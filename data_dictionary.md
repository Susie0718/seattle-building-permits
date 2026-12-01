# Data Dictionary: Seattle Building Permits (`Building_Permits.csv`)

## Dataset source

| Item | Value |
|---|---|
| Dataset name | Building Permits |
| Official description | All building permits issued or in progress within the city of Seattle. |
| Publisher / attribution | City of Seattle ([Seattle Department of Construction & Inspections, SDCI](http://www.seattle.gov/sdci)) |
| Portal | Seattle Open Data (data.seattle.gov), category *Built Environment* |
| Dataset ID | `76t5-zqzr` |
| About page | https://data.seattle.gov/Built-Environment/Building-Permits/76t5-zqzr/about_data |
| Metadata endpoint used | https://data.seattle.gov/api/views/76t5-zqzr.json |
| Refresh frequency | Daily (official metadata field *Refresh Frequency*) |
| License | Public Domain (official `licenseId`: `PUBLIC_DOMAIN`) |
| Official data last updated | 2026-11-28 15:32 UTC (`rowsUpdatedAt`) |
| Metadata retrieved | 2026-11-30 |

## Local dataset profile

| Item | Value |
|---|---|
| File | `Building_Permits.csv` |
| File size | 102,068,118 bytes (about 97 MB) |
| Rows | 194,541 data rows (plus 1 header row) |
| Columns | 41 |
| Key | `PermitNum` is unique in every row of the downloaded snapshot (194,541 distinct values) |

## Column name check against the local CSV

All 41 official column names match the local CSV header exactly, in the same order. No columns are missing or extra.

## Columns

The descriptions are copied verbatim from the official metadata, including the original spelling and wording.

| # | Original column name | API field name | Official data type | Official description |
|---|---|---|---|---|
| 1 | `PermitNum` | `permitnum` | text | The tracking number used to refer to this permit in SDCI's tracking system. |
| 2 | `PermitClass` | `permitclass` | text | The permit class tells you the type of project. |
| 3 | `PermitClassMapped` | `permitclassmapped` | text | A description of whether the permit is for a residential or non-residential project. |
| 4 | `PermitTypeMapped` | `permittypemapped` | text | The permit type by category, such as building, demolition, roofing, grading, and environmentally critical areas. |
| 5 | `PermitTypeDesc` | `permittypedesc` | text | Additional information about the type of permit. For example, whether it is an addition/alternation or a new project. |
| 6 | `Description` | `description` | text | A brief description of the work that will be done under this permit. This description is subject to change before SDCI issues the permit. The description is generally more stable if we have issued the permit. Very long descriptions have been truncated. |
| 7 | `HousingUnits` | `housingunits` | number | The change (net) in the number of housing units for the completed project. |
| 8 | `HousingUnitsRemoved` | `housingunitsremoved` | number | The number of housing units removed during the project. |
| 9 | `HousingUnitsAdded` | `housingunitsadded` | number | The number of housing units added during the project. |
| 10 | `EstProjectCost` | `estprojectcost` | number | The estimated project cost of the work being proposed is based on fair market value (parts plus labor). The estimated cost (if any) represents the best available information to date, and is subject to change if the project is modified. We do not collect the estimated project cost for all permit types. |
| 11 | `AppliedDate` | `applieddate` | calendar_date | The date SDCI accepted the application as a complete submittal. |
| 12 | `IssuedDate` | `issueddate` | calendar_date | The date SDCI issued the permit. If there is an Application Date but no Issue Date, this generally means the application is still under review. |
| 13 | `ExpiresDate` | `expiresdate` | calendar_date | The date the application is due to expire. Generally, this is the date by which work is supposed to be completed (barring renewals or further extensions). If there is not an Expiration Date, this generally means the permit has not been issued. |
| 14 | `CompletedDate` | `completeddate` | calendar_date | The date the permit had all its inspections completed. If there is an Issue Date but not a Completed Date, this generally means the permit is still under inspection. |
| 15 | `StatusCurrent` | `statuscurrent` | text | The current status in the application/review/inspection life cycle. This status shows the most recent process step that was fully completed. |
| 16 | `RelatedMup` | `relatedmup` | text | The land use permit that is related to this building permit, if there is one. |
| 17 | `OriginalAddress1` | `originaladdress1` | text | The street name and number of the project. |
| 18 | `OriginalCity` | `originalcity` | text | The city for the project's address. |
| 19 | `OriginalState` | `originalstate` | text | The state for the project's address. |
| 20 | `OriginalZip` | `originalzip` | text | The Zip code for the project's address. |
| 21 | `ContractorCompanyName` | `contractorcompanyname` | text | The contractor(s) associated with this permit. |
| 22 | `Link` | `link` | url | A link to view full details and current status information about this permit at SDCI's website. |
| 23 | `Latitude` | `latitude` | number | Latitude of the worksite where permit activity occurs. May be missing for a small number of permits considered "unaddressable." |
| 24 | `Longitude` | `longitude` | number | Longitude of the worksite where permit activity occurs. May be missing for a small number of permits considered "unaddressable." |
| 25 | `Location1` | `location1` | location | The latitude and longitude location for mapping purposes. |
| 26 | `TotalDaysPlanReview` | `totaldaysplanreview` | number | The number of calendar days between when a permit application was finished (the AppliedDate) and the date SDCI completed all plan reviews. |
| 27 | `DaysInitialPlanReview` | `daysinitialplanreview` | number | The number of calendar days between when a permit application was finished (the AppliedDate) and when the initial plan review was completed. |
| 28 | `DaysPlanReviewCity` | `daysplanreviewcity` | number | The number of calendar days in city control between when a permit application was finished (the AppliedDate) and when all plan reviews were completed. |
| 29 | `DaysOutCorrections` | `daysoutcorrections` | number | The number of calendar days in the applicant's control for corrections between when a permit application was finished (the AppliedDate) and when all plan reviews were completed. |
| 30 | `NumberReviewCycles` | `numberreviewcycles` | number | The total number of review cycles completed for this permit. There may be multiple review cycles before a permit is issued. |
| 31 | `InitialReviewCompleteDate` | `initialreviewcompletedate` | calendar_date | The date SDCI completed the initial plan review. |
| 32 | `PlanReviewCompleteDate` | `planreviewcompletedate` | calendar_date | The date SDCI completed all plan reviews. |
| 33 | `DaysIssuePermitCity` | `daysissuepermitcity` | number | The number of calendar days in city control between when a permit application was finished (the AppliedDate) and when SDCI issued the permit. |
| 34 | `ReadyToIssueDate` | `readytoissuedate` | calendar_date | The date SDCI is ready to issue the permit, pending payment of final permit fees. |
| 35 | `Zoning` | `zoning` | text | The zoning code for the project location. |
| 36 | `DwellingUnitType` | `dwellingunittype` | text | The type of housing being built. |
| 37 | `StandardPlan` | `standardplan` | text | A description of whether this permit uses a pre-approved DADU plan. |
| 38 | `DependentBuilding` | `dependentbuilding` | text | A description of whether this permit is dependent on another permit application. |
| 39 | `ParentPermitNum` | `parentpermitnum` | text | The permit number of the overarching permit related to this building permit, if there is one. |
| 40 | `HousingCategory` | `housingcategory` | text | The type of created housing created such as single-family rebuilds, pre-approved DADUs, 'middle' multifamily housing, and 'large' multifamily housing. |
| 41 | `Development Site` | `development_site` | text | A Development Site, referenced using a Development Site Number, is a property boundary that SDCI uses to apply code standards. A Development Site may overlap with one or more King County tax parcels. |

**Data type key.** The type values are the Socrata API names (`dataTypeName`). The About page shows the same types under display names: `text` = Text, `number` = Number, `calendar_date` = Date & Time (floating timestamp), `url` = URL, `location` = Location.

## Items flagged for review

**Completeness.** All 41 columns have an official description in the metadata, and none of the descriptions appear to be cut off.

**Wording in the official text that I kept unchanged:**

- `PermitTypeDesc` says "addition/alternation". The data values say "Addition/Alteration", so this is probably a typo in the official text.
- `HousingCategory` says "The type of created housing created ...", which repeats "created".
- `AppliedDate` has a trailing space in the official metadata. It was removed here, and the text is otherwise unchanged.
- `Description`: the official definition says "Very long descriptions have been truncated." This refers to the values in the data, not to the definition itself.

**Where the local CSV differs from the official data types.** These notes come from profiling the local CSV. They are not part of the official definitions.

- `EstProjectCost` is officially a `number`, but in the CSV it contains thousands separators (for example `20,000`).
- `TotalDaysPlanReview`, `DaysInitialPlanReview`, `DaysPlanReviewCity`, `DaysOutCorrections` and `DaysIssuePermitCity` are officially `number`, but values of 1,000 or more contain commas (for example `1,168`). Each also has a small number of negative values.
- `InitialReviewCompleteDate`, `PlanReviewCompleteDate` and `ReadyToIssueDate` are officially `calendar_date`, but in the CSV they use the format `2024 Mar 14 12:00:00 AM`. `AppliedDate`, `IssuedDate` and `CompletedDate` use `YYYY-MM-DD`.
- `ExpiresDate` has an official definition, but it is empty in all 194,541 rows of this snapshot.
- `StandardPlan` and `DependentBuilding` are officially `text`, but they contain only `0`/`1` (or blank).
- `OriginalZip` is officially `text`, which is correct for a ZIP code; do not convert it to a number. 17 rows contain `0`.
- `HousingUnits` is the net change in units, so it can be negative (7,866 rows).
