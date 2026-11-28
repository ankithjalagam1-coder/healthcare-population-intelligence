-- Cutoff is exclusive. Keep inactive members and count only completed 30-day windows.
CREATE TABLE reconciliation AS
SELECT e.*, CASE
 WHEN EXISTS (SELECT 1 FROM eligibility c WHERE c.member_id=e.member_id
 AND e.start_day>=c.from_day AND e.start_day<c.until_day) THEN 'covered'
 WHEN EXISTS (SELECT 1 FROM eligibility c WHERE c.member_id=e.member_id) THEN 'outside interval'
 ELSE 'no record' END AS coverage
FROM enrollment e;
CREATE UNIQUE INDEX ix_recon_member ON reconciliation(member_id);
CREATE TABLE cohort AS
WITH event_windows AS (
 SELECT e.member_id, CAST((v.event_day-e.start_day)/30 AS INTEGER) AS age, COUNT(*) AS events
 FROM enrollment e JOIN engagement v ON e.member_id=v.member_id
 WHERE v.event_day>=e.start_day AND v.event_day<:cutoff AND v.event_day<e.start_day+180
 GROUP BY e.member_id, age
)
SELECT r.program,m.channel,CAST(r.start_day/30 AS INTEGER) AS entry_period,p.age,r.coverage,
 COUNT(*) AS mature_members,COUNT(w.member_id) AS active_members, SUM(COALESCE(w.events,0)) AS events
FROM reconciliation r JOIN member m USING(member_id) CROSS JOIN period p
LEFT JOIN event_windows w ON w.member_id=r.member_id AND w.age=p.age
WHERE r.start_day+(p.age+1)*30<=:cutoff
GROUP BY r.program,m.channel,entry_period,p.age,r.coverage;
