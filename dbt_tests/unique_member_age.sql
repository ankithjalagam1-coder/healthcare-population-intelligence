select member_id,age from {{ ref('member_windows') }} group by 1,2 having count(*)<>1
