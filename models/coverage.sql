select e.*, case
 when exists (select 1 from read_parquet('build/raw/eligibility.parquet') c
 where c.member_id=e.member_id and e.start_day>=c.from_day and e.start_day<c.until_day) then 'covered'
 when exists (select 1 from read_parquet('build/raw/eligibility.parquet') c where c.member_id=e.member_id) then 'outside interval'
 else 'no record' end as coverage
from read_parquet('build/raw/enrollment.parquet') e
