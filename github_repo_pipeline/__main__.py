"""Command line: python -m github_repo_pipeline {fetch,report} OWNER"""

import argparse
import logging
import os
import sys
from contextlib import closing
from datetime import datetime, timezone

from .extract import GitHubClient, GitHubError
from .load import connect, export_csv, run_query, save_snapshot
from .transform import transform

REPORTS = {
    "languages": "Main languages (forks excluded)",
    "activity": "Last push",
    "growth": "Most stars gained since the previous snapshot",
}


def positive(value):
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("must be 1 or more")
    return number


def parse_args(argv=None):
    parser = argparse.ArgumentParser(prog="github_repo_pipeline", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    fetch = commands.add_parser("fetch", help="save today's snapshot for an owner")
    fetch.add_argument("--limit", type=positive, help="only the most recently pushed N repositories")
    fetch.add_argument("--csv", help="also write the snapshot to this CSV file")
    fetch.add_argument("--max-wait", type=positive, default=900, help="longest rate limit wait in seconds")
    report = commands.add_parser("report", help="summarize the saved snapshots")
    for command in (fetch, report):
        command.add_argument("owner", help="GitHub user or organization")
        command.add_argument("--db", default="data/repositories.db", help="SQLite file")
    return parser.parse_args(argv)


def fetch(args, client=None):
    client = client or GitHubClient(os.getenv("GITHUB_TOKEN"), max_wait=args.max_wait)
    # Read everything first, so an interrupted run never saves a partial snapshot.
    # Pages can shift while they are being read, so keep one record per repository.
    repos = {repo["id"]: repo for repo in client.repositories(args.owner, args.limit)}
    if not repos:
        print(f"{args.owner} has no public repositories.")
        return
    today = datetime.now(timezone.utc).date().isoformat()
    with closing(connect(args.db)) as connection:
        saved = save_snapshot(connection, today, [transform(repo) for repo in repos.values()])
        print(f"Saved {saved} repositories for {args.owner} to {args.db} ({today}).")
        if args.csv:
            export_csv(connection, args.owner, args.csv)
            print(f"Wrote {args.csv}.")


def report(args):
    if not os.path.exists(args.db):
        raise GitHubError(f"{args.db} does not exist. Run fetch first.")
    with closing(connect(args.db)) as connection:
        if not run_query(connection, "latest", args.owner)[1]:
            raise GitHubError(f"No snapshots saved for {args.owner}. Run fetch first.")
        for name, title in REPORTS.items():
            print(f"\n{title}")
            print(format_table(*run_query(connection, name, args.owner)))


def format_table(columns, rows):
    if not rows:
        return "  Nothing to show yet."
    table = [columns, *[[str(value) for value in row] for row in rows]]
    widths = [max(map(len, column)) for column in zip(*table)]
    return "\n".join(
        "  " + "  ".join(cell.ljust(width) for cell, width in zip(line, widths)).rstrip()
        for line in table
    )


def main(argv=None):
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    args = parse_args(argv)
    try:
        {"fetch": fetch, "report": report}[args.command](args)
    except GitHubError as error:
        sys.exit(f"Error: {error}")


if __name__ == "__main__":
    main()
