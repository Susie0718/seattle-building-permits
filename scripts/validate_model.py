"""Model validation: recompute key Malloy measures with independent DuckDB SQL.

Snapshot check. The expected values below are the Malloy results recorded on
2026-11-30 for the data as last updated 2026-11-28; after a data refresh, re-run
the Malloy queries and update them before comparing.

usage: python3 -I scripts/validate_model.py data/building_permits.parquet
"""
import sys, duckdb

PARQUET = sys.argv[1]
c = duckdb.connect()
c.execute(f"""
CREATE VIEW p AS
SELECT *,
  permit_type_mapped = 'Building' AND issued_date IS NOT NULL
    AND coalesce(status_current NOT IN ('Expired','Withdrawn','Canceled','Denied'), true) AS housing_scope,
  CASE WHEN permit_type_mapped = 'Building' AND issued_date IS NOT NULL AND est_project_cost > 0
       THEN est_project_cost END AS cost,
  CASE WHEN applied_date <= issued_date THEN date_diff('day', applied_date, issued_date) END AS d2i,
  applied_date >= TIMESTAMP '2018-01-01' AND total_days_plan_review IS NOT NULL AS rev
FROM '{PARQUET}'
""")

fails = 0
def check(label, got, exp, tol=1e-9):
    global fails
    ok = (got is None and exp is None) or (got is not None and exp is not None and abs(float(got) - float(exp)) <= tol * max(1, abs(float(exp))))
    fails += not ok
    print(f"  {'OK ' if ok else 'BAD'} {label:44} malloy={exp!s:>22}  duckdb={got!s:>22}")

print("\n[1] Overall measures")
overall = dict(
 permit_count=("count(*)",194541), permits_applied=("count(applied_date)",148259),
 permits_issued=("count(issued_date)",141473), permits_completed=("count(completed_date)",108440),
 new_building_permits_issued=("count(*) FILTER (WHERE issued_date IS NOT NULL AND permit_type_mapped='Building' AND permit_type_desc='New')",23849),
 open_applications=("count(*) FILTER (WHERE applied_date IS NOT NULL AND issued_date IS NULL AND status_current NOT IN ('Withdrawn','Canceled','Denied','Expired','Closed'))",4651),
 permitted_units_added=("sum(housing_units_added) FILTER (WHERE housing_scope)",155884),
 permitted_units_removed=("sum(housing_units_removed) FILTER (WHERE housing_scope)",1432),
 permitted_net_units=("sum(housing_units) FILTER (WHERE housing_scope)",154452),
 housing_permits=("count(*) FILTER (WHERE housing_scope AND housing_units_added>0)",24231),
 permitted_units_added_on_child_permits=("sum(housing_units_added) FILTER (WHERE housing_scope AND parent_permit_num IS NOT NULL)",12076),
 cost_permits=("count(cost)",121913),
 total_estimated_cost=("sum(cost)",60756040463.8028),
 average_estimated_cost=("avg(cost)",498355.71648472926),
 cost_reporting_share=("count(cost) / count(*) FILTER (WHERE permit_type_mapped='Building' AND issued_date IS NOT NULL)",0.9623317677704543),
 timed_permits=("count(d2i)",139301), average_days_to_issue=("avg(d2i)",96.78929799498927),
 same_day_issue_share=("count(*) FILTER (WHERE d2i=0) / count(d2i)",0.3139532379523478),
 reviewed_permits=("count(*) FILTER (WHERE rev)",33145),
 average_total_review_days=("avg(total_days_plan_review) FILTER (WHERE rev AND total_days_plan_review>=0)",158.67576069203315),
 average_city_review_days=("avg(days_plan_review_city) FILTER (WHERE rev AND days_plan_review_city>=0)",89.26605283018868),
 average_applicant_correction_days=("avg(days_out_corrections) FILTER (WHERE rev AND days_out_corrections>=0)",80.0949542330369),
 average_review_cycles=("avg(number_review_cycles) FILTER (WHERE rev)",2.546477598431136),
)
row = c.execute("SELECT " + ", ".join(f"{e} AS {k}" for k,(e,_) in overall.items()) + " FROM p").fetchone()
for (k,(_,exp)),got in zip(overall.items(), row): check(k, got, exp)

print("\n[2] By issued year, 2018-2026")
exp_year = {  # yr: issued, new_bldg, added, removed, net, housing_permits, cost_permits, total_cost, reporting_share
 2018:(7570,1130,7572,63,7509,1105,6708,3651723405.78,0.9731611780066735),
 2019:(7825,1279,10328,115,10213,1188,6817,4584099364.74,0.9852579852579852),
 2020:(6161,1009,8505,29,8476,1110,5238,2797161982.1,0.993739328400683),
 2021:(6531,1008,13260,35,13225,1156,5560,3721010298.87,0.9965943717512099),
 2022:(6446,1146,8555,30,8525,1259,5534,3331066211.86,0.9983763305069457),
 2023:(5848,1102,5820,90,5730,1228,5066,2675751382,0.9982266009852216),
 2024:(5853,1031,6724,32,6692,1192,5053,2274873979.55,0.9988139948606444),
 2025:(6334,1101,6313,144,6169,1336,5324,2328294155.6128,0.9979381443298969),
 2026:(5856,1244,3938,234,3704,1336,4940,1976679284.29,0.9985850010107136)}
names = ["permits_issued","new_building_permits_issued","permitted_units_added","permitted_units_removed","permitted_net_units","housing_permits","cost_permits","total_estimated_cost","cost_reporting_share"]
rows = c.execute("""SELECT year(issued_date), count(*), count(*) FILTER (WHERE permit_type_mapped='Building' AND permit_type_desc='New'),
  coalesce(sum(housing_units_added) FILTER (WHERE housing_scope),0), coalesce(sum(housing_units_removed) FILTER (WHERE housing_scope),0),
  coalesce(sum(housing_units) FILTER (WHERE housing_scope),0), count(*) FILTER (WHERE housing_scope AND housing_units_added>0),
  count(cost), sum(cost), count(cost) / count(*) FILTER (WHERE permit_type_mapped='Building')
  FROM p WHERE issued_date >= TIMESTAMP '2018-01-01' GROUP BY 1 ORDER BY 1""").fetchall()
for r in rows:
    bad = [n for n,g,e in zip(names, r[1:], exp_year[r[0]]) if abs(float(g)-float(e)) > 1e-9*max(1,abs(float(e)))]
    fails += bool(bad)
    print(f"  {'OK ' if not bad else 'BAD'} {r[0]}: issued={r[1]} new={r[2]} added={r[3]} removed={r[4]} net={r[5]} housing_permits={r[6]} cost_permits={r[7]} total=${float(r[8]):,.2f} share={float(r[9]):.4f} {bad or ''}")

print("\n[3] Housing by category (all issued years)")
exp_cat = {"Large Multifamily":(108453,108484,1379),"Middle Housing":(33934,34000,17762),"N/A":(10222,11194,3686),
 "Multifamily - Other":(842,847,426),"Single-Family Add/Alt":(576,708,634),"Pre-Approved DADU Plans":(342,342,289),"Commercial Add/Alt":(83,309,55)}
for cat,net,add,hp in c.execute("SELECT housing_category, sum(housing_units), sum(housing_units_added), count(*) FILTER (WHERE housing_units_added>0) FROM p WHERE housing_scope GROUP BY 1 ORDER BY 2 DESC").fetchall():
    ok = (net,add,hp) == exp_cat[cat]; fails += not ok
    print(f"  {'OK ' if ok else 'BAD'} {cat:24} net={net} added={add} permits={hp}")

print("\n[4] Medians: Malloy nearest-rank view vs DuckDB quantile_disc and explicit rank (median() = interpolated, reference only)")
def medians(label, col, grp, where, exp):
    global fails
    g = f"year({grp})" if grp else "1"
    sql = f"""WITH x AS (SELECT {g} AS g, {col} AS v FROM p WHERE {col} IS NOT NULL AND {where}),
      r AS (SELECT g, v, row_number() OVER (PARTITION BY g ORDER BY v) rn, count(*) OVER (PARTITION BY g) n FROM x)
      SELECT g, (SELECT quantile_disc(v,0.5) FROM x WHERE x.g=r.g) qd, min(v) FILTER (WHERE rn = ceil(n*0.5)) nr,
             (SELECT median(v) FROM x WHERE x.g=r.g) med, max(n) n FROM r GROUP BY g ORDER BY g"""
    print(f"  {label}")
    for g,qd,nr,med,n in c.execute(sql).fetchall():
        e = exp[g] if grp else exp
        ok = float(qd)==float(e) and float(nr)==float(e); fails += not ok
        print(f"    {'OK ' if ok else 'BAD'} {g if grp else 'all':>5}: malloy={e:>9}  quantile_disc={float(qd):>9g}  rank={float(nr):>9g}  interpolated median={float(med):>10g}  n={n}")
medians("median_estimated_cost (overall)", "cost", None, "true", 60000)
medians("median_estimated_cost_by_issued_year", "cost", "issued_date", "issued_date >= TIMESTAMP '2018-01-01'",
  dict(zip(range(2018,2027),[57000,70000,75000,75000,100000,100000,109660,100000,120000])))
medians("median_days_to_issue_by_application_year", "d2i", "applied_date", "applied_date >= TIMESTAMP '2018-01-01'",
  dict(zip(range(2018,2027),[39,34,48,57,61,55,55,55,28])))
medians("median_city_review_days_by_application_year", "CASE WHEN rev AND days_plan_review_city>=0 THEN days_plan_review_city END", "applied_date", "true",
  dict(zip(range(2018,2027),[84,55,52,65,57,41,47,50,34])))
medians("median_applicant_correction_days_by_application_year", "CASE WHEN rev AND days_out_corrections>=0 THEN days_out_corrections END", "applied_date", "true",
  dict(zip(range(2018,2027),[27,22,32,28,29,26,24,17,12])))

print("\n[5] Efficiency by application year, 2018-2026")
exp_eff = {  # applied, issued_share, open, timed, avg_d2i, same_day, reviewed, avg_city, avg_corr, avg_cycles
 2018:(8409,0.9469615887739327,152,7962,130.50992213011807,0.386586284853052,3544,123.37492941840767,136.4893487522824,2.9878668171557563),
 2019:(7646,0.9381375882814543,146,7173,112.27296807472466,0.36762860727728985,3935,96.12175902389426,92.50151390035784,2.639644218551461),
 2020:(6550,0.9291603053435115,217,6085,133.7962202136401,0.19687756778964668,3811,99.01208617971623,93.38326241134752,2.678562057202834),
 2021:(7056,0.9340986394557823,242,6591,137.0911849491731,0.10772265210135033,4086,109.96937775600196,91.84291688447465,2.646842878120411),
 2022:(6770,0.9069423929098966,275,6139,134.64489330509855,0.10278546994624532,3995,101.26753507014028,82.57921453379642,2.5707133917396745),
 2023:(5603,0.9112975191861503,408,5106,113.587348217783,0.08715236976106541,3526,68.45544835414302,75.31551776495597,2.567214974475326),
 2024:(6064,0.9142480211081794,444,5544,105.23069985569985,0.0946969696969697,3840,71.1526439176869,63.12012178245226,2.48671875),
 2025:(6257,0.8897235096691706,607,5567,88.10418537812107,0.09646128974312915,3889,70.14998713660921,42.770856507230256,2.193880174852147),
 2026:(5720,0.6753496503496503,1810,3863,50.05073776857365,0.12347916127362153,2519,49.52004763795157,25.064560439560438,1.9853116315998411)}
rows = c.execute("""SELECT year(applied_date), count(*), count(issued_date)/count(*),
  count(*) FILTER (WHERE issued_date IS NULL AND status_current NOT IN ('Withdrawn','Canceled','Denied','Expired','Closed')),
  count(d2i), avg(d2i), count(*) FILTER (WHERE d2i=0)/count(d2i), count(*) FILTER (WHERE rev),
  avg(days_plan_review_city) FILTER (WHERE rev AND days_plan_review_city>=0), avg(days_out_corrections) FILTER (WHERE rev AND days_out_corrections>=0),
  avg(number_review_cycles) FILTER (WHERE rev)
  FROM p WHERE applied_date >= TIMESTAMP '2018-01-01' GROUP BY 1 ORDER BY 1""").fetchall()
for r in rows:
    bad = [i for i,(g,e) in enumerate(zip(r[1:], exp_eff[r[0]])) if abs(float(g)-float(e)) > 1e-9*max(1,abs(float(e)))]
    fails += bool(bad)
    print(f"  {'OK ' if not bad else 'BAD'} {r[0]}: applied={r[1]} issued={r[2]:.1%} open={r[3]} timed={r[4]} avg_d2i={r[5]:.1f} same_day={r[6]:.1%} reviewed={r[7]} avg_city={r[8]:.1f} avg_corr={r[9]:.1f} cycles={r[10]:.2f} {bad or ''}")

print(f"\nRESULT: {'ALL CHECKS PASSED' if fails == 0 else f'{fails} MISMATCH(ES)'}")
sys.exit(1 if fails else 0)
