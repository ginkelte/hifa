"""One entry resolves the team once, however many reads it composes.

SPEC-040 R23 / REQ-F040-39, SPEC-070 §2.1.4 and §5.1, D-082. The measurement is a counter
around `hifa.adapters.sqlite.reads.team_by_ref`: every entry of the dashboard answers an
HTTP call, and the counter says how many times that entry asked the database who the team
is. Before R23 the board, the filtered board, the list and the `view=list` fragment paid
**4** each — `require_team`, `resolve_filters`, the board or listing read and
`board_counts` — and the detail page and the CLI paid 1.

The counter is reset at each `When`, so every step asserts one call of one entry and never
an accumulated total: read that way the steps would be 1, 2, 3, 4, 5, 6, 7. That convention
is what makes the failure R23 names detectable — a module-level memo of the last team, the
shape `AGENTS.md` A8 forbids, would answer the first `When` from the database and the next
ones from the memo, so those steps would read `0` and fail.

Every step keeps its content beside the number: a `1` reached by dropping a read (the
listing, the counters, the filter ids) or by handing `resolve_filters` an empty dict fails
on the page that is left over.
"""

from __future__ import annotations

import contextlib
import re
import sqlite3
from collections.abc import Callable, Iterator
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from typer.testing import CliRunner

from hifa.adapters.clock import SystemClock
from hifa.adapters.idgen import UlidGen
from hifa.adapters.sqlite import reads
from hifa.adapters.sqlite.connection import Database
from hifa.adapters.sqlite.uow import UnitOfWork
from hifa.app import boards
from hifa.cli.main import app as cli_app
from hifa.domain.entities import Member, Team
from hifa.web.app import create_app

#: The `Given` of the scenario: 140 issues in HIFA, `HIFA-7` assigned to `mo`.
ISSUES = 140
HTMX = {"HX-Request": "true"}
COLUMN_IDS = re.compile(r'<section class="column" data-state-id="([^"]+)"')
CARD_IDS = re.compile(r'id="card-([A-Z]+-\d+)"')
ROW_IDS = re.compile(r'<tr id="issue-([A-Z]+-\d+)"')

runner = CliRunner()


def _run(*args: str) -> None:
    result = runner.invoke(cli_app, list(args))
    assert result.exit_code == 0, result.output


def _assign_seventh(db: Path) -> None:
    """Add the member `mo` and assign `HIFA-7` to it, through the repositories.

    The CLI has no `member` verb, so the scenario's `Given` — a board where `?assignee=mo`
    carries one card — is completed here, the way `scripts/count_team_by_ref.py` does it.
    """
    uow = UnitOfWork(db, clock=SystemClock(), idgen=UlidGen())
    try:
        with uow.write() as tx:
            workspace = tx.teams.workspace()
            assert workspace is not None
            team = tx.teams.get_by_key(workspace.id, "HIFA")
            assert team is not None
            issue = tx.issues.get_by_identifier("HIFA-7")
            assert issue is not None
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


def _state_ids(db: Path, key: str) -> list[str]:
    """The ids of one team's non-archived states, in the order the board renders them."""
    with sqlite3.connect(db) as conn:
        rows = conn.execute(
            "SELECT s.id FROM workflow_state s JOIN team t ON t.id = s.team_id"
            " WHERE t.key = ? AND s.archived_at IS NULL ORDER BY s.position, s.id",
            (key,),
        ).fetchall()
    return [row[0] for row in rows]


@contextlib.contextmanager
def counted() -> Iterator[list[str]]:
    """Patch `reads.team_by_ref`, yield the refs it was called with.

    `app/boards.py` reaches the adapter as `reads.team_by_ref`, a module attribute lookup, so
    this wrapper sees every call the layer makes — and nothing else does.
    """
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


@pytest.fixture
def seeded(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
    """Two teams and 140 issues in HIFA, seeded by the real CLI; `mo` owns `HIFA-7`."""
    project = tmp_path / "proj"
    project.mkdir()
    monkeypatch.chdir(project)
    monkeypatch.setenv("HIFA_DB", str(tmp_path / "hifa.db"))
    _run("init", "--team-key", "HIFA")
    _run("init", "--team-key", "ENG", "--force")
    for number in range(1, ISSUES + 1):
        _run("issue", "create", f"Seeded issue {number}", "--team", "HIFA")
    db = tmp_path / "hifa.db"
    _assign_seventh(db)
    return SimpleNamespace(db=db, client=TestClient(create_app(db, default_team="HIFA")))


def test_one_entry_resolves_the_team_once(seeded: SimpleNamespace) -> None:
    """R23: six entries, six single resolutions, and the misuse branch beside them."""
    client = seeded.client
    hifa = _state_ids(seeded.db, "HIFA")
    eng = _state_ids(seeded.db, "ENG")

    # When the client answers GET /HIFA/board
    with counted() as calls:
        board = client.get("/HIFA/board")
    assert board.status_code == 200
    assert len(calls) == 1
    html = board.text
    assert COLUMN_IDS.findall(html) == hifa
    # The counters of the unfiltered board. Its statusbar publishes `open` and `urgent`
    # (SPEC-070 §2.5); `total` is read below, on the one surface that prints it.
    assert "<span>140 open</span>" in html
    assert "<span>0 urgent</span>" in html

    # When the client answers GET /HIFA/board?assignee=mo — `resolve_filters` is the second
    # of the four reads, the one a filter would otherwise re-resolve.
    with counted() as calls:
        filtered = client.get("/HIFA/board?assignee=mo")
    assert filtered.status_code == 200
    assert len(calls) == 1
    assert CARD_IDS.findall(filtered.text) == ["HIFA-7"]

    # When the client answers GET /HIFA/list
    with counted() as calls:
        listing = client.get("/HIFA/list")
    assert listing.status_code == 200
    assert len(calls) == 1
    html = listing.text
    assert ROW_IDS.findall(html) == [f"HIFA-{number}" for number in range(1, 51)]
    # `50 of 140 issues` is the listing's pager line: the `total` of `board_counts`.
    assert "50 of 140 issues" in html
    assert "<span>140 open</span>" in html
    assert "<span>0 urgent</span>" in html

    # When the client answers GET /HIFA/issue/HIFA-1 — the detail takes `team`, not
    # `resolved` (SPEC-070 §2.1.4), and it is the one entry that keeps its own resolution.
    with counted() as calls:
        detail = client.get("/HIFA/issue/HIFA-1")
    assert detail.status_code == 200
    assert len(calls) == 1
    assert "HIFA-1" in detail.text

    # When the client answers GET /_/issues?view=list&team=HIFA with HX-Request: true — the
    # fragment SPEC-070 R26's poller reloads, which shares `list_page`'s pipeline.
    with counted() as calls:
        fragment = client.get("/_/issues?view=list&team=HIFA", headers=HTMX)
    assert fragment.status_code == 200
    assert len(calls) == 1
    assert ROW_IDS.findall(fragment.text) == [f"HIFA-{number}" for number in range(1, 51)]
    assert "<html" not in fragment.text

    # When the client answers GET /NOPE/board
    with counted() as calls:
        missing = client.get("/NOPE/board")
    assert missing.status_code == 404
    assert len(calls) == 1

    # When list_board is called for ENG with the HIFA Team as `resolved` — the misuse
    # branch: no route can pass another team's `resolved`, so the read is called directly.
    # The value is ignored, one `team_by_ref` is paid and the answer is ENG's board.
    database = Database(seeded.db)
    wrong = boards.require_team(database, "HIFA")
    asked = boards.require_team(database, "ENG")
    with counted() as calls:
        misused = boards.list_board(database, team="ENG", resolved=wrong)
    assert len(calls) == 1
    assert misused.team_id == asked.id
    assert [group.key for group in misused.groups] == eng
    identifiers = [item.identifier for group in misused.groups for item in group.issues]
    assert identifiers == []
    assert all(not identifier.startswith("HIFA-") for identifier in identifiers)
