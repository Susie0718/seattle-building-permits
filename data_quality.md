# Data quality and cleaning decisions: Seattle Building Permits

This document covers how `data/building_permits.parquet` is produced from the
City of Seattle's official CSV, which values the conversion changes, which it
deliberately leaves alone, and the data quality issues found.

- Build script: `scripts/build_building_permits.sql` (run with `bash scripts/build_data.sh`)
- Official column definitions: `data_dictionary.md` (not modified)
- All counts measured on 2026-11-30 against the source as last updated
  2026-11-28 15:21 UTC (194,541 rows). They will drift as the city updates the data.

## How to read the labels

| Label | Meaning |
|---|---|
| **Official** | Stated in the City of Seattle / Socrata metadata (the column descriptions and types in `data_dictionary.md`, or HTTP headers from the portal). |
| **Observed** | Measured directly in the data. A fact about the values, not a judgment. |
| **Inferred** | Our interpretation. Not confirmed by the publisher, and reversible. |

---

## 1. Source endpoint

| | URL | Status |
|---|---|---|
| Used | `https://data.seattle.gov/api/v3/views/76t5-zqzr/export.csv` | Current. Socrata's developer docs ([dev.socrata.com/docs/queries](https://dev.socrata.com/docs/queries/)) describe `/export` as providing "the entire dataset"; it has no paging option. |
| Replaced | `https://data.seattle.gov/api/views/76t5-zqzr/rows.csv?accessType=DOWNLOAD` | **Official:** the server sends `Deprecation` and `Sunset: Tue, 22 Dec 2026 00:00:00 GMT` headers. |
| Not used | `https://data.seattle.gov/api/v3/views/76t5-zqzr/query.csv` | It returns results in pages. The docs say query requests need an app token or login. |

**Verification (Observed, 2026-11-30):** the new endpoint returned 194,541 rows
with the same 41 column headers, in the same order, as the legacy URL. Running the
same conversion script on both produced parquet files with identical rows
(`EXCEPT ALL` in both directions = 0 rows). Before the cost precision fix in
section 3, the two files were also byte-identical. The export worked without an
app token. Socrata's docs don't say whether `/export` requires one; if the city
starts requiring it, the build will fail loudly rather than produce partial data.

**Format differences between endpoints (Observed).** The legacy URL wrote
`InitialReviewCompleteDate`, `PlanReviewCompleteDate` and `ReadyToIssueDate` as
`03/14/2024 12:00:00 AM` and numbers without thousands separators. The SODA 3
export and the local snapshot `Building_Permits.csv` use `2024 Mar 14 12:00:00 AM`
and `20,000`. The script accepts both, so either source converts to identical values.

TLS certificate verification stays enabled throughout. (malloyyo's bundled
DuckDB 1.5.5 does not trust data.seattle.gov's GlobalSign Root R46 certificate,
so the build uses the DuckDB Python package, pinned at 2.0.0, which does.)

---

## 2. Schema: 41 columns

| DuckDB type | Count | Columns |
|---|---|---|
| VARCHAR | 22 | permit_num, permit_class, permit_class_mapped, permit_type_mapped, permit_type_desc, description, status_current, related_mup, original_address_1, original_city, original_state, original_zip, contractor_company_name, link, location_1, zoning, dwelling_unit_type, standard_plan, dependent_building, parent_permit_num, housing_category, development_site |
| INTEGER | 9 | housing_units, housing_units_removed, housing_units_added, total_days_plan_review, days_initial_plan_review, days_plan_review_city, days_out_corrections, number_review_cycles, days_issue_permit_city |
| TIMESTAMP | 7 | applied_date, issued_date, expires_date, completed_date, initial_review_complete_date, plan_review_complete_date, ready_to_issue_date |
| DOUBLE | 2 | latitude, longitude |
| DECIMAL(18,4) | 1 | est_project_cost |
| **Total** | **41** | |

How these map to the **official** types:

- `text` (22 columns): VARCHAR. This includes every ID (`permit_num`, `related_mup`, `parent_permit_num`, `development_site`) and `original_zip`.
- `url` (`Link`) and `location` (`Location1`): VARCHAR.
- `number`: INTEGER for counts and day spans; DOUBLE for coordinates; DECIMAL(18,4) for cost. The source has at most 4 decimal places and 11 integer digits, so every value is stored exactly.
- `calendar_date` (Socrata "floating timestamp", meaning no time zone): TIMESTAMP without time zone. **Observed:** every time component is midnight.

Column names are the official names converted to lower_snake_case
(`OriginalAddress1` → `original_address_1`, `Development Site` → `development_site`).
Column order follows the official dictionary. Rows are sorted by `permit_num`.

---

## 3. Values the conversion changes

| Change | Columns | Cells affected | Basis |
|---|---|---|---|
| Empty or whitespace-only cell → NULL | all | Empty fields are read as NULL. 0 cells were whitespace-only, and 0 cells had leading or trailing spaces, so trimming changed nothing. | Standard |
| `1900-01-01` → NULL | applied_date (21), issued_date (4), completed_date (2) | **27** | **Inferred** placeholder for "no date". The real dates closest to it are 1986–1989 (4 permits), and the 1900 values appear in no other date column. |
| ZIP `0` → NULL | original_zip | **17** | **Inferred** placeholder. `0` is not a valid ZIP code. |
| Thousands separators removed (`1,168` → 1168) | est_project_cost (154,155), total_days_plan_review (517), days_initial_plan_review (96), days_plan_review_city (163), days_out_corrections (885), days_issue_permit_city (8) | formatting only | **Official** type is `number`. The numeric value is unchanged. |
| Date text → TIMESTAMP | 7 date columns | formatting only | **Official** type is `calendar_date`. |

**Fixed in this round:** the cost column was first typed `DECIMAL(15,2)`, which
rounded 6 values (e.g. `0.3428` → `0.34` for `7097376-CN`, `127.764` → `127.76`
for `7025386-EX`, and `34.599` → `34.60` for four permits). It is now
`DECIMAL(18,4)`, and all 194,541 costs match the source text exactly. If a future
value has a 5th decimal, the build stops instead of rounding it.

Nothing else is changed: no rows are dropped, deduplicated, re-cased or corrected.

---

## 4. Values preserved as published (known issues)

These are left alone so the parquet stays a faithful typed copy. Decide how to
treat them in the semantic model, where the choice is visible and reversible.

### Official meaning: expected, not errors

| Observation | Count | Official definition |
|---|---|---|
| `housing_units` < 0 | 7,866 | "The change (net) in the number of housing units". Net losses are negative. `housing_units = housing_units_added − housing_units_removed` holds on every row where both are present (Observed). |
| `issued_date` NULL | 53,068 | "If there is an Application Date but no Issue Date, this generally means the application is still under review." |
| `completed_date` NULL | 86,101 | "If there is an Issue Date but not a Completed Date, this generally means the permit is still under inspection." |
| `latitude`/`longitude` NULL | 1,146 | "May be missing for a small number of permits considered 'unaddressable.'" |
| `est_project_cost` NULL | 35,244 | "We do not collect the estimated project cost for all permit types." |
| `description` may be cut short (max length 499) | n/a | "Very long descriptions have been truncated." |
| `expires_date` NULL in every row of the original snapshot | 194,541 of 194,541 (original November 2026 snapshot) | Defined officially, but that snapshot contains no values. The source has since begun publishing them: the December 2, 2026 refresh has values in 141,707 of 194,564 rows. Kept as published; not used in any measure. |

### Observed: suspect values, preserved

| Issue | Count | Detail |
|---|---|---|
| Very large estimated costs | 11 ≥ $1B | Highest: `6973063-CN` and `6973064-DM` at $25,000,000,000; `7103217-CN` at $3,320,000,555. Others are $1.0–1.6B. Likely data-entry errors. |
| Zero estimated cost | 3,002 | `0` may mean "not estimated" rather than free work. |
| Issued before applied | 14 | `issued_date < applied_date` |
| Completed before issued | 8 | `completed_date < issued_date` |
| Applied before 1990 | 4 | `6091175-CN` (1986-04-28), `6118172-CN` (1988-04-15), `6099343-CN` (1989-02-27), `6094764-CN` (1989-07-26). Plausible old permits, so kept. |
| Negative day counts | 83 / 86 / 20 | `total_days_plan_review` / `days_initial_plan_review` / `days_plan_review_city`. A day span can't be negative. |
| Short ZIP codes | 15 | `90` ×5, `78` ×2, and one each of `35`, `46`, `70`, `74`, `76`, `83`, `92`, `100`. Kept as text, since they aren't clearly placeholders. |
| ZIP outside Seattle (981xx) | 2 | `98004` (Bellevue), `98019` (Duvall). |
| `original_city` variants | 76 | `Seattle` 59, `seattle` 6, `SEATTTLE` 1, `SEATLLE` 1, plus `KING COUNTY` 7, `BURIEN` 1, `TUKWILA` 1 (main value `SEATTLE`). |
| `original_state` lower case | 1 | `wa` |
| Missing address parts | 992 / 9,154 / 9,012 / 10,253 | `original_address_1` / `original_city` / `original_state` / `original_zip` (ZIP count includes the 17 converted `0`s) |

### Inferred: kept as-is by decision

| Item | Decision |
|---|---|
| `N/A` in `permit_class_mapped` (6,954) and `housing_category` (78,381) | Kept as a category value, not NULL. It's a published label meaning "not applicable", not a missing value. |
| `standard_plan`, `dependent_building` | Contain only `0`/`1` (and NULL for `standard_plan`). Kept as text to match the official `text` type. They can be modeled as booleans later. |
| `location_1` | Always exactly `(latitude, longitude)` (0 mismatches, Observed). Redundant, but kept to preserve all 41 official columns. |
| `development_site` | Can hold several comma-separated IDs (e.g. `DV0001109, DV0083085`). Kept as one text value. |

---

## 5. Checks the build enforces

The build writes nothing, and the scheduled job fails, if any of these is true:

- The source doesn't have exactly 41 columns, or an expected column name is missing.
- Zero rows.
- Any `PermitNum` is missing or duplicated.
- Any non-blank numeric or date value can't be converted.
- Any cost has more than 4 decimal places.
- The written parquet has zero rows (checked again on the file itself).

Determinism: rows are sorted by `permit_num` and written with one thread, a
fixed row-group size (100,000), ZSTD level 3 compression, and DuckDB pinned to
2.0.0. **Observed:** two consecutive builds on 2026-11-30 produced byte-identical
files (SHA-256 `b7a66875…1b34f53`, 13,654,651 bytes).

---

## 6. Semantic model scope and remaining risks

The Malloy model (`datasets/seattle_building_permits/`) doesn't change any
values. It decides which rows each measure counts. These are analytical choices
(**Inferred**), made on 2026-11-30:

| Area | Rows counted | Excluded on purpose |
|---|---|---|
| Construction activity | Grouped by **issue** date | ECA/shoreline exemptions never appear in date trends (they have no application or issue dates) |
| Permitted housing units | Issued **Building** permits, including phased `-PH` permits | Demolition permits (they repeat the new building's units). Statuses Expired, Withdrawn, Canceled, Denied. `Closed` is kept because its meaning is undocumented (65 issued Building permits, 33 units). |
| Estimated cost | Issued Building permits with cost > 0, no upper cap | Demolition permits (they copy the building permit's cost), unissued applications (this removes every $1B+ estimate except one exemption), `$0` estimates |
| Permitting efficiency | Grouped by **application** year. `days_to_issue` requires issue ≥ application (14 invalid records dropped; same-day 0 kept). Review-time fields only for applications from 2018 with a review recorded; negative values dropped. | Pre-2018 review values (only long-running cases have them) |

**Remaining parent/child duplication risk (Observed).** Within the housing
scope, permits with a `parent_permit_num` carry 12,076 of the 155,884
permitted units added (7.7%). Samples show these are mostly separate buildings
on one site (e.g. 21 townhouse child permits under `6575774-CN`), so they are
counted. The strongest duplicate signal, where a parent's units exactly equal
its children's total, covers 838 parent permits and 1,803 units (1.2%).
783 of those have a single child (e.g. 1 = 1), which is just as consistent with
two separate one-unit buildings. The model exposes
`permitted_units_added_on_child_permits` so the share stays visible.

**Medians are nearest-rank views, not measures (Observed).** This Malloy build
can't express a median as a reusable measure, so `median_*` views compute the
nearest-rank median: the lower middle value for an even count. All validated
medians equal DuckDB `quantile_disc(x, 0.5)` and, for this data, the
interpolated `median()`.

**Incomplete recent cohorts.** Application-year timing for recent years only
includes permits issued so far: 1,810 applications from 2026 and 607 from 2025
were still open on 2026-11-25, so those years look faster than they will end up.
