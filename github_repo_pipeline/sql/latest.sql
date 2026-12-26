-- Every repository in the owner's latest snapshot, with topics in one column.
SELECT
    r.*,
    (SELECT group_concat(topic, ';')
     FROM topics AS t
     WHERE t.snapshot_date = r.snapshot_date
       AND t.repo_id = r.repo_id) AS topics
FROM repositories AS r
WHERE r.owner = :owner
  AND r.snapshot_date = (SELECT max(snapshot_date) FROM repositories WHERE owner = :owner)
ORDER BY r.stars DESC, r.name;
