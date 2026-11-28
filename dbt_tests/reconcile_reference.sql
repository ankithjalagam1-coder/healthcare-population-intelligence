-- Full-join comparison against the independently executed SQLite reference at day 360.
select a.*, b.* from {{ ref('cohort') }} a
full outer join read_csv_auto('build/cohort.csv') b using(program,channel,entry_period,age,coverage)
where {{ var('cutoff',360) }}=360 and (
a.mature_members is distinct from b.mature_members or a.active_members is distinct from b.active_members
or a.events is distinct from b.events)
