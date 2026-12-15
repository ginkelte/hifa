#!/usr/bin/env python3
"""Count how many times one entry resolves its team (SPEC-040 R23, HIFA-17).

The instrument REQ-F040-39 publishes. It seeds a throwaway database with the real CLI
(`hifa init` twice, then `hifa issue create` N times), adds the member `mo` and assigns
`HIFA-7` to it through the repositories — the CLI has no member verb — wraps
`reads.team_by_ref` in a counter and drives the real factory through `TestClient`,
printing one line per entry: the number of `team_by_ref` calls the entry paid and the
references it passed.

    python scripts/count_team_by_ref.py --issues 140
    ... --keep /tmp/hifa17.db

It is an instrument, not a gate: the exit code stays 0 and the numbers are what a reader
compares. Run it against the build under test; the same command on the build before R23
prints 4 for the board, the filtered board, the list and the fragment, and 1 for the detail
read and the CLI. The counters reset per entry, which is what the `Then` steps of the §7
scenario assert.
"""

from __future__ import annotations

import argparse
import contextlib
import os
import sqlite3
import sys
import tempfile
from collections.abc import Callable, Iterator
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from fastapi.testclient import TestClient  # noqa: E402
from typer.testing import CliRunner  # noqa: E402

from hifa.adapters.clock import SystemClock  # noqa: E402
from hifa.adapters.idgen import UlidGen  # noqa: E402
from hifa.adapters.sqlite import reads  # noqa: E402
from hifa.adapters.sqlite.connection import Database  # noqa: E402
from hifa.adapters.sqlite.uow import UnitOfWork  # noqa: E402
from hifa.app import boards  # noqa: E402
from hifa.cli.main import app as cli_app  # noqa: E402
from hifa.domain.entities import Member, Team  # noqa: E402
from hifa.web.app import create_app  # noqa: E402

HTMX = {"HX-Request": "true"}


def _run(runner: CliRunner, *args: str) -> None:
    """Invoke one CLI command and stop the probe if it does not answer 0."""
    result = runner.invoke(cli_app, list(args))
    if result.exit_code != 0:
        raise SystemExit(f"seed failed: hifa {' '.join(args)}\n{result.output}")


def seed(db: Path, issues: int, runner: CliRunner) -> None:
    """Two teams and `issues` issues in HIFA, all written by the CLI; then the `mo` member."""
    _run(runner, "init", "--team-key", "HIFA")
    _run(runner, "init", "--team-key", "ENG", "--force")
    for number in range(1, issues + 1):
        _run(runner, "issue", "create", f"Seeded issue {number}", "--team", "HIFA")
    if not db.exists():  # pragma: no cover - the CLI resolves the path itself
        raise SystemExit("seed wrote no database")
    assign_seventh(db)


def assign_seventh(db: Path) -> None:
    """Add the member `mo` and assign `HIFA-7` to it, through the repositories.

    The CLI has no `member` verb (`hifa init` seeds the OS user), so the scenario's `Given`
    — a board where `?assignee=mo` carries one card — is completed here, the way the test
    over the same seed does it.
    """
    uow = UnitOfWork(db, clock=SystemClock(), idgen=UlidGen())
    try:
        with uow.write() as tx:
            workspace = tx.teams.workspace()
            if workspace is None:
                raise SystemExit("seed left no workspace")
            team = tx.teams.get_by_key(workspace.id, "HIFA")
            if team is None:
                raise SystemExit("seed left no HIFA team")
            issue = tx.issues.get_by_identifier("HIFA-7")
            if issue is None:
                raise SystemExit("seed left no HIFA-7")
            member = tx.members.insert(
                Member(
                    id=tx.members.new_id(),
                    workspace_id=workspace.id,
                    name="mo",
                    display_name="mo",
                    initials="MO",
                    created_at=tx.members.now,
                )
            )
            tx.teams.add_member(team.id, member.id)
            tx.issues.update(
                issue.model_copy(update={"assignee_id": member.id, "updated_at": tx.issues.now})
            )
    finally:
        uow.close()


@contextlib.contextmanager
def counted() -> Iterator[list[str]]:
    """Patch `reads.team_by_ref`, yield the list of refs it was called with."""
    calls: list[str] = []
    original: Callable[[sqlite3.Connection, str], Team | None] = reads.team_by_ref

    def wrapper(conn: sqlite3.Connection, ref: str) -> Team | None:
        calls.append(ref)
        return original(conn, ref)

    reads.team_by_ref = wrapper  # type: ignore[assignment]
    try:
        yield calls
    finally:
        reads.team_by_ref = original  # type: ignore[assignment]


def measure(db: Path, issues: int) -> list[tuple[str, str, int, list[str]]]:
    """One row per entry: label, status, `team_by_ref` calls and the refs passed."""
    rows: list[tuple[str, str, int, list[str]]] = []
    client = TestClient(create_app(db, default_team="HIFA"))

    def entry(label: str, path: str, *, headers: dict[str, str] | None = None) -> None:
        with counted() as calls:
            answer = client.get(path, headers=headers or {})
        rows.append((label, str(answer.status_code), len(calls), list(calls)))

    entry("GET /HIFA/board", "/HIFA/board")
    entry("GET /HIFA/board?assignee=mo", "/HIFA/board?assignee=mo")
    entry("GET /HIFA/list", "/HIFA/list")
    entry("GET /HIFA/issue/HIFA-1", "/HIFA/issue/HIFA-1")
    entry("GET /_/issues?view=list&team=HIFA", "/_/issues?view=list&team=HIFA", headers=HTMX)
    entry("GET /NOPE/board", "/NOPE/board")

    runner = CliRunner()
    with counted() as calls:
        result = runner.invoke(cli_app, ["issue", "list", "--team", "HIFA"])
    rows.append(("hifa issue list --team HIFA", str(result.exit_code), len(calls), list(calls)))

    # The misuse branch: a `resolved` naming another team must be ignored, not trusted. It
    # cannot be produced through a route (the entry always passes its own resolution), so the
    # probe calls the read the way a mistaken caller would.
    database = Database(db)
    wrong = boards.require_team(database, "HIFA")
    asked = boards.require_team(database, "ENG")
    with counted() as calls:
        try:
            board = boards.list_board(database, team="ENG", resolved=wrong)  # type: ignore[call-arg]
        except TypeError:  # the build before R23 has no `resolved` parameter
            rows.append(("list_board(ENG, resolved=HIFA)", "n/a", -1, []))
        else:
            verdict = "ENG" if board.team_id == asked.id else "WRONG TEAM"
            rows.append(
                (f"list_board(ENG, resolved=HIFA) -> {verdict}", verdict, len(calls), list(calls))
            )
    return rows


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--issues", type=int, default=140, help="issues to seed in HIFA (140)")
    parser.add_argument("--keep", type=Path, default=None, help="write the database here")
    options = parser.parse_args(argv)

    with tempfile.TemporaryDirectory() as tmp:
        work = Path(options.keep) if options.keep else Path(tmp) / "hifa17.db"
        project = Path(tmp) / "proj"
        project.mkdir()
        os.chdir(project)
        os.environ["HIFA_DB"] = str(work)
        seed(work, options.issues, CliRunner())
        rows = measure(work, options.issues)

    width = max(len(label) for label, _, _, _ in rows)
    print(f"database: {options.issues} issues seeded by the CLI, teams HIFA and ENG")
    for label, status, calls, refs in rows:
        shown = "n/a" if calls < 0 else str(calls)
        if calls < 0:
            detail = "[]"
        else:
            detail = str([ref if len(ref) < 30 else ref[:8] + "..." for ref in refs])
        print(f"{label:<{width}}  status={status:<4} team_by_ref={shown:<4} {detail}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
