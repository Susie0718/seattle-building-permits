#!/usr/bin/env bash
# Rebuild data/building_permits.parquet from the official City of Seattle CSV.
# One command, used both by hand and by .github/workflows/refresh-data.yml.
#
# Runs scripts/build_building_permits.sql with the DuckDB Python package
# (pinned in requirements.txt). We don't use `malloyyo sql` here: its embedded
# DuckDB (v1.5.5) rejects data.seattle.gov's TLS certificate (GlobalSign Root
# R46) on macOS, while the standalone DuckDB verifies it correctly.
set -euo pipefail
cd "$(dirname "$0")/.."

mkdir -p data
python3 -I - scripts/build_building_permits.sql <<'PY'
import sys, duckdb
sql = open(sys.argv[1], encoding="utf-8").read()
con = duckdb.connect()            # in-memory; nothing but the parquet touches disk
con.execute(sql)                  # runs every statement; error() in the checks raises

n = con.execute("SELECT count(*) FROM 'data/building_permits.parquet'").fetchone()[0]
if n <= 0:
    sys.exit("ERROR: data/building_permits.parquet has zero rows")
print(f"data/building_permits.parquet: {n} rows (duckdb {duckdb.__version__})")
PY
