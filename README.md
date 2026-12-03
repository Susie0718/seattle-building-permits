# Seattle Building Permits: Construction, Housing, and Permitting Trends

A live data site built for MSBA 604 (Chapter 22). It turns the City of Seattle's
public building-permit records into two interactive dashboards. Visitors can
explore construction activity, permitted housing units, estimated project costs
and permitting times. A scheduled pipeline is set up to keep the data current.

- **Live dashboards:** https://susie0718.github.io/seattle-building-permits/
- **Repository:** https://github.com/Susie0718/seattle-building-permits

## Data source

| | |
|---|---|
| Dataset | [Building Permits](https://data.seattle.gov/Built-Environment/Building-Permits/76t5-zqzr/about_data) (dataset `76t5-zqzr`) |
| Publisher | City of Seattle, Seattle Department of Construction & Inspections (SDCI), via Seattle Open Data |
| Description | All building permits issued or in progress within the city of Seattle |
| License | Public Domain |
| Update frequency | Daily (per the City's metadata) |
| Data in this repo (as of the December 3, 2026 UTC refresh) | 194,564 permit records, 41 columns; latest activity date December 1, 2026. The dashboards always show the current count and date. |

The official column definitions are in [`data_dictionary.md`](data_dictionary.md).
The cleaning decisions and known data issues are in [`data_quality.md`](data_quality.md).

## Dashboards

Both pages share three filters, implemented as Malloy *givens*:
- **Project class:** a dropdown (Residential, Non-Residential, Not classified, or All).
- **Permit type:** a multi-select (Building, Demolition, Roof, Grading, ECA/shoreline exemption). Empty means all types.
- **Year range:** a slider from 2005 to the latest year in the data. It defaults to 2018 onward.

Every number and chart is computed from the Malloy model at page load. Each page shows a
"Data through …" indicator, taken from the latest dates in the data, and links to the official source.

### 1. Construction & Housing Trends

*How much is being permitted in Seattle, of what kind, and where is permitted housing concentrated?*
Everything on this page is grouped and filtered by **issue year**.

- **KPI cards:** issued permits, permitted housing units added, and net permitted housing units.
- **Issued permits per year:** all permits (bars) with new-building permits (line).
- **Residential vs. non-residential activity:** issued permits per year by project class.
- **Permitted housing units by year and housing category:** stacked bars, with a line for net units.
- **Top 10 ZIP codes by net permitted housing units.**
- **"How to read these figures" notes:** permitted vs. built, possible duplication, undercounted removals, partial years.

### 2. Project Costs & Permitting Efficiency

*What do permitted projects typically cost, and how long does permitting take?*
Cost figures use the **issue year**; permitting-time figures use the **application year**, so each cohort is tracked from when it applied.

- **KPI cards:** median estimated project cost, median days from application to issue, and the share of applications issued so far.
- **Median estimated project cost per year.**
- **Median days from application to issue, by work type and project class.**
- **City review time vs. applicant correction time:** median days per application year.
- **Estimated project cost distribution:** share of permits and share of total estimated value, by cost band.

## Pipeline

```
data.seattle.gov (official CSV export)
   │  scripts/build_building_permits.sql   DuckDB: read, check, type, rename
   ▼
data/building_permits.parquet             ZSTD-compressed, sorted by permit number
   │  GitHub raw URL (public, CORS-enabled)
   ▼
datasets/seattle_building_permits/        Malloy semantic model + dashboards
   │  malloyyo dashboard bundle --out docs
   ▼
docs/  →  GitHub Pages                    static site; DuckDB-WASM runs queries in the browser
```

1. **Download.** DuckDB reads the CSV directly from the City's official export endpoint,
   `https://data.seattle.gov/api/v3/views/76t5-zqzr/export.csv`. No CSV is written to disk.
   This endpoint replaced the older `rows.csv` URL, which the portal has marked deprecated (sunset December 22, 2026).
2. **Transform.**
   - **Columns:** renamed to `lower_snake_case`.
   - **Types:** IDs and ZIP codes are kept as text, dates become timestamps, and numbers are cast with thousands separators removed.
   - **Placeholders:** placeholder dates (`1900-01-01`) and ZIP codes (`0`) become null.
   - **Checks:** the build stops, without writing anything, if the column count changes, any value can't be converted, or a permit number is missing or duplicated.
3. **Store.**
   - **File:** `data/building_permits.parquet`, ZSTD-compressed and sorted by `permit_num`.
   - **Reproducible:** written single-threaded with DuckDB pinned in `requirements.txt`, so rebuilding from the same source data gives a byte-identical file.
   - **Not committed:** the original `Building_Permits.csv` snapshot is excluded from Git.
4. **Model.** `datasets/seattle_building_permits/building_permits.malloy` defines readable dimensions and scoped measures, with descriptions on every public field.
   - **Hidden fields:** raw columns that are easy to misuse are marked `internal`.
   - **Medians:** saved views using the nearest-rank method, because this Malloy version can't express a median as a reusable measure.
   - **Publishing:** `index.malloy` exports only the `building_permits` source.
5. **Publish.** `malloyyo dashboard bundle --out docs` builds static HTML into `docs/`, which GitHub Pages serves from the `main` branch.

## Automatic data refresh

The [`refresh-data`](.github/workflows/refresh-data.yml) GitHub Actions workflow is scheduled for
**09:00 UTC on the 1st and 15th of every month**, and can also be run manually from the Actions tab.
It reruns `scripts/build_data.sh`, fails if the output has zero rows, and commits and pushes
`data/building_permits.parquet` only when its contents have changed.

The dashboards don't contain a copy of the data. Each page load fetches
`https://raw.githubusercontent.com/Susie0718/seattle-building-permits/main/data/building_permits.parquet`.
A committed refresh should therefore appear on the site without rebuilding it, after GitHub's
short raw-file cache expires (about 5 minutes). The site only needs rebuilding when the model or dashboard code changes.

Scheduled runs are best-effort on GitHub and can start late.

### Refresh verification

Both a scheduled run and a manual run have completed successfully and been verified end to end.

#### Scheduled run (December 2, 2026)

Two dates matter here, and they differ:

- **Refresh execution date: December 2, 2026**, when the workflow ran and committed the new file.
- **Latest activity date in the data: December 1, 2026**, the most recent application, issue or completion date among the permits. This is the date shown as "Data through …" on the dashboards.

| | Before | After |
|---|---|---|
| Permit records | 194,541 | 194,564 |
| Latest activity date | November 25, 2026 | December 1, 2026 |

| Check | Result |
|---|---|
| Run | [`refresh-data` #1](https://github.com/Susie0718/seattle-building-permits/actions/runs/46823396031), scheduled trigger, success in 40 seconds |
| Start time | 06:16 UTC on December 2, about 21 hours after the scheduled 09:00 UTC on December 1 |
| Commit | `7b990cd`, by `github-actions[bot]`; only the Parquet file changed |
| Published file | The raw URL serves a file byte-identical to the committed one |
| Dashboards | Both public pages showed 194,564 records and data through December 1, 2026, without a site rebuild |
| Figures | Dashboard figures matched independent DuckDB queries on the refreshed file |

#### Manual run (December 3, 2026 UTC)

| Check | Result |
|---|---|
| Run | [`refresh-data` #2](https://github.com/Susie0718/seattle-building-permits/actions/runs/47046330509), manual trigger, success in 39 seconds (05:57 UTC; the evening of December 2 in Seattle) |
| Data change | 42 existing records updated by the City, none added or removed; still 194,564 records with a latest activity date of December 1, 2026 |
| Commit | `8d0a41b`, committed and pushed automatically by `github-actions[bot]`; only the Parquet file changed |
| Warnings | No GitHub Actions warnings; the earlier Node.js 20 deprecation warning is gone with `actions/checkout@v5` and `actions/setup-python@v6` |
| Validation script | 217 checks passed, 0 failed, 1 expected warning (`expires_date` was empty in the November snapshot and is now populated) |
| Dashboards | Both public pages loaded the updated file, and their headline figures matched independent DuckDB queries under seven filter settings |

**Not yet tested:** a run in which the source data has not changed. The workflow is designed to make no commit in that case, but both runs so far found changes.

## Analytical definitions

| Area | Definition |
|---|---|
| Construction activity | Permits counted by issue date. ECA/shoreline exemptions have no application or issue dates, so they don't appear in trends. |
| Housing | **Permitted** units, not completed housing. Counted on issued Building permits (including phased `-PH` permits), excluding Expired, Withdrawn, Canceled and Denied statuses. |
| Estimated cost | Issued Building permits with a positive estimate, with no upper cap. The median is the headline statistic. |
| Permitting efficiency | Application-year cohorts. Permits issued before their application date are excluded; same-day issues (0 days) are kept. City review and applicant correction times only cover applications from 2018 with a recorded plan review; negative values are excluded. |

## Limitations

- **Possible housing duplication:** child permits under a parent permit carry about 7.7% of permitted units added. Most are separate buildings, but some may repeat the parent's units.
- **Removals are undercounted:** demolition permits are excluded from housing measures because they repeat the new building's units.
- **Estimated costs:** these are applicant estimates, not actual spending, and aren't adjusted for inflation. A few very large projects dominate totals and means.
- **Partial periods and incomplete cohorts:** the latest year is partial, and recent application cohorts include only the permits issued so far, so their medians may rise as more permits are issued.
- **Housing categories:** many recent permits are not yet categorized.
- **Geography:** ZIP code is the finest area grouping available; the data has no neighborhood field.
- **Raw data issues:** some source values are kept as published, including outliers, out-of-order dates, negative durations and misspelled city names (see `data_quality.md`).
- **Page load:** each visit downloads the full Parquet file (about 14 MB), so the initial load took approximately 20 seconds in testing.

## Running locally

Requirements: Python 3.12, Node.js, and an internet connection (the model reads the Parquet file from GitHub).

```bash
# 1. Rebuild the Parquet file from the official source (optional)
pip install -r requirements.txt
bash scripts/build_data.sh                 # writes data/building_permits.parquet

# 2. Install the Malloy CLI, check the model, and preview the dashboards
npm install -g @malloydata/malloyyo
malloyyo lint
malloyyo dashboard dev                     # live preview at http://localhost:4173

# 3. Build the static site (as published on GitHub Pages)
malloyyo dashboard bundle --out docs
```

To validate the model, run `python3 -I scripts/validate_model.py` (needs the Malloy CLI and a full Git clone; takes a few minutes). It:

- checks the data's integrity, and warns about source changes such as new status values;
- runs the model and every dashboard query live, under several filter settings, and compares each result with independent DuckDB SQL on the same file;
- repeats the model comparison on the fixed November 30, 2026 snapshot from Git history and compares it with recorded values, to detect unintended definition changes.

It expects no particular totals for the current data, so a normal refresh doesn't require updating it.

## Repository layout

```
.github/workflows/refresh-data.yml   scheduled data refresh
scripts/                             build_data.sh, build_building_permits.sql, validate_model.py
data/building_permits.parquet        published data file
datasets/seattle_building_permits/   Malloy model, givens, index.malloy, dashboards/
docs/                                generated static site (GitHub Pages)
data_dictionary.md, data_quality.md  official definitions and data-quality notes
```
