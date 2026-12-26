-- How recently the owner's repositories were pushed to, as of the snapshot date.
WITH latest AS (
    SELECT
        is_archived,
        stars,
        julianday(snapshot_date) - julianday(date(pushed_at)) AS idle_days
    FROM repositories
    WHERE owner = :owner
      AND snapshot_date = (SELECT max(snapshot_date) FROM repositories WHERE owner = :owner)
)
SELECT
    CASE
        WHEN is_archived = 1 THEN 'Archived'
        WHEN idle_days <= 30 THEN 'Last 30 days'
        WHEN idle_days <= 365 THEN 'Last year'
        ELSE 'Over a year ago'
    END AS last_push,
    count(*) AS repositories,
    sum(stars) AS stars
FROM latest
GROUP BY 1
ORDER BY repositories DESC;
