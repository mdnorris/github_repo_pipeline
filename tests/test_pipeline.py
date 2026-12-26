import csv
import time
from types import SimpleNamespace

import pytest
import requests

from github_repo_pipeline.__main__ import fetch, main, parse_args
from github_repo_pipeline.extract import GitHubClient, GitHubError
from github_repo_pipeline.load import connect, export_csv, run_query, save_snapshot
from github_repo_pipeline.transform import transform


def api_repo(repo_id=1, **changes):
    repo = {
        "id": repo_id,
        "name": f"repo{repo_id}",
        "owner": {"login": "Example"},
        "description": None,
        "language": "Python",
        "license": {"spdx_id": "MIT"},
        "stargazers_count": 10,
        "forks_count": 2,
        "open_issues_count": 1,
        "size": 50,
        "fork": False,
        "archived": False,
        "created_at": "2024-01-01T00:00:00Z",
        "pushed_at": "2026-01-01T00:00:00Z",
        "topics": ["etl", "data"],
    }
    return {**repo, **changes}


class FakeResponse:
    def __init__(self, body, status=200, headers=None, next_url=None):
        self.body, self.status_code, self.headers = body, status, headers or {}
        self.ok = status < 400
        self.links = {"next": {"url": next_url}} if next_url else {}

    def json(self):
        return self.body


class FakeSession:
    def __init__(self, *responses):
        self.responses, self.headers, self.calls = list(responses), {}, []

    def get(self, url, params=None, timeout=None):
        self.calls.append((url, params))
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


def client(*responses, **options):
    waits = []
    made = GitHubClient(session=FakeSession(*responses), sleep=waits.append, **options)
    return made, waits


@pytest.fixture
def db(tmp_path):
    connection = connect(tmp_path / "new_folder" / "test.db")
    yield connection
    connection.close()


def test_follows_pages():
    made, _ = client(FakeResponse([api_repo(1)], next_url="page2"), FakeResponse([api_repo(2)]))
    assert [repo["id"] for repo in made.repositories("example")] == [1, 2]
    assert made.session.calls[1] == ("page2", None)


def test_limit_stops_without_an_extra_request():
    made, _ = client(FakeResponse([api_repo(1), api_repo(2)], next_url="page2"))
    assert len(list(made.repositories("example", limit=2))) == 2
    assert len(made.session.calls) == 1


def test_waits_for_rate_limit_reset():
    headers = {"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": str(time.time() + 30)}
    made, waits = client(FakeResponse({}, 403, headers), FakeResponse([api_repo()]))
    assert len(list(made.repositories("example"))) == 1
    assert 29 <= waits[0] <= 31


def test_refuses_a_wait_over_the_maximum():
    made, waits = client(FakeResponse({}, 429, {"Retry-After": "5000"}), max_wait=60)
    with pytest.raises(GitHubError, match="GITHUB_TOKEN"):
        list(made.repositories("example"))
    assert waits == []


def test_retries_temporary_failures():
    made, waits = client(FakeResponse({}, 502), requests.ConnectionError("down"), FakeResponse([]))
    assert list(made.repositories("example")) == []
    assert waits == [2, 4]


def test_gives_up_after_repeated_failures():
    made, waits = client(*[FakeResponse({}, 500) for _ in range(4)])
    with pytest.raises(GitHubError, match="after 4 attempts"):
        list(made.repositories("example"))
    assert len(waits) == 3


@pytest.mark.parametrize("status", [401, 403, 404])
def test_does_not_retry_permanent_errors(status):
    made, waits = client(FakeResponse({"message": "Nope"}, status))
    with pytest.raises(GitHubError, match="Nope"):
        list(made.repositories("example"))
    assert waits == []


def test_token_is_only_sent_when_set():
    assert "Authorization" not in client()[0].session.headers
    assert client(token="abc")[0].session.headers["Authorization"] == "Bearer abc"


def test_transform_handles_missing_values():
    row, topics = transform(api_repo(license=None, language=None, topics=None))
    assert row["license"] is None and row["language"] is None and topics == []


def test_same_day_snapshot_is_replaced(db):
    save_snapshot(db, "2026-01-01", [transform(api_repo(1)), transform(api_repo(2))])
    save_snapshot(db, "2026-01-01", [transform(api_repo(1, stargazers_count=11))])
    assert [row["stars"] for row in db.execute("SELECT stars FROM repositories")] == [11]
    assert db.execute("SELECT count(*) FROM topics").fetchone()[0] == 2


def test_failed_save_keeps_the_earlier_snapshot(db):
    save_snapshot(db, "2026-01-01", [transform(api_repo(1))])
    with pytest.raises(Exception):
        save_snapshot(db, "2026-01-01", [transform(api_repo(3)), transform(api_repo(4, name=None))])
    assert [row["repo_id"] for row in db.execute("SELECT repo_id FROM repositories")] == [1]


def test_growth_compares_the_two_latest_snapshots(db):
    for day, stars in [("2026-01-01", 1), ("2026-01-08", 10), ("2026-01-15", 25)]:
        save_snapshot(db, day, [transform(api_repo(1, stargazers_count=stars)), transform(api_repo(2))])
    _, rows = run_query(db, "growth", "example")
    assert [tuple(row) for row in rows] == [("repo1", "2026-01-08", 25, 15)]


def test_languages_leave_out_forks(db):
    records = [api_repo(1), api_repo(2, language=None), api_repo(3, fork=True)]
    save_snapshot(db, "2026-01-01", [transform(repo) for repo in records])
    _, rows = run_query(db, "languages", "example")
    assert {row["language"]: row["percent"] for row in rows} == {"Python": 50.0, "None detected": 50.0}


def test_activity_groups(db):
    records = [
        api_repo(1, pushed_at="2026-01-20T00:00:00Z"),
        api_repo(2, pushed_at="2025-06-01T00:00:00Z"),
        api_repo(3, pushed_at="2020-01-01T00:00:00Z"),
        api_repo(4, archived=True),
    ]
    save_snapshot(db, "2026-01-31", [transform(repo) for repo in records])
    _, rows = run_query(db, "activity", "example")
    assert {row["last_push"] for row in rows} == {
        "Last 30 days", "Last year", "Over a year ago", "Archived",
    }


def test_csv_holds_the_latest_snapshot(db, tmp_path):
    save_snapshot(db, "2026-01-01", [transform(api_repo(1)), transform(api_repo(2))])
    save_snapshot(db, "2026-01-02", [transform(api_repo(1, description='Has, "quotes"'))])
    assert export_csv(db, "example", tmp_path / "out" / "repos.csv") == 1
    with open(tmp_path / "out" / "repos.csv", newline="", encoding="utf-8") as stream:
        row = next(csv.DictReader(stream))
    assert row["description"] == 'Has, "quotes"' and row["topics"] == "data;etl"


def test_fetch_ignores_a_repository_repeated_across_pages(tmp_path, capsys):
    args = parse_args(["fetch", "example", "--db", str(tmp_path / "test.db")])
    fake = SimpleNamespace(repositories=lambda owner, limit: [api_repo(1), api_repo(1)])
    fetch(args, client=fake)
    assert "Saved 1 repositories" in capsys.readouterr().out
    main(["report", "example", "--db", str(tmp_path / "test.db")])
    assert "Python" in capsys.readouterr().out


def test_report_without_data_explains_what_to_do(tmp_path):
    with pytest.raises(SystemExit, match="Run fetch first"):
        main(["report", "example", "--db", str(tmp_path / "none.db")])
