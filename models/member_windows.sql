with events as (
 select e.member_id, floor((v.event_day-e.start_day)/30)::integer as age, count(*) as events
 from {{ ref('coverage') }} e inner join read_parquet('build/raw/engagement.parquet') v using(member_id)
 where v.event_day>=e.start_day and v.event_day<{{ var('cutoff',360) }} and v.event_day<e.start_day+180
 group by 1,2
)
select e.member_id,e.program,m.channel,e.coverage,floor(e.start_day/30)::integer as entry_period,
 p.age, coalesce(v.events,0) as events
from {{ ref('coverage') }} e join read_parquet('build/raw/member.parquet') m using(member_id)
cross join read_parquet('build/raw/period.parquet') p
left join events v on v.member_id=e.member_id and v.age=p.age
where e.start_day+(p.age+1)*30<={{ var('cutoff',360) }}
