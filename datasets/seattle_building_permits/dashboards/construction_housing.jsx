// Page 1 layout: Construction & Housing Trends.
// Every number and chart comes from a query in construction_housing.malloy
// (or site_common.malloy). This file only lays the results out.

import React, { useEffect } from "react";
import { Controls, Select, MultiSelect, Range, VegaChart, useQuery, useGiven, filters } from "@malloyyo/dashboard";

// ---------- shared look (duplicated in costs_efficiency.jsx: components are sandboxed) ----------
const SITE_TITLE = "Seattle Building Permits: Construction, Housing, and Permitting Trends";
const SOURCE_URL = "https://data.seattle.gov/Built-Environment/Building-Permits/76t5-zqzr/about_data";
const C = {
  ink: "var(--dash-fg, #1d2733)",
  muted: "var(--dash-muted, #5b6675)",
  border: "var(--dash-border, #e2e6eb)",
  panel: "var(--dash-panel-bg, #ffffff)",
  accent: "#1f5f99",
  accent2: "#e07b22",
  faint: "#9fb4c8",
};
const CLASS_COLORS = { domain: ["Residential", "Non-Residential", "Not classified"], range: ["#1f5f99", "#e07b22", "#9aa3ad"] };
const HOUSING_COLORS = {
  domain: ["Large Multifamily", "Middle Housing", "Multifamily - Other", "Single-Family Add/Alt",
    "Pre-Approved DADU Plans", "Commercial Add/Alt", "Not categorized"],
  range: ["#1f5f99", "#4c9a6a", "#8a6bbe", "#e07b22", "#d1495b", "#6b7c8f", "#c3cbd4"],
};
const VEGA_CONFIG = {
  font: "system-ui, -apple-system, Segoe UI, Roboto, sans-serif",
  view: { stroke: null },
  axis: { labelColor: "#5b6675", titleColor: "#3b4652", gridColor: "#edf0f3", domainColor: "#c9d1da",
    tickColor: "#c9d1da", labelFontSize: 11, titleFontSize: 11, titleFontWeight: 600 },
  legend: { labelColor: "#3b4652", titleColor: "#3b4652", labelFontSize: 11, titleFontSize: 11, orient: "bottom", labelLimit: 360 },
};
const fmtInt = (n) => (n == null ? "–" : Math.round(Number(n)).toLocaleString("en-US"));
const fmtDate = (s) => (s ? new Date(s).toLocaleDateString("en-US", { timeZone: "UTC", year: "numeric", month: "long", day: "numeric" }) : "…");

// Partial final period, derived from the data (never the visible rows): the
// latest issue/application date in the whole dataset, from data_freshness.
function useFreshness() {
  const { rows } = useQuery({ query: "data_freshness" });
  const f = rows[0] || {};
  const latest = f.latest_issued_date ? new Date(f.latest_issued_date) : null;
  const latestYear = f.latest_issue_year ?? null;
  const yearIsPartial = latest ? !(latest.getUTCMonth() === 11 && latest.getUTCDate() === 31) : false;
  return { f, latestYear, partialYear: yearIsPartial ? latestYear : null };
}

// The model declares YEAR_RANGE as '>= 2018' so the upper bound never goes
// stale. The slider needs two ends, so once the data's latest year is known the
// open-ended default becomes '[2018 to <latest year>]' — the same rows.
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
    : [{ name: "costs_efficiency", title: "Project Costs & Permitting Efficiency", href: "./seattle_building_permits.costs_efficiency.html" }];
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
              {d.title} →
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

// A chart fed by a named query, with loading / error / empty states.
function QueryChart({ query, givens, spec, height = 260, empty, map, skip }) {
  const { rows, loading, error } = useQuery({ query, givens, skip });
  if (error) return <div style={{ color: "#b42318", fontSize: 12 }}>Query failed: {String(error)}</div>;
  if (skip) return <Empty text="Loading…" />;
  if (!loading && rows.length === 0) return <Empty text={empty} />;
  const data = map ? map(rows) : rows;
  return <VegaChart spec={{ ...spec, height, config: VEGA_CONFIG }} data={data} style={{ opacity: loading ? 0.4 : 1 }} />;
}
const Empty = ({ text }) => (
  <div style={{ height: 120, display: "grid", placeItems: "center", color: C.muted, fontSize: 13, textAlign: "center" }}>
    {text || "No permits match the current filters."}
  </div>
);

// The slider's upper bound is the data's latest year (from data_freshness).
// Permit-type options come from the model's permit_type_suggest query (narrowed
// by the chosen project class), passed explicitly so the list is always loaded.
// Fixed-width columns keep the bar stable: permit-type chips wrap inside their
// own box instead of pushing the slider, and the slider track fills its column.
const FILTER_CSS = `.dash-range { width: 100% !important; }`;
function FilterBar({ maxYear, yearLabel, givens }) {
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
        {maxYear ? <Range given="YEAR_RANGE" label={yearLabel} max={maxYear} /> : <div style={{ fontSize: 12, color: C.muted }}>Loading years…</div>}
      </div>
    </Controls>
  );
}

// ---------------------------------------------------------------- page
export default function Dashboard({ givens }) {
  const freshness = useFreshness();
  const { text: yearsText, ready, includes } = useYearRange(freshness.latestYear);
  const skip = !ready;
  // The incomplete issue year (from the data), only when it is in the selection.
  const partial = includes(freshness.partialYear) ? freshness.partialYear : null;
  const kpi = useQuery({ query: "construction_housing", givens, skip });
  const k = kpi.rows[0] || {};
  const partialNote = partial ? ` ${partial} is a partial year (data through ${fmtDate(freshness.f.latest_issued_date)}).` : "";
  const childShare = k.permitted_units_added ? (100 * k.permitted_units_added_on_child_permits) / k.permitted_units_added : null;

  const yearAxis = { field: "issue_year", type: "ordinal", title: "Issue year",
    axis: { labelAngle: 0, labelExpr: partial ? `datum.value == ${partial} ? datum.value + '*' : datum.value` : "datum.value" } };
  const partialOpacity = partial ? { condition: { test: `datum.issue_year == ${partial}`, value: 0.45 }, value: 1 } : { value: 1 };

  return (
    <div style={{ maxWidth: 1240, margin: "0 auto", padding: "20px 22px 40px", color: C.ink }}>
      <Header page="Construction & Housing Trends" freshness={freshness} />
      <FilterBar maxYear={freshness.latestYear} yearLabel="Issue year" givens={givens} />
      <div style={{ fontSize: 12.5, color: C.muted, margin: "-4px 0 14px" }}>
        All figures on this page are grouped and filtered by <strong>issue year</strong> (the year SDCI issued the permit), showing {yearsText}.
        Housing and unit figures only include issued <strong>Building</strong> permits, so choosing only other permit types empties them.{partialNote}
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "repeat(3, minmax(0, 1fr))", gap: 14, marginBottom: 14 }}>
        <Kpi loading={skip || kpi.loading} label="Issued permits" value={fmtInt(k.permits_issued)}
          detail={`All permit types matching the filters, issue years ${yearsText}`} />
        <Kpi loading={skip || kpi.loading} label="Permitted housing units added" value={fmtInt(k.permitted_units_added)}
          detail={`On ${fmtInt(k.housing_permits)} issued Building permits — permitted, not completed`} />
        <Kpi loading={skip || kpi.loading} label="Net permitted housing units" value={fmtInt(k.permitted_net_units)}
          detail={`Added minus ${fmtInt(k.permitted_units_removed)} removed on the same permits`} />
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "repeat(2, minmax(0, 1fr))", gap: 14 }}>
        <Card title="Issued permits per year" subtitle="All issued permits (bars) and permits for new buildings (line), by issue year"
          footnote={partial ? `* ${partial} is a partial year, shown lighter.` : null}>
          <QueryChart query="issued_by_year" givens={givens} skip={skip} spec={{
            layer: [
              { mark: { type: "bar", color: C.accent, cornerRadiusTopLeft: 2, cornerRadiusTopRight: 2, tooltip: true },
                encoding: { x: yearAxis, y: { field: "permits_issued", type: "quantitative", title: "Permits issued" },
                  color: { datum: "All issued permits" }, opacity: partialOpacity,
                  tooltip: [{ field: "issue_year", title: "Issue year" }, { field: "permits_issued", title: "Issued permits", format: "," },
                    { field: "new_building_permits_issued", title: "New-building permits", format: "," }] } },
              { mark: { type: "line", point: true, strokeWidth: 2.5 },
                encoding: { x: yearAxis, y: { field: "new_building_permits_issued", type: "quantitative" },
                  color: { datum: "New-building permits" },
                  tooltip: [{ field: "issue_year", title: "Issue year" }, { field: "new_building_permits_issued", title: "New-building permits", format: "," }] } },
            ],
            encoding: { color: { scale: { domain: ["All issued permits", "New-building permits"], range: [C.accent, C.accent2] }, title: null } },
          }} />
        </Card>

        <Card title="Residential vs. non-residential activity" subtitle="Issued permits per issue year by project class"
          footnote={partial ? `* ${partial} is a partial year.` : null}>
          <QueryChart query="issued_by_year_and_class" givens={givens} skip={skip} spec={{
            mark: { type: "line", point: true, strokeWidth: 2.5, tooltip: true },
            encoding: {
              x: yearAxis,
              y: { field: "permits_issued", type: "quantitative", title: "Permits issued" },
              color: { field: "project_class", type: "nominal", title: "Project class", scale: CLASS_COLORS },
              tooltip: [{ field: "issue_year", title: "Issue year" }, { field: "project_class", title: "Project class" },
                { field: "permits_issued", title: "Issued permits", format: "," }],
            },
          }} />
        </Card>

        <Card span={2} title="Permitted housing units by year and housing category"
          subtitle="Units added on issued Building permits (stacked bars, by housing category) and net permitted units after removals (line), by issue year"
          footnote={`Permitted units, not completed housing. Expired, withdrawn, canceled and denied permits are excluded. "Not categorized" is published as N/A; many recent permits have no housing category yet, so category shares for the latest years are less reliable.${partial ? ` * ${partial} is a partial year.` : ""}`}>
          <HousingChart givens={givens} yearAxis={yearAxis} skip={skip} />
        </Card>

        <Card title="Top 10 ZIP codes by net permitted housing units" subtitle="Issued Building permits in the selected issue years">
          <QueryChart query="top_zip_codes" givens={givens} skip={skip} height={280} spec={{
            mark: { type: "bar", color: C.accent, cornerRadiusEnd: 2, tooltip: true },
            encoding: {
              y: { field: "zip_code", type: "nominal", sort: "-x", title: "ZIP code" },
              x: { field: "permitted_net_units", type: "quantitative", title: "Net permitted housing units" },
              tooltip: [{ field: "zip_code", title: "ZIP code" }, { field: "permitted_net_units", title: "Net permitted units", format: "," },
                { field: "permitted_units_added", title: "Units added", format: "," }, { field: "housing_permits", title: "Housing permits", format: "," }],
            },
          }} />
        </Card>

        <Card title="How to read these figures">
          <ul style={{ fontSize: 12.5, color: C.ink, lineHeight: 1.55, paddingLeft: 18, margin: "6px 0 0" }}>
            <li><strong>Permitted, not built.</strong> Housing figures count units on issued permits. They are not completions, and some permitted projects are never built.</li>
            <li><strong>Possible duplication.</strong> {fmtInt(k.permitted_units_added_on_child_permits)} of the units added here
              {childShare != null ? ` (${childShare.toFixed(1)}%)` : ""} sit on child permits of a larger parent permit. Most are separate buildings, but a small share may repeat the parent's units.</li>
            <li><strong>Removals are undercounted.</strong> Demolition permits are excluded (they repeat the new building's units), so units removed only on a demolition permit are not subtracted from the net.</li>
            <li><strong>Partial periods.</strong> {partial ? `${partial} only covers activity through ${fmtDate(freshness.f.latest_issued_date)}.` : "Every year in the current selection is complete."} Very old years (before 2005) are sparse and outside the slider.</li>
            <li><strong>Coverage.</strong> ECA/shoreline exemptions have no issue date, so they never appear in these trends.</li>
          </ul>
        </Card>
      </div>
    </div>
  );
}

// Stacked category bars + a net-units line need two result sets, so both are
// fetched and tagged with a `kind` field; each layer filters to its own rows.
function HousingChart({ givens, yearAxis, skip }) {
  const cats = useQuery({ query: "housing_by_year_and_category", givens, skip });
  const tot = useQuery({ query: "housing_by_year", givens, skip });
  const loading = cats.loading || tot.loading;
  const err = cats.error || tot.error;
  if (err) return <div style={{ color: "#b42318", fontSize: 12 }}>Query failed: {String(err)}</div>;
  if (skip) return <Empty text="Loading…" />;
  if (!loading && cats.rows.length === 0 && tot.rows.length === 0)
    return <Empty text="No issued Building permits match the current filters (housing units are only recorded on Building permits)." />;
  const data = [...cats.rows.map((r) => ({ ...r, kind: "cat" })), ...tot.rows.map((r) => ({ ...r, kind: "net" }))];
  const spec = {
    height: 300,
    config: VEGA_CONFIG,
    layer: [
      { transform: [{ filter: "datum.kind == 'cat'" }],
        mark: { type: "bar", tooltip: true },
        encoding: {
          x: yearAxis,
          y: { field: "permitted_units_added", type: "quantitative", stack: "zero", title: "Permitted housing units" },
          color: { field: "housing_category_label", type: "nominal", title: "Housing category", scale: HOUSING_COLORS },
          tooltip: [{ field: "issue_year", title: "Issue year" }, { field: "housing_category_label", title: "Housing category" },
            { field: "permitted_units_added", title: "Permitted units added", format: "," }, { field: "permitted_net_units", title: "Net permitted units", format: "," }],
        } },
      { transform: [{ filter: "datum.kind == 'net'" }],
        mark: { type: "line", point: { filled: true, size: 45 }, color: "#1d2733", strokeWidth: 2, strokeDash: [5, 3], tooltip: true },
        encoding: {
          x: yearAxis,
          y: { field: "permitted_net_units", type: "quantitative" },
          tooltip: [{ field: "issue_year", title: "Issue year" }, { field: "permitted_units_added", title: "Units added", format: "," },
            { field: "permitted_units_removed", title: "Units removed", format: "," }, { field: "permitted_net_units", title: "Net permitted units (line)", format: "," }],
        } },
    ],
  };
  return (
    <>
      <VegaChart spec={spec} data={data} style={{ opacity: loading ? 0.4 : 1 }} />
      <div style={{ fontSize: 11.5, color: C.muted, marginTop: 4 }}>Dashed line: net permitted units (added minus removed) for all categories combined.</div>
    </>
  );
}
