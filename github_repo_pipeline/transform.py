"""Turn an API response into the rows stored in the database."""


def transform(repo):
    """Return (repository row, list of topics) for one API record."""
    row = {
        "repo_id": repo["id"],
        "owner": repo["owner"]["login"],
        "name": repo["name"],
        "description": repo.get("description"),
        "language": repo.get("language"),
        "license": (repo.get("license") or {}).get("spdx_id"),
        "stars": repo["stargazers_count"],
        "forks": repo["forks_count"],
        # GitHub counts open pull requests as issues in this field.
        "open_issues_and_prs": repo["open_issues_count"],
        "size_kb": repo["size"],
        "is_fork": int(repo["fork"]),
        "is_archived": int(repo["archived"]),
        "created_at": repo["created_at"],
        "pushed_at": repo.get("pushed_at"),
    }
    return row, sorted(set(repo.get("topics") or []))
