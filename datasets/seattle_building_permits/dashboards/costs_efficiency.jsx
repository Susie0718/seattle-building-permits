// Page 2 layout: Project Costs & Permitting Efficiency.
// Every number and chart comes from a query in costs_efficiency.malloy
// (or site_common.malloy). This file only lays the results out.

import React, { useEffect } from "react";
import { Controls, Select, MultiSelect, Range, VegaChart, useQuery, useGiven, filters } from "@malloyyo/dashboard";

// ---------- shared look (duplicated in construction_housing.jsx: components are sandboxed) ----------
const SITE_TITLE = "Seattle Building Permits: Construction, Housing, and Permitting Trends";
const SOURCE_URL = "https://data.seattle.gov/Built-Environment/Building-Permits/76t5-zqzr/about_data";
const C = {
  ink: "var(--dash-fg, #1d2733)",
  muted: "var(--dash-muted, #5b6675)",
  border: "var(--dash-border, #e2e6eb)",
  panel: "var(--dash-panel-bg, #ffffff)",
  accent: "#1f5f99",
  accent2: "#e07b22",
};
const CLASS_COLORS = { domain: ["Residential", "Non-Residential", "Not classified"], range: ["#1f5f99", "#e07b22", "#9aa3ad"] };
const VEGA_CONFIG = {
  font: "system-ui, -apple-system, Segoe UI, Roboto, sans-serif",
  view: { stroke: null },
  axis: { labelColor: "#5b6675", titleColor: "#3b4652", gridColor: "#edf0f3", domainColor: "#c9d1da",
    tickColor: "#c9d1da", labelFontSize: 11, titleFontSize: 11, titleFontWeight: 600 },
  legend: { labelColor: "#3b4652", titleColor: "#3b4652", labelFontSize: 11, titleFontSize: 11, orient: "bottom", labelLimit: 360 },
};
// Compact currency for axes: $1.2M / $3.4B (d3 SI prefix "G" shown as "B").
const MONEY_AXIS = "replace(format(datum.value, '$.2~s'), 'G', 'B')";
const fmtInt = (n) => (n == null ? "–" : Math.round(Number(n)).toLocaleString("en-US"));
const fmtUsd = (n) => (n == null ? "–" : "$" + Math.round(Number(n)).toLocaleString("en-US"));
const fmtPct = (x) => (x == null ? "–" : `${(100 * Number(x)).toFixed(1)}%`);
const fmtDate = (s) => (s ? new Date(s).toLocaleDateString("en-US", { timeZone: "UTC", year: "numeric", month: "long", day: "numeric" }) : "…");
const yearOf = (ts) => (ts == null ? null : Number(String(ts).slice(0, 4))); // year-truncated timestamps → number

function useFreshness() {
  const { rows } = useQuery({ query: "data_freshness" });
  const f = rows[0] || {};
  const latest = f.latest_issued_date ? new Date(f.latest_issued_date) : null;
  const latestYear = f.latest_issue_year ?? null;
  const isPartial = (d) => !(d.getUTCMonth() === 11 && d.getUTCDate() === 31);
  const yearIsPartial = latest ? isPartial(latest) : false;
  // Application cohorts have their own latest date (latest_applied_date).
  const latestApplied = f.latest_applied_date ? new Date(f.latest_applied_date) : null;
  const partialApplicationYear = latestApplied && isPartial(latestApplied) ? f.latest_application_year : null;
  return { f, latestYear, partialYear: yearIsPartial ? latestYear : null, partialApplicationYear };
}

// See construction_housing.jsx: turns the open-ended '>= 2018' default into a
// two-ended slider range once the data's latest year is known.
function useYearRange(maxYear) {
  const yr = useGiven("YEAR_RANGE");
  useEffect(() => {
    if (!maxYear) return;
    const t = filters.threshold(yr.value || "");
    if (t && (t.op === ">=" || t.op === ">")) yr.set(filters.between(t.op === ">" ? t.n + 1 : t.n, maxYear));
  }, [maxYear, yr.value]);
  const r = filters.numberRange(yr.value || "");
  // Hold the page's queries until the range is final, so they run once, not twice.
  const ready = !!maxYear && !filters.threshold(yr.value || "");
  // Whether a given year is inside the current selection (no range = all years).
  const includes = (y) => y != null && (!r || (y >= r.lo && y <= r.hi));
  return { text: r ? `${r.lo}–${r.hi}` : "all years", ready, includes };
}

function Header({ page, freshness }) {
  // Dev and hosted runtimes list sibling dashboards in __DASHBOARDS__; the static
  // bundle does not, so fall back to the other page's static file name there.
  const listed = (typeof window !== "undefined" && window.__DASHBOARDS__) || [];
  const siblings = listed.length ? listed
    : [{ name: "construction_housing", title: "Construction & Housing Trends", href: "./seattle_building_permits.construction_housing.html" }];
  const { f } = freshness;
  return (
    <header style={{ marginBottom: 16 }}>
      <div style={{ fontSize: 12, letterSpacing: ".06em", textTransform: "uppercase", color: C.muted, fontWeight: 600 }}>
        {SITE_TITLE}
      </div>
      <div style={{ display: "flex", alignItems: "baseline", justifyContent: "space-between", flexWrap: "wrap", gap: 12 }}>
        <h1 style={{ fontSize: 26, margin: "4px 0 6px", color: C.ink }}>{page}</h1>
        <nav style={{ fontSize: 13 }}>
          {siblings.map((d) => (
            <a key={d.name} href={d.href} style={{ color: C.accent, marginLeft: 16, fontWeight: 600, textDecoration: "none" }}>
              ← {d.title}
            </a>
          ))}
        </nav>
      </div>
      <div style={{ fontSize: 13, color: C.muted }}>
        <span style={{ display: "inline-block", padding: "2px 8px", borderRadius: 999, background: "#e8f1fa", color: C.accent, fontWeight: 600, marginRight: 8 }}>
          Data through {fmtDate(f.latest_issued_date)}
        </span>
        {fmtInt(f.permit_records)} permit records · Source:{" "}
        <a href={SOURCE_URL} target="_blank" rel="noreferrer" style={{ color: C.accent }}>
          City of Seattle, SDCI — Building Permits (data.seattle.gov)
        </a>
        , public domain · refreshed automatically on the 1st and 15th of each month
      </div>
    </header>
  );
}

function Card({ title, subtitle, children, span = 1, footnote }) {
  return (
    <section style={{ gridColumn: `span ${span}`, background: C.panel, border: `1px solid ${C.border}`, borderRadius: 10, padding: "14px 16px", minWidth: 0 }}>
      <h2 style={{ fontSize: 15, margin: 0, color: C.ink }}>{title}</h2>
      {subtitle && <div style={{ fontSize: 12, color: C.muted, margin: "3px 0 8px" }}>{subtitle}</div>}
      {children}
      {footnote && <div style={{ fontSize: 11.5, color: C.muted, marginTop: 8 }}>{footnote}</div>}
    </section>
  );
}

function Kpi({ label, value, detail, loading }) {
  return (
    <div style={{ background: C.panel, border: `1px solid ${C.border}`, borderRadius: 10, padding: "14px 16px", borderTop: `3px solid ${C.accent}` }}>
      <div style={{ fontSize: 12.5, color: C.muted, fontWeight: 600 }}>{label}</div>
      <div style={{ fontSize: 30, fontWeight: 700, color: C.ink, margin: "4px 0 2px", opacity: loading ? 0.4 : 1 }}>{loading ? "…" : value}</div>
      <div style={{ fontSize: 12, color: C.muted }}>{loading ? "Loading…" : detail}</div>
    </div>
  );
}

const Empty = ({ text }) => (
  <div style={{ height: 120, display: "grid", placeItems: "center", color: C.muted, fontSize: 13, textAlign: "center" }}>
    {text || "No permits match the current filters."}
  </div>
);
const Failed = ({ error }) => <div style={{ color: "#b42318", fontSize: 12 }}>Query failed: {String(error)}</div>;

function QueryChart({ query, givens, spec, height = 260, empty, map, skip }) {
  const { rows, loading, error } = useQuery({ query, givens, skip });
  if (error) return <Failed error={error} />;
  if (skip) return <Empty text="Loading…" />;
  if (!loading && rows.length === 0) return <Empty text={empty} />;
  const data = map ? map(rows) : rows;
  const base = typeof spec === "function" ? spec(data) : spec; // a spec may depend on the rows (e.g. axis headroom)
  return <VegaChart spec={{ ...base, height, config: VEGA_CONFIG }} data={data} style={{ opacity: loading ? 0.4 : 1 }} />;
}

// Permit-type options come from the model's permit_type_suggest query (narrowed
// by the chosen project class), passed explicitly so the list is always loaded.
// Fixed-width columns keep the bar stable: permit-type chips wrap inside their
// own box instead of pushing the slider, and the slider track fills its column.
const FILTER_CSS = `.dash-range { width: 100% !important; }`;
function FilterBar({ maxYear, givens }) {
  const types = useQuery({ query: "permit_type_suggest", givens: { PROJECT_CLASS: givens.PROJECT_CLASS ?? "" } });
  return (
    <Controls style={{ alignItems: "flex-start" }}>
      <style>{FILTER_CSS}</style>
      <div style={{ flex: "0 0 170px" }}>
        <Select given="PROJECT_CLASS" label="Project class" style={{ width: "100%" }} />
      </div>
      <div style={{ flex: "0 0 340px" }}>
        <MultiSelect given="PERMIT_TYPE" label="Permit type (any if empty)" placeholder="All permit types"
          options={types.rows.map((r) => r.permit_type)} style={{ width: 340, boxSizing: "border-box" }} />
      </div>
      <div style={{ flex: "1 1 380px", minWidth: 320, maxWidth: 520 }}>
        {maxYear ? <Range given="YEAR_RANGE" label="Year (issue year for costs · application year for timing)" max={maxYear} />
          : <div style={{ fontSize: 12, color: C.muted }}>Loading years…</div>}
      </div>
    </Controls>
  );
}

// ---------------------------------------------------------------- page
export default function Dashboard({ givens }) {
  const freshness = useFreshness();
  const { text: yearsText, ready, includes } = useYearRange(freshness.latestYear);
  const skip = !ready;
  // Incomplete years (from the data), shown only when inside the selection:
  // issue year for cost charts, application year for permitting-time charts.
  const partial = includes(freshness.partialYear) ? freshness.partialYear : null;
  const partialApplication = includes(freshness.partialApplicationYear) ? freshness.partialApplicationYear : null;

  const head = useQuery({ query: "costs_efficiency", givens, skip });
  const mc = useQuery({ query: "kpi_median_cost", givens, skip });
  const md = useQuery({ query: "kpi_median_days_to_issue", givens, skip });
  const cohorts = useQuery({ query: "cohort_status_by_year", givens, skip });
  const h = head.rows[0] || {};
  const c = mc.rows[0] || {};
  const d = md.rows[0] || {};

  // Incomplete cohorts, described from the data: the two most recent
  // application years in the selection and the share issued so far.
  const recent = [...cohorts.rows].sort((a, b) => String(b.applied_year).localeCompare(String(a.applied_year))).slice(0, 2);
  const cohortText = recent.length
    ? recent.map((r) => `${yearOf(r.applied_year)}: ${fmtPct(r.application_issued_share)} issued, ${fmtInt(r.open_applications)} still open`).join(" · ")
    : null;

  return (
    <div style={{ maxWidth: 1240, margin: "0 auto", padding: "20px 22px 40px", color: C.ink }}>
      <Header page="Project Costs & Permitting Efficiency" freshness={freshness} />
      <FilterBar maxYear={freshness.latestYear} givens={givens} />
      <div style={{ fontSize: 12.5, color: C.muted, margin: "-4px 0 14px" }}>
        Selected years: {yearsText}. <strong>Cost</strong> figures use the permit's <strong>issue year</strong> and cover issued Building permits with a positive
        estimate. <strong>Permitting-time</strong> figures use the <strong>application year</strong> (the cohort a permit was applied for in). Medians use the
        nearest-rank method (for an even count, the lower middle value).
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "repeat(3, minmax(0, 1fr))", gap: 14, marginBottom: 14 }}>
        <Kpi loading={skip || mc.loading} label="Median estimated project cost" value={c.cost_permits ? fmtUsd(c.median_estimated_cost) : "–"}
          detail={c.cost_permits ? `Of ${fmtInt(c.cost_permits)} issued Building permits, issue years ${yearsText}. Applicant estimates, not actual spending.`
            : "No issued Building permits with a cost estimate match the filters."} />
        <Kpi loading={skip || md.loading} label="Median days from application to issue" value={d.timed_permits ? `${fmtInt(d.median_days_to_issue)} days` : "–"}
          detail={d.timed_permits ? `Calendar days, ${fmtInt(d.timed_permits)} issued permits applied for in ${yearsText}. Same-day issues count as 0.`
            : "No issued permits with valid dates match the filters."} />
        <Kpi loading={skip || head.loading} label="Applications issued so far" value={fmtPct(h.applications_issued_share)}
          detail={`${fmtInt(h.applications)} applications in ${yearsText}; ${fmtInt(h.open_applications_in_years)} still open, so recent timings are incomplete.`} />
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "repeat(2, minmax(0, 1fr))", gap: 14 }}>
        <Card title="Median estimated project cost per year" subtitle="Issued Building permits with a positive estimate, by issue year"
          footnote={`Estimated costs as reported by applicants; not inflation-adjusted.${partial ? ` * ${partial} is a partial year.` : ""}`}>
          <QueryChart query="median_cost_by_year" givens={givens} skip={skip}
            empty="No issued Building permits with a cost estimate match the filters (costs are only recorded for Building permits)."
            map={(rows) => rows.map((r) => ({ ...r, issue_year: yearOf(r.issued_year) }))}
            spec={{
              mark: { type: "line", point: { filled: true, size: 55 }, strokeWidth: 2.5, color: C.accent, tooltip: true },
              encoding: {
                x: { field: "issue_year", type: "ordinal", title: "Issue year",
                  axis: { labelAngle: 0, labelExpr: partial ? `datum.value == ${partial} ? datum.value + '*' : datum.value` : "datum.value" } },
                y: { field: "median_estimated_cost", type: "quantitative", title: "Median estimated cost (USD)", axis: { labelExpr: MONEY_AXIS } },
                tooltip: [{ field: "issue_year", title: "Issue year" }, { field: "median_estimated_cost", title: "Median estimated cost", format: "$,.0f" },
                  { field: "cost_permits", title: "Permits with an estimate", format: "," }],
              },
            }} />
        </Card>

        <Card title="Median days from application to issue, by work type" subtitle="Issued permits, application years in the selection; bars colored by project class"
          footnote="Calendar days. Permits issued before their application date are excluded; same-day issues (0 days) are kept.">
          <QueryChart query="median_days_by_work_type" givens={givens} height={280}
            skip={skip}
            map={(rows) => rows.map((r) => ({ ...r, group: `${r.work_type} · ${r.project_class}` }))}
            // Headroom past the longest bar (from the data) so its value label never clips.
            spec={(data) => ({
              encoding: {
                y: { field: "group", type: "nominal", sort: "-x", title: null, axis: { labelLimit: 230 } },
                x: { field: "median_days_to_issue", type: "quantitative", title: "Median days to issue",
                  scale: { domainMin: 0, domainMax: Math.max(1, ...data.map((r) => Number(r.median_days_to_issue) || 0)) * 1.18, nice: true } },
                tooltip: [{ field: "work_type", title: "Work type" }, { field: "project_class", title: "Project class" },
                  { field: "median_days_to_issue", title: "Median days to issue" }, { field: "timed_permits", title: "Issued permits", format: "," }],
              },
              layer: [
                { mark: { type: "bar", cornerRadiusEnd: 2, tooltip: true },
                  encoding: { color: { field: "project_class", type: "nominal", title: "Project class", scale: CLASS_COLORS } } },
                // value labels, so a 0-day median (same-day issue) is still readable
                { mark: { type: "text", align: "left", dx: 4, fontSize: 10.5, color: "#3b4652" },
                  encoding: { text: { field: "median_days_to_issue", type: "quantitative" } } },
              ],
            })} />
        </Card>

        <Card span={2} title="City review time vs. applicant correction time"
          subtitle="Median days per application year, for permits with recorded plan review (applications from 2018 on)"
          footnote={cohortText ? `Recent cohorts are incomplete — slow permits are not issued yet, so their medians may rise as more permits are issued. ${cohortText}.` : null}>
          <ReviewChart givens={givens} partial={partialApplication} skip={skip} />
        </Card>

        <Card title="Estimated project cost distribution" subtitle="Issued Building permits with a positive estimate, by cost band (issue years in the selection)"
          footnote="Bands are fixed powers of ten, chosen for readability. A few very large projects hold a large share of the total value.">
          <QueryChart query="cost_distribution_filtered" givens={givens} height={230} skip={skip}
            empty="No issued Building permits with a cost estimate match the filters."
            spec={{
              transform: [{ joinaggregate: [{ op: "sum", field: "total_estimated_cost", as: "all_value" },
                { op: "sum", field: "cost_permits", as: "all_permits" }] },
                { calculate: "datum.total_estimated_cost / datum.all_value", as: "value_share" },
                { calculate: "datum.cost_permits / datum.all_permits", as: "permit_share" },
                { calculate: "slice(datum.estimated_cost_band, 3)", as: "band" }],
              hconcat: [
                { width: 215, mark: { type: "bar", color: C.accent, tooltip: true },
                  encoding: { x: { field: "band", type: "ordinal", sort: null, title: "Estimated cost band", axis: { labelAngle: -30 } },
                    y: { field: "permit_share", type: "quantitative", title: "Share of permits", axis: { format: ".0%" } },
                    tooltip: [{ field: "band", title: "Cost band" }, { field: "cost_permits", title: "Permits", format: "," },
                      { field: "permit_share", title: "Share of permits", format: ".1%" }] } },
                { width: 215, mark: { type: "bar", color: C.accent2, tooltip: true },
                  encoding: { x: { field: "band", type: "ordinal", sort: null, title: "Estimated cost band", axis: { labelAngle: -30 } },
                    y: { field: "value_share", type: "quantitative", title: "Share of total estimated value", axis: { format: ".0%" } },
                    tooltip: [{ field: "band", title: "Cost band" }, { field: "total_estimated_cost", title: "Total estimated value", format: "$,.0f" },
                      { field: "value_share", title: "Share of value", format: ".1%" }] } },
              ],
            }} />
        </Card>

        <Card title="How to read these figures">
          <ul style={{ fontSize: 12.5, color: C.ink, lineHeight: 1.55, paddingLeft: 18, margin: "6px 0 0" }}>
            <li><strong>Estimated, not actual.</strong> Project costs are applicants' estimates at permit time, not final spending, and are not adjusted for inflation. No upper cap is applied; the median resists the few very large estimates.</li>
            <li><strong>Issue year vs. application year.</strong> Costs follow the year a permit was issued; permitting times follow the year it was applied for, so each cohort is tracked from application.</li>
            <li><strong>Incomplete recent cohorts.</strong> Applications still in review are not timed yet, so the latest application years may look faster than their final figures. Their medians may rise as more permits are issued.</li>
            <li><strong>Three different clocks.</strong> Days to issue = application to issue (every issued permit). City review and applicant correction days split plan-review time for permits with recorded review (2018 on).</li>
            <li><strong>Invalid durations excluded.</strong> Negative review times and permits issued before application are left out.</li>
          </ul>
        </Card>
      </div>
    </div>
  );
}

// City-review and correction medians come from two model views; they are
// combined into one long table (metric, year, days) for a two-line chart.
function ReviewChart({ givens, partial, skip }) {
  const city = useQuery({ query: "city_review_by_year", givens, skip });
  const corr = useQuery({ query: "correction_by_year", givens, skip });
  const loading = city.loading || corr.loading;
  const err = city.error || corr.error;
  if (err) return <Failed error={err} />;
  if (skip) return <Empty text="Loading…" />;
  const data = [
    ...city.rows.map((r) => ({ year: yearOf(r.applied_year), metric: "City review (in the City's control)", days: r.median_city_review_days, n: r.reviewed_permits })),
    ...corr.rows.map((r) => ({ year: yearOf(r.applied_year), metric: "Applicant corrections (in the applicant's control)", days: r.median_applicant_correction_days, n: r.reviewed_permits })),
  ];
  if (!loading && data.length === 0)
    return <Empty text="No permits with recorded plan review match the filters. Review-time data starts with applications from 2018." />;
  const spec = {
    height: 260,
    config: VEGA_CONFIG,
    mark: { type: "line", point: { filled: true, size: 55 }, strokeWidth: 2.5, tooltip: true },
    encoding: {
      x: { field: "year", type: "ordinal", title: "Application year",
        axis: { labelAngle: 0, labelExpr: partial ? `datum.value == ${partial} ? datum.value + '*' : datum.value` : "datum.value" } },
      y: { field: "days", type: "quantitative", title: "Median days" },
      color: { field: "metric", type: "nominal", title: null,
        scale: { domain: ["City review (in the City's control)", "Applicant corrections (in the applicant's control)"], range: [C.accent, C.accent2] } },
      tooltip: [{ field: "year", title: "Application year" }, { field: "metric", title: "Measure" },
        { field: "days", title: "Median days" }, { field: "n", title: "Permits with review data", format: "," }],
    },
  };
  return <VegaChart spec={spec} data={data} style={{ opacity: loading ? 0.4 : 1 }} />;
}
