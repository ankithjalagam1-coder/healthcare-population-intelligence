# Healthcare Population Intelligence & Operational Performance Platform

## Current release candidate

At the sixth follow-up window, the lowest simulated activity is Lifestyle / Self-service (39.45%, 41,777 observed). The 13.28-point overall channel gap warrants investigation of cohort mix. The near-identical program exception rates support using exception type for routing. All three population rules retain the declining pattern.


## Business challenge and requirements

A hypothetical digital healthcare organization manages 500,000 synthetic enrollments. Its program director needs to decide where to investigate declining activity, its operations director needs to route enrollment coverage discrepancies, and its clinical analytics lead needs to judge whether enough paired measurements exist to draw conclusions. The engineering lead needs evidence that those figures can be reproduced independently.

## Data and architecture

The deterministic operational simulation contains 500,000 enrollments and 4,508,957 engagement events. The separate Synthea sample contains 1,171 patients. The pipeline compares its SQLite reference with DuckDB models built with dbt from Parquet inputs. Tableau serves packaged Hyper extracts scoped to each analytical question.

```mermaid
flowchart LR
  S["Synthetic operational records"] --> R["SQLite reference"]
  S --> P["Parquet inputs"]
  P --> D["DuckDB and dbt"]
  R --> V["Reconciled aggregates"]
  D --> V
  V --> T["Tableau operational views"]
  C["Synthea clinical sample"] --> Q["Clinical Tableau view"]
```

## Methods and findings

| Decision | Evidence | Hypothetical response |
|---|---|---|
| Where to investigate engagement | At reporting day 360, 250,819 members each had six fully observed windows. Activity went from 82.91% to 45.65%, down 37.27 percentage points using unrounded rates. | Compare program, channel and entry cohorts at the same follow-up age. Inspect outreach and program design where large segments show low activity. |
| How to route coverage exceptions | 474,961 enrollments were covered at entry. 9,000 had no record, and 16,039 fell outside the coverage interval. | Route missing records to feed completeness review and mismatches to effective-date review. |
| Whether clinical outcomes can be evaluated broadly | Forty of 925 adult baselines had qualifying follow-up in 90 to 180 days. That is 4.32%. Median paired weight change was 0.0 kg. | Investigate measurement coverage before evaluating program effects. Report the paired result in its observed population. |
| Whether the numbers reconcile | Both engines agreed across 1,025 cohort groups. All 36 cohort rule, cutoff and window combinations were validated, and two dbt data tests passed. | Maintain independent counts and explicit checks for observation-window boundaries and unique member-window keys. |

Weighted activity equals active members divided by fully observed members at a given follow-up age. A member is active for a particular window if they had at least one qualifying event. Members can miss one window and return in the next. The fixed cohort restricts the analysis to members eligible for all six windows. Synthea has its own measurements and follow-up process.

## SQL optimization

The SQLite evidence records a median of 1,162.51 ms for full scans and 0.059 ms with the covering member-and-day index. The recorded plans changed from SCAN engagement to SEARCH engagement USING COVERING INDEX ix_event_member_day. Each plan returned the same counts for six lookups. These are local timings for bounded point lookups, with potential effects from caching and execution order.

## Two-minute walkthrough

Start Here introduces the scope and the three operational decisions. Open Executive Overview for the recommended actions. Open Engagement and select a program bar to demonstrate how a scope change affects both the numerator and denominator. Open Explore and choose Six full windows at day 360. Switch to day 270 to explain why the denominator changes. Use Enrollment to distinguish which team should review each exception type. Refer to the accompanying engineering evidence for the independent validation and benchmark scope.

## Technical interview walkthrough

Trace member and enrollment keys through the coverage and event joins. Explain why coverage intervals are half-open, and why mature windows are retained when a member has zero events. Show how dbt tests uniqueness and ties out the cohort aggregates, and how the sensitivity check derives each weighted rate. Explain how the covering index lets SQLite resolve both search predicates without reading the full event table. Use the clinical sample to discuss how sparse follow-up and selection into the paired set limit interpretation.

## Limitations and reproduction

The engagement and coverage patterns are built into the deterministic generator and demonstrate how the analytics would behave. The separate clinical sample is synthetic. Project evidence supports a technical demonstration and hypothetical decisions.

Use README.md to reproduce the engineering pipeline. From the healthcare directory, run the regression suite with python -m unittest discover -s tests -v. Reproduce the six-dashboard release with python build_stakeholder_workbook.py. The native Tableau Presentation Mode captures and the consolidated REVIEW_PACKET.md document the released views and interaction checks.

**Interview attribution.** This independent, AI-assisted portfolio project uses simulated operations and a separate public synthetic clinical sample. Describe your actual healthcare BI employment and its deliverables separately. A design lesson from the project is that stable and changing denominators can answer different questions even when their rates nearly overlap.
