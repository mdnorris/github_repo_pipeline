CREATE TABLE IF NOT EXISTS repositories (
    snapshot_date       TEXT    NOT NULL,
    repo_id             INTEGER NOT NULL,
    owner               TEXT    NOT NULL COLLATE NOCASE,
    name                TEXT    NOT NULL,
    description         TEXT,
    language            TEXT,
    license             TEXT,
    stars               INTEGER NOT NULL,
    forks               INTEGER NOT NULL,
    open_issues_and_prs INTEGER NOT NULL,
    size_kb             INTEGER NOT NULL,
    is_fork             INTEGER NOT NULL,
    is_archived         INTEGER NOT NULL,
    created_at          TEXT    NOT NULL,
    pushed_at           TEXT,
    PRIMARY KEY (snapshot_date, repo_id)
);

CREATE INDEX IF NOT EXISTS repositories_by_owner
    ON repositories (owner, snapshot_date);

CREATE TABLE IF NOT EXISTS topics (
    snapshot_date TEXT    NOT NULL,
    repo_id       INTEGER NOT NULL,
    topic         TEXT    NOT NULL,
    PRIMARY KEY (snapshot_date, repo_id, topic),
    FOREIGN KEY (snapshot_date, repo_id)
        REFERENCES repositories (snapshot_date, repo_id) ON DELETE CASCADE
);
