# GitHub Repository Pipeline

A small Python and SQL data pipeline that collects public repository details for any GitHub user or organization. Each run saves a dated snapshot to SQLite, so you can see how an account changes over time.

## How it works

1. **Extract:** reads repositories from the GitHub REST API, one page at a time. It retries temporary failures and waits when GitHub's rate limit is reached.
2. **Transform:** keeps the useful fields and handles missing languages, licenses and topics.
3. **Load:** saves the snapshot to SQLite in one transaction, so a failed run never leaves partial data. Running it again on the same day replaces that day's snapshot.
4. **Report:** summarizes the snapshots with SQL.

## Running it

You need Python 3.10 or later.

```sh
git clone https://github.com/mdnorris/github_repo_pipeline.git
cd github_repo_pipeline
pip install .

python -m github_repo_pipeline fetch pallets --csv data/pallets.csv
python -m github_repo_pipeline report pallets
```

Sample output:

```
Main languages (forks excluded)
  language       repositories  percent  stars
  Python         13            81.3     119514
  None detected  2             12.5     17
  HTML           1             6.3      146

Last push
  last_push        repositories  stars
  Last year        5             74495
  Archived         5             1703
  Last 30 days     4             40332
  Over a year ago  2             3147
```

After snapshots on two different days, the report also shows which repositories gained the most stars.

### Options for `fetch`

| Option | Purpose |
| --- | --- |
| `--limit N` | Collect only the N most recently pushed repositories |
| `--csv FILE` | Also write the latest snapshot to a CSV file |
| `--db FILE` | Choose the database file (default `data/repositories.db`) |
| `--max-wait SECONDS` | Longest rate limit wait before stopping (default 900) |

### Access token

No token is needed for small accounts. For larger ones, set `GITHUB_TOKEN` in your environment to get a higher rate limit. The pipeline only reads public repositories, so the token needs no extra permissions. Never save it in the code.

### Docker

```sh
docker build -t github-repo-pipeline .
docker run --rm -e GITHUB_TOKEN -v "$PWD/data:/app/data" github-repo-pipeline fetch pallets
```

## Files

| Path | Contents |
| --- | --- |
| `github_repo_pipeline/extract.py` | API client with paging, retries and rate limits |
| `github_repo_pipeline/transform.py` | Converts API records to database rows |
| `github_repo_pipeline/load.py` | Saves snapshots and exports CSV files |
| `github_repo_pipeline/sql/` | Table definitions and report queries |
| `tests/` | Tests that run without a network connection |

## Tests

```sh
pip install ".[test]"
pytest
```

## Limits

- GitHub counts open pull requests as issues, so the two are stored as one number.
- With `--limit`, a snapshot covers only part of an account, so its totals are partial too.

**Stack:** Python, SQL, SQLite, Docker
