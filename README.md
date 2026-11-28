# Healthcare Population Intelligence

**Ankith Jalagam · Independent analytics portfolio**  
How should a health program investigate declining activity, route coverage discrepancies and decide whether it has enough clinical follow-up to evaluate outcomes?

[Explore the dashboard on Tableau Public](https://public.tableau.com/app/profile/ankith.jalagam6672/viz/Healthcare_Population_Intelligence_Final/StartHere) · [Download the packaged Tableau workbook](build/Healthcare_Population_Intelligence.twbx) · [Executive case study and data lineage](FLAGSHIP_CASE_STUDY.md) · [Reproduce the analysis](REPRODUCE.md)

![Member Engagement dashboard showing cohort activity and the six program and channel comparisons](screenshots/04_Member_Engagement.jpg)

| Decision | Evidence | Recommended action |
|---|---|---|
| Where should operations investigate activity? | Among 250,819 members observed for six windows, activity fell from 82.91% to 45.65%. Assisted exceeded Self-service by 13.28 points in window six overall. | Inspect cohort mix and onboarding instrumentation before testing explanations. |
| How should eligibility exceptions be routed? | Of 500,000 enrollments, 9,000 had no eligibility record and 16,039 fell outside the recorded dates. | Separate missing-record routing from date reconciliation. |
| Can paired weight data support an outcomes claim? | Of 925 Synthea adult baselines, 40 qualified within 90–180 days. Median paired change was 0.0 kg. | Investigate follow-up availability before interpreting changes. |

The operational data are simulated. Synthea supplies a separate synthetic clinical population. This independent, AI-assisted project demonstrates analytical and engineering methods.

[Requirements](BUSINESS_REQUIREMENTS.md) · [Metric definitions](KPI_DICTIONARY.md) · [SQL](sql/) · [dbt models](models/) · [Validation and benchmark evidence](build/) · [All six native screenshots](screenshots/) · [Source credits](ATTRIBUTION.md)
