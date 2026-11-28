# KPI dictionary

| Metric | Numerator or calculation | Denominator and scope |
|---|---|---|
| Enrollments | One synthetic enrollment per member | All programs or selected program on Enrollment |
| Covered at enrollment | Coverage interval contains the entry date | All enrollments in the same program scope |
| Coverage exceptions | Missing coverage record plus records outside coverage dates | Exception percentage divides by all enrollments in scope |
| Active members | Members with a qualifying event within the selected 30-day window | A member must have the entire window available by the reporting cutoff |
| Activity rate | Sum of active members | Sum of fully observed members in the same window and selection. Blank heatmap cells indicate unavailable combinations |
| Six full windows | Members observed through day 180 after entry | The same members contribute to each of six windows |
| All mature | Members fully observed for each window | Membership can vary by window |
| Covered at entry | All mature with coverage at entry | Membership can vary by window |
| Percentage-point change | 100 × (sixth-window rate − first-window rate) | Use full precision before rounding to two decimal places |
| Qualifying follow-up yield | Adults with a paired weight 90–180 days after baseline | 925 adults with a baseline in the separate Synthea sample. 40 / 925 = 4.32% |
| Wider-window follow-up | Adults with a qualifying paired weight 90–365 days after baseline | Same 925 adult baselines. 69 / 925 = 7.46% |
| Median weight change | Median of follow-up minus baseline weight in kilograms | The 40 measured adults with a qualifying 90–180-day pair |

The Overview and Engagement cards use the day-360 window-specific population. Explore varies reporting cutoff and cohort definition. Its fixed day-360 population contains 250,819 members in every window. The first-window rate is 82.91% and the sixth-window rate is 45.65%, a 37.27 percentage-point decline.
