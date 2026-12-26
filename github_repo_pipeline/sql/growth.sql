-- Repositories that gained the most stars between the two latest snapshots.
WITH dates AS (
    SELECT DISTINCT snapshot_date
    FROM repositories
    WHERE owner = :owner
    ORDER BY snapshot_date DESC
    LIMIT 2
),
history AS (
    SELECT
        name,
        snapshot_date,
        stars,
        lag(stars) OVER (PARTITION BY repo_id ORDER BY snapshot_date) AS earlier_stars,
        lag(snapshot_date) OVER (PARTITION BY repo_id ORDER BY snapshot_date) AS since
    FROM repositories
    WHERE owner = :owner
      AND snapshot_date IN (SELECT snapshot_date FROM dates)
)
SELECT name, since, stars, stars - earlier_stars AS gained
FROM history
WHERE earlier_stars IS NOT NULL
  AND stars > earlier_stars
ORDER BY gained DESC, name
LIMIT 10;
