"""Validate the Malloy model and dashboard queries against independent DuckDB SQL.

Nothing here expects particular totals for the current data, so a legitimate
refresh does not break it. Three kinds of check:

  [A] Data integrity    rules the published file must always satisfy (FAIL), and
                        changes in the source worth a human look (WARN only).
  [B] Malloy = DuckDB   the model is run live through malloyyo and every result is
                        compared with SQL written separately from the model, on
                        the same Parquet bytes, under several filter settings.
  [C] Pinned baseline   the same comparison on the fixed 2026-11-30 snapshot, plus
                        its recorded values. That file never changes, so a failure
                        means a definition changed, not the data.

The model is copied to a temporary folder and pointed at the file under test;
the project files are never modified.

usage: python3 -I scripts/validate_model.py [PARQUET] [--no-baseline]
  PARQUET        default data/building_permits.parquet
  --no-baseline  skip [C] (it reads the snapshot from Git history, so it needs a
                 full clone, not a shallow one)
Needs: duckdb (requirements.txt) and the malloyyo CLI on PATH.
Exit code: 0 = no failures (warnings allowed), 1 = a check failed or could not run.
"""
import datetime, hashlib, json, os, pathlib, re, shutil, subprocess, sys, tempfile
import duckdb

ROOT = pathlib.Path(__file__).resolve().parent.parent
MODEL_DIR = pathlib.Path("datasets/seattle_building_permits")
BASELINE_COMMIT = "03de85c"   # initial commit: the 2026-11-30 snapshot
BASELINE_SHA256 = "b7a66875727f5df8fab7cbeda09521b147aebcf939fde49a7f03ff0fe1b34f53"
TOL = 1e-9

counts = {"OK": 0, "FAIL": 0, "WARN": 0}
def report(level, label, detail=""):
    counts[level] += 1
    print(f"  {level:4} {label}{'  ' + detail if detail else ''}")
def check(ok, label, detail=""):
    report("OK" if ok else "FAIL", label, detail)
    return ok


# ---------- Running Malloy ----------
class Malloy:
    """The project's model, pointed at one local Parquet file, run by malloyyo."""
    def __init__(self, parquet):
        self.tmp = tempfile.TemporaryDirectory()
        root = pathlib.Path(self.tmp.name)
        shutil.copytree(ROOT / "datasets", root / "datasets")
        shutil.copy(ROOT / "malloy-config.json", root)
        model = root / MODEL_DIR / "building_permits.malloy"
        text, n = re.subn(r"duckdb\.table\('[^']*'\)", lambda _: f"duckdb.table('{parquet}')",
                          model.read_text(encoding="utf-8"))
        if n != 1:
            sys.exit(f"ERROR: expected one duckdb.table(...) in {model.name}, found {n}")
        model.write_text(text, encoding="utf-8")
        self.proc = subprocess.Popen(
            ["malloyyo", "mcp", "--develop", "-C", str(root)], text=True, cwd=root,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            env={**os.environ, "MALLOYYO_NO_UPDATE_CHECK": "1"})
        self.id = 0
        self._call("initialize", {"protocolVersion": "2024-11-05", "capabilities": {},
                                  "clientInfo": {"name": "validate_model", "version": "1"}})
        self._send({"jsonrpc": "2.0", "method": "notifications/initialized"})

    def _send(self, msg):
        self.proc.stdin.write(json.dumps(msg) + "\n"); self.proc.stdin.flush()

    def _call(self, method, params):
        self.id += 1
        self._send({"jsonrpc": "2.0", "id": self.id, "method": method, "params": params})
        for line in self.proc.stdout:
            msg = json.loads(line)
            if msg.get("id") == self.id:
                if "error" in msg:
                    raise RuntimeError(msg["error"])
                return msg["result"]
        raise RuntimeError("malloyyo exited")

    def run(self, file, malloy, givens=None):
        args = {"model_ref": str(MODEL_DIR / file), "malloy": malloy}
        if givens:
            args["givens"] = givens
        res = self._call("tools/call", {"name": "query", "arguments": args})["structuredContent"]
        if not res.get("ok"):
            raise RuntimeError(json.dumps(res.get("problems", res))[:500])
        if res["rows_returned"] != res["row_count"]:
            raise RuntimeError(f"truncated result: {res['rows_returned']} of {res['row_count']} rows")
        return res["rows"]

    def close(self):
        self.proc.kill(); self.proc.wait(); self.tmp.cleanup()


# ---------- Independent DuckDB definitions ----------
# Deliberately restated from data_quality.md instead of reusing Malloy's generated SQL.
def connect(parquet):
    c = duckdb.connect()
    c.execute(f"""
    CREATE VIEW raw AS SELECT * FROM '{parquet}';
    CREATE VIEW p AS
    SELECT *,
      year(issued_date) AS iy, year(applied_date) AS ay,
      if(permit_class_mapped = 'N/A', 'Not classified', permit_class_mapped) AS cls,
      if(starts_with(permit_type_mapped, 'ECA and Shoreline'), 'ECA/shoreline exemption', permit_type_mapped) AS ptype,
      CASE WHEN permit_type_mapped <> 'Building' THEN
             if(starts_with(permit_type_mapped, 'ECA and Shoreline'), 'ECA/shoreline exemption', permit_type_mapped)
           WHEN permit_type_desc = 'New' THEN 'New building'
           WHEN permit_type_desc = 'Addition/Alteration' THEN 'Addition/alteration'
           WHEN permit_type_desc IN ('Tenant Improvment', 'Tenant Improvement Pre-Approval') THEN 'Tenant improvement'
           ELSE 'Other building work' END AS wtype,
      if(length(original_zip) = 5 AND translate(original_zip, '0123456789', '') = '', original_zip, NULL) AS zip,
      permit_type_mapped = 'Building' AND issued_date IS NOT NULL
        AND coalesce(status_current NOT IN ('Expired','Withdrawn','Canceled','Denied'), true) AS housing,
      CASE WHEN permit_type_mapped = 'Building' AND issued_date IS NOT NULL AND est_project_cost > 0
           THEN est_project_cost END AS cost,
      CASE WHEN applied_date <= issued_date THEN date_diff('day', applied_date, issued_date) END AS d2i,
      applied_date IS NOT NULL AND issued_date IS NULL
        AND coalesce(status_current NOT IN ('Withdrawn','Canceled','Denied','Expired','Closed'), true) AS is_open,
      coalesce(applied_date >= TIMESTAMP '2018-01-01' AND total_days_plan_review IS NOT NULL, false) AS rev,
      CASE WHEN rev AND total_days_plan_review >= 0 THEN total_days_plan_review END AS total_rev,
      CASE WHEN rev AND days_plan_review_city >= 0 THEN days_plan_review_city END AS city_rev,
      CASE WHEN rev AND days_out_corrections >= 0 THEN days_out_corrections END AS corr,
      CASE WHEN rev THEN number_review_cycles END AS cycles
    FROM raw""")
    return c

M = {  # measure: SQL
 "permit_count": "count(*)", "permits_applied": "count(applied_date)",
 "permits_issued": "count(issued_date)", "permits_completed": "count(completed_date)",
 "new_building_permits_issued": "count(*) FILTER (WHERE issued_date IS NOT NULL AND permit_type_mapped='Building' AND permit_type_desc='New')",
 "application_issued_share": "count(issued_date) FILTER (WHERE applied_date IS NOT NULL) / nullif(count(applied_date), 0)",
 "open_applications": "count(*) FILTER (WHERE is_open)",
 "permitted_units_added": "coalesce(sum(housing_units_added) FILTER (WHERE housing), 0)",
 "permitted_units_removed": "coalesce(sum(housing_units_removed) FILTER (WHERE housing), 0)",
 "permitted_net_units": "coalesce(sum(housing_units) FILTER (WHERE housing), 0)",
 "housing_permits": "count(*) FILTER (WHERE housing AND housing_units_added > 0)",
 "permitted_units_added_on_child_permits": "coalesce(sum(housing_units_added) FILTER (WHERE housing AND parent_permit_num IS NOT NULL), 0)",
 "cost_permits": "count(cost)", "total_estimated_cost": "coalesce(sum(cost), 0)",
 "average_estimated_cost": "avg(cost)",
 "cost_reporting_share": "count(cost) / nullif(count(*) FILTER (WHERE permit_type_mapped='Building' AND issued_date IS NOT NULL), 0)",
 "timed_permits": "count(d2i)", "average_days_to_issue": "avg(d2i)",
 "same_day_issue_share": "count(*) FILTER (WHERE d2i = 0) / nullif(count(d2i), 0)",
 "reviewed_permits": "count(*) FILTER (WHERE rev)",
 "average_total_review_days": "avg(total_rev)", "average_city_review_days": "avg(city_rev)",
 "average_applicant_correction_days": "avg(corr)", "average_review_cycles": "avg(cycles)",
}
BAND = """CASE WHEN cost < 1e4 THEN '1. Under $10K' WHEN cost < 1e5 THEN '2. $10K-100K' WHEN cost < 1e6 THEN '3. $100K-1M'
  WHEN cost < 1e7 THEN '4. $1M-10M' WHEN cost < 1e8 THEN '5. $10M-100M' ELSE '6. $100M+' END"""

def grouped(where, keys, measures):
    k = ", ".join(f"{e} AS {n}" for n, e in keys.items())
    m = ", ".join(f"{M[x]} AS {x}" for x in measures)
    return f"SELECT {k + ', ' if k else ''}{m} FROM p WHERE {where}" + (" GROUP BY ALL" if k else "")

def ranked(where, keys, col, name, n):
    """Nearest-rank median: the value at position ceil(n/2) in sorted order."""
    k = ", ".join(f"{e} AS {a}" for a, e in keys.items()) or "1 AS _"
    part = ", ".join(keys) or "_"
    sel = "".join(a + ", " for a in keys)
    return f"""WITH x AS (SELECT {k}, {col} AS v FROM p WHERE {col} IS NOT NULL AND {where}),
      r AS (SELECT *, row_number() OVER (PARTITION BY {part} ORDER BY v) rn, count(*) OVER (PARTITION BY {part}) n FROM x)
      SELECT {sel}min(v) FILTER (WHERE rn = (n + 1) // 2) AS {name}, max(n) AS {n} FROM r""" + \
      (" GROUP BY ALL" if keys else " HAVING count(*) > 0")


# ---------- Comparison ----------
def norm(v):
    if isinstance(v, bool) or v is None: return v
    if isinstance(v, (datetime.datetime, datetime.date)): return v.isoformat()[:10]
    if isinstance(v, str):
        return v[:10] if re.match(r"\d{4}-\d\d-\d\d", v) else v
    return float(v)

def same(a, b):
    if isinstance(a, float) and isinstance(b, float):
        return abs(a - b) <= TOL * max(1.0, abs(b))
    return a == b

def compare(label, malloy_rows, cur, keys=()):
    cols = [d[0] for d in cur.description]
    sql_rows = [dict(zip(cols, map(norm, r))) for r in cur.fetchall()]
    rows = [{k: norm(v) for k, v in r.items()} for r in malloy_rows]
    for r in rows:              # truncated years arrive as '2024-01-01'
        for k in keys:
            if k.endswith("_year") and isinstance(r[k], str): r[k] = float(r[k][:4])
    if not keys and rows and all(v in (None, 0.0) for r in rows for v in r.values()) and not sql_rows:
        sql_rows = rows         # an aggregate over no rows: one empty row versus none
    key = lambda r: tuple(str(r[k]) for k in keys)
    a, b = {key(r): r for r in rows}, {key(r): r for r in sql_rows}
    bad = []
    if len(rows) != len(a) or len(sql_rows) != len(b): bad.append("duplicate group keys")
    if set(a) != set(b): bad.append(f"groups differ: {sorted(set(a) ^ set(b))[:5]}")
    cells = 0
    for k in set(a) & set(b):
        if set(a[k]) != set(b[k]):
            bad.append(f"columns differ: {sorted(set(a[k]) ^ set(b[k]))}"); break
        for col in a[k]:
            cells += 1
            if not same(a[k][col], b[k][col]):
                bad.append(f"{'/'.join(k)} {col}: malloy={a[k][col]} duckdb={b[k][col]}")
    check(not bad, label, "; ".join(bad[:4]) if bad else f"{len(rows)} rows, {cells} values")


# ---------- [A] Data integrity ----------
def integrity(c, base):
    print("\n[A] Data integrity")
    one = lambda s: c.execute(s).fetchone()
    n, uniq, nulls = one("SELECT count(*), count(DISTINCT permit_num), count(*) - count(permit_num) FROM raw")
    check(n > 0, "has rows", f"{n:,}")
    check(uniq == n and nulls == 0, "permit_num is unique and never null")
    types = [t for _, t, *_ in c.execute("DESCRIBE raw").fetchall()]
    check(len(types) == 41 and {t: types.count(t) for t in set(types)} ==
          {"VARCHAR": 22, "INTEGER": 9, "TIMESTAMP": 7, "DOUBLE": 2, "DECIMAL(18,4)": 1}, "41 columns with the documented types")
    check(one("SELECT count(*) FROM raw WHERE least(applied_date, issued_date, completed_date) < TIMESTAMP '1901-01-01'")[0] == 0,
          "no 1900 placeholder dates left")
    limit = datetime.datetime.now(datetime.timezone.utc).date() + datetime.timedelta(days=1)
    latest = one("SELECT max(applied_date), max(issued_date), max(completed_date) FROM raw")
    check(all(d is not None and d.date() <= limit for d in latest), "latest activity dates exist and are not in the future",
          "applied {:%Y-%m-%d}, issued {:%Y-%m-%d}, completed {:%Y-%m-%d}".format(*latest))
    check(one("SELECT count(*) FROM (SELECT DISTINCT permit_num, cls FROM p) HAVING bool_and(cls IN ('Residential','Non-Residential','Not classified'))") is not None,
          "project classes are the three the dashboards use")
    if base:
        c.execute(f"CREATE VIEW base AS SELECT * FROM '{base}'")
        check([r[:2] for r in c.execute("DESCRIBE raw").fetchall()] == [r[:2] for r in c.execute("DESCRIBE base").fetchall()],
              "column names, order and types match the baseline")
        bn = one("SELECT count(*) FROM base")[0]
        gone = one("SELECT count(*) FROM base ANTI JOIN raw USING (permit_num)")[0]
        check(gone <= bn * 0.01, "no more than 1% of baseline permits disappeared", f"{gone:,} of {bn:,}")
        older = [f for f, l in zip(("applied_date", "issued_date", "completed_date"), latest)
                 if l < one(f"SELECT max({f}) FROM base")[0]]
        check(not older, "latest dates are not older than the baseline", ", ".join(older))
        # A human should look at these, but they can be legitimate.
        for col in ("status_current", "permit_type_mapped", "permit_type_desc", "housing_category", "permit_class_mapped"):
            new = [r[0] for r in c.execute(f"SELECT DISTINCT {col} FROM raw EXCEPT SELECT DISTINCT {col} FROM base").fetchall()]
            report("WARN" if new else "OK", f"{col}: values not in the baseline", f"{new} - check the model's rules for them" if new else "none")
        shifted = []
        for (col, *_) in c.execute("DESCRIBE raw").fetchall():
            a = one(f'SELECT count("{col}") / count(*) FROM raw')[0]; b = one(f'SELECT count("{col}") / count(*) FROM base')[0]
            if abs(a - b) > 0.05: shifted.append(f"{col} {b:.1%} -> {a:.1%}")
        report("WARN" if shifted else "OK", "columns whose fill rate moved more than 5 points since the baseline", "; ".join(shifted) or "none")


# ---------- [B] Malloy = DuckDB ----------
YEAR_ALL = (1900, 2999)
def scenarios(c):
    last = c.execute("SELECT max(iy) FROM p").fetchone()[0]
    return [  # label, givens sent to Malloy, then the same filter in SQL: class, types, (first, last year)
        ("default (2018 onward)", {}, None, [], (2018, 2999)),
        ("what the slider sends", {"YEAR_RANGE": f"[2018 to {last}]"}, None, [], (2018, last)),
        ("all years", {"YEAR_RANGE": "[1900 to 2999]"}, None, [], YEAR_ALL),
        ("Residential", {"PROJECT_CLASS": "Residential"}, "Residential", [], (2018, 2999)),
        ("Non-Residential, 2020-2024", {"PROJECT_CLASS": "Non-Residential", "YEAR_RANGE": "[2020 to 2024]"}, "Non-Residential", [], (2020, 2024)),
        ("Building + Demolition", {"PERMIT_TYPE": "Building, Demolition"}, None, ["Building", "Demolition"], (2018, 2999)),
        ("Not classified, all years", {"PROJECT_CLASS": "Not classified", "YEAR_RANGE": "[1900 to 2999]"}, "Not classified", [], YEAR_ALL),
        ("Residential Roof, latest year", {"PROJECT_CLASS": "Residential", "PERMIT_TYPE": "Roof", "YEAR_RANGE": f"[{last} to {last}]"}, "Residential", ["Roof"], (last, last)),
    ]

def model_vs_duckdb(m, c):
    print("\n[B1] Model measures and views (unfiltered)")
    src = "run: building_permits -> "
    run = lambda q: m.run("building_permits.malloy", src + q)
    compare(f"all {len(M)} measures", run("{ aggregate: " + ", ".join(M) + " }"), c.execute(grouped("true", {}, M)))
    iss, app = {"issued_year": "iy"}, {"applied_year": "ay"}
    wt = {"project_class": "cls", "work_type": "wtype"}
    for view, where, keys, ms in [
        ("activity_by_issued_year", "iy IS NOT NULL", iss, ["permits_issued", "new_building_permits_issued", "permits_completed"]),
        ("issued_by_year_and_class", "iy IS NOT NULL", {**iss, "project_class": "cls"}, ["permits_issued"]),
        ("issued_by_work_type", "iy IS NOT NULL", {"permit_type": "ptype", "work_type": "wtype"}, ["permits_issued"]),
        ("housing_by_issued_year", "housing", iss, ["permitted_units_added", "permitted_units_removed", "permitted_net_units", "housing_permits"]),
        ("housing_by_category", "housing", {"housing_category": "housing_category"}, ["permitted_net_units", "permitted_units_added", "housing_permits"]),
        ("housing_by_zip", "housing", {"zip_code": "zip"}, ["permitted_net_units", "permitted_units_added", "housing_permits"]),
        ("cost_by_issued_year", "permit_type_mapped='Building' AND iy IS NOT NULL", iss, ["cost_permits", "total_estimated_cost", "average_estimated_cost", "cost_reporting_share"]),
        ("cost_distribution", "cost IS NOT NULL", {"estimated_cost_band": BAND}, ["cost_permits", "total_estimated_cost"]),
        ("efficiency_by_application_year", "ay IS NOT NULL", app, EFF),
    ]:
        compare(view, run(view), c.execute(grouped(where, keys, ms)), tuple(keys))
    for view, keys, col, name, n in MEDIANS:
        compare(view, run(view), c.execute(ranked("true", keys, col, name, n)), tuple(keys))

EFF = ["permits_applied", "application_issued_share", "open_applications", "timed_permits", "average_days_to_issue",
       "same_day_issue_share", "reviewed_permits", "average_city_review_days", "average_applicant_correction_days", "average_review_cycles"]
_iss, _app, _wt = {"issued_year": "iy"}, {"applied_year": "ay"}, {"project_class": "cls", "work_type": "wtype"}
MEDIANS = [
    ("median_estimated_cost", {}, "cost", "median_estimated_cost", "cost_permits"),
    ("median_estimated_cost_by_issued_year", _iss, "cost", "median_estimated_cost", "cost_permits"),
    ("median_estimated_cost_by_work_type", _wt, "cost", "median_estimated_cost", "cost_permits"),
    ("median_days_to_issue_by_application_year", _app, "d2i", "median_days_to_issue", "timed_permits"),
    ("median_days_to_issue_by_work_type", _wt, "d2i", "median_days_to_issue", "timed_permits"),
    ("median_city_review_days_by_application_year", _app, "city_rev", "median_city_review_days", "reviewed_permits"),
    ("median_applicant_correction_days_by_application_year", _app, "corr", "median_applicant_correction_days", "reviewed_permits"),
]

def dashboards_vs_duckdb(m, c):
    print("\n[B2] Every dashboard query, under several filter settings")
    compare("data_freshness", m.run("dashboards/site_common.malloy", "run: data_freshness"), c.execute("""
      SELECT max(applied_date)::date latest_applied_date, max(issued_date)::date latest_issued_date, max(completed_date)::date latest_completed_date,
        year(max(issued_date)) latest_issue_year, year(max(applied_date)) latest_application_year, count(*) permit_records FROM raw"""))
    for label, givens, cls, types, (y0, y1) in scenarios(c):
        f = "true" + (f" AND cls = '{cls}'" if cls else "")
        fi_types = " AND ptype IN (" + ", ".join(f"'{t}'" for t in types) + ")" if types else ""
        f += fi_types
        fi, fa = f"{f} AND iy BETWEEN {y0} AND {y1}", f"{f} AND ay BETWEEN {y0} AND {y1}"
        one = lambda q: m.run("dashboards/construction_housing.malloy", "run: " + q, givens)
        two = lambda q: m.run("dashboards/costs_efficiency.malloy", "run: " + q, givens)
        t = lambda q: f"{label}: {q}"
        for q, where, keys, ms in [
            ("construction_housing", fi, {}, ["permits_issued", "permitted_units_added", "permitted_net_units", "permitted_units_removed", "permitted_units_added_on_child_permits", "housing_permits"]),
            ("issued_by_year", fi, {"issue_year": "iy"}, ["permits_issued", "new_building_permits_issued"]),
            ("issued_by_year_and_class", fi, {"issue_year": "iy", "project_class": "cls"}, ["permits_issued"]),
            ("housing_by_year", fi + " AND housing", {"issue_year": "iy"}, ["permitted_units_added", "permitted_units_removed", "permitted_net_units"]),
        ]:
            compare(t(q), one(q), c.execute(grouped(where, keys, ms)), tuple(keys))
        compare(t("housing_by_year_and_category"), one("housing_by_year_and_category"), c.execute(
            "SELECT * FROM (" + grouped(fi + " AND housing", {"issue_year": "iy", "housing_category_label": "if(housing_category='N/A','Not categorized',housing_category)"},
            ["permitted_units_added", "permitted_net_units"]) + ") WHERE permitted_units_added > 0"), ("issue_year", "housing_category_label"))
        # Top 10: ties at the cutoff may legitimately pick different ZIPs, so check each ZIP's values and the ranked totals.
        z = grouped(fi + " AND housing AND zip IS NOT NULL", {"zip_code": "zip"}, ["permitted_net_units", "permitted_units_added", "housing_permits"])
        top = one("top_zip_codes")
        chosen = ", ".join(f"'{r['zip_code']}'" for r in top) or "''"
        compare(t("top_zip_codes values"), top, c.execute(f"SELECT * FROM ({z}) WHERE zip_code IN ({chosen})"), ("zip_code",))
        want = [float(r[0]) for r in c.execute(f"SELECT permitted_net_units FROM ({z}) ORDER BY 1 DESC LIMIT 10").fetchall()]
        check([float(r["permitted_net_units"]) for r in top] == want, t("top_zip_codes ranking"))

        compare(t("costs_efficiency"), two("costs_efficiency"), c.execute(f"""SELECT
            count(cost) FILTER (WHERE iy BETWEEN {y0} AND {y1}) cost_permits_in_years,
            count(*) FILTER (WHERE ay BETWEEN {y0} AND {y1}) applications,
            count(issued_date) FILTER (WHERE ay BETWEEN {y0} AND {y1}) / nullif(count(*) FILTER (WHERE ay BETWEEN {y0} AND {y1}), 0) applications_issued_share,
            count(*) FILTER (WHERE is_open AND ay BETWEEN {y0} AND {y1}) open_applications_in_years FROM p WHERE {f}"""))
        for q, where, keys, col, name, n in [
            ("kpi_median_cost", fi, {}, "cost", "median_estimated_cost", "cost_permits"),
            ("kpi_median_days_to_issue", fa, {}, "d2i", "median_days_to_issue", "timed_permits"),
            ("median_cost_by_year", fi, _iss, "cost", "median_estimated_cost", "cost_permits"),
            ("median_days_by_work_type", fa, _wt, "d2i", "median_days_to_issue", "timed_permits"),
            ("city_review_by_year", fa, _app, "city_rev", "median_city_review_days", "reviewed_permits"),
            ("correction_by_year", fa, _app, "corr", "median_applicant_correction_days", "reviewed_permits"),
        ]:
            compare(t(q), two(q), c.execute(ranked(where, keys, col, name, n)), tuple(keys))
        compare(t("cohort_status_by_year"), two("cohort_status_by_year"), c.execute(grouped(fa, _app, EFF)), ("applied_year",))
        compare(t("cost_distribution_filtered"), two("cost_distribution_filtered"), c.execute(
            grouped(fi + " AND cost IS NOT NULL", {"estimated_cost_band": BAND}, ["cost_permits", "total_estimated_cost"])), ("estimated_cost_band",))


# ---------- [C] Pinned baseline ----------
# Values recorded on 2026-11-30 for the fixed snapshot. Do NOT update them after a
# data refresh; change them only with a deliberate change to a definition.
PINNED = dict(permit_count=194541, permits_applied=148259, permits_issued=141473, permits_completed=108440,
  new_building_permits_issued=23849, open_applications=4651, permitted_units_added=155884, permitted_units_removed=1432,
  permitted_net_units=154452, housing_permits=24231, permitted_units_added_on_child_permits=12076, cost_permits=121913,
  total_estimated_cost=60756040463.8028, average_estimated_cost=498355.71648472926, cost_reporting_share=0.9623317677704543,
  timed_permits=139301, average_days_to_issue=96.78929799498927, same_day_issue_share=0.3139532379523478, reviewed_permits=33145,
  average_total_review_days=158.67576069203315, average_city_review_days=89.26605283018868,
  average_applicant_correction_days=80.0949542330369, average_review_cycles=2.546477598431136)
PINNED_BY_YEAR = {  # 2018-2026
  ("activity_by_issued_year", "permits_issued"): [7570, 7825, 6161, 6531, 6446, 5848, 5853, 6334, 5856],
  ("activity_by_issued_year", "new_building_permits_issued"): [1130, 1279, 1009, 1008, 1146, 1102, 1031, 1101, 1244],
  ("housing_by_issued_year", "permitted_units_added"): [7572, 10328, 8505, 13260, 8555, 5820, 6724, 6313, 3938],
  ("housing_by_issued_year", "permitted_units_removed"): [63, 115, 29, 35, 30, 90, 32, 144, 234],
  ("housing_by_issued_year", "permitted_net_units"): [7509, 10213, 8476, 13225, 8525, 5730, 6692, 6169, 3704],
  ("cost_by_issued_year", "cost_permits"): [6708, 6817, 5238, 5560, 5534, 5066, 5053, 5324, 4940],
  ("cost_by_issued_year", "total_estimated_cost"): [3651723405.78, 4584099364.74, 2797161982.1, 3721010298.87, 3331066211.86, 2675751382, 2274873979.55, 2328294155.6128, 1976679284.29],
  ("median_estimated_cost_by_issued_year", "median_estimated_cost"): [57000, 70000, 75000, 75000, 100000, 100000, 109660, 100000, 120000],
  ("median_days_to_issue_by_application_year", "median_days_to_issue"): [39, 34, 48, 57, 61, 55, 55, 55, 28],
  ("median_city_review_days_by_application_year", "median_city_review_days"): [84, 55, 52, 65, 57, 41, 47, 50, 34],
  ("median_applicant_correction_days_by_application_year", "median_applicant_correction_days"): [27, 22, 32, 28, 29, 26, 24, 17, 12],
  ("efficiency_by_application_year", "permits_applied"): [8409, 7646, 6550, 7056, 6770, 5603, 6064, 6257, 5720],
  ("efficiency_by_application_year", "open_applications"): [152, 146, 217, 242, 275, 408, 444, 607, 1810],
  ("efficiency_by_application_year", "timed_permits"): [7962, 7173, 6085, 6591, 6139, 5106, 5544, 5567, 3863],
  ("efficiency_by_application_year", "reviewed_permits"): [3544, 3935, 3811, 4086, 3995, 3526, 3840, 3889, 2519],
}
PINNED_CATEGORY = {"Large Multifamily": (108453, 108484, 1379), "Middle Housing": (33934, 34000, 17762), "N/A": (10222, 11194, 3686),
  "Multifamily - Other": (842, 847, 426), "Single-Family Add/Alt": (576, 708, 634), "Pre-Approved DADU Plans": (342, 342, 289),
  "Commercial Add/Alt": (83, 309, 55)}

def baseline_file(folder):
    """The pinned snapshot from Git history, verified by SHA-256; None if unavailable."""
    res = subprocess.run(["git", "-C", str(ROOT), "show", f"{BASELINE_COMMIT}:data/building_permits.parquet"], capture_output=True)
    if res.returncode or hashlib.sha256(res.stdout).hexdigest() != BASELINE_SHA256:
        return None
    path = pathlib.Path(folder) / "baseline.parquet"
    path.write_bytes(res.stdout)
    return path

def pinned(m):
    print("\n[C2] Recorded values for the pinned snapshot")
    run = lambda q: m.run("building_permits.malloy", "run: building_permits -> " + q)
    row = run("{ aggregate: " + ", ".join(PINNED) + " }")[0]
    for k, want in PINNED.items():
        check(same(norm(row[k]), float(want)), k, f"malloy={row[k]} recorded={want}")
    check(run("median_estimated_cost")[0]["median_estimated_cost"] == 60000, "median_estimated_cost", "recorded=60000")
    for (view, col), want in PINNED_BY_YEAR.items():
        got = {}
        for r in run(view):
            y = next(v for k, v in r.items() if k.endswith("_year"))
            if y is not None: got[int(str(y)[:4])] = norm(r[col])
        check(all(y in got and same(got[y], float(w)) for y, w in zip(range(2018, 2027), want)), f"{view}.{col}, 2018-2026")
    got = {r["housing_category"]: (r["permitted_net_units"], r["permitted_units_added"], r["housing_permits"]) for r in run("housing_by_category")}
    check(got == PINNED_CATEGORY, "housing_by_category")


def main():
    args = sys.argv[1:]
    use_base = "--no-baseline" not in args
    paths = [a for a in args if not a.startswith("--")]
    if any(a.startswith("--") and a != "--no-baseline" for a in args) or len(paths) > 1:
        sys.exit(__doc__)
    parquet = pathlib.Path(paths[0]).resolve() if paths else ROOT / "data/building_permits.parquet"
    if not shutil.which("malloyyo"):
        sys.exit("ERROR: malloyyo is not on PATH (npm install -g @malloydata/malloyyo)")
    print(f"File under test: {parquet}\nSHA-256: {hashlib.sha256(parquet.read_bytes()).hexdigest()}")
    with tempfile.TemporaryDirectory() as tmp:
        base = baseline_file(tmp) if use_base else None
        if use_base and not base:
            report("FAIL", "pinned baseline not found in Git history", "use a full clone, or --no-baseline to skip it")
        c = connect(parquet)
        integrity(c, base)
        m = Malloy(parquet)
        try:
            model_vs_duckdb(m, c); dashboards_vs_duckdb(m, c)
        finally:
            m.close()
        if base:
            print("\n[C1] Pinned snapshot: Malloy = DuckDB")
            m = Malloy(base)
            try:
                model_vs_duckdb(m, connect(base)); pinned(m)
            finally:
                m.close()
    print(f"\nRESULT: {counts['OK']} passed, {counts['FAIL']} failed, {counts['WARN']} warning(s)"
          + ("" if base else " (pinned baseline NOT checked)"))
    sys.exit(1 if counts["FAIL"] else 0)

if __name__ == "__main__":
    main()
