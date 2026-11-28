# Engineering and reproduction

## Findings
| Decision measure | Verified result | Interpretation |
|---|---|---|
| First 30-day activity | 381,212 / 459,515 = 82.96% | Dividing by all 500,000 enrollments gives 76.24%, understating activity by 6.72 percentage points. 40,485 recent entrants still had incomplete windows. |
| Sixth-window activity | 114,487 / 250,819 = 45.65% | Among these same 250,819 members, first-window activity was 82.91%. Changing eligibility for observation explains little of the synthetic decline. |
| Enrollment reconciliation | 474,961 covered; 9,000 without any coverage record; 16,039 with coverage starting outside the enrollment date | Route missing records to feed-completeness review and mismatched dates to effective-date review. Both exception types together account for 5.01% of enrollments. |
| Sixth window by enrollment channel | Assisted 52.78%; referral 44.66%; self-service 39.51% | Channel differences are explicitly encoded in the generator. These figures validate the reporting design; intervention effectiveness would require separate evidence. |

**Recommended operating decision.** Show each rate with its eligible denominator. Route the two coverage exceptions separately before a performance review. Use stable-cohort comparisons when a stakeholder attributes a trend to changes in enrollment mix. Activity means a qualifying event during that window. A member may skip a window and return.

## Data and model
The operational source is independently generated, using a deterministic PRNG with seed 71. Days 0–359 represent the reporting year. Enrollment days are drawn uniformly. Programs and channels are assigned independently. A uniform propensity adjustment and a decreasing window-specific probability generate activity. An active window generates one to five events, censored at the cutoff. Coverage anomalies are planted test cases. One enrollment per member, no reenrollment, no death or disenrollment, no real identities. Windows are relative 30-day periods, rather than calendar months. The simulation contains no inferred medical outcomes.

```mermaid
flowchart TD
  A["Synthetic member and enrollment"] --> R["Entry-date reconciliation"]
  B["Coverage intervals"] --> R
  R --> M["Member by mature window"]
  E["Engagement events"] --> M
  M --> C["Cohort aggregates"]
  R --> T["Tableau enrollment view"]
  C --> V["Tableau engagement view"]
```

| Object | Grain and key | Use |
|---|---|---|
| member | One row per synthetic member ID | Enrollment channel |
| enrollment | One start day and program per member | Cohort anchor |
| eligibility | One row per member and coverage start day | Half-open coverage interval, start inclusive and end exclusive |
| engagement | One row per event ID | Repeat activity and volume |
| period | One row per relative age 0–5 | Supplies windows even for inactive members |
| reconciliation | One row per enrollment | Coverage on entry date |
| cohort | Program × channel × entry period × age × coverage class | Add counts within a selected age, then divide |
| sensitivity.csv | Reporting cutoff × cohort rule × age | Compare all mature, six full windows, and covered-at-entry populations |

For eligibility, check whether any interval covers the enrollment date before classifying an exception. Multiple intervals cannot multiply the enrollment count. The reference uses a left join from mature windows to aggregated events. A separate query uses indexed existence checks against raw events to recompute the sensitivity cohorts.

## Clinical track
clinical.py accepts the official Synthea CSV ZIP directly. It reads synthetic patients and body-weight observations (LOINC 29463-7, kg), selects the earliest valid adult baseline, collapses multiple same-day measurements by median, and selects the follow-up closest to day 135 within days 90–180 inclusive. Ties favor the earlier date. It reports paired coverage and the median within-person change, plus the input checksum. The index is the first eligible observation, not a program enrollment. Clinical results cannot be linked to the independently generated engagement population. The April 2020 sample contained 1,171 synthetic patients. Of 925 adult baselines, 40 (4.32%) had a qualifying second measurement. Among those 40, 4 had a lower weight, 28 had the same weight and 8 had a higher weight. Median paired change was 0.0 kg. Counting follow-ups across days 90–365 and choosing the date closest to the new midpoint yielded 69 pairs (7.46% of baselines). Sparse follow-up limits interpretation to these measured patients. Independent SQL agreed on baseline, paired and unpaired counts and median change. See build/clinical_windows.csv. [Synthea downloads and citation](https://synthetichealth.github.io/downloads.html)

## Run locally
From this folder in PowerShell, with Python 3.10 or later available:

```powershell
python -m unittest discover -s tests -v
python build.py --members 500000 --seed 71
python evidence.py
python make_workbook.py
```

The first three analytical steps require only the Python standard library. The workbook generator also uses the standard library. build.py creates an indexed SQLite database under build/ and regenerates the published CSVs and JSON. Use a separate --output directory for exploratory runs. Run writers serially. To regenerate the optional evidence figure in an environment with ReportLab, use `python plot_evidence.py`.

To run the clinical track after downloading the official ZIP:

```powershell
python clinical_audit.py "C:\path\to\synthea_sample_data_csv_apr2020.zip"
```

For the preferred warehouse implementation, the owner runs the isolated environment setup from an extracted project folder. Review setup-warehouse.ps1, then run the following in PowerShell on a computer with Python and network access:

```powershell
.\setup-warehouse.ps1
.\.venv\Scripts\python.exe export_parquet.py
.\.venv\Scripts\dbt.exe build --profiles-dir .
```

Build the reference database before exporting Parquet. This project targets dbt Core 1.x with the DuckDB adapter. Warehouse verified. All five Parquet source counts reconciled. dbt built three models, checked 2,131,679 member-windows for unique member/age keys and matched all 1,025 cohort groups to the SQLite reference. Both data tests passed. Evidence: build/warehouse_validation.json. The reference outputs allow exact comparisons after installation. The full-join test at cutoff 360 checks every aggregate cell. The raw Parquet export creates its own local staging files. No warehouse credentials are required. [DuckDB adapter](https://github.com/duckdb/dbt-duckdb)

## Validation and performance
Three automated regression tests passed. The default-scale run passed all six integrity checks. The full reference run took 97.76 seconds and produced a 235 MB database. A member/date index changed the median of six single-member event count lookups from 1,162.51 ms to 0.059 ms, with identical counts. The result describes this machine, fixed query and measured run order; caching and index construction affect timings. It cannot establish a comparable speedup for a dashboard refresh.

Evidence files include the run manifest, eligibility reconciliation, cohort counts, window changes and all 36 sensitivity comparisons. The distributable omits the regenerable database. No clinical performance claim is made from fixture results.

## Native Tableau delivery


Run python verify_workbook_build.py to reproduce the final workbook from the packaged inputs.
