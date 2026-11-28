select program,channel,entry_period,age,coverage,count(*) as mature_members,
 count(*) filter(where events>0) as active_members,sum(events) as events
from {{ ref('member_windows') }}
group by 1,2,3,4,5
