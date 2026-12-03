# PROMPTS.md: Five Key Prompts

These are the five most important prompts from my MSBA 604 Chapter 22 project, in the order I used them. I worked with Claude Code. Each prompt is copied from the saved conversation record, including its original spacing.

## 1. Data Preparation: Build the Data Pipeline

**Original prompt**

~~~text
I want to build a public GitHub data site using the Seattle Building Permits dataset.Dataset: Seattle Building Permits, published by the City of Seattle.Source: https://data.seattle.gov/Built-Environment/Building-Permits/76t5-zqzr/about_dataCSV download URL: https://data.seattle.gov/api/views/76t5-zqzr/rows.csv?accessType=DOWNLOADThe official data dictionary is in data_dictionary.md. A local CSV snapshot, Building_Permits.csv, is also available for reference.Please:1. Write a DuckDB SQL script that reads the CSV directly from the official download URL and saves it as data/building_permits.parquet using ZSTD compression, without saving another CSV to disk.
2. Use the official data dictionary to assign appropriate column types and lower_snake_case column names. Preserve IDs and ZIP codes as text, convert dates to timestamps, and handle missing values appropriately.
3. Create a GitHub Actions workflow that runs on the 1st and 15th of every month at 09:00 UTC and supports manual execution. It should commit and push the Parquet file only when it changes and fail if the output contains zero rows.
4. Make the Parquet output deterministic by sorting by the unique permit number and ensuring consistent output.
5. Run the conversion locally and report the row count, column types, Parquet file size, and any data quality issues. Check the types against the official data dictionary.
6. Preserve the original CSV and data dictionary. Exclude the local CSV from Git tracking.
Do not create or publish a GitHub repository yet. Do not build the Malloy model or dashboard yet. Complete this step, validate the results, and explain what you created. Use the project root directory, not .claude/skills.
~~~

**What it was meant to do:** Turn the City of Seattle's permit data into a clean, compact file, and set up a schedule to update it automatically.

**What happened:** Claude created a DuckDB script that downloads the data and saves it as a Parquet file. The file had 194,541 rows and 41 columns, with one row per permit. Claude also created a GitHub Actions workflow for the 1st and 15th of each month. The work showed that the City planned to shut down this download link, so a later step moved to its replacement.

## 2. Semantic Modeling: Build the Malloy Model

**Original prompt**

~~~text
Let's move on to Step 5 of Chapter 22: Build the Malloy Semantic Model.

Based on your exploratory analysis, I have made the following decisions:
1. Use issued dates for construction activity trends and application years for permitting efficiency analysis.
2. For housing measures, use issued Building permits and exclude expired, withdrawn, canceled, denied, and other confirmed invalid permits. Include phased permits. Label these measures as permitted housing units, not actual housing production. Document any remaining parent/child duplication risks.
3. For cost measures, use issued Building permits with positive estimated project costs. Prioritize median cost and do not impose an arbitrary upper limit.
4. Use 2018 onward as the default dashboard period, but retain earlier records in the underlying model.
5. For permitting efficiency, exclude invalid negative durations, preserve valid same-day issuances, and distinguish total elapsed time, city review time, and applicant correction time. Document incomplete recent application cohorts.
Build a Malloy semantic model using data/building_permits.parquet, data_dictionary.md, and data_quality.md.

Follow these Chapter 22 requirements:
- Create readable dimensions and reusable measures covering construction activity, housing development, estimated project costs, and permitting efficiency.
- Add a clear #" description to every public field, explaining its meaning, calculation scope, and important limitations.
- Use access modifiers to hide raw or easily misused fields as internal and expose readable fields as public.
- Create an index.malloy that exports only the intended public sources.
- Follow the installed Malloy skills and malloyyo dataset conventions.
- Use the local Parquet file for initial testing. We will switch to the public GitHub raw URL after creating the repository.
- Run malloyyo lint after every change and fix all errors.
- Validate key Malloy measures against independent DuckDB queries. Show me the actual results.
Do not build the dashboard or publish anything yet. When finished, summarize the files created, dimensions, measures, views, validation results, and remaining limitations.
~~~

**What it was meant to do:** Define how to count permits, housing units, costs, and waiting times, so every chart uses the same rules.

**What happened:** Claude built a Malloy model with reusable measures, a description for every public field, and easily misused fields hidden. The key results matched separate DuckDB queries. This version of Malloy could not store a median as a reusable measure, so the medians were built as saved views.

## 3. Dashboard Development: Build Two Interactive Pages

**Original prompt**

~~~text
Let's move on to building the interactive dashboard for Chapter 22.

Use the existing validated Malloy semantic model and follow the installed malloyyo-data-site and Malloy dashboard skills.

Create a cohesive data site titled "Seattle Building Permits: Construction, Housing, and Permitting Trends" with two dashboard pages.

Page 1: Construction & Housing Trends
- KPI cards for issued permits, permitted housing units added, and net permitted housing units.
- Annual issued permit trends.
- Residential vs. non-residential permit activity.
- Permitted housing units by year and housing category.
- Top ZIP codes by permitted housing units.
Page 2: Project Costs & Permitting Efficiency
- KPI cards for median estimated project cost and median days to issue, if supported by the existing median views.
- Annual median estimated project cost.
- Median days to issue by project or work type.
- City review time and applicant correction time trends.
- Estimated project cost distribution.
Interactive requirements:
- A dropdown for project class, with an All option.
- A multi-select for permit type.
- A year range slider or date range control.
- Use Malloy givens for the interactive controls.
- Make sure filters actually affect the relevant charts and KPI cards, including the median views.
- Default to 2018 onward and allow earlier years where supported.
Design requirements:
- Use a clean, professional and consistent visual style.
- Use readable chart titles, axis labels, legends, currency formatting and appropriate units.
- Clearly distinguish issued year from application year.
- Label housing measures as permitted units, not completed housing.
- Explain partial periods, incomplete application cohorts, potential housing duplication, undercounted removals, and estimated rather than actual project costs.
- Do not hardcode chart data or KPI values. All results must come from the Malloy model.
- Display the official data source and a data freshness indicator derived from the pipeline, not a hardcoded date.
Testing:
- Preserve the existing validation script from the scratchpad in the project scripts directory, if available.
- Run malloyyo lint and fix all errors.
- Test all dashboard queries and interactive controls.
- Build and preview the site locally.
- Provide the local preview URL and summarize the files created, the controls implemented, and any limitations.
Do not publish to GitHub yet. Preserve the original CSV and the working data pipeline. Avoid modifying the semantic model unless necessary, and explain any changes.
~~~

**What it was meant to do:** Build a two-page website where people can explore the data with filters.

**What happened:** Claude built both pages with KPI cards, charts, and three filters: project class, permit type, and year range. The filters also update the medians. Both pages worked in a local preview. A later step made small fixes, such as clipped labels and partial-year warnings.

## 4. Publishing: Put the Live Site Online

**Original prompt**

~~~text
The initial repository setup and remote Parquet verification are approved. Please proceed with publishing the live data site.

Check the current remote main branch and synchronize any changes before proceeding. Preserve all local dashboard improvements.

Update the table reference in building_permits.malloy to use:

https://raw.githubusercontent.com/Susie0718/seattle-building-permits/main/data/building_permits.parquet

Run malloyyo lint and validate the semantic model against independent DuckDB queries using the same current data snapshot. If the scheduled refresh has changed the dataset, distinguish legitimate data changes from model errors rather than blindly changing the expected validation values.

Rebuild the static site into docs/ using malloyyo dashboard bundle --out docs.

Verify that both dashboard pages load successfully from the remote Parquet URL and that all interactive controls, charts, KPI cards, and data-freshness indicators still work.

Confirm that the static site no longer depends on a bundled local Parquet copy.

Commit and push the updated semantic model and generated static site to the main branch.

Enable GitHub Pages using the main branch and /docs folder.

Wait for deployment to complete and test the actual public GitHub Pages website, including both dashboard pages and their interactive controls.

Preserve the existing data pipeline, analytical definitions, dashboard design, and original files. Do not modify any unrelated repositories.

Do not manually trigger the refresh-data workflow yet. We will test the automatic data refresh separately after confirming that the public website works.

Report the public website URL, deployment status, validation results, and any remaining issues.
~~~

**What it was meant to do:** Make the site read its data from GitHub, publish it with GitHub Pages, and test the public site.

**What happened:** The site went live at https://susie0718.github.io/seattle-building-permits/. It reads the Parquet file from GitHub, with no copy of the data inside the site. Testing found a broken link between the two pages, which Claude fixed and published again.

## 5. Validation: Check the First Automatic Refresh

**Original prompt**

~~~text
The first scheduled GitHub Actions refresh completed successfully.

Here are the verified results:

Workflow: refresh-data #1

Trigger: scheduled

Status: Success

Total duration: 40 seconds

Automatic data commit: 7b990cd

Commit date: December 2, 2026

Previous row count: 194,541

Updated row count: 194,564

Previous data-through date: November 25, 2026

Updated data-through date: December 1, 2026

I also manually verified the public Construction & Housing Trends dashboard. It now displays 194,564 permit records, 58,475 issued permits, 71,029 permitted housing units added, and 70,256 net permitted housing units, without rebuilding the website.

Please:

Synchronize the local repository with the remote main branch without overwriting the uncommitted README.md.

Verify the refreshed Parquet file and independently validate the updated dashboard results using DuckDB.

Verify that the second public dashboard also reads the updated data.

Update the validation script so future legitimate data refreshes do not automatically cause failures due to outdated hard-coded expected values. Preserve meaningful independent validation checks.

Update README.md to document the successful scheduled refresh and end-to-end verification. Clearly distinguish the refresh execution date from the latest activity date in the dataset.

Check the Node.js deprecation warning from GitHub Actions and recommend whether any changes are necessary.

Do not change the dashboard design, analytical definitions, or refresh schedule. Do not trigger another workflow run. Do not commit or push yet.

Report all changes, validation results, and remaining issues.
~~~

**What it was meant to do:** Confirm that the first scheduled update worked, and improve the validation script so new data does not cause false errors.

**What happened:** The update grew the data from 194,541 to 194,564 rows, and both public pages showed the new data. The figures checked matched DuckDB. The new validation script passed 217 checks with 0 failures and 1 warning. The warning showed that `expires_date`, once empty, now has values. Six errors added on purpose were all caught.
