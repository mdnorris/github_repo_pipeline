-- Main languages in the latest snapshot, leaving out forks.
SELECT
    coalesce(language, 'None detected') AS language,
    count(*) AS repositories,
    round(100.0 * count(*) / sum(count(*)) OVER (), 1) AS percent,
    sum(stars) AS stars
FROM repositories
WHERE owner = :owner
  AND is_fork = 0
  AND snapshot_date = (SELECT max(snapshot_date) FROM repositories WHERE owner = :owner)
GROUP BY 1
ORDER BY repositories DESC, stars DESC
LIMIT 10;
