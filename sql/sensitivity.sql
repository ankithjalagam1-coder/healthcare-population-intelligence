-- Compare definitions on the same reporting cutoff. Parameters are bound by Python.
-- Full observation requires entry day + (age+1)*30 <= cutoff.
WITH eligible_windows AS (
 SELECT e.member_id,e.coverage,e.start_day,p.age
 FROM reconciliation e CROSS JOIN period p
 WHERE e.start_day+(p.age+1)*30<=:cutoff
 AND (:fixed=0 OR e.start_day+180<=:cutoff)
 AND (:covered=0 OR e.coverage='covered')
),
classified AS (
 SELECT w.age, EXISTS (
 SELECT 1 FROM engagement v WHERE v.member_id=w.member_id
 AND v.event_day>=w.start_day+w.age*30 AND v.event_day<w.start_day+(w.age+1)*30
 ) AS active FROM eligible_windows w
)
SELECT age,count(*) AS denominator,sum(active) AS numerator,
 100.0*sum(active)/count(*) AS active_pct
FROM classified GROUP BY age ORDER BY age;
