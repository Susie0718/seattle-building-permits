-- Seattle Building Permits -> data/building_permits.parquet
--
-- Source:     City of Seattle, SDCI — Building Permits (data.seattle.gov, dataset 76t5-zqzr)
--             https://data.seattle.gov/Built-Environment/Building-Permits/76t5-zqzr/about_data
-- Dictionary: data_dictionary.md (official Socrata metadata)
--
-- Run from the repo root:   bash scripts/build_data.sh
--   (equivalently:          malloyyo sql -f scripts/build_building_permits.sql)
--
-- The CSV is streamed straight from the official URL into memory; no CSV is
-- written to disk. The output file is only written after every check below
-- passes, so a failed run never leaves a bad or partial parquet behind.
--
-- Type mapping (official Socrata type -> DuckDB type):
--   text          -> VARCHAR   (IDs, ZIP codes, 0/1 flags kept as text, as published)
--   number        -> INTEGER for counts and day spans; DECIMAL(18,4) for cost
--                    (source has up to 4 decimals, e.g. 0.3428, kept exactly);
--                    DOUBLE for latitude/longitude. Thousands separators removed.
--   calendar_date -> TIMESTAMP (floating, no time zone). Source formats seen:
--                    '2024-03-14', '2024 Mar 14 12:00:00 AM' (SODA 3 export,
--                    and the local snapshot) and '03/14/2024 12:00:00 AM'
--                    (legacy rows.csv URL). All are accepted.
--   url, location -> VARCHAR
--
-- Missing values:
--   * blank / whitespace-only cells       -> NULL (every column)
--   * placeholder date 1900-01-01         -> NULL (the portal's "no date" stand-in)
--   * placeholder ZIP '0'                 -> NULL
--   Category labels such as 'N/A' in PermitClassMapped / HousingCategory are
--   real published values and are kept as-is.

SET TimeZone = 'UTC';

-- 1. Read the official CSV, every column as text, so nothing is guessed.
--    Endpoint: Socrata SODA 3 export, documented as returning the entire
--    dataset (no paging): https://dev.socrata.com/docs/queries/
--    It replaces the legacy /api/views/76t5-zqzr/rows.csv?accessType=DOWNLOAD,
--    which sends `Deprecation` and `Sunset: Tue, 22 Dec 2026` headers.
--    Verified 2026-11-30: same 41 headers and 194,541 rows as the legacy URL,
--    and a byte-identical parquet.
CREATE TEMP TABLE raw AS
SELECT *
FROM read_csv(
    'https://data.seattle.gov/api/v3/views/76t5-zqzr/export.csv',
    header = true,
    all_varchar = true,
    delim = ',',
    quote = '"',
    escape = '"'
);

-- 2. Conversion helpers.
CREATE TEMP MACRO txt(x)   AS NULLIF(trim(x), '');
CREATE TEMP MACRO numtxt(x) AS replace(txt(x), ',', '');
CREATE TEMP MACRO to_int(x) AS TRY_CAST(numtxt(x) AS INTEGER);
CREATE TEMP MACRO to_dec(x) AS TRY_CAST(numtxt(x) AS DECIMAL(18, 4));
CREATE TEMP MACRO to_dbl(x) AS TRY_CAST(numtxt(x) AS DOUBLE);
CREATE TEMP MACRO parse_ts(x) AS
    try_strptime(txt(x), [
        '%Y-%m-%d',                 -- Applied/Issued/Completed: 2024-03-14
        '%Y %b %d %I:%M:%S %p',     -- review/ready dates, SODA 3 export:   2024 Mar 14 12:00:00 AM
        '%m/%d/%Y %I:%M:%S %p',     -- same columns, legacy rows.csv URL:   03/14/2024 12:00:00 AM
        '%Y-%m-%dT%H:%M:%S.%g',     -- Socrata ISO floating timestamp
        '%Y-%m-%dT%H:%M:%S'
    ]);
CREATE TEMP MACRO to_ts(x) AS
    CASE WHEN parse_ts(x) = TIMESTAMP '1900-01-01 00:00:00' THEN NULL ELSE parse_ts(x) END;
-- A cell "fails" when it has a value that the conversion could not read.
CREATE TEMP MACRO bad(x, converted) AS (txt(x) IS NOT NULL AND converted IS NULL);

-- 3. Fail loudly if the upstream file changed shape or values we can't convert.
CREATE TEMP TABLE checks AS
SELECT
    (SELECT count(*) FROM information_schema.columns WHERE table_name = 'raw') AS n_columns,
    count(*)                                              AS n_rows,
    count(*) FILTER (WHERE txt(PermitNum) IS NULL)        AS null_permit_num,
    count(*) - count(DISTINCT txt(PermitNum))             AS dup_permit_num,
    -- DECIMAL(18,4) would silently round a 5th decimal; refuse instead.
    count(*) FILTER (WHERE regexp_matches(numtxt(EstProjectCost), '\.[0-9]{5,}$')) AS cost_over_4_decimals,
    concat_ws(', ',
        CASE WHEN count(*) FILTER (WHERE bad(HousingUnits,              to_int(HousingUnits)))              > 0 THEN 'HousingUnits' END,
        CASE WHEN count(*) FILTER (WHERE bad(HousingUnitsRemoved,       to_int(HousingUnitsRemoved)))       > 0 THEN 'HousingUnitsRemoved' END,
        CASE WHEN count(*) FILTER (WHERE bad(HousingUnitsAdded,         to_int(HousingUnitsAdded)))         > 0 THEN 'HousingUnitsAdded' END,
        CASE WHEN count(*) FILTER (WHERE bad(EstProjectCost,            to_dec(EstProjectCost)))            > 0 THEN 'EstProjectCost' END,
        CASE WHEN count(*) FILTER (WHERE bad(AppliedDate,               parse_ts(AppliedDate)))             > 0 THEN 'AppliedDate' END,
        CASE WHEN count(*) FILTER (WHERE bad(IssuedDate,                parse_ts(IssuedDate)))              > 0 THEN 'IssuedDate' END,
        CASE WHEN count(*) FILTER (WHERE bad(ExpiresDate,               parse_ts(ExpiresDate)))             > 0 THEN 'ExpiresDate' END,
        CASE WHEN count(*) FILTER (WHERE bad(CompletedDate,             parse_ts(CompletedDate)))           > 0 THEN 'CompletedDate' END,
        CASE WHEN count(*) FILTER (WHERE bad(Latitude,                  to_dbl(Latitude)))                  > 0 THEN 'Latitude' END,
        CASE WHEN count(*) FILTER (WHERE bad(Longitude,                 to_dbl(Longitude)))                 > 0 THEN 'Longitude' END,
        CASE WHEN count(*) FILTER (WHERE bad(TotalDaysPlanReview,       to_int(TotalDaysPlanReview)))       > 0 THEN 'TotalDaysPlanReview' END,
        CASE WHEN count(*) FILTER (WHERE bad(DaysInitialPlanReview,     to_int(DaysInitialPlanReview)))     > 0 THEN 'DaysInitialPlanReview' END,
        CASE WHEN count(*) FILTER (WHERE bad(DaysPlanReviewCity,        to_int(DaysPlanReviewCity)))        > 0 THEN 'DaysPlanReviewCity' END,
        CASE WHEN count(*) FILTER (WHERE bad(DaysOutCorrections,        to_int(DaysOutCorrections)))        > 0 THEN 'DaysOutCorrections' END,
        CASE WHEN count(*) FILTER (WHERE bad(NumberReviewCycles,        to_int(NumberReviewCycles)))        > 0 THEN 'NumberReviewCycles' END,
        CASE WHEN count(*) FILTER (WHERE bad(InitialReviewCompleteDate, parse_ts(InitialReviewCompleteDate))) > 0 THEN 'InitialReviewCompleteDate' END,
        CASE WHEN count(*) FILTER (WHERE bad(PlanReviewCompleteDate,    parse_ts(PlanReviewCompleteDate)))  > 0 THEN 'PlanReviewCompleteDate' END,
        CASE WHEN count(*) FILTER (WHERE bad(DaysIssuePermitCity,       to_int(DaysIssuePermitCity)))       > 0 THEN 'DaysIssuePermitCity' END,
        CASE WHEN count(*) FILTER (WHERE bad(ReadyToIssueDate,          parse_ts(ReadyToIssueDate)))        > 0 THEN 'ReadyToIssueDate' END
    ) AS unconvertible_columns
FROM raw;

SELECT
    CASE
        WHEN n_columns <> 41            THEN error('expected 41 columns, got ' || n_columns)
        WHEN n_rows = 0                 THEN error('source returned zero rows')
        WHEN null_permit_num > 0        THEN error(null_permit_num || ' rows have no PermitNum')
        WHEN dup_permit_num > 0         THEN error(dup_permit_num || ' duplicate PermitNum values')
        WHEN cost_over_4_decimals > 0   THEN error(cost_over_4_decimals || ' EstProjectCost values have more than 4 decimals')
        WHEN unconvertible_columns <> '' THEN error('values could not be converted in: ' || unconvertible_columns)
        ELSE 'checks passed: ' || n_rows || ' rows'
    END AS status
FROM checks;

-- 4. Typed, renamed table (column order follows the official dictionary).
CREATE TEMP TABLE permits AS
SELECT
    txt(PermitNum)                          AS permit_num,
    txt(PermitClass)                        AS permit_class,
    txt(PermitClassMapped)                  AS permit_class_mapped,
    txt(PermitTypeMapped)                   AS permit_type_mapped,
    txt(PermitTypeDesc)                     AS permit_type_desc,
    txt(Description)                        AS description,
    to_int(HousingUnits)                    AS housing_units,
    to_int(HousingUnitsRemoved)             AS housing_units_removed,
    to_int(HousingUnitsAdded)               AS housing_units_added,
    to_dec(EstProjectCost)                  AS est_project_cost,
    to_ts(AppliedDate)                      AS applied_date,
    to_ts(IssuedDate)                       AS issued_date,
    to_ts(ExpiresDate)                      AS expires_date,
    to_ts(CompletedDate)                    AS completed_date,
    txt(StatusCurrent)                      AS status_current,
    txt(RelatedMup)                         AS related_mup,
    txt(OriginalAddress1)                   AS original_address_1,
    txt(OriginalCity)                       AS original_city,
    txt(OriginalState)                      AS original_state,
    NULLIF(txt(OriginalZip), '0')           AS original_zip,
    txt(ContractorCompanyName)              AS contractor_company_name,
    txt(Link)                               AS link,
    to_dbl(Latitude)                        AS latitude,
    to_dbl(Longitude)                       AS longitude,
    txt(Location1)                          AS location_1,
    to_int(TotalDaysPlanReview)             AS total_days_plan_review,
    to_int(DaysInitialPlanReview)           AS days_initial_plan_review,
    to_int(DaysPlanReviewCity)              AS days_plan_review_city,
    to_int(DaysOutCorrections)              AS days_out_corrections,
    to_int(NumberReviewCycles)              AS number_review_cycles,
    to_ts(InitialReviewCompleteDate)        AS initial_review_complete_date,
    to_ts(PlanReviewCompleteDate)           AS plan_review_complete_date,
    to_int(DaysIssuePermitCity)             AS days_issue_permit_city,
    to_ts(ReadyToIssueDate)                 AS ready_to_issue_date,
    txt(Zoning)                             AS zoning,
    txt(DwellingUnitType)                   AS dwelling_unit_type,
    txt(StandardPlan)                       AS standard_plan,
    txt(DependentBuilding)                  AS dependent_building,
    txt(ParentPermitNum)                    AS parent_permit_num,
    txt(HousingCategory)                    AS housing_category,
    txt("Development Site")                 AS development_site
FROM raw;

-- 5. Write deterministically: one thread, rows sorted by the unique permit
--    number, fixed row-group size and compression settings.
SET threads = 1;
SET preserve_insertion_order = true;

COPY (SELECT * FROM permits ORDER BY permit_num)
TO 'data/building_permits.parquet'
(FORMAT parquet, COMPRESSION zstd, COMPRESSION_LEVEL 3, ROW_GROUP_SIZE 100000);
