---
id: SPEC-040
title: Application services
component: application
status: review
version: 15
spec_revision: 44
depends_on: [SPEC-020, SPEC-030]
implements:
  - src/hifa/app/**
  - tests/integration/app/**
acceptance: specs/acceptance/040-application-services.feature
owner: Ginkelte
created: 2026-11-08
updated: 2026-12-15
---

# SPEC-040 — Application services

## 1. Responsibility and boundaries

**Does:** composes the use cases. It receives an already parsed command, opens **one** transaction, reads what
the rule needs, calls the domain validations, writes entity + relations + history
in that same transaction and returns the resulting entity. It is the layer where the **composite
invariants** live: the ones that need to combine a pure rule (SPEC-020) with a read (SPEC-030).

**Does NOT do (explicit):**

- **It knows nothing about HTTP or the terminal.** Zero `fastapi`, `typer`, `click`, `argparse`, `print`,
  `sys.stdout`, exit codes, HTTP status, ASCII tables or colors. The use cases return
  objects; formatting them belongs to `cli/output.py` (SPEC-050) and `api/schemas.py` (SPEC-060).
- **It does not write SQL.** Not a single statement: everything goes through repos and read models of SPEC-030. Forbidden:
  `sqlite3` and strings with `SELECT`/`INSERT`.
- **It does not validate input syntax.** It does not parse flags nor JSON: it receives `CreateIssue` already built. It does
  validate **semantics** (ranges, membership, cycles) by delegating to `domain.rules`.
- **It does not implement pure rules.** If a rule does not need to read anything, it lives in `domain/rules.py` and here
  it is only invoked. Duplicating a rule in `app/` is a bug.
- **It does not decide the ID format nor the clock.** `idgen.new()` and `clock.now()` enter through
  the `UnitOfWork` constructor; `app/` uses them, does not define them.
- **It does not open nested transactions.** One use case = one `uow.write()`; if it needs another, it is badly
  designed.
- **It does not cache nor remember state between calls.** Every use case is a stateless function.
  The `resolved` keyword of §2.2 is an **argument**, not state: the team arrives from the caller,
  no read stores it and no call reads it back from anywhere (R23).
- **It does not implement search nor import/export.** It declares the **signature** of `search_issues` (the port that
  060 and 070 consume) but its semantics, its envelope and its filters belong to SPEC-090 §2 (D-016); here they are neither
  redefined nor given extra parameters. The one keyword this layer adds is `now` — the instant the edge's clock read —
  because a read use case has no unit of work to carry one, and the alternative (a clock inside `app/`) is what A2
  forbids; the timezone rule that consumes it is SPEC-090 R13. `app/transfer.py` (import/export) belongs to SPEC-080 and does not appear in
  this contract.

## 2. Public contract

> Normative. Modules: `commands.py`, `issues.py`, `teams.py`, `labels.py`, `members.py`,
> `projects.py`, `cycles.py`, `boards.py`. Exact signatures; no `...` and no "etc.".
>
> **This §2 is the complete application port** (D-012). The three edges —CLI (SPEC-050), API
> (SPEC-060) and web (SPEC-070)— consume **these** functions and these dataclasses; no edge declares
> its own signatures nor writes two functions for the same mutation. A name that an edge uses and that is not
> here is edge drift (§2.3), unless it is a presentation helper, which by definition is not part of the
> port.

**Two forms of call, and only two:**

| Family | Signature | Transaction |
|---|---|---|
| Write | `def f(uow: UnitOfWork, cmd: X, actor: Actor) -> R` | exactly one `uow.write()` (R1) |
| Read | `def f(db: Database, ...) -> R` | none; `db.ro_connection()` or `uow.read()` |

No read receives `actor`: it does not write history nor need identity. No write receives
a `dict` of changes: the typed command is the only transport (R4).

| Symbol | Module | Type | Stable |
|---|---|---|---|
| `Actor`, `UNSET`, `Unset` | `commands` | dataclasses / sentinel | yes |
| `CreateIssue`, `UpdateIssue`, `AssignIssue`, `SetPriority`, `SetDueDate`, `MoveIssue`, `ReorderIssue`, `RebalanceBoard`, `ArchiveIssue`, `TrashIssue`, `RestoreIssue` | `commands` | dataclasses | yes |
| `AddLabel`, `RemoveLabel`, `RelateIssues`, `UnrelateIssues`, `CommentOnIssue`, `UpdateComment`, `ResolveComment`, `AddAttachment` | `commands` | dataclasses | yes |
| `CreateTeam`, `UpdateTeam`, `ArchiveTeam`, `CreateState`, `UpdateState` | `commands` | dataclasses | yes |
| `CreateLabel`, `UpdateLabel`, `RetireLabel`, `RestoreLabel` | `commands` | dataclasses | yes |
| `CreateMember`, `UpdateMember`, `DeactivateMember` | `commands` | dataclasses | yes |
| `CreateProject`, `UpdateProject`, `ArchiveProject`, `CreateMilestone` | `commands` | dataclasses | yes |
| `CreateCycle`, `CompleteCycle`, `AddIssuesToCycle` | `commands` | dataclasses | yes |
| `IssuePage` | `boards` (re-exported from `reads`) | return dataclass, **single owner: SPEC-030 §2.6** | yes |
| `Board`, `BoardColumn` | `boards` | return dataclasses | yes |
| `create_issue`, `update_issue`, `assign_issue`, `set_priority`, `set_due_date`, `move_issue`, `reorder_issue`, `rebalance_board`, `archive_issue`, `trash_issue`, `restore_issue`, `relate_issues`, `unrelate_issues`, `comment_on_issue`, `update_comment`, `resolve_comment`, `add_attachment` | `issues` | write functions | yes |
| `add_label`, `remove_label`, `create_label`, `update_label`, `retire_label`, `restore_label` | `labels` | write functions | yes |
| `create_team`, `update_team`, `archive_team`, `create_state`, `update_state` | `teams` | write functions | yes |
| `AddLabelResult` | `labels` | `@dataclass(frozen=True, slots=True) class AddLabelResult: issue: Issue; replaced: Label \| None` — declared in the `labels.py` block of §2.2 | yes |
| `create_member`, `update_member`, `deactivate_member` | `members` | write functions | yes |
| `create_project`, `update_project`, `archive_project`, `add_milestone` | `projects` | write functions | yes |
| `create_cycle`, `complete_cycle`, `add_issues_to_cycle` | `cycles` | write functions | yes |
| `issue_detail`, `list_issues`, `list_board`, `list_blocked`, `agenda`, `search_issues`, `list_comments`, `list_attachments`, `list_members`, `member_detail`, `list_teams`, `team_detail`, `list_states`, `list_labels`, `label_detail`, `list_projects`, `project_detail`, `list_cycles`, `cycle_detail` | `boards` / `teams` / `labels` / `members` / `projects` / `cycles` | read functions | yes |
| `history_rows` | `history` | read function: `(rows, *, states, members, parents=None, priorities=PRIORITY_LABELS, due_dates=None) -> HistoryPage` — the one formatter of `issue_history` rows for every edge (HIFA-46, D-074) | yes |
| `HistoryRow` | `history` | `@dataclass(frozen=True, slots=True)`: eleven fields, declared in the `history.py` block of §2.2 — the one shape the edges read a history row as | yes |
| `HistoryPage` | `history` | `@dataclass(frozen=True, slots=True)`: `rows`, `window_size`, `truncated`, `last_activity: LastActivity \| None` — declared in the same block | yes |
| `LastActivity` | `history` | `@dataclass(frozen=True, slots=True)`: `text`, `row_id` — the one-line summary under the title (SPEC-070 §2.5.7.2) | yes |
| `PRIORITY_LABELS`, `DUE_DATE_FORMAT` | `history` | constants: the five priority labels of `v_priority` and the `20 Nov 2026` date shape — the two producers `priority`/`due_date` rows had none of, declared **here**. The signature says how each arrives: `priorities: Mapping[int, str] = PRIORITY_LABELS` is a **default**, while `due_dates` defaults to `None` and `DUE_DATE_FORMAT` is the format that branch builds its map from; the read builds no map for either (SPEC-030 §2.4) | yes |
| `wire_instant` | `history` | function: `(moment: datetime) -> str` — the one rendering of an instant on the wire, `2026-11-11T18:35:35Z` (seconds, UTC, `Z`), for the `created_at` of the CLI element, the REST element and the web element | yes |

Read vocabulary, without exceptions: `list_<plural>` returns a tuple of summary rows;
`<singular>_detail` returns the detail read model. `issue_detail` is the only one with a name of its
own because D-019 fixes that name for the read model of SPEC-030.

### 2.1 `app/commands.py`

```python
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Final, Literal, TypeVar

from hifa.domain.enums import EstimationType, Priority, ProjectStatusType, RelationType


class _Unset:
    """Sentinel for 'do not touch this field'. It is not None: None clears."""

    __slots__ = ()

    def __repr__(self) -> str:
        return "UNSET"


Unset = _Unset
UNSET: Final = _Unset()
Maybe = TypeVar("Maybe")  # documentary alias: T | Unset


@dataclass(frozen=True, slots=True)
class Actor:
    member_id: str | None = None
    source: Literal["cli", "api", "web", "import"] = "cli"
    label: str | None = None  # display name for history; never persisted in issue

    def __post_init__(self) -> None:
        """source outside the Literal -> Validation(rule='ACTOR_SOURCE')."""


@dataclass(frozen=True, slots=True)
class CreateIssue:
    team: str  # ULID or key ("ENG")
    title: str
    description: str | None = None
    priority: Priority | int = Priority.NO_PRIORITY
    state: str | None = None  # name or ULID; None -> team's default/triage
    assignee_id: str | None = None
    project_id: str | None = None
    milestone_id: str | None = None
    cycle_id: str | None = None
    parent: str | None = None  # identifier or ULID
    labels: tuple[str, ...] = ()  # ULIDs or names, without duplicates
    estimate: float | None = None
    due_date: date | str | None = None
    board_order: float | None = None  # None -> last() of the board
    sort_order: float | None = None  # None -> last() of the backlog
    creator_id: str | None = None  # None -> actor.member_id


@dataclass(frozen=True, slots=True)
class UpdateIssue:
    issue: str
    title: str | Unset = UNSET
    description: str | None | Unset = UNSET  # None clears
    priority: Priority | int | Unset = UNSET
    state: str | Unset = UNSET  # goes through the same path as move_issue
    assignee_id: str | None | Unset = UNSET
    project_id: str | None | Unset = UNSET
    milestone_id: str | None | Unset = UNSET
    cycle_id: str | None | Unset = UNSET
    parent: str | None | Unset = UNSET
    estimate: float | None | Unset = UNSET
    due_date: date | str | None | Unset = UNSET


@dataclass(frozen=True, slots=True)
class MoveIssue:
    issue: str
    target_state: str | None = None  # None -> same state (reorder only)
    position: Literal["first", "last", "before", "after"] = "last"
    before_id: str | None = None  # mandatory if position == "before"
    after_id: str | None = None  # mandatory if position == "after"
    sort_order: float | None = None  # API edge shortcut (060): validated, not trusted (R8)
    rebalance: bool = False  # forces a column rebalance before positioning


@dataclass(frozen=True, slots=True)
class RebalanceBoard:
    team: str
    scope: Literal["board", "backlog", "sub"] = "board"
    state: str | None = None  # only with scope="board"; None -> all columns


@dataclass(frozen=True, slots=True)
class ReorderIssue:
    issue: str
    before: str | None = None  # identifier/ULID of the previous neighbor
    after: str | None = None  # identifier/ULID of the next neighbor
    scope: Literal["backlog", "board", "sub"] = "backlog"


@dataclass(frozen=True, slots=True)
class ArchiveIssue:
    issue: str


@dataclass(frozen=True, slots=True)
class TrashIssue:
    issue: str


@dataclass(frozen=True, slots=True)
class RestoreIssue:
    issue: str


@dataclass(frozen=True, slots=True)
class AddLabel:
    issue: str
    label: str  # ULID or name; a name resolves team first, then workspace (§2.2)
    create_if_missing: bool = False  # creates a team label of the issue's team (R22)
    color: str | None = None  # only if create_if_missing; it is required then


@dataclass(frozen=True, slots=True)
class RemoveLabel:
    issue: str
    label: str


@dataclass(frozen=True, slots=True)
class RelateIssues:
    issue: str
    related: str
    type: str | RelationType = RelationType.RELATED  # accepts 'blocked_by' and inverts it


@dataclass(frozen=True, slots=True)
class UnrelateIssues:
    issue: str
    related: str
    type: str | RelationType | None = None  # None -> any between the pair


@dataclass(frozen=True, slots=True)
class CommentOnIssue:
    issue: str
    body: str
    parent_id: str | None = None
    author_id: str | None = None  # None -> actor.member_id


@dataclass(frozen=True, slots=True)
class ResolveComment:
    comment_id: str


@dataclass(frozen=True, slots=True)
class CreateTeam:
    key: str
    name: str
    icon: str | None = None
    color: str | None = None
    description: str | None = None
    timezone: str = "America/Santiago"
    visibility: str = "public"
    estimation_type: EstimationType | str = EstimationType.FIBONACCI
    cycles_enabled: bool = False
    cycle_duration: int = 2
    cycle_start_day: int = 1
    triage_enabled: bool = False
    default_state: str | None = None  # name; None -> "Backlog"


@dataclass(frozen=True, slots=True)
class UpdateTeam:
    team: str
    name: str | Unset = UNSET
    icon: str | None | Unset = UNSET
    color: str | None | Unset = UNSET
    description: str | None | Unset = UNSET
    timezone: str | Unset = UNSET
    estimation_type: EstimationType | str | Unset = UNSET
    cycles_enabled: bool | Unset = UNSET
    cycle_duration: int | Unset = UNSET
    cycle_start_day: int | Unset = UNSET


@dataclass(frozen=True, slots=True)
class ArchiveTeam:
    team: str


@dataclass(frozen=True, slots=True)
class CreateProject:
    name: str
    team: str | None = None  # None -> cross-team project
    description: str | None = None
    icon: str | None = None
    color: str | None = None
    status_type: ProjectStatusType | str = ProjectStatusType.PLANNED
    priority: Priority | int = Priority.NO_PRIORITY
    lead_id: str | None = None
    start_date: date | str | None = None
    target_date: date | str | None = None


@dataclass(frozen=True, slots=True)
class UpdateProject:
    project: str
    name: str | Unset = UNSET
    description: str | None | Unset = UNSET
    status_type: ProjectStatusType | str | Unset = UNSET
    priority: Priority | int | Unset = UNSET
    lead_id: str | None | Unset = UNSET
    start_date: date | str | None | Unset = UNSET
    target_date: date | str | None | Unset = UNSET


@dataclass(frozen=True, slots=True)
class ArchiveProject:
    project: str


@dataclass(frozen=True, slots=True)
class CreateMilestone:
    project: str
    name: str
    target_date: date | str | None = None


@dataclass(frozen=True, slots=True)
class CreateCycle:
    team: str
    starts_at: datetime | str  # ISO-8601; normalized to UTC
    ends_at: datetime | str | None = None
    duration_weeks: int | None = None  # alternative to ends_at; exactly one of the two
    name: str | None = None


@dataclass(frozen=True, slots=True)
class CompleteCycle:
    cycle: str


@dataclass(frozen=True, slots=True)
class AddIssuesToCycle:
    cycle: str
    issues: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class AssignIssue:
    issue: str
    member_id: str | None  # None -> unassign (NULL, never "")


@dataclass(frozen=True, slots=True)
class SetPriority:
    issue: str
    priority: Priority | int


@dataclass(frozen=True, slots=True)
class SetDueDate:
    issue: str
    due_date: date | str | None  # None -> no date


@dataclass(frozen=True, slots=True)
class UpdateComment:
    comment_id: str
    body: str


@dataclass(frozen=True, slots=True)
class AddAttachment:
    issue: str
    url: str
    title: str | None = None
    metadata: dict[str, object] | None = None  # serialized as JSON in `attachment.metadata`


@dataclass(frozen=True, slots=True)
class CreateMember:
    name: str
    email: str
    display_name: str | None = None
    avatar_url: str | None = None
    is_active: bool = True


@dataclass(frozen=True, slots=True)
class UpdateMember:
    member: str
    name: str | Unset = UNSET
    email: str | Unset = UNSET
    display_name: str | None | Unset = UNSET
    avatar_url: str | None | Unset = UNSET


@dataclass(frozen=True, slots=True)
class DeactivateMember:
    member: str


@dataclass(frozen=True, slots=True)
class CreateLabel:
    name: str
    team: str | None = None  # None -> workspace label (visible in all)
    color: str | None = None  # None -> '#6B6F76', the default of `hifa label add --color`
    description: str | None = None  # "" -> None
    parent: str | None = None  # ULID or name of the group label
    is_group: bool = False
    group_type: LabelGroupType | str | None = None  # required iff is_group, NULL otherwise


@dataclass(frozen=True, slots=True)
class UpdateLabel:
    label: str
    name: str | Unset = UNSET
    color: str | Unset = UNSET  # a label always has a color: there is no "clear the color"
    description: str | None | Unset = UNSET  # None clears, "" is normalized to None


@dataclass(frozen=True, slots=True)
class RetireLabel:
    label: str  # `retired_at = now`; it does not delete the row (D-015)


@dataclass(frozen=True, slots=True)
class RestoreLabel:
    label: str  # `retired_at = NULL`; the undo of RetireLabel


@dataclass(frozen=True, slots=True)
class CreateState:
    team: str
    name: str
    state_type: str  # triage|backlog|unstarted|started|completed|canceled
    color: str | None = None
    position: float | None = None  # None -> last of the team


@dataclass(frozen=True, slots=True)
class UpdateState:
    state: str
    name: str | Unset = UNSET
    color: str | None | Unset = UNSET
    position: float | None | Unset = UNSET
```

**Editable columns.** A write command of this layer changes exactly these `issue` columns and no others:

| Command | Columns it can change |
|---|---|
| `UpdateIssue` | `title`, `description`, `priority`, `state_id`, `assignee_id`, `project_id`, `milestone_id`, `cycle_id`, `parent_id`, `estimate`, `due_date`, `branch_name` (derived, R17), plus the move columns when `state` is set (REQ-F040-32, R7): `board_order`, `started_at`, `completed_at`, `canceled_at` |
| `MoveIssue` | `state_id`, `board_order`, `started_at`, `completed_at`, `canceled_at` |
| `ReorderIssue` | one position column, the one its `scope` names: `sort_order` (`scope="backlog"`), `board_order` (`scope="board"`) or `sub_issue_sort_order` (`scope="sub"`) |
| `RebalanceBoard` | `board_order` (`scope="board"`) or `sort_order` (`scope="backlog"`), for every issue of the scope |
| `ArchiveIssue` / `TrashIssue` / `RestoreIssue` | `archived_at` / `trashed` |
| `AssignIssue` / `SetPriority` / `SetDueDate` | `assignee_id` / `priority` / `due_date` |

Never written by a command in v1: `team_id`, `number`, `identifier` and `creator_id` (SPEC-030 §2.5 SQL-3
declares them non-updatable: moving an issue across teams would rewrite the `identifier`),
`snoozed_until_at` and `auto_archived_at` (no use case owns them), and the labels (their own commands,
§2.2). `sort_order` and `sub_issue_sort_order` are also written, but only by `create_issue` (which seeds the
order of the scope it creates in) and by the rows above whose `scope` names them: `ReorderIssue` and
`RebalanceBoard`. `created_at` is never updated. `updated_at` is written by this layer whenever it changes
a column other than `archived_at`: `archive_issue` stamps `archived_at` and leaves `updated_at` alone,
while `trash_issue` writes `trashed` together with `updated_at` (R12). It is **never** a history field (R3).

Command validation (`__post_init__`, identical in all):

1. It accepts the declared type **or its primitive**: `Priority | int`, `EstimationType | str`,
   `ProjectStatusType | str`, `RelationType | str`, `date | "YYYY-MM-DD"`, `datetime | ISO-8601`.
   It normalizes with `object.__setattr__` (the dataclass is frozen) and leaves the strong type in the field.
2. A primitive that does not convert ⇒ `Validation(rule='COMMAND_FIELD', field=<field name>)`.
3. It does not validate membership in the database (that needs the transaction). It only validates shape and local
   combinations: `MoveIssue` requires `before_id` if `position == "before"` and `after_id` if
   `position == "after"`, and rejects both anchors with `first`/`last`; `CreateCycle` requires exactly
   one of `ends_at`/`duration_weeks`; `AddLabel` requires `color` if `create_if_missing`;
   `CreateLabel` requires `group_type` if `is_group` and rejects `parent` if `is_group` (the DDL
   `CHECK (is_group = 0 OR parent_id IS NULL)`); `AddAttachment.url` must be `http`/`https`/`file`;
   `SetDueDate.due_date` accepts `YYYY-MM-DD` or `None`; `RebalanceBoard.state` is only admitted with
   `scope="board"`.
4. `title`/`body`/`name`/`url` are validated with `rules.validate_title` / `validate_comment_body` /
   `validate_attachment_url` in the **use case**, not in the command, so that the message includes the
   resource.
5. **One exception to (1) and (2): `RelateIssues.type` and `UnrelateIssues.type`.** They stay as they
   arrived (`str | RelationType`) and the use case parses them with `RelationType.parse`, because that
   function answers `(type, swap)` and the swap is part of the value (D-046): a `__post_init__` that kept
   only the enum would turn `blocked_by` into `blocks` and write the pair in the direction the caller
   gave, which is the opposite edge. A token outside the vocabulary is `Validation(rule='COMMAND_FIELD',
   field='type')`, raised by the use case before any read.

### 2.2 Use cases — signatures

Every **write** has the form `(uow: UnitOfWork, cmd: X, actor: Actor) -> R` and opens
**exactly one** `uow.write()` (R1). Every **read** has the form `(db: Database, ...) -> R`, does not
receive `actor` and does not open a write transaction: it uses `db.ro_connection()` and, if it chains several
queries that must see the same snapshot, `uow.read()`.

In the signatures, `# raises:` enumerates the domain errors the function can raise (the classes and
their `rule`/`code` are in §6). What is not listed is not raised: an undeclared `Validation` is a
bug of the implementation, not a variant.

**Status of the team writes.** `create_team` is implemented (`src/hifa/app/teams.py`). `update_team`
and `archive_team` are **declared, not implemented**: they are deferred together (D-031) because they
are the same "mutate an existing team" family and because `--undo` at the edge cannot be built before
`update_team` exists. The signatures below are the contract for the revision that lands them, and the
`# raises:` line of `archive_team` stays normative *for that function* — which is why the
`TEAM_HAS_OPEN_ISSUES` (exit 2) and `TEAM_ALREADY_ARCHIVED` (exit 4) rows of §6 are untouched. Those
codes were never the contract of an existing command: SPEC-050 §2.5.2 declares no `team archive` row
until the use case exists (D-031), so no edge publishes a behaviour that contradicts this table.

```python
# src/hifa/app/issues.py  -- writes


def create_issue(uow: UnitOfWork, cmd: CreateIssue, actor: Actor) -> Issue: ...


# raises: NotFound(team|parent|label|project|milestone|cycle),
#         Validation(PARENT_SELF|PARENT_TEAM_MISMATCH|PARENT_CYCLE|PARENT_DEPTH_EXCEEDED,
#                    TITLE_EMPTY|TITLE_TOO_LONG|PRIORITY_OUT_OF_RANGE|TEAM_ARCHIVED,
#                    STATE_TEAM_MISMATCH|LABEL_TEAM_MISMATCH|LABEL_NOT_FOUND|LABEL_AMBIGUOUS,
#                    PROJECT_TEAM_MISMATCH,
#                    MILESTONE_PROJECT_MISMATCH|CYCLE_TEAM_MISMATCH|CYCLE_COMPLETED,
#                    MEMBER_INACTIVE|ESTIMATE_*),
#         Conflict(UNIQUE_IDENTIFIER|DUPLICATE_NUMBER|LABEL_RETIRED)  # a retired label is a state
#         conflict, raised by `validate_label_scope` (SPEC-020 §2.5, D-061)


def update_issue(uow: UnitOfWork, cmd: UpdateIssue, actor: Actor) -> Issue: ...


# raises: NotFound(issue|state|member|project|milestone|cycle|parent),
#         Validation(those of create_issue that a field of this command can reach — no `LABEL_*`,
#                    because `UpdateIssue` carries no label and no name of one is resolved here —
#                    PARENT_SELF|PARENT_TEAM_MISMATCH|PARENT_CYCLE|PARENT_DEPTH_EXCEEDED included —
#                    + TEAM_ARCHIVED|CLOSE_WITH_OPEN_CHILDREN|ISSUE_TRASHED|STATE_ARCHIVED),
#         InvalidTransition(ISSUE_ARCHIVED)
# Field-by-field diff: one history row per column that changes, none when the value is identical (§5.4).


def assign_issue(uow: UnitOfWork, cmd: AssignIssue, actor: Actor) -> Issue: ...


# raises: NotFound(issue|member), Validation(MEMBER_INACTIVE|ISSUE_TRASHED),
#         InvalidTransition(ISSUE_ARCHIVED)


def set_priority(uow: UnitOfWork, cmd: SetPriority, actor: Actor) -> Issue: ...


# raises: NotFound(issue), Validation(PRIORITY_OUT_OF_RANGE), InvalidTransition(ISSUE_ARCHIVED)


def set_due_date(uow: UnitOfWork, cmd: SetDueDate, actor: Actor) -> Issue: ...


# raises: NotFound(issue), Validation(DUE_DATE_FORMAT), InvalidTransition(ISSUE_ARCHIVED)


def move_issue(uow: UnitOfWork, cmd: MoveIssue, actor: Actor) -> Issue: ...


# raises: NotFound(issue|state|neighbor),
#         Validation(STATE_TEAM_MISMATCH|STATE_ARCHIVED|CLOSE_WITH_OPEN_CHILDREN|POSITION_NEIGHBOR
#                    |POSITION_OUT_OF_ORDER|RANKING_EXHAUSTED|ISSUE_TRASHED),
#         InvalidTransition(ISSUE_ARCHIVED)
# `target_state=None` reorders inside the current column and changes no state (§5.2).


def reorder_issue(uow: UnitOfWork, cmd: ReorderIssue, actor: Actor) -> Issue: ...


# raises: NotFound(issue|neighbor), Validation(POSITION_NEIGHBOR|POSITION_OUT_OF_ORDER),
#         InvalidTransition(ISSUE_ARCHIVED)


def rebalance_board(uow: UnitOfWork, cmd: RebalanceBoard, actor: Actor) -> RebalanceReport: ...


# raises: NotFound(team|state), Validation(RANKING_DEGRADED)


def archive_issue(uow: UnitOfWork, cmd: ArchiveIssue, actor: Actor) -> Issue: ...


# raises: NotFound(issue), Validation(CLOSE_WITH_OPEN_CHILDREN|ISSUE_TRASHED)
# Already archived => no-op: the same Issue is returned, nothing is written, no history row (§5.5).


def trash_issue(uow: UnitOfWork, cmd: TrashIssue, actor: Actor) -> Issue: ...


# raises: NotFound(issue). Already trashed => no-op. An archived issue can be trashed (§5.5).


def restore_issue(uow: UnitOfWork, cmd: RestoreIssue, actor: Actor) -> Issue: ...


# raises: NotFound(issue). Clears `archived_at` and/or `trashed` in one transaction, one row per column
# cleared; neither set => no-op. It is the only write that accepts an archived issue (R20).
# The two label links of an issue are writes of `labels.py`, not of this module (§2.2, R10, R22).


def relate_issues(uow: UnitOfWork, cmd: RelateIssues, actor: Actor) -> IssueRelation: ...


# raises: NotFound(issue), Validation(COMMAND_FIELD|RELATION_SELF|RELATION_WORKSPACE_MISMATCH),
#         Conflict(RELATION_DUPLICATE)


def unrelate_issues(uow: UnitOfWork, cmd: UnrelateIssues, actor: Actor) -> None: ...


# raises: NotFound(issue|relation), Validation(COMMAND_FIELD)


# raises: NotFound(issue|comment), Validation(BODY_EMPTY|COMMENT_PARENT_MISMATCH|COMMENT_DEPTH_EXCEEDED),
#         Validation(ISSUE_TRASHED), InvalidTransition(ISSUE_ARCHIVED)


def comment_on_issue(uow: UnitOfWork, cmd: CommentOnIssue, actor: Actor) -> Comment: ...


# raises: NotFound(issue|comment), Validation(BODY_EMPTY|COMMENT_PARENT_MISMATCH)


def update_comment(uow: UnitOfWork, cmd: UpdateComment, actor: Actor) -> Comment: ...


# raises: NotFound(comment), Validation(BODY_EMPTY)


def resolve_comment(uow: UnitOfWork, cmd: ResolveComment, actor: Actor) -> Comment: ...


# raises: NotFound(comment)


def add_attachment(uow: UnitOfWork, cmd: AddAttachment, actor: Actor) -> Attachment: ...


# raises: NotFound(issue), Validation(ATTACHMENT_URL_INVALID|ATTACHMENT_URL_SCHEME)

# src/hifa/app/teams.py  -- writes


def create_team(uow: UnitOfWork, cmd: CreateTeam, actor: Actor) -> Team: ...


# raises: Validation(TEAM_KEY_INVALID|TEAM_WITHOUT_STATES), Conflict(UNIQUE_TEAM_KEY)


def update_team(uow: UnitOfWork, cmd: UpdateTeam, actor: Actor) -> Team: ...


# raises: NotFound(team), Validation(TEAM_KEY_INVALID), Conflict(UNIQUE_TEAM_KEY)


def archive_team(uow: UnitOfWork, cmd: ArchiveTeam, actor: Actor) -> Team: ...


# raises: NotFound(team), Validation(TEAM_HAS_OPEN_ISSUES), Conflict(TEAM_ALREADY_ARCHIVED)
# status: declared, not implemented — deferred with update_team (D-031)


def create_state(uow: UnitOfWork, cmd: CreateState, actor: Actor) -> WorkflowState: ...


# raises: NotFound(team), Validation(STATE_TYPE_INVALID|STATE_NAME_EMPTY), Conflict(UNIQUE_STATE_NAME)


def update_state(uow: UnitOfWork, cmd: UpdateState, actor: Actor) -> WorkflowState: ...


# raises: NotFound(state), Validation(STATE_TYPE_INVALID), Conflict(UNIQUE_STATE_NAME)

# src/hifa/app/labels.py  -- writes


def add_label(uow: UnitOfWork, cmd: AddLabel, actor: Actor) -> AddLabelResult: ...


@dataclass(frozen=True, slots=True)
class AddLabelResult:
    issue: Issue  # the issue as read back inside the same transaction, after the write
    replaced: Label | None  # the sibling this write took off the issue; `None` in every other case


# raises: NotFound(issue|label), Validation(ISSUE_TRASHED|LABEL_TEAM_MISMATCH|LABEL_NOT_FOUND|
#         LABEL_AMBIGUOUS|COLOR_FORMAT), Conflict(LABEL_RETIRED|UNIQUE_LABEL_NAME),
#         InvalidTransition(ISSUE_ARCHIVED)
# `replaced` is the label this write took off the issue because it belongs to the same `singleSelect`
# group, and `None` in every other case (R10). `create_if_missing` creates a team label of the issue's
# team when neither level has the name (R22). A ref that is a ULID and exists nowhere is
# `NotFound(resource='label')`; a ref that is a **name** and resolves at neither level is
# `Validation(rule='LABEL_NOT_FOUND')` — §2.2 assigns that code to this verb and to `create_issue`'s
# `-l/--label` path (§5.1 step 10), and `remove_label`
# answers the same input with `NotFound(resource='label')` (below). A **name** that fits more than one
# row of one scope step is `Validation(rule='LABEL_AMBIGUOUS', field='ref')` (R22): two spellings inside
# the issue's team, or two inside the workspace when the team step found none. The team step decides
# before the workspace one, so a team `bug` beside a workspace `Bug` is two labels and neither is
# ambiguous. That refusal also means `create_if_missing` never writes a second spelling — a name that
# resolves at either level is used — so `UNIQUE_LABEL_NAME` survives in this set only for the insert
# that loses a race with a concurrent creator.


def remove_label(uow: UnitOfWork, cmd: RemoveLabel, actor: Actor) -> Issue: ...


# raises: NotFound(issue|label|label_link), Validation(ISSUE_TRASHED|LABEL_AMBIGUOUS),
#         InvalidTransition(ISSUE_ARCHIVED)
# The ref resolves as in `add_label` (§5.6), `LABEL_AMBIGUOUS` included: a name that fits two spellings
# of one scope step is refused here exactly as it is there. The two verbs differ on one input: a **name**
# that resolves at neither level is `NotFound(resource='label', key=cmd.label)` here and `Validation(rule=
# 'LABEL_NOT_FOUND')` there. `rules.validate_label_scope` is not called: a retired label has to stay
# detachable, or a retire would strand the chips it left behind (SPEC-050 §2.5.3). A name that resolves
# to a label the issue does not carry is `NotFound(resource='label_link')`.


def create_label(uow: UnitOfWork, cmd: CreateLabel, actor: Actor) -> Label: ...


# raises: NotFound(team), Validation(TEAM_ARCHIVED|LABEL_NAME_EMPTY|LABEL_GROUP_INVALID|
#         LABEL_AMBIGUOUS|COLOR_FORMAT), Conflict(UNIQUE_LABEL_NAME)
# `NotFound(label)` is not in that set because the flow cannot raise it: a `parent` that does not exist
# at the new label's own level is `Validation(rule='LABEL_GROUP_INVALID', field='parent')`, never a 404
# (R22). The two refusals of a *name* live here: a `parent` whose name fits more than one row of that
# level is `Validation(rule='LABEL_AMBIGUOUS', field='ref')`, and a `name` that is a case variant of a
# row of that level (`Bug` beside `bug`, retired rows included) is
# `Conflict(rule='UNIQUE_LABEL_NAME', field='name')` — the partial indexes compare binary, so that
# refusal is the use case's (R22).


def update_label(uow: UnitOfWork, cmd: UpdateLabel, actor: Actor) -> Label: ...


# raises: NotFound(label), Validation(LABEL_NAME_EMPTY|LABEL_AMBIGUOUS|COLOR_FORMAT),
#         Conflict(UNIQUE_LABEL_NAME)


def retire_label(uow: UnitOfWork, cmd: RetireLabel, actor: Actor) -> Label: ...


# raises: NotFound(label), Validation(LABEL_AMBIGUOUS), Conflict(LABEL_RETIRED|LABEL_IN_USE)


def restore_label(uow: UnitOfWork, cmd: RestoreLabel, actor: Actor) -> Label: ...


# raises: NotFound(label), Validation(LABEL_AMBIGUOUS),
#         Conflict(LABEL_NOT_RETIRED|UNIQUE_LABEL_NAME)
# Clearing `retired_at` puts the row back among the live ones, so the write is judged by the one
# spelling rule of R22: a **live** case variant at the label's own level (`bug` beside a retired
# `Bug`) is `Conflict(rule='UNIQUE_LABEL_NAME', field='name')`, compared over the rows with the same
# `workspace_id` and `team_id` — a retired sibling is not the pair this refuses, and a case variant at
# another level is a second label.

# src/hifa/app/members.py  -- writes


def create_member(uow: UnitOfWork, cmd: CreateMember, actor: Actor) -> Member: ...


# raises: Validation(MEMBER_EMAIL_INVALID|MEMBER_NAME_EMPTY), Conflict(UNIQUE_MEMBER_EMAIL)


def update_member(uow: UnitOfWork, cmd: UpdateMember, actor: Actor) -> Member: ...


# raises: NotFound(member), Validation(MEMBER_EMAIL_INVALID), Conflict(UNIQUE_MEMBER_EMAIL)


def deactivate_member(uow: UnitOfWork, cmd: DeactivateMember, actor: Actor) -> Member: ...


# raises: NotFound(member), Conflict(MEMBER_ALREADY_INACTIVE)

# src/hifa/app/projects.py  -- writes


def create_project(uow: UnitOfWork, cmd: CreateProject, actor: Actor) -> Project: ...


# raises: NotFound(team|member), Validation(PROJECT_TEAM_MISMATCH|DATE_RANGE_INVERTED)


def update_project(uow: UnitOfWork, cmd: UpdateProject, actor: Actor) -> Project: ...


# raises: NotFound(project|team|member), Validation(DATE_RANGE_INVERTED)


def archive_project(uow: UnitOfWork, cmd: ArchiveProject, actor: Actor) -> Project: ...


# raises: NotFound(project)


def add_milestone(uow: UnitOfWork, cmd: CreateMilestone, actor: Actor) -> ProjectMilestone: ...


# raises: NotFound(project), Validation(MILESTONE_PROJECT_MISMATCH|DATE_RANGE_INVERTED), Conflict(DUPLICATE_MILESTONE)

# src/hifa/app/cycles.py  -- writes


def create_cycle(uow: UnitOfWork, cmd: CreateCycle, actor: Actor) -> Cycle: ...


# raises: NotFound(team), Validation(DATE_RANGE_INVERTED), Conflict(DUPLICATE_CYCLE_NUMBER)


def complete_cycle(uow: UnitOfWork, cmd: CompleteCycle, actor: Actor) -> Cycle: ...


# raises: NotFound(cycle), Conflict(CYCLE_ALREADY_COMPLETED)


def add_issues_to_cycle(
    uow: UnitOfWork, cmd: AddIssuesToCycle, actor: Actor
) -> tuple[Issue, ...]: ...


# raises: NotFound(cycle|issue), Validation(CYCLE_COMPLETED|CYCLE_TEAM_MISMATCH)

# src/hifa/app/boards.py  -- reads, no writes

# What a full detail page shows. A public constant, NOT the default of `include`: the row/card
# fragments call `issue_detail(db, ref)` with no `include` and must not pay for them; the detail page
# and the panel pass this constant, because both render the comments (D-027, D-029).
DETAIL_INCLUDE: frozenset[str] = frozenset({"comments", "attachments", "history"})


def require_team(db: Database, ref: str) -> Team: ...


# raises: NotFound(team, key=ref). Accepts key (case-insensitive) or ULID.
# This is the one resolution of an entry: the answer is what the reads below take as `resolved`
# (R23), and the entry decides to call it once.


def resolve_filters(
    db: Database,
    team: str,
    *,
    state: str | None = None,
    assignee: str | None = None,
    label: str | None = None,
    resolved: Team | None = None,
) -> dict[str, str | None]: ...


# returns {"state_id", "assignee_id", "label_id"}: name/key/ULID -> id. An unknown value resolves
# to None (filter dropped); it does NOT raise, so a stale bookmark renders an unfiltered view (D-027).
# raises: NotFound(team), and none at all when `resolved` names `team` (R23).


def board_counts(db: Database, team: str, *, resolved: Team | None = None) -> dict[str, int]: ...


# {"open", "urgent", "total"} of one team, one aggregate query; raises: NotFound(team), and none at
# all when `resolved` names `team` (R23).


def issue_detail(
    db: Database,
    ref: str,
    *,
    include: frozenset[str] = frozenset(),
    include_trashed: bool = False,
    team: str | None = None,
) -> IssueDetail: ...


# raises: NotFound(issue); include ⊆ DETAIL_INCLUDE (frozenset({"comments","attachments","history"})) -> Validation(INCLUDE_INVALID)
# `relations` and `children` are NOT include names: SQL-7 rows 8 and 9 run on every read, so they are
# never gated and asking for them is INCLUDE_INVALID like any other name outside the constant (SPEC-030
# §2.6, corrected at spec_revision 36: this line listed all five and the constant never did).
#
# The order of the answer is part of the contract, and one of the four collections gets it here rather
# than from SQL: `children` arrives ordered by SQL-7 row 8 (`sub_issue_sort_order, number`), `comments`
# by row 10 and `history` by row 11, while `relations` arrives from SQL-7 row 9 as an **unordered set**
# -- that statement selects from `issue_relation` on both ends and carries no `ORDER BY` -- and is
# sorted by this function, in Python, on `(rank(name_as_seen(direction)), far_end.identifier)`: the
# vocabulary order of SPEC-020 §2.1 first (`blocks`, `blocked_by`, `duplicate`, `related`, `similar`),
# then the far end's `identifier` ASC as text. Every caller inherits the order because this is the one
# read (SPEC-050 §2.4.2, §2.5.3, D-072 §1), and no statement of SPEC-030 grows an `ORDER BY` for it.
#
# Visibility is SPEC-030 §2.6's one sentence, applied to the three pointers this object carries: a child
# the trash layer holds is absent from `children`, a far end from `relations`, and a parent from `parent`
# (SQL-7 rows 7-9) -- the predicate `issue list --parent` applies to the same children (SQL-4's
# `i.trashed = 0`). That predicate is **all** the two readers share: `issue list --parent` also binds
# `is_open = 1` in its default view and this read has no open axis, so a closed child is listed by one and
# not the other, and no sentence here claims the two list the same set. The filter is unconditional: a
# neighbour the trash layer holds is absent even on the one read that may see a trashed `ref`
# (`include_trashed=True`, below). `comments` and `history` carry no such rule and need none: neither
# table has a `trashed` column (SPEC-030 §2.6, D-072 §2 as amended).
#
# `include_trashed=False` is the read every caller gets: statement 1 filters `i.trashed = 0`, so a
# trashed reference -- an identifier or a ULID -- answers `NotFound` and no detail exists to carry the
# flag. `include_trashed=True` is the one declared exception and it changes that predicate and nothing
# else: the same statements, the same order, the same count (SPEC-030 §2.6, SQL-7), and `trashed` may be
# `True` on the answer. It is a visibility argument of the *caller*, not a second read: SPEC-070 §2.1.1
# is the only consumer (the detail page and the panel of a trashed issue, D-059), and every listing,
# every count and the row/card fragments keep the default.


# src/hifa/app/history.py  -- reads: one formatter and the two shapes it answers, no writes

#: The five priority labels: the same five `v_priority` fixes (SPEC-010 §3, SPEC-020 §2.1). A **constant**
#: and not a query — `priority` is a closed 0-4, so this map is total and costs no statement (SPEC-030 §2.6).
PRIORITY_LABELS: Final[Mapping[int, str]] = {
    0: "No priority",
    1: "Urgent",
    2: "High",
    3: "Medium",
    4: "Low",
}

#: The one date shape a row renders (`20 Nov 2026`), the shape the timeline's day separators print too
#: (SPEC-070 §2.5.7.2). A format and not a map: `due_date` is a calendar date, so a format is total where
#: a map could miss the one value a row carries.
DUE_DATE_FORMAT: Final[str] = "%d %b %Y"


@dataclass(frozen=True, slots=True)
class HistoryRow:
    id: int  # issue_history.id: the table's integer AUTOINCREMENT key (SPEC-010 §3), not a ULID
    field: str  # the writer's name, one of the 21 values of SPEC-030 §2.4
    old_value: str | None  # the stored TEXT of the old side, untouched (P7)
    new_value: str | None  # the stored TEXT of the new side, untouched (P7)
    old_label: (
        str | None
    )  # the old side resolved: a state, a member, an identifier, `High`, `20 Nov 2026`
    new_label: (
        str | None
    )  # the same for the new side; None when that side is NULL or names no target
    actor_id: str | None  # issue_history.actor_id, the ULID; None when the writer had no actor
    actor_label: str  # the actor's display name, or `someone` (§2.5.7.1 rule 4 of SPEC-070)
    sentence: str  # the wording of SPEC-070 §2.5.7, composed here and nowhere else (P2/P4)
    dot_color: str | None  # workflow_state.color for a `state_id` row, None for every other field
    created_at: (
        datetime  # UTC; the row's own instant — `wire_instant` below renders the wire's string
    )


@dataclass(frozen=True, slots=True)
class LastActivity:
    text: (
        str  # "<actor_label> <sentence> · <relative>", the one dim line under the title (§2.5.7.2)
    )
    row_id: int  # the HistoryRow.id the line links to


@dataclass(frozen=True, slots=True)
class HistoryPage:
    rows: list[HistoryRow]  # oldest-first: the read's window, sorted by (created_at, id) — D-D
    window_size: int  # len(rows) as the read returned it, ≤ 100: the N of `Show all N` (§2.5.7.2)
    truncated: (
        bool  # window_size == the read's LIMIT, so older rows may exist: a floor, never a total
    )
    last_activity: LastActivity | None  # None only when `rows` is empty


def history_rows(
    rows: Sequence[IssueHistory],
    *,
    states: Mapping[str, str],
    members: Mapping[str, str],
    parents: Mapping[str, str] | None = None,
    priorities: Mapping[int, str] = PRIORITY_LABELS,
    due_dates: Mapping[str, str] | None = None,
) -> HistoryPage: ...


def wire_instant(moment: datetime) -> str:
    """`2026-11-11T18:35:35Z` — the one rendering of an instant on the wire.

    Seconds, UTC, `Z`: the same shape SPEC-030 §2.4 stores a `datetime` in and the only one the three
    edges publish. `HistoryRow.created_at` is a `datetime` because the adapter's type mapping yields one
    (SPEC-030 §2.4, REQ-F030-18) and because `history_rows` sorts on it; this function is the row→wire
    step that turns it into the element's `created_at`, and each edge calls it from its own serializer:
    SPEC-050 §2.4.2's `HistoryEntry` from the CLI's element serialization, SPEC-060 §2.4.2's
    `HistoryEntry` from the REST serializer and SPEC-070 §2.3.4's element from the web read model all
    carry this string. No route, no read model and no template or filter formats an instant of its own,
    and SPEC-070 §2.5.7.2's `time` row puts that ISO instant into `<time datetime>`.
    """
    ...


# The one formatter of the history timeline: the CLI (`hifa issue history` and the HISTORY section of
# `issue show --with`, SPEC-050 §2.5.3.2/§2.5.3.3), the REST envelope (SPEC-060 §2.4.2) and the two web
# hosts (SPEC-070 §2.3.4/§2.5.7) all project the rows this function returns, and no edge owns a
# prettifying step of its own (P2).
#
# `rows` is the `history` tuple of `IssueDetail` or the `HistoryRepo.list_for_issue` window; the order
# it arrives in is not the order it answers in. The answer is **oldest-first** by `(created_at, id)` --
# D-D's order, the index order of `idx_history_issue`, and the only order a story reads in -- so a
# caller holding the read's newest-first window passes it as it is. This function sorts; no edge does.
#
# The maps arrive in two families and only one is the read's. `states` (SPEC-030 §2.6 row 16), `members`
# (row 13) and `parents` (row 17) are `{stored value: label}` and cost the read its statements; they are
# resolved by the read and never here, and never one lookup per row (§2.4 of SPEC-030 names the N+1 as the
# thing not to do). `priorities` and `due_dates` are **not** the read's at all: a closed 0-4 and a calendar
# date are not lookups, so they are this module's constants below -- `PRIORITY_LABELS` and
# `DUE_DATE_FORMAT` -- declared once here. They reach the function differently, and the signature says so:
# `priorities` is a default -- `Mapping[int, str] = PRIORITY_LABELS`, so a caller that has nothing to add
# passes nothing and a read that wants to hand over its own map may -- while `due_dates` is **not** a map
# default: it defaults to `None`, and `DUE_DATE_FORMAT` is the format this function builds the map with
# when that branch is taken. `due_dates=None` means "label the dates this module formats": the map is
# built here from `DUE_DATE_FORMAT` for exactly the distinct values the rows carry, which is why `due_date`
# rows render as `20 Nov 2026` and not as `2026-11-20`. A value a map does not hold is a target that no
# longer exists and renders as `<kind> (deleted)`; a kind with no map at all renders `changed <field>`.
# `domain/` is not imported for a label: the labels arrive as strings.
#
# `HistoryRow` is the only shape the edges read a row as, and it is declared above rather than described:
# eleven fields, of which `old_value`/`new_value` are the raw pair (P7: the `--json` envelope and the
# `data-*` attributes carry it) and `sentence`/`dot_color`/`old_label`/`new_label` are the four renderings
# a template may not compute (SPEC-070 §2.3.7). `HistoryPage` carries the two facts a row cannot: how many
# rows the window held (`window_size`, the N of `Show all N`) and whether it was full (`truncated`, which
# is what makes an `N` a floor rather than a total) beside `last_activity`, the one-line summary the
# panel renders under the title. No edge counts, slices or re-sorts anything it answers.
#
# **One field of the row changes type at the wire, and this module owns the change.** `created_at` is a
# `datetime` here (it is what the adapter parses and what the sort reads) and a string on every payload
# that publishes it, and `wire_instant` above is the only producer of that string. **Each of the three
# edges calls it from its own serializer** -- SPEC-050 §2.4.2's `HistoryEntry` from the CLI's element
# serialization, SPEC-060 §2.4.2's `HistoryEntry` from the REST serializer, and SPEC-070 §2.3.4's element
# from the web read model -- while `history_rows` itself returns the `datetime` and converts nothing. No
# route, no read model and no template or template filter formats an instant of its own: the `created_at`
# row of SPEC-050 §2.4.2's table and of SPEC-060 §2.4.2's table is a `…Z` string, and SPEC-070 §2.5.7.2's
# `time` row puts that ISO instant into `<time datetime>`, so a second rendering of the same instant would
# be the way the two edges started printing different seconds.
#
# raises: nothing. An unknown `field`, an unresolvable value and a missing actor are answers, not
# refusals: `changed <field>`, `<kind> (deleted)` and `someone`.

# src/hifa/app/boards.py  -- reads, continued (DETAIL_INCLUDE's other readers)


def list_issues(
    db: Database, filters: ListFilters, *, resolved: Team | None = None
) -> IssuePage: ...


# raises: NotFound(team), Validation(INVALID_CURSOR|LIMIT_RANGE|ORDER_INVALID); no NotFound at all
# when `resolved` names `filters.team_id` (R23).


def list_board(
    db: Database,
    *,
    team: str,
    resolved: Team | None = None,
    filters: ListFilters | None = None,
    group_by: Literal["state", "assignee", "priority", "project"] = "state",
    limit_per_group: int = 50,
) -> Board: ...


# raises: NotFound(team), Validation(LIMIT_RANGE|ORDER_INVALID); no NotFound at all when `resolved`
# names `team` (R23).
#
# This signature is the contract (D-027). Filters — `q` included (D-025) — travel inside ONE
# `ListFilters`; six loose kwargs (`state`, `assignee`, `label`, `cycle`, `project`, `q`) are NOT
# the contract and no edge may reintroduce them. `order`, `cursor` and `offset` are ignored by the
# board: the column order is `board_order`, not the listing's sort key (D-011).


def list_blocked(db: Database, *, team: str | None = None) -> tuple[IssueListItem, ...]: ...


# raises: NotFound(team).
#
# The live issues that are the target of a `blocks` edge whose source's `state.type` is neither
# `completed` nor `canceled`: the verdict of SPEC-020 §4.1 R7 (D-046), read by `blocked_view` of
# SPEC-030 §2.6 (SQL-10) and not re-decided here — no flag, no column and no `blocked_by` name
# travels in a command. `team=None` spans the workspace; a key or ULID resolves like every other
# team reference (`team_by_ref`) and no team is `NotFound(team)`. Ordered by `identifier` ASC. It is
# not paginated: R18 pages `list_issues` and `list_board` only, and this read has no cursor and no
# total. It is a read, so it opens `Database.ro_connection()` and takes no unit of work.


def agenda(
    db: Database,
    *,
    start: date,
    days: int = 7,
    team: str | None = None,
    include_overdue: bool = True,
) -> tuple[AgendaEntry, ...]: ...


# raises: NotFound(team), Validation(DATE_RANGE_INVERTED)


def search_issues(db: Database, query: SearchQuery, *, now: datetime) -> SearchPage: ...


# raises: SearchError — the four refusals of SPEC-090 §6 (`query_empty`, `query_too_long`,
# `invalid_limit`, `invalid_filter`), with the codes and sentences that section declares; the
# semantics, the filters and the envelope are SPEC-090 §2 (D-016), not redefined here.
# `now` is **aware and in UTC** (the `Clock.now()` contract of SPEC-030 §2.7) and it is a required
# parameter because this layer reads no clock: a read use case has no unit of work, so the edge that
# owns the clock passes the instant down, and SPEC-090 R13 derives `today` from it in the query's
# timezone (`team.timezone` of the team the query names, UTC otherwise) — never `datetime.now`, which
# A2 forbids here.


def list_comments(
    db: Database, ref: str, *, include_resolved: bool = True
) -> tuple[Comment, ...]: ...


# raises: NotFound(issue)


def list_attachments(db: Database, ref: str) -> tuple[Attachment, ...]: ...


# raises: NotFound(issue)

# src/hifa/app/teams.py  -- reads


def list_teams(db: Database, *, include_archived: bool = False) -> tuple[Team, ...]: ...
def team_detail(db: Database, ref: str) -> TeamDetail: ...  # raises: NotFound(team)
def list_states(
    db: Database, *, team: str, include_archived: bool = False
) -> tuple[WorkflowState, ...]: ...


# raises: NotFound(team)

# src/hifa/app/labels.py  -- reads


def list_labels(
    db: Database, *, team: str | None = None, include_retired: bool = False
) -> tuple[Label, ...]: ...


# raises: NotFound(team)
#
# `team=None` is every label of the workspace, both levels. `team=KEY` is the set an issue of that
# team may wear (SPEC-020 R8): that team's labels **plus** the workspace ones (`team_id IS NULL`),
# read as two statements of `LabelRepo.list` (UNSET team is not this call) and merged. `include_retired
# =False` drops every row with `retired_at` not null. Ordered by `name` ASC and then by `id` ASC, so
# two runs over the same data print the same table.
#
# That default is the **display** rule of a read that renders a catalogue, and it is not the rule the
# catalogue writes resolve with: a read hides retired rows unless the caller asks for `--all`, while a
# write that acts on a reference must see the retired label it was asked to restore or rename
# (§4.1 R22 resolves with `include_retired=True`). Rendering a catalogue and acting on one reference
# have different visibility needs, and this is the one place the difference is decided.
#
# This read resolves **no label name**: its one reference is a team, and the labels are what it returns.
# `LABEL_AMBIGUOUS` is therefore absent from its set on purpose (SPEC-040 §6) — there is no reference to
# be ambiguous about, and filtering the answer down to one spelling would hide rows a catalogue exists
# to show.


def label_detail(
    db: Database, ref: str
) -> Label: ...  # raises: NotFound(label), Validation(LABEL_AMBIGUOUS)


#
# `ref` is a ULID or a name, and the resolution rule depends on the kind of reference (§4.1 R22):
#  - a **ULID** resolves with `LabelRepo.get` on every one of them, and it never meets the ambiguity
#    rule below: it names exactly one row;
#  - catalogue-scoped (`update_label`, `retire_label`, `restore_label`, `label_detail`): a name resolves
#    case-insensitively over every row of the workspace, retired ones included (`LabelRepo.list`, no
#    team filter, `include_retired=True`): exactly one match is the answer, none is `NotFound(label)`,
#    and more than one is `Validation(rule='LABEL_AMBIGUOUS', field='ref')` instead of a silent pick,
#    because these references have no team scope to narrow with. The set they read spans **two levels**
#    — every team's rows and the workspace's — so it is the one reference that can meet both shapes of
#    the refusal: several spellings of the name (`Bug`, `bug`) and several levels holding it (two team
#    keys, or a team and the workspace). §4.1 R22 says which key the **message** carries and which keys
#    the exception's `details` accessor merges; the wire `details` of this refusal is `null` (§6);
#  - issue-scoped (`add_label`, `remove_label`): the same ULID rule, and a name resolves in the issue's
#    team and then in the workspace (§5.6 step 4). The team's rows are read **first and on their own**,
#    so a name that fits two spellings inside that one step is `Validation(rule='LABEL_AMBIGUOUS',
#    field='ref')` — the team is the tie-breaker between **levels**, not between two rows of one level —
#    and the workspace step carries the same refusal when a team match was found nowhere;
#  - `create_label.parent`: resolved at the label's own level (its team, or the workspace when the new
#    label is a workspace label), and absent there, not a group, or a group of the other level is
#    `Validation(rule='LABEL_GROUP_INVALID', field='parent')`; two spellings of that name inside that
#    level are `Validation(rule='LABEL_AMBIGUOUS', field='ref')`.
#
# `include_retired=True` is what makes the four catalogue verbs able to act on a retired label at all:
# `label archive infra --undo` on a retired label is the case the flag exists for, and with the read
# default it would resolve `None` and answer `NotFound` where the contract says exit 0.


# src/hifa/app/members.py  -- reads


def list_members(db: Database, *, include_inactive: bool = False) -> tuple[Member, ...]: ...
def member_detail(db: Database, ref: str) -> Member: ...  # raises: NotFound(member)


# src/hifa/app/projects.py  -- reads


def list_projects(
    db: Database,
    *,
    team: str | None = None,
    status_type: str | None = None,
    include_archived: bool = False,
) -> tuple[Project, ...]: ...
# raises: NotFound(team)
def project_detail(db: Database, ref: str) -> Project: ...  # raises: NotFound(project)


# src/hifa/app/cycles.py  -- reads


def list_cycles(
    db: Database, *, team: str | None = None, include_completed: bool = True
) -> tuple[Cycle, ...]: ...
# raises: NotFound(team)
def cycle_detail(db: Database, ref: str) -> Cycle: ...  # raises: NotFound(cycle)
```

`Database` is the connection source of SPEC-030 §2.1; `UnitOfWork` and `Clock`/`IdGen` are from
SPEC-030 §2.2/§2.7 (D-017: `ports.py` is not declared here). `ListFilters`, `IssueDetail`,
`IssueListItem`, `AgendaEntry`, `IssuePage`… the read models are from SPEC-030 §2.6; the return
types owned by this layer are only the **two** below.

`IssuePage` has **a single owner** (SPEC-030 §2.6, where it lives next to `ListFilters` and `list_view`).
This layer imports it and returns it; it does **not** redefine it: two dataclasses with the same shape are two
contracts and they diverge at the first edit.

**Pure helpers that this layer owns.** Every symbol that §5 invokes and that is not part of the SPEC-020 port
is declared here, with owner and signature; none is delegated to SPEC-020 (R17: the formula lives in the owner, not
in the consumer).

| Symbol | Module | Signature | Rule |
|---|---|---|---|
| `with_write_retry` | `app/retry.py` | `(fn: Callable[[], T], *, attempts: int = 3, base_delay: float = 0.05, retry_on: frozenset[str] = frozenset({'DB_BUSY'})) -> T` | D-018: the system's only retry; it re-executes the complete transaction |
| `slugify` | `app/rules.py` | `(text: str) -> str` | NFKD→ASCII, `[a-z0-9]` joined by `-`, capped at 60 (R17) |
| `branch_name` | `app/rules.py` | `(identifier: str, title: str) -> str` | R17: `f"{identifier.lower()}-{slugify(title)}"` |
| `apply_milestones` | `app/rules.py` | `(*, current: str \| None, target: str, issue: Issue, now: datetime) -> dict[str, datetime \| None]` | R7bis; `current=None` is an issue that does not exist yet, so every milestone of the target type is stamped; returns only the milestone columns that change |
| `exhausted` | `app/ranking.py` | `(column: Sequence[float]) -> bool` | `True` if the largest gap between neighbors is `< 1e-6` |
| `validate_attachment_url` | `app/validation.py` | `(url: str) -> str` | `http`/`https`/`file`; otherwise `Validation(rule='ATTACHMENT_URL_SCHEME')` or `ATTACHMENT_URL_INVALID` |

`with_write_retry` is the **only** retry loop (D-018). `UnitOfWork.write()` of SPEC-030 does not
retry —it cannot: the body of the `with` already ran— so the owner of the retry is the use
case, which can call it again:

```python
# src/hifa/app/retry.py
def with_write_retry(
    fn: Callable[[], T],
    *,
    attempts: int = 3,
    base_delay: float = 0.05,
    retry_on: frozenset[str] = frozenset({"DB_BUSY"}),
) -> T:
    """Runs `fn` (which opens its own `uow.write()`) up to `attempts` times.
    It only retries a `Conflict` whose `code`/`rule` is in `retry_on`; every attempt is a
    new transaction (the `ROLLBACK` of the previous one already happened). Once the attempts are exhausted, it propagates."""
    for attempt in range(1, attempts + 1):
        try:
            return fn()
        except Conflict as exc:
            if (exc.code or exc.rule) not in retry_on or attempt == attempts:
                raise
            time.sleep(base_delay * 2 ** (attempt - 1))  # 50/100/200 ms
    raise AssertionError("unreachable")
```

All write use cases are invoked wrapped (`return with_write_retry(lambda: _impl(...))`);
`create_issue` additionally passes `retry_on={'DB_BUSY', 'DUPLICATE_NUMBER'}` (SPEC-030 SQL-1). No use
case writes its own retry `for`.

```python
# src/hifa/app/boards.py  -- return dataclasses owned by the application layer
from hifa.adapters.sqlite.reads import IssuePage  # single owner: SPEC-030 §2.6


@dataclass(frozen=True, slots=True)
class BoardColumn:
    state_id: str
    name: str
    type: str
    position: float
    items: tuple[IssueListItem, ...]
    count: int  # group total, not len(items)


@dataclass(frozen=True, slots=True)
class Board:
    team_id: str
    group_by: str
    columns: tuple[BoardColumn, ...]
    has_more: bool  # some group was trimmed by limit_per_group
```

Return conventions, mandatory:

- Writes return the **final state** of the affected entity (after the commit), not the
  command nor a boolean. `unrelate_issues` returns `None`; if the relation did not exist,
  `NotFound(resource='relation')`.
- Reads return tuples (immutable) and **never** generators: the edge can iterate them twice
  (count and render) without consuming them.
- `issue_detail` accepts the four reference forms of SPEC-050 §2.5.3.2 — a full ULID, a current
  `identifier`, a previous identifier and a bare number inside the team the call was given — and the
  grammar, the order that settles two forms naming one issue, the comparison of an identifier, the
  rotation rule, the codes, the fields and the wording of the warning are that section's and are not
  restated here (D-076, D-077, D-078). What this layer owns is that the read answers all four forms and
  that it reports a renamed reference to its caller, so the edge can print the line. `team` — a key,
  case-insensitive, or a ULID — is keyword-only and defaulted, and the number form alone consults it: an
  identifier names its own team, so a `team` that disagrees with one has no effect on the answer and an
  unknown one is `NotFound(team, key=team)`. The answer's `previous_identifier` carries the identifier
  the previous key stood for and is `None` on every other form; the issue's own `identifier` is the
  current one in all four. The form is resolved to an issue id before the detail read is called, and the
  read is called once: which lookups that costs, and the one predicate they share with the read, are
  SPEC-030 §2.6's. `team_detail`, `project_detail`, `cycle_detail`,
  `label_detail` and `member_detail` accept a ULID or name/key depending on the resource, and raise
  `NotFound(resource=..., key=...)` with the `key` as it arrived.
- `is_number_ref(text)` is the one test of "is this reference the number form" — ASCII digits — and it
  is public because the CLI asks it before it resolves the context that form alone needs (§2.2.2). One
  copy, in the layer that owns the four forms; an edge that keeps its own copy is how the two ends came
  apart.
- `list_issues` resolves `filters.team_id` by ULID **or** key: if it is not a 26-character ULID, it
  treats it as a key, resolves it with `TeamRepo.get_by_key` and replaces the filter with the ULID before
  calling `reads.list_view` (which only compares against `issue.team_id`). A `resolved` that names
  that team short-circuits the resolution (below).
- `list_board` and `agenda` resolve `team` by ULID or key with the same rule.
- **`resolved` is the team the caller already holds, and it is the one keyword this revision adds
  to a read (R23).** It is keyword-only and defaulted on the four reads an entry of the dashboard
  composes after `require_team` — `resolve_filters`, `list_issues`, `list_board`, `board_counts` —
  and on no other read: `agenda`, `list_blocked`, `list_labels`, `list_projects`, `list_cycles`,
  `list_states` and `issue_detail` each resolve the reference they are given, because no entry calls
  one of them twice. `resolved=None` is every caller that has not resolved anything, and each of
  the four resolves `team` exactly as it always did: one `team_by_ref` inside its own
  `ro_connection`. `resolved=Team` is the caller saying *this is that team*: the read issues its
  statements with `resolved.id` and pays **no** reference read, provided the value names the same
  team — `resolved.id == team or identifier.normalize_key(resolved.key) ==
  identifier.normalize_key(team)` (SPEC-020 §2.3), a pure comparison that costs no
  statement. A `resolved` naming another team is **ignored**, not refused: the read falls back to
  the reference read and answers the slow, correct page, so misuse degrades to the old behaviour and
  never to a wrong board. What it is not: a cache (nothing survives the call, §1), a request context
  (the reads keep opening their own `ro_connection`, so an entry that composes four reads still pays
  four connections) and a claim about the database (the read does not verify that the row still
  exists; a team archived between the entry's resolution and the read sits inside the caller's
  window, and v1 has no team delete, D-015).
- No read sorts by `set`/`dict` without an explicit key (R16) nor does `COUNT(*)` to paginate.

### 2.3 Reconciliation with the edges

This spec is the source of truth for `hifa.app` (D-012): the edge **builds the command** and calls the
function. The following table is the record of the names the edges used in the previous round and
their real contract. A name from the left column that survives in 050/060/070 is edge drift:
it is fixed there, not here.

| Name in the edge | 040 contract | Resolution |
|---|---|---|
| `get_issue(db, ref)` | `issue_detail(db, ref, *, include=...)` | rename in the edge |
| `get_board(...)` | `list_board(db, *, team, filters, group_by, limit_per_group)` | rename in the edge |
| `get_agenda(...)` | `agenda(db, *, start, days, team, include_overdue)` | rename in the edge |
| `assign_issue(uow, *, ref, member)` | `assign_issue(uow, AssignIssue(issue=ref, member_id=member), actor)` | aligned |
| `set_priority` / `set_due_date` | `set_priority` / `set_due_date` with `SetPriority` / `SetDueDate` | aligned |
| `rebalance` / `rebalance_board(team, state)` | `rebalance_board(uow, RebalanceBoard(team=..., scope=..., state=...), actor)` | aligned |
| `move_issue(uow, *, ref, state, after, before, sort_order)` | `move_issue(uow, MoveIssue(issue=ref, target_state=state, position="before"\|"after", before_id=..., after_id=..., sort_order=...), actor)` | map in the edge (§5.2) |
| `create_relation` / `delete_relation` | `relate_issues` / `unrelate_issues` | aliases are **not** added: two write functions for the same table would duplicate validations (R1) |
| `add_comment` | `comment_on_issue(uow, CommentOnIssue(issue=..., body=..., parent_id=...), actor)` | rename in the edge |
| `update_comment` | `update_comment(uow, UpdateComment(comment_id=..., body=...), actor)` | aligned |
| `add_labels` / `remove_labels` (plural) | `add_label` / `remove_label`, one call per label; the edge iterates (GAP-05) | rename in the edge |
| `delete_issue` / `--hard` | does not exist: `trash_issue` (soft) and `archive_issue` (D-015) | remove from the edge |
| `list_issues(uow, *, filters, sort, cursor) -> Page[Issue]` | **one form only:** `list_issues(db, filters: ListFilters) -> IssuePage`, with `limit`, `cursor`, `order` and `reverse` carried by `ListFilters` (D-011); the read path opens its own read-only connection, so it takes no unit of work | the edge adapts; the port does not grow a second shape |
| `search_issues(q, ...)` | `search_issues(db, SearchQuery, *, now)`; the envelope and the timezone rule belong to SPEC-090 (D-016, R13) | aligned |
| `bootstrap_workspace(...)` | not from this spec: `app/teams.py::bootstrap(...)` is from SPEC-100 §2.5 | no change |

**Edge names that are NOT part of the port.** They appear as `fn(` in 050/060/070 and are not added to
§2.2 because they are not use cases: they are presentation, infrastructure or stdlib helpers.
Adding them here would be moving edge logic into the application layer.

| Name | Where | Why it is not part of the port |
|---|---|---|
| `base64url` | 050, 060 | cursor codec, not an operation: `encode_cursor`/`decode_cursor` live in the keyset of SPEC-030 (D-011); 040 only transports the opaque string |
| `render`, `to_json`, `board_vm`, `snippet` | 050, 060, 070 | formatting and view models: `cli/output.py`, `api/schemas.py`, `web/readmodels.py` (D-028) |
| `basename`, `fetch` | 050, 070 | CLI/JS helpers (paths and query string), they do not touch the database |
| `create_app` | 060 | ASGI factory of SPEC-060 |
| `bootstrap` | 050 | workspace startup, SPEC-100 §2.5 |
| `doctor`, `migrate`, `reindex`, `resolve_config` | 050 | `doctor`/`reindex` are from SPEC-100 §2.6, `migrate` from SPEC-030 §2.3, `resolve_config` from SPEC-100 §2.1 |
| `min`, `len`, `default`, `fractional`, `http`, `write`, `alert`, `select`, `trim`, `length` | 070, 050, 060 | stdlib, Jinja filters, UI JS and `CHECK` fragments quoted from the schema |
| `build_board_vm`, `build_list_vm`, `build_issue_vm`, `render_markdown` | 070 | view models and web markdown (`web/readmodels.py`, `web/markdown.py`); `app/` does not format |
| `slug` | 060 | schema comment (`display_name ⇒ slug(name)`): the pure function is `domain.rules.slugify`, not a use case |
| `get_uow`, `connect` | 060 | FastAPI dependencies and connection opening (`api/deps.py`), edge infrastructure |
| `_one_anchor`, `model_validator`, `model_dump` | 060 | Pydantic internals in the input schema |
| `issue_history` | 050 | **table** name quoted in prose (`issue_history(field="state_id")`), not a function |
| `use_case` | 050 | generic marker in an example (`result = use_case(...)`), not a real symbol |

**`parse_query` is not an edge helper, and this table listed it that way for nine revisions.**
It is `app/search.py::parse_query(raw) -> ParsedQuery`, the public parser of **SPEC-090 §2.3** and the
first half of the one search entry point this port declares (`search_issues`, above): every
parser-touching edge calls it and then composes its `SearchQuery` from the `ParsedQuery` (D-064). It
touches no database and returns no page, so it is not an operation of §2.2 either — its signature, its
`ParsedQuery` and its five fields belong to the section that owns the search contract, and a second
declaration here would be the second spelling of one function. An edge that needs it reads SPEC-090 §2.3,
not this table.

Closing rule: `scripts/spec_contract_check.py` (SPEC-000 §6) compares the `def`s of §2.2 against the
names invoked by the three edges and fails if a port name does not exist here or if an edge
declares its own signature.

## 3. Data it touches

### 3.1 Transactional unit per use case

Every row is **one** transaction (`uow.write()`). What is in "writes" is committed together or nothing is
committed at all. What is in "reads" happens inside the same transaction, after
the write lock of the UoW (SPEC-030 §2.2), so that the decision and the write see the same state.

| Use case | Writes (same tx) | Reads before writing |
|---|---|---|
| `create_issue` | `issue` (1 INSERT), `issue_label` (N), `issue_history` (`created`) | `team`, `workspace`, `workflow_state`, `label`×N, `project`, `project_milestone`, `cycle`, `issue` (parent), board/backlog positions |
| `update_issue` | `issue` (at most 1 UPDATE, and none when no column changes), `issue_history` (1 row per column changed) | `issue`, `team`, `workflow_state` (current and target), `member`, `project`, `project_milestone`, `cycle`, `issue` (parent) + `ancestor_chain`, `list_children` of the issue (only when `parent` changes, for the height of the moved subtree), `count_open_children` (only when the target state is terminal), positions of the target column (only when `state` changes) |
| `move_issue` | `issue` (`state_id` + milestones + `board_order` + `updated_at`), `issue_history` (1 row per column changed) | `issue`, current and target `workflow_state`, `count_open_children`, positions of the target state |
| `reorder_issue` | `issue` (1 position UPDATE) or `issue`×N if there is a rebalance, `issue_history` | `positions` of the scope, neighbors |
| `archive_issue` / `trash_issue` / `restore_issue` | `issue` (1 UPDATE of `archived_at` and/or `trashed`, none when the layer already has the requested value), `issue_history` (1 row per column changed) | `issue`, `count_open_children` (only in `archive_issue`, of the three) |
| `add_label` | `issue_label` (0..N DELETE of the replaced rows of the same `singleSelect` group, then 1 INSERT OR IGNORE), `issue_history` (1 row per label attached, 1 per label detached, in that order), `label` (1 INSERT when `create_if_missing` finds neither level) | `issue`, `label` (team then workspace), the parent group of the label (only when `label.parent_id` is set), `label_ids` of the issue |
| `remove_label` | `issue_label` (1 DELETE), `issue_history` (1 row) | `issue`, `label` |
| `relate_issues` | `issue_relation` (1 INSERT), `issue_history` (`relation`) | both `issue`s (each one's `workspace_id`, D-047), existing relations of the pair read in both orders (D-045) |
| `unrelate_issues` | `issue_relation` (1 DELETE), `issue_history` | both `issue`s, existing relation (matched on the normalised pair, D-045) |
| `comment_on_issue` | `comment` (1 INSERT) | `issue`, `comment` (parent) |
| `resolve_comment` | `comment` (`resolved_at`), `issue_history`? **no** | `comment`, `issue` |
| `create_team` | `workspace` (if it does not exist), `team`, `workflow_state`×6 | `workspace`, `team` (key collision) |
| `update_team` | `team` (1 UPDATE) | `team`, `workspace` |
| `archive_team` | `team` (`archived_at`) | `team`, `count_open_issues` |
| `create_project` | `project` (1 INSERT) | `team` (if `team` is not None), `workspace` |
| `update_project` | `project` (1 UPDATE) | `project`, `team` |
| `archive_project` | `project` (`archived_at`) | `project` |
| `add_milestone` | `project_milestone` (1 INSERT) | `project` |
| `create_cycle` | `cycle` (1 INSERT) | `team`, `next_number`, last cycle |
| `complete_cycle` | `cycle` (`completed_at`) | `cycle`, open issues of the cycle (only for the message) |
| `add_issues_to_cycle` | `issue`×N (`cycle_id`), `issue_history`×N | `cycle`, `issue`×N |
| `assign_issue` / `set_priority` / `set_due_date` | `issue` (1 UPDATE), `issue_history` (1 row) | `issue`, `member` (only `assign_issue`) |
| `rebalance_board` | `issue`×N (`board_order` or `sort_order`), `issue_history`×N | `team`, `workflow_state`, `positions` of the scope |
| `update_comment` | `comment` (`body`, `edited_at`) | `comment`, `issue` |
| `add_attachment` | `attachment` (1 INSERT) | `issue` |
| `create_member` | `member` (1 INSERT), `team_membership` (N) | `workspace`, `member` (email collision) |
| `update_member` / `deactivate_member` | `member` (1 UPDATE) | `member`, `workspace` |
| `create_label` / `update_label` / `retire_label` / `restore_label` | `label` (1 INSERT / 1 UPDATE) | `team`, `label` (the ref, and the parent group when creating or when judging the `singleSelect` group), `count_uses` for `retire_label` |
| `create_state` / `update_state` | `workflow_state` (1 INSERT/UPDATE) | `team`, `workflow_state` of the team |

None of this writes `issue_fts` (the triggers of SPEC-090/010 do) nor `v_*` (they are views). The only
use case that writes `attachment` is `add_attachment`, and only INSERT: there is no UPDATE nor DELETE of
attachments in v1.

### 3.2 Invariants: where each one lives

The rule is explicit because it is the source of most duplications: **if it does not need to read,
it lives in `domain`; if it needs to read, it lives in `app` and uses the domain function for the judgment.**

| # | Invariant | Lives in | Why |
|---|---|---|---|
| I1 | Title not empty, priority 0-4, valid `due_date`, estimate scale | `domain.rules` | needs no IO |
| I2 | The state belongs to the issue's team | `domain.rules.validate_state_team` | the judge is pure; `app` reads the `state` |
| I3 | Do not close with open children | `domain.rules.validate_close` (judgment) + `app` (`count_open_children`) | the domain cannot count |
| I4 | No hierarchy cycles, no parent from another team, no tree deeper than 5 levels | `domain.rules.validate_parent` (judgment) + `app` (`ancestor_chain`, and the height of the moved subtree) | the graph is read by the repo (SPEC-020 R6, D-047) |
| I5 | Label from the correct team and not retired | `domain.rules.validate_label_scope` | the `label` is read by `app` |
| I6 | One row per edge: no self-reference, no duplicate — the symmetric pair in one canonical order (D-045) — and no edge across workspaces (D-047) | `domain.rules.validate_relation` + `validate_relation_scope` | existing relations and both `workspace_id`s are read by `app` |
| I7 | `project`/`milestone` compatible with the issue's team | **`app` only** | requires reading `project` and `project_milestone`; there is no pure rule that fits |
| I8 | `cycle` from the same team and not completed | **`app` only** | requires reading `cycle` |
| I9 | Unique `number`/`identifier` | `adapters` (SPEC-030 R2/SQL-1) | requires the write lock |
| I10 | Default state when none is specified | **`app` only** (`triage` if `triage_enabled`, else `is_default`, else `Backlog`) | requires reading the team's states |
| I11 | Rebalance when the fractional gap is exhausted | `domain.ranking.needs_rebalance/rebalance` (calculation) + `app` (decision and retry) | the group of positions is read by the repo |
| I12 | Field diff for history | **`app` only** | compares the before and after of the use case |
| I13 | A team with open issues is not archived | `domain.rules.validate_archive_team` | the count is read by `app` |
| I14 | `milestone` belongs to the issue's `project` | **`app` only** | requires reading the milestone |

## 4. Business rules

### 4.1 Invariants (R)

- **R1 — One transaction per use case.** Exactly one `with uow.write()`. If the use case
  needs two, it is redesigned or split into two commands.
- **R2 — Read inside, not before.** Every read a decision depends on happens inside the
  transaction. A `get` before the `with` and a `write` after is a race condition.
- **R3 — Mandatory history.** Every mutation of `issue` that changes a column records exactly **one** row in
  `issue_history` per column changed, with `old_value`/`new_value` **already converted to text by this
  layer** and `actor_id = actor.member_id`. `HistoryRepo.record` takes
  `Sequence[tuple[str, str | None, str | None]]` (SPEC-030 §2.4) and stores what it receives: the
  conversion is `_text` of `app/issues.py` (`_text_rows` maps it over the `changes` list), applied when the
  `changes` list is built — `datetime` →
  ISO-8601 with the offset the row stores, `float` → its decimal form (`1024.0`), `bool`/`int` → `"0"`/
  `"1"` and the decimal, `str`/`None` → unchanged. §5.2, §5.4 and §5.5 all go through it, so no flow
  hands the repo a `datetime` or a `float`. What this layer owes, in full:
  - **The stored value, not a label.** A `state_id` row carries the two ULIDs; the display name is an edge
    read model (SPEC-070 §2.3 renders `old_label`/`new_label`), because `app/` formats nothing (R14). Same
    rule for `parent_id`, `assignee_id`, `project_id`, `milestone_id` and `cycle_id`.
  - **An unchanged column produces no row** and is not written: `UNSET` never produces one, and `None`
    against a non-NULL value is a change (R4). A command where nothing changes writes no row at all.
  - **One clock per use case.** `now = uow.clock.now()` is called once and the whole batch shares that
    `created_at`; the rows of one write are ordered by `id` and are indistinguishable by timestamp
    (SPEC-030 §2.5 SQL-8).
  - **Fixed order, same batch.** `update_issue` follows the field order of §2.1 — `title`, `description`,
    `priority`, `state_id`, `assignee_id`, `project_id`, `milestone_id`, `cycle_id`, `parent_id`,
    `estimate`, `due_date`, then `branch_name` when R17 regenerates it. `move_issue` emits `state_id`,
    `board_order`, `started_at`, `completed_at`, `canceled_at`. `archive_issue`/`trash_issue`/
    `restore_issue` emit `archived_at`, `trashed`. Two runs of the same command over the same state produce
    the same rows in the same order (R16).
  - **`updated_at` is never a `field`.** It is the version stamp of the row, written once per successful
    write that changes a field of the issue (§5.2, §5.4 and the field-level writes); `archive_issue`
    stamps `archived_at` and leaves `updated_at` alone, while `trash_issue` writes `trashed` together
    with it (R12). It is not history.
  - Exception: `comment` does not generate history (the comment **is** the record) and neither does
    `resolve_comment`.
- **R4 — `UNSET` vs `None`.** In `Update*`, `UNSET` means "do not touch" and `None` means "set
  NULL". An absent field and a field at `None` are different operations and the history reflects it.
- **R5 — Default state.** Without `state`: if `team.triage_enabled` → the state of type `triage`;
  else the `is_default`; if there is none, the first `unstarted` state by `position`; if the team
  has no states, `Validation(rule='TEAM_WITHOUT_STATES')`.
- **R6 — Closing a parent (composite invariant, lives here).** A state change and an archive both execute:
  (1) `count_open_children(id)` in the same transaction, (2) the pure judgment of SPEC-020.
  - `move_issue` and `update_issue` (when they change `state_id`) call
    `rules.validate_transition(current=issue.state, target=target, open_children=n)`, which is the **only**
    composite validation of a transition: it covers the team (I2), the archived target state and the close
    with open children. `n` is `count_open_children(id)` when `target.type` is terminal and `0` otherwise —
    the count is only paid when it decides something.
  - `archive_issue` calls `rules.validate_close(WorkflowStateType.CANCELED, count_open_children(id))`
    **unconditionally**. Archiving is a terminal outcome for the parent: it leaves every listing while its
    children do not, so a single open child is `Validation(rule='CLOSE_WITH_OPEN_CHILDREN')`. The constant
    `CANCELED` is passed because `validate_close` only asks "is this target terminal" and the archive has no
    target state of its own; no second rule is written for it.
  - In either case the error leaves **nothing written**. The judgment is pure (SPEC-020), the count is a read
    (SPEC-030) and the composition belongs to this layer: `issues.set_state` of SPEC-030 validates nothing,
    it only persists the columns it receives.
- **R7 — Temporal milestones.** On entering `started`: `started_at = now` only if it was `NULL`.
  On entering `completed`: `completed_at = now`, `canceled_at = NULL`.
  On entering `canceled`: `canceled_at = now`, `completed_at = NULL`.
  On returning to an open type: `completed_at = NULL`, `canceled_at = NULL`, `started_at` is kept
  (it is a historical milestone, not the current state).
  R7 is keyed on a **change of type**: when `current.type == target.type` there is no transition,
  `rules.apply_milestones` returns `{}`, no milestone column is written and no milestone row reaches the
  history. That is what makes a repeated move to the same state idempotent.
- **R8 — Position.** `position="first"` ⇒ `between(None, first)`; `"last"` ⇒
  `between(last, None)`; `"before"` ⇒ `between(previous_to(before_id), position(before_id))`;
  `"after"` ⇒ `between(position(after_id), next_to(after_id))`. The anchor (`before_id`/`after_id`)
  must be in the same team and in the target state, otherwise `Validation(rule='POSITION_NEIGHBOR')`.
  `cmd.sort_order` (API edge shortcut, 060 `IssueMove`) is **not written as is**: it is accepted only if it is strictly
  greater than the previous neighbor's position and strictly less than the next one's; otherwise,
  `Validation(rule='POSITION_OUT_OF_ORDER')`. `rebalance=True` forces R9 before computing the position.
  The `between` calculation belongs to `domain.ranking`; this layer only reads the neighbors and decides.
  `first` and `last` are **idempotent**: when the issue is already the first (resp. last) element of the
  target column — no other element of that column has a lower (resp. higher) `board_order` — its position
  is not rewritten and no `board_order` row is produced. `before` and `after` always write, because the
  anchor is an explicit intent.
- **R9 — Rebalance (the decision lives here).** Three triggers, a single mechanism:
  1. `between` returns a gap `< 1e-6` (the float no longer distinguishes the neighbors) ⇒ **automatic**
     rebalance, without error: the scope's positions are read, `ranking.rebalance` rewrites them
     with multiples of 1024 (1024, 2048, …) in the **same** transaction and `between` is recomputed.
  2. `between` raises `RANKING_EXHAUSTED` ⇒ same rebalance and one retry.
  3. `cmd.rebalance=True` ⇒ rebalance before computing the position. It is the internal forcing
     switch of this rule; no edge sets it in v1 (SPEC-070 R9/R10, D-052).
  If after the rebalance the gap is still `< 1e-6`, or the second `between` fails again, it is
  `HifaError(code='RANKING_DEGRADED')`: a column with more than ~2²⁰ elements is not a use case, it is
  a caller bug (D-014 ⇒ 6/500). A duplicated or `NULL` position is never written.
- **R7bis — Milestones on create.** `create_issue` applies R7 with `current=None`: if the resolved state is of
  type `started`, `started_at = now`; if it is `completed`/`canceled`, the corresponding milestone. It is the
  same milestone table, not a second rule.
- **R10 — Idempotent labels, and the one replacement (REQ-F024).** A label link is a row of
  `issue_label`; the two writes of §2.2 are the only ones that touch it outside `create_issue`.
  - **Idempotent.** `add_label` of a label the issue already carries is not an error: when the issue
    carries no other label of the same `singleSelect` group it produces no write, no history row, reads
    no clock and answers `AddLabelResult(issue, None)`. The sibling set is read **without the incoming
    label** (§5.6 step 6, `l.id != label.id`), so a linked child is never its own replacement.
    `remove_label` of a link that does not exist is `NotFound(resource='label_link')`.
  - **`singleSelect` replaces.** When the incoming label has a `parent_id` and that parent is a group
    with `group_type = 'singleSelect'`, every label the issue carries with the same `parent_id` **and a
    different `id`** is **removed** in the same transaction, before the insert. The invariant is read
    over the set, not over one row: after `add_label` the issue carries at most one label of that group
    and it is the requested one. A label whose `parent_id` is `NULL`, or whose parent is a
    `multiSelect` group, replaces nothing, and a `multiSelect` group therefore keeps every child it had.
  - **The removal is visible.** `AddLabelResult.replaced` carries the label that was taken off the
    issue, or `None` when nothing was; when the row set was already inconsistent (two siblings, only
    reachable by editing the database by hand) the guard of §5.6 step 7 does not fire, every sibling
    other than the incoming label is removed, the detach rows are written and `replaced` is the first of
    them in `label.name` ASC order, because R16 forbids an order that depends on the read.
  - **History, and its order.** One row per label moved, all in the same batch and sharing the single
    `now` of the use case: the detach row first, `('label', <replaced name>, NULL)`, then the attach
    row, `('label', NULL, <incoming name>)`. `label` is the logical key SPEC-030 §2.5 already declares
    for this table, so the replacement is two rows with one `field` and no invented name. A write that
    only removes (the label was already linked) emits the detach row alone; a write that only attaches
    emits the attach row alone.
  - **The link is by ULID.** Renaming a label changes no `issue_label` row: every chip, every filter
    and every history row keeps pointing at the same label, and the history keeps the name the label
    had at the time of the write.
- **R11 — One row per edge, in the order the type declares (D-045, D-046).** The pair reaches the
  repository already normalised by `RelationType.canonical_pair`, which is the only place that order is
  decided: `blocks` is persisted **once**, `(blocker, blocked)`, because that direction is the meaning
  of the row, and the symmetric types (`related`, `similar`, `duplicate`) are persisted as
  `(min ULID, max ULID)`. `import_json` is the other writer and calls the same function before its
  `INSERT` (SPEC-080 §5.3, R25); the `UNIQUE` of SPEC-010 is the backstop behind both. `blocked_by` is
  accepted as input — `RelationType.parse` returns
  `(BLOCKS, swap=True)` and the pair is swapped before the write, on `relate` **and** on `unrelate`,
  so the alias addresses the same row it created — and it is never a stored `type`. The consequence
  the tests assert: `relate B related A` after `relate A related B` is `Conflict(RELATION_DUPLICATE)`,
  because both spellings normalise to the one triple the `UNIQUE` of SPEC-010 has.
- **R12 — Layered, reversible, and never a delete.** `archive_issue` sets `archived_at = now`;
  `trash_issue` sets `trashed = 1`; `restore_issue` clears both. None of them deletes a row, and none of
  them touches `state_id`, `board_order`, `sort_order`, the milestones, the labels, the comments, the
  relations or the attachments. A layer that is already applied is a **no-op**: the same entity is
  returned, nothing is written and no history row is produced. `restore_issue` writes one row per column it
  actually cleared, `archived_at` first and `trashed` second, and does nothing when neither was set. The
  layers do not imply each other: an archived issue can be trashed, and a trashed issue must be restored
  before it is archived (`archive_issue` rejects `ISSUE_TRASHED`). `archive_issue` stamps `archived_at`
  and leaves `updated_at` alone — the archive timestamp is the record of that layer — while `trash_issue`
  writes `trashed` together with `updated_at` (SPEC-030 §2.4). `updated_at` therefore tracks the edits of
  an issue's fields, not how deep it sits in the visibility stack.
  No use case of this layer emits `DELETE FROM issue` (D-015).
- **R13 — Actor.** `actor.member_id` is written to `issue_history.actor_id` and to `comment.author_id`
  when the command does not bring one. `actor` is never written to `issue`.
- **R14 — No formatting.** No use case prints, formats or serializes. Forbidden: `print`,
  `json.dumps`, `str.format` for output and access to `sys.stdout`.
- **R15 — Domain errors only.** `app/` raises `NotFound`, `Conflict`, `Validation`,
  `InvalidTransition` or `HifaError`; never `ValueError`, `KeyError` nor `sqlite3.Error` (SPEC-030 §6
  translates them first).
- **R16 — Determinism per command.** The same command over the same state produces the same
  result (except IDs and `now`). Sorting by `set` or by `dict` without an explicit key is forbidden.
- **R17 — `branch_name` (the formula lives here; SPEC-020 §10 **consumes** it).**
  `branch_name = f"{identifier.lower()}-{rules.slugify(title)}"` where `rules.slugify` is a pure function
  of **`app/rules.py`, owner of the formula** (SPEC-020 §10 consumes it, does not define it: delegating it there would
  make it circular) = NFKD → ASCII, lowercase, everything
  that is not `[a-z0-9]` collapsed to `-`, trimmed to **60** characters at the last `-` and without a trailing `-`. It is computed in `create_issue` (always) and in `update_issue` **only** when `title` changes
  **and** the current value is `NULL` or equal to what the formula would produce with the previous title (that is:
  nobody edited it by hand). A manual `branch_name` is never regenerated, and the change is recorded in
  `issue_history` as one more column. `identifier` is stable, so the branch does not change when the
  issue moves state.
- **R18 — Paginated reads (D-011).** `list_issues` and `list_board` are the **only** paginated
  reads. `order ∈ {manual, created, updated, priority, due}` (default `manual`), with `sort_key`
  per order and final tie-break by `issue.id`; `limit` 1-200 (default 50) is validated here and not in the
  edge; `has_more` comes from asking for `limit + 1` (never `COUNT(*)`); the cursor is
  `base64url(sort_key + "|" + id)`, opaque, and is decoded with the codec of SPEC-030 —`app/` does not do
  `base64`—; an unreadable cursor, one from another `order` or one from the other direction is
  `Validation(rule='INVALID_CURSOR')`. `NULL` goes to the end in **both** directions: `reverse` inverts
  the values and the `issue.id` tie-breaker, never the treatment of the absence (D-044), so an issue
  without a `due_date` and one with `No priority` are last in `ASC` and in `DESC` alike. The keyset
  predicate that follows from it is declared once, in SPEC-030 §2.6.1, in its two forms — an anchor
  with a value and an anchor without one, where a row comparison against `NULL` would return no row.
  `offset` does not exist in this layer: web pagination uses a cursor, and the cap 500 of D-011 is
  applied in SPEC-070 before calling. The direction of each `order`
  is the one SPEC-030 §2.6.1 declares (ASC, with `reverse` inverting key and tie-breaker together):
  this layer neither chooses it nor passes a second one. `IssuePage` carries **no total** — no use case
  counts the filtered set (REQ-N008) — and the `total_estimate` key the edges publish is a constant
  `null` added at the edge.
- **R19 — Read models without shadowing (D-019).** `IssueDetail`, `IssueListItem` and `AgendaEntry` are
  consumed as SPEC-030 declares them, including `visible` (not `is_visible`) and `is_open`; `app/` does not
  rename nor recompute those fields. `IssueRepo.positions` is invoked with `state_id` to read only the
  target column (drag & drop) and with `scope` for the backlog.
- **R20 — An archived issue is read-only until it is restored.** `update_issue`, `assign_issue`,
  `set_priority`, `set_due_date`, `move_issue`, `reorder_issue`, `add_label` and `remove_label` read
  `issue.archived_at` inside the transaction and raise `InvalidTransition(rule='ISSUE_ARCHIVED',
  field='ref')` when it is not NULL — `field` names the parameter that carried the reference (`REF` in the
  CLI, `{ref}` in the REST route, `data-identifier` in the board), the same value at every edge.
  `reorder_issue` is included because a drag inside a column is a write of the issue like any other:
  an archived row is not the source of a position either. Archiving is the layer that takes a row out
  of every listing, so a row that accepts edits while
  nobody can find it is a row whose history is written where no one reads it; the two operations that stay
  available are the ones that change the layer itself: `restore_issue` (clears the flag) and `trash_issue`
  (a deeper layer). `archive_issue` is **not** part of the rule — on an already-archived issue it is the
  no-op of R12, not an error. `rebalance_board`, `relate_issues` and `add_issues_to_cycle` are outside this rule in v1:
  they change other tables and the product has no declared semantics for them under archive yet.
  `comment_on_issue` was among them and is not any more: a comment is a write to the row, it is read
  on the page that just said the issue is parked, and a page that renders `Restore` and nothing else
  cannot also offer a composer (D-060). This rule is the **single producer of `InvalidTransition`** in the
  system (§6).
- **R21 — The detail read is complete for a render, and the issue's own model costs one connection
  (HIFA-55).** `issue_detail` returns everything a render of one issue decides from: the header, the
  team and its state, the collections `include` asked for, **the archive flags of the row**
  (`archived_at`, `trashed`) and **the team's non-archived workflow states, in `position, name`
  order** — the three fields SPEC-030 §2.6 declares on `IssueDetail`. `states` is the set and the
  order of SQL-7 row 16, the statement `TeamRepo.states` runs: `archived_at IS NULL`, ties broken by
  `name`, never the order a page happens to hold, so the state `<select>` and the team's own list
  offer the same columns in the same order. Every render of an issue — the page, the panel and the
  `422`/`409` that re-renders the refused write — is therefore served by **one** call of
  `issue_detail` over **one** connection: the edge composes the model and never opens a second read to
  learn whether the issue may be written (`archived_at`, the input R20 decides on) or which columns
  the state `<select>` offers. That connection is the issue and what the render decides **about it**,
  not the whole page: the same render also reads the sidebar's team list (SPEC-070 R23) and the
  viewer, each under its own rule, and R21 neither counts nor forbids those reads. A fact a render of
  the issue needs and this read does not carry is a defect of this read, not a reason for the edge to
  read again. **The trash is the one layer this read can be asked to look through, and the asking is a
  declared argument rather than a second read (D-059).** `include_trashed=False` — the default, and the
  value no listing, no count, no row and no card overrides — keeps statement 1's `i.trashed = 0`, so a
  trashed reference answers `NotFound` and `trashed` is `False` on every detail returned that way;
  `include_trashed=True` drops that one predicate and changes nothing else — the same statements in the
  same order, so the count below does not move — and it is the only way a returned detail can carry
  `trashed = True`. Its single consumer is SPEC-070 §2.1.1: the detail page and the panel that render the
  `Restore` control of an issue the trash layer holds, a page the dashboard already promises (§2.6.9) and
  the refusals already instruct (`ENG-13 is in the trash; restore it first`). The flag is a **visibility
  argument of the caller**, not a verdict about the trash: the trash stays out of every collection, every
  count and every listing, and `archived_at` remains the layer a default render can find set.
  The states cost one statement and nothing else: the fixed set is **12** with
  `DETAIL_INCLUDE` and **8** with an empty `include` (11 and 7 before this revision added row 16),
  independent of how many children, labels, comments or history events the issue has; a project, a
  cycle, a parent, an assignee and a creator add one each when the row carries the id they look up,
  and each relation adds one (SQL-7).

- **R22 — The label catalogue: one creation path, an editable name, a refusal to retire what is in
  use.** `create_label`, `update_label`, `retire_label` and `restore_label` are the only writes of the
  `label` table **in this layer** (`add_label` creates only under `create_if_missing`, below), and the
  seed of `hifa init` is the one other writer of that table (SPEC-100 §5.2 step 8, R11bis) — which is
  why the rule below binds it too. None of them deletes a row (D-015) and none touches `issue_label`.
  - **Resolution: one rule per kind of reference, and one refusal for a name that fits two rows of one
    step.** The three catalogue writes (`update_label`, `retire_label`, `restore_label`) and the
    catalogue read (`label_detail`) share one scope; the two issue verbs share another;
    `create_label.parent` is resolved at the level it belongs to and is **not** one of the three kinds —
    it takes no `ref`, it names a parent.
    - *Every kind reads its candidates in one step, and a step that matches more than one row refuses.*
      A **ULID** resolves with `LabelRepo.get` and never meets this refusal: it names exactly one row. A
      **name** is matched case-insensitively against the rows of the step, and **more than one row whose
      `name` matches is `Validation(rule='LABEL_AMBIGUOUS', field='ref', value=<the reference as
      typed>)`** — never a silent pick of one row, which is the failure this refusal exists for: with
      `Bug` and `bug` in one team, a resolution that took the first matching row attached the wrong label
      and answered as if nothing had happened. The refusal names the **spellings** it found in the
      exception's own **accessor mapping** — `exc.details == {"labels": ["Bug", "bug"], "rule":
      "LABEL_AMBIGUOUS", "field": "ref", "value": "bug"}`, `labels` in `name` ASC order so two runs over
      the same data print the same text — because "the name is ambiguous" without the rows it fits
      leaves the caller with nothing to type. That mapping is the domain consumer's (SPEC-020 §2.6) and
      **no edge publishes it**: the wire `details` of the envelope is **`null`** on both edges
      (SPEC-050 §2.4.5, SPEC-060 §6.3, D-062), and the names travel in `message`, which is complete on
      its own — `label bug is ambiguous: 'Bug', 'bug'`. When the colliding rows sit in **different
      levels** instead — two teams, or a team and the workspace, which only a catalogue reference can
      see — the level is what the caller has to choose between, so the message and the accessor keep
      the team keys (`exc.details["teams"]`, D-061) and no spelling is named; the message then reads
      `label bug is ambiguous: it exists in ENG, OPS`. A set that holds **both shapes**
      (a team's `Bug`, that team's `bug`, and the OPS team's `Bug`) is one refusal carrying both keys:
      `labels` and `teams`. This rule is the **only** producer of `LABEL_AMBIGUOUS`, and it is raised by
      every use case that resolves a label by name — the four catalogue references, `add_label`,
      `remove_label`, `create_issue` (whose `labels` are the `-l/--label` path of `issue create`,
      SPEC-050 §2.5) and `create_label`'s parent.
    - *Issue-scoped* (`add_label`, `remove_label`): a name resolves **in the issue's team, then in the
      workspace** (§5.6 step 4), the two steps read one at a time. A team match wins over a workspace one
      and two teams are never consulted, so the issue's team is the tie-breaker between **levels** — not
      between two rows of one level: two spellings inside the issue's team refuse, and so does a name the
      team does not carry but the workspace does, twice (`Bug` and `bug`, both `team_id IS NULL`). A team
      `bug` beside a workspace `Bug` is two labels of two levels and neither of them is ambiguous.
    - *Catalogue-scoped* (`update_label`, `retire_label`, `restore_label`, `label_detail`): a name
      resolves case-insensitively across the **workspace**, **retired rows included** —
      `LabelRepo.list(..., include_retired=True)`, no team filter. The flag is not an option here: these
      four verbs exist to act on the catalogue, and the three things they must be able to do with a
      retired row — clear `retired_at`, rename it, print it for `label show` — are invisible under the
      read default of §2.2 (`include_retired=False`), which is the *display* rule of a listing. A read
      that renders a catalogue hides retired rows; a reference that acts on one row must see them. One
      match is the label, none is `NotFound(label, key=<ref>)`, and more than one is the refusal above —
      with the spellings when the rows share a level, with the team keys when they do not. Ambiguity is
      judged over the same set the resolution reads, retired rows included, so a retired `Bug` of one
      team and a live `Bug` of another is ambiguous rather than a silent pick of the live one. Nothing
      narrows it: the ULID of a retired row comes from `hifa label list --json --all` (SPEC-050 §2.5.4).
    - *`create_label.parent`* is resolved at the label's own level — the new label's team for a team
      label, the workspace for a workspace label: a parent absent at that level, not `is_group=1`, or a
      group of the other level is `Validation(rule='LABEL_GROUP_INVALID', field='parent')` (below), and
      a parent name that fits more than one row of that level is the `LABEL_AMBIGUOUS` refusal above. Its
      `field` is `ref` on every site of that rule, `parent` being the field the **group** refusals carry.
  - **One spelling per level: `create_label` and `update_label` refuse a case variant, `restore_label`
    refuses to bring one back, and the index cannot help.** `create_label` refuses a `name` that a row
    of its own level already carries **in
    another case**, and `update_label` refuses a rename onto one: `Conflict(rule='UNIQUE_LABEL_NAME',
    field='name')`, the code the exact repeat already gets, compared case-insensitively over the rows
    with the same `workspace_id` and the same `team_id` — **retired rows included**, because
    `uq_label_team`/`uq_label_ws` count them, so a spelling freed by a retire is not free. A rename that
    changes only the row's **own** case (`Bug` → `BUG`) is allowed: the row is not a second spelling of
    itself, and refusing it would make a cosmetic fix need two steps. A case variant at **another**
    level is a second label and no conflict: a team `bug` beside a workspace `Bug` is the shape the
    resolution above is built on. **`restore_label` is the same property from the other direction**: it
    writes `retired_at = NULL`, so it puts a row back among the live ones and refuses
    `Conflict(rule='UNIQUE_LABEL_NAME', field='name')` when the label's own level already holds a
    **live** case variant — a retired `Bug` restored beside a live `bug` is exactly the pair §1's
    refusal exists for, and the write is where it must not be created. A retired sibling is not that
    pair — the refusal is about the live set a name resolves against — and a variant at another
    level is a second label, as above.
    **Why this is a rule of the use case and not of the schema.** Both partial unique indexes compare
    **binary** — the column carries no collation — so `Bug` and `bug` satisfy them both; the same rule as
    an index would be `COLLATE NOCASE` inside `uq_label_team` and `uq_label_ws`, and an applied migration
    is never rewritten (SPEC-010 R5.4, D-006: the checksum aborts it), so that is a schema migration plus
    a rebuild of every `label` table — for a refusal that one read of `LabelRepo.list` over the level
    decides, in the transaction that already holds the row. The index keeps the exact repeat and stays
    the safety net; the use case owns the spelling, and D-070 records why.
  - **Every path that writes a `label` row obeys it.** Six are the ones this corpus names:
    `create_label`, `update_label`, `restore_label` — which writes `retired_at = NULL` and is therefore a
    writer of a **live** row, refused as above when a live case variant holds the name at its level —
    `add_label`'s `create_if_missing`, which cannot write a second spelling at all because a name that
    resolves at either level is used and nothing is created (§5.6 step 4), so its `UNIQUE_LABEL_NAME`
    survives only for an insert that loses a race; `hifa init`'s seed, which is a writer of this table
    like any other and resolves its four names case-insensitively (SPEC-100 R11bis), so a workspace that
    already carries `bug` keeps `bug`, gains no `Bug`, and reports the entry as `skipped` — the seed
    declines to write and never refuses, because a database whose labels are legal must not make `init`
    fail, and skipping is also what keeps `init` idempotent and its exit set unchanged; and `hifa
    import`, which does **not** get a pass. SPEC-080 R10 used to match a name across `(workspace-wide)
    OR (target team)` and prefer the non-null `team_id`, a silent pick of one row the rule above
    forbids; it now reads the target team and then the workspace one step at a time and rejects the row
    with its own `ambiguous_label` verdict when a step carries two spellings (SPEC-080 §4.2 R10, §6.2).
  - **`create_label`.** `name` must have non-blank content after trimming, else
    `Validation(rule='LABEL_NAME_EMPTY', field='name')`. `color` is `'#6B6F76'` when the command brings
    `None`, and is validated against `#RRGGBB` (`COLOR_FORMAT`) either way. `description` is stored as
    `NULL` when it is `None` or empty. `team` resolves like every other team reference
    (`NotFound(team)`) and an archived team is `Validation(TEAM_ARCHIVED)`; `team=None` is a workspace
    label, so `label add` without `--team` creates one (REQ-F024). A group (`is_group=True`) carries
    `group_type` and no parent; a child carries `parent`, resolved at its own level — `parent.team_id =
    cmd.team` for a team label, `parent.team_id IS NULL` for a workspace one — and that parent must be
    an existing `is_group=1` label there; a parent that exists only at the other level or in another
    team is `Validation(rule='LABEL_GROUP_INVALID', field='parent')`, and a group without a
    `group_type` is the same code with `field='group_type'`. A repeated
    `(workspace_id, team_id, name)` — or a second **spelling** of it, the bullet above — is
    `Conflict(rule='UNIQUE_LABEL_NAME', field='name')`, which is the condition `LabelRepo.insert` reports
    as `DUPLICATE_LABEL` (SPEC-030 §2.4): the use case translates it, because §6 is the vocabulary the
    edges map.
  - **`update_label`** changes `name`, `color` and `description` and nothing else. `team_id`,
    `parent_id`, `is_group`, `group_type` and `retired_at` are not editable in v1: moving a label
    between levels or re-parenting it has no use case and no verb. An empty `name` is
    `LABEL_NAME_EMPTY`, a `color` outside `#RRGGBB` is `COLOR_FORMAT`, and the uniqueness of the new
    name is judged at the label's own level, case-insensitively and over every row of that level except
    the one being renamed (`UNIQUE_LABEL_NAME`; the partial index of D-010 decides which one applies, and
    the case variant is the use case's, as above). A retired label may be renamed and recolored — the
    row is the record and the fix is worth having — and `retired_at` is not touched by this command.
    `UNSET` leaves a field as it is, `None` clears `description`, and a command that changes nothing
    writes nothing and returns the label unchanged.
  - **`retire_label`** writes `retired_at = now` and no other column. An already retired label is
    `Conflict(rule='LABEL_RETIRED')`, decided before the usage count is paid. A label **in use** is
    `Conflict(rule='LABEL_IN_USE')`, and in use means `LabelRepo.count_uses(label_id) > 0`: at least
    one `issue_label` row, whatever layer the issue is in. The trash and the archive are counted on
    purpose — a restored issue comes back with a chip, and a label retired under it is a chip nothing
    can re-attach — so the rule is the stricter of the two readings and the one a single declared read
    can decide (D-061).
  - **`restore_label`** writes `retired_at = NULL` and no other column. A label that is not retired is
    `Conflict(rule='LABEL_NOT_RETIRED')` — the same shape as the double retire, not a silent no-op,
    because the family's layer already answers a repeated change with exit 4 — and a label whose own
    level holds a **live** case variant is `Conflict(rule='UNIQUE_LABEL_NAME', field='name')` instead of
    a restore that recreates the pair of §1 (above). It is the undo SPEC-050 §2.5.4 publishes as `label
    archive --undo`, and it is the only way back.
  - **Retiring a group retires the group only.** Its children keep their own `retired_at` and stay
    attachable: SPEC-020 R8 judges the label itself, `group_type` is still readable on the retired
    group, and the replacement of R10 keeps working for its children.
  - **`create_if_missing` of `add_label` is the one creation that is not `create_label`.** When the
    name resolves at neither level, the label is created in the **issue's team** — not the workspace —
    with `is_group=0`, `group_type=NULL`, `parent_id=NULL`, `description=NULL` and the command's
    `color`, in the same transaction as the link. A name that resolves at either level is used and
    nothing is created. It is what `hifa issue label --create` publishes (SPEC-050 §2.5.3) and it is
    why `CreateLabel` is still the only path to a group, a workspace label or a description
    (REQ-F040-26).

- **R23 — One team resolution per entry (HIFA-17).** Within one HTTP entry the team reference is
  resolved **once**, and every read the entry composes afterwards uses the resolution it already
  holds. The entry resolves with `require_team` — the `404` and the navigation both need the entity
  — and passes the answer as `resolved` to each read it calls next; the four that accept it are
  `resolve_filters`, `list_issues`, `list_board` and `board_counts`, the set an entry of the
  dashboard composes after that first call (§2.2). A read that receives `resolved` uses
  `resolved.id` and issues no `team_by_ref`; the guard is the pure comparison
  `resolved.id == team or identifier.normalize_key(resolved.key) ==
  identifier.normalize_key(team)` — the `strip()` and the fold SPEC-020 §2.3 defines, the same pair
  `team_by_ref` applies to the reference it resolves, so a reference with surrounding spaces and a
  stored key in another case still match — and a `resolved` that names another team is ignored
  rather than trusted: the read resolves `team` again and answers the slow, correct page of the
  team it was asked for, never the fast page of the wrong one.
  - **The entries this binds.** `GET /{team}/board`, `GET /{team}/list`, the
    `GET /_/issues?view=list&team={team}` fragment that SPEC-070 R26's poller reloads on every
    refresh — the three compositions SPEC-070 §2.1.4 and §5.1 publish (D-082) — `GET
    /{team}/issue/{identifier}`, and `hifa issue list --team {team}`, whose one read carries its own
    resolution. Before the change each of the three compositions paid four `team_by_ref` calls,
    `require_team` included, and the fragment, which shares `list_page`'s pipeline, paid the same
    four; after it, one.
  - **Why the entry and not the read below it.** `Database` (SPEC-030 §2.1) holds no pool and no
    connection: it is the app's object, not the request's, and every concurrent request shares it. A
    memo of the last team on it would answer a later request with an earlier one's team — the exact
    failure a request-scoped object exists to prevent — so there is nowhere under the entry to
    remember a resolution, and the only correct home for a fact that lives as long as one entry is
    the stack of the function that serves it.
  - **Measured, not assumed.** `scripts/count_team_by_ref.py` — the probe of §9, run as
    `` python scripts/count_team_by_ref.py --issues 140 `` over a
    140-issue database seeded by the CLI — wraps `reads.team_by_ref` in a counter and prints one
    line per entry: `GET /HIFA/board`, `GET /HIFA/board?assignee=mo`, `GET /HIFA/list` and
    `GET /_/issues?view=list&team=HIFA` call it **four** times each — `require_team`,
    `resolve_filters`, the listing or board read and `board_counts`, each opening its own
    `ro_connection` — while `GET /HIFA/issue/HIFA-1` calls it **once** and `hifa issue list --team
    HIFA` **once**. The defect is the composition of the two pages and the fragment, not the reads:
    every read resolves a reference it cannot know is already resolved. After the change all three
    answer **1** and the other two do not move. REQ-F040-39 and the §7 scenario are the executable
    form of this rule.
  - **What it does not buy.** Not fewer connections: each read keeps its own `ro_connection`, and
    collapsing them would need a request-scoped connection object, which is the cache A8 forbids and
    is not what this parameter is. Not a re-validation: the reads do not check that the team still
    exists, so the entry's resolution is the only existence check of the page. Not a new call shape:
    the parameter is optional, so a caller that passes nothing keeps the old behaviour and the
    contract of §2 does not grow a second form.

### 4.2 Functional requirements (REQ-F)

| ID | Requirement |
|---|---|
| **REQ-F040-01** | `create_issue` writes `issue` + `issue_label` + `issue_history` in a single transaction; if the history fails, the issue does not remain |
| **REQ-F040-02** | `create_issue` resolves the default state according to R5 and uses it when `cmd.state is None` |
| **REQ-F040-03** | `create_issue` validates team, state, labels, parent, project, milestone and cycle **before** inserting and writes nothing if any of them fails |
| **REQ-F040-04** | `update_issue` writes exactly one history row per column actually changed, in the fixed order of R3, all sharing the single `now` of the use case; it respects `UNSET` vs `None`; a command where no column changes writes no row, does not touch `updated_at` and returns the issue unchanged |
| **REQ-F040-05** | `move_issue` applies R7 (milestones) and records `state_id` in the history as the old and the new ULID, plus `board_order` and each milestone column that changed; a move inside the same state records no `state_id` row and no milestone row |
| **REQ-F040-06** | `move_issue` computes the position with `ranking.between` for `first`/`last`/`before`/`after` and validates the neighbor |
| **REQ-F040-07** | `move_issue` toward a terminal state with open children raises `Validation(rule='CLOSE_WITH_OPEN_CHILDREN')` and does not modify the issue |
| **REQ-F040-08** | `reorder_issue` uses `between`; on `RANKING_EXHAUSTED` it rebalances the scope and retries once |
| **REQ-F040-09** | `add_label` validates scope with `rules.validate_label_scope` (retired, team) and is idempotent on add; `remove_label` calls no scope rule, because a retired label has to stay detachable; both write one history row per label moved and refuse a trashed issue with `Validation(rule='ISSUE_TRASHED')` and an archived one with `InvalidTransition(rule='ISSUE_ARCHIVED')` before anything is written; a name that resolves nowhere is `Validation(rule='LABEL_NOT_FOUND')` on `add_label` (exit 2) and `NotFound(resource='label')` on `remove_label` (exit 3) |
| **REQ-F040-10** | `relate_issues` normalizes `blocked_by` to inverted `blocks` and stores every symmetric type in the canonical order (D-045), so the reversed pair of an existing edge is `Conflict(RELATION_DUPLICATE)` and one row answers both ends; rejects a self-relation and an edge across workspaces (D-047) |
| **REQ-F040-11** | `unrelate_issues` deletes the relation and writes history; if it does not exist, `NotFound(resource='relation')` |
| **REQ-F040-12** | `comment_on_issue` validates `body`, requires `parent_id` to be a comment of the same issue and sets `author_id` from the actor |
| **REQ-F040-13** | `resolve_comment` sets `resolved_at` only once (idempotent) and returns the comment |
| **REQ-F040-14** | `create_team` creates the workspace if missing, inserts the team and its 7 default states, all in one transaction |
| **REQ-F040-15** | `archive_team` rejects with `Validation(rule='TEAM_HAS_OPEN_ISSUES')` if there are open issues |
| **REQ-F040-16** | `create_project`/`update_project`/`archive_project` write only `project` and validate `team` and the date range |
| **REQ-F040-17** | `add_milestone` requires the project to exist and validates `target_date`; the name is unique per project |
| **REQ-F040-18** | `create_cycle` computes `number = MAX+1`, derives `ends_at` from `duration_weeks` if needed and requires `ends_at > starts_at` |
| **REQ-F040-19** | `complete_cycle` sets `completed_at` once; `add_issues_to_cycle` rejects completed cycles and cycles from another team |
| **REQ-F040-20** | `archive_issue`/`trash_issue`/`restore_issue` are UPDATEs (SPEC-030 REQ-F030-21) and write history |
| **REQ-F040-21** | `actor.member_id` reaches `issue_history.actor_id` and `comment.author_id`; an `Actor` without a member leaves `NULL` |
| **REQ-F040-22** | Every `app/` error is a subclass of `HifaError` with a stable `code`; no `sqlite3.Error` nor `ValueError` escapes |
| **REQ-F040-23** | No use case prints nor serializes: there is no `print`, `sys.stdout`, `json.dumps` in `src/hifa/app/` |
| **REQ-F040-24** | `issue_detail`/`list_issues`/`list_board`/`agenda` resolve the team by ULID or key and do not open a write transaction |
| **REQ-F040-25** | `create_member`/`update_member`/`deactivate_member` write only `member` (plus `team_membership` on create) and map the duplicate email to `Conflict(rule='UNIQUE_MEMBER_EMAIL')`, not to `sqlite3.IntegrityError` |
| **REQ-F040-26** | `create_label`/`update_label`/`retire_label`/`restore_label` and `create_state`/`update_state` validate scope (team, parent group, state type) and are the only creation paths: `add_label` creates a label only under `create_if_missing=True`, and then only a team label of the issue's team (R22) |
| **REQ-F040-27** | `add_attachment` validates the URL scheme (`http`/`https`/`file`) and serializes `metadata` as JSON; there is no use case for deleting attachments (D-015) |
| **REQ-F040-28** | `update_comment` changes `body` and `edited_at`, does not touch `resolved_at` nor `parent_id`, and does **not** write `issue_history` (R3); an empty body is `Validation(rule='BODY_EMPTY')`. `comment` has no soft delete in SPEC-010, so there is no "deleted comment" case to reject |
| **REQ-F040-29** | `list_issues` returns `IssuePage` with `has_more` computed by `limit + 1` and an opaque `next_cursor`; with `limit=200` and 10,000 issues it executes no `COUNT(*)` nor `OFFSET` |
| **REQ-F040-30** | `branch_name` is computed with R17 in `create_issue` and is regenerated only if the title changes and the previous value was derived; a manual `branch_name` survives any edit |
| **REQ-F040-31** | `update_issue` resolves and validates every reference it writes — `state`, `assignee_id`, `project_id`, `milestone_id`, `cycle_id`, `parent` — inside the transaction, in the order of §5.4, and writes nothing if any of them fails; the errors are those of `create_issue` (`I2`, `I5`, `I7`, `I8`, `I4`) |
| **REQ-F040-32** | `update_issue` with `state` set behaves as `move_issue` with `position="last"` for the state axis: same `validate_transition`, same R7 milestones, and the issue is appended to the target column so that no two issues of one column share a `board_order`; `state_id` and `board_order` are both recorded |
| **REQ-F040-33** | `archive_issue` refuses a parent with open children with `Validation(rule='CLOSE_WITH_OPEN_CHILDREN')`, is a no-op when the issue is already archived, and `restore_issue` clears `archived_at` and/or `trashed` writing one row per column cleared |
| **REQ-F040-34** | `update_issue`, `move_issue`, `reorder_issue` and the field-level writes reject an issue with `archived_at` not null with `InvalidTransition(rule='ISSUE_ARCHIVED', field='ref')` (R20); `archive_issue`, `trash_issue` and `restore_issue` do not |
| **REQ-F040-35** | A comment thread stops at three: `comment_on_issue` refuses the reply that would sit deeper with `Validation(rule='COMMENT_DEPTH_EXCEEDED', field='parent_id')` and inserts nothing, and the reply that lands at depth 3 is stored | 2 scenarios, one at the boundary and one past it |
| **REQ-F040-36** | `comment_on_issue` refuses a trashed issue with `Validation(rule='ISSUE_TRASHED')` and an archived one with `InvalidTransition(rule='ISSUE_ARCHIVED')`, both before a parent is read, and writes no row either way | 2 scenarios, one per layer |
| **REQ-F040-37** | `add_label` returns `AddLabelResult(issue, replaced)`; a label of a `singleSelect` group replaces every sibling the issue carries, in the same transaction and before the insert, and the removal is recorded as its own `('label', <replaced name>, NULL)` row before the attach row; a `multiSelect` group and a label outside any group replace nothing | 3 scenarios: one replacement, one group that must not replace, one no-op |
| **REQ-F040-38** | `update_label` changes `name`, `color` and `description` only and judges the new name's uniqueness at the label's own level — case-insensitively, over every row of that level except its own, retired rows included; `create_label` refuses a **second spelling** of a name its level already carries (`Conflict(rule='UNIQUE_LABEL_NAME', field='name')`) and so does a rename onto one, while a rename that changes only the row's own case is allowed and a case variant at another level is a second label; `retire_label` refuses a label with any `issue_label` row (`Conflict(rule='LABEL_IN_USE')`) and an already retired one (`Conflict(rule='LABEL_RETIRED')`); `restore_label` clears `retired_at` and refuses a label that is not retired (`Conflict(rule='LABEL_NOT_RETIRED')`), and refuses to put a row back beside a **live case variant** at its level (`Conflict(rule='UNIQUE_LABEL_NAME', field='name')`) because that would recreate the pair the name rule forbids; a name that fits **more than one row of one scope step** is `Validation(rule='LABEL_AMBIGUOUS', field='ref')` on **every** reference that resolves a label by name — the four catalogue-scoped ones (`update_label`, `retire_label`, `restore_label`, `label_detail`), `add_label`, `remove_label`, `create_issue` (`issue create -l`) and `create_label`'s parent — with the spellings in `message` and in the exception's `exc.details` (`labels`) when the rows share a level and the team keys (`teams`) when they do not, while the wire `details` stays `null`; and a **ULID** never reaching that rule; those four resolve a **name** with `LabelRepo.list(..., include_retired=True)`, retired rows included, so `restore_label`, a repeated `retire_label` and the rename of a retired label are reachable by name instead of answering `NotFound` | 10 scenarios: the rename, `LABEL_IN_USE`, `LABEL_RETIRED`, the undo with `LABEL_NOT_RETIRED`, `LABEL_AMBIGUOUS` across two teams, the rename of a retired row resolved by name, two spellings of one name inside one team refused by three verbs, the case-variant refusal of create and rename, a case variant at another level read as a second label, and the restore that refuses to bring one back |
| **REQ-F040-39** | **A team is resolved once per entry** (R23): `list_issues`, `list_board`, `board_counts` and `resolve_filters` take a keyword-only, defaulted `resolved: Team \| None`, and a read that receives a value naming the same team (`resolved.id == team` or `identifier.normalize_key(resolved.key) == identifier.normalize_key(team)`) issues no `team_by_ref` at all — no statement, no `NotFound(team)` — while a value naming another team, and the default `None`, fall back to resolving `team` as before and answer the team that was asked for, slower and correct; so a dashboard entry that resolves through `require_team` answers its `404` and renders its page with **one** resolution whatever the number of reads it composes | 3 entries measured, `GET /{team}/board`, `GET /{team}/list` and the `GET /_/issues?view=list` fragment, four calls each before the change and one after; `scripts/count_team_by_ref.py` prints the numbers and the §7 scenario asserts them |

### 4.3 Non-functional requirements (REQ-N)

- **REQ-N040-01** — Full `create_issue` (resolve team + state + insert + labels + history) in
  **< 5 ms p95** on a database with 10,000 issues.
- **REQ-N040-02** — `move_issue` in **< 3 ms p95** (includes counting open children).
- **REQ-N040-03** — `update_issue` with 5 changed fields executes **≤ 6 statements** (1 read of the
  issue, 1 UPDATE, 1 history `executemany` and at most 3 reference reads).
- **REQ-N040-04** — No use case opens more than **1** write transaction; verified with the connection's
  `set_trace_callback` counting openings.

## 5. Flow

Six flows are normative because the three edges depend on their exact order: creation (§5.1), movement
with fractional reordering (§5.2), keyset listing (§5.3), the field diff of an edit (§5.4), the layered
archive axis (§5.5) and the label link with its `singleSelect` replacement (§5.6). The remaining use
cases follow the same pattern (read → validate with `rules` → write → history → commit).

### 5.1 `create_issue` — step by step

```
 1. cmd already validated by its __post_init__ (normalized types; title not yet validated).
 2. with uow.write() as tx:                       # a single write transaction
 3.     ws = tx.teams.workspace()                    # 030 §2.4: single row of `workspace`
                                                     -> None => HifaError(code='NO_WORKSPACE')
        team = tx.teams.get_by_key(ws.id, cmd.team) or tx.teams.get(cmd.team)
        -> None => NotFound(resource='team', key=cmd.team)
        -> team.archived_at != None => Validation(rule='TEAM_ARCHIVED')
 4.     title = rules.validate_title(cmd.title)            # R1 of SPEC-020
 5.     priority = rules.validate_priority(cmd.priority)
 6.     due = rules.validate_due_date(cmd.due_date)
 7.     state = <R5: triage | is_default | first unstarted>
        rules.validate_state_team(team.id, state)          # defense in depth
 8.     estimate = rules.validate_estimate(cmd.estimate, team.issue_estimation_type)
 9.     parent = tx.issues.get_by_identifier(cmd.parent) or tx.issues.get(cmd.parent) if given
        rules.validate_parent(child_id=<new id>, child_team_id=team.id,
                              parent=parent, ancestors=tx.issues.ancestor_chain(parent.id),
                              subtree_height=0)     # the new issue has no children yet (R6, D-047)
10.     for each label: by ULID, else the name resolved in the issue's team and then in the workspace,
        one level at a time and case-insensitively (§5.6 step 4, R22)
          -> more than one row of one level => Validation(rule='LABEL_AMBIGUOUS', field='ref')
          -> none at either level            => Validation(rule='LABEL_NOT_FOUND')
        rules.validate_label_scope(team.id, label)          # includes label.retired_at
11.     project / milestone / cycle: same matrix as §3.1 (PROJECT_TEAM_MISMATCH,
        MILESTONE_PROJECT_MISMATCH, CYCLE_TEAM_MISMATCH, CYCLE_COMPLETED)
12.     number = tx.issues.next_number(team.id)             # SQL-1, under the lock; retries UNIQUE
13.     now = uow.clock.now(); new_id = uow.idgen.new()
        identifier = identifier.format(team.key, number)
        branch = rules.branch_name(identifier, title)       # R17
        backlog_positions = tx.issues.positions(team_id=team.id, scope="backlog")
        board_positions   = (tx.issues.positions(team_id=team.id, scope="board",
                                                 state_id=state.id) if board else backlog)
        issue = Issue(id=new_id, workspace_id=team.workspace_id, team_id=team.id,
                      number=number, identifier=identifier, title=title, description=cmd.description,
                      priority=priority, estimate=estimate, due_date=due, state_id=state.id,
                      assignee_id=cmd.assignee_id, creator_id=cmd.creator_id or actor.member_id,
                      project_id=..., milestone_id=..., cycle_id=..., parent_id=...,
                      sort_order=(cmd.sort_order if cmd.sort_order is not None
                                  else ranking.last(backlog_positions)),
                      board_order=(cmd.board_order if cmd.board_order is not None
                                  else ranking.last(board_positions)),
                      sub_issue_sort_order=ranking.last(parent positions) if parent,
                      branch_name=branch,
                      milestones per R7bis, created_at=now, updated_at=now)
14.     saved = tx.issues.insert(issue)                     # RETURNING *
15.     tx.issues.set_labels(saved.id, [l.id for l in labels])
16.     tx.history.record(saved.id, [("created", None, None)], actor_id=actor.member_id, now=now)
    # the value is NULL: the row says the issue was created and the identifier is the issue's identity,
    # which every rendering already has (SPEC-030 §2.4, migration 004 of SPEC-010 §3.7, D-074)
    # COMMIT on leaving the with; any exception up to here => total ROLLBACK
17. return saved
```

Details that are not obvious and are part of the contract:

- `idgen.new()` is called **once** per issue; the `number` does not come from the idgen.
- `sub_issue_sort_order` is computed only if there is a `parent_id`; otherwise it stays at its default `0`.
- Step 10 resolves a name **exactly as §5.6 step 4 does** — one level at a time, case-insensitively, and
  refusing a level that answers with more than one row — because `issue create -l` and `issue label` are
  two paths to one rule: `add_label` and `create_issue` share the resolution and the refusal
  (SPEC-050 §2.5, D-070). A creation whose label name is ambiguous writes nothing at all, since step 10
  runs before the first INSERT.
- Step 3 tolerates `cmd.team` being a ULID or a key: key is tried first and then id (never the other way around, because
  a key is never a valid ULID).
- If `cmd.labels` brings duplicates, they are deduplicated preserving the order before step 15 (the
  `INSERT OR IGNORE` does not fail, but the history and the label count would be incorrect).
- `assignee_id` is validated against `member.is_active` (step 11): an inactive member is
  `Validation(rule='MEMBER_INACTIVE')`, not a broken FK.
- The resolved state is read **inside** the transaction: two concurrent creations in the same team cannot
  compute the same `number` (serialized by the write lock + `UNIQUE(team_id, number)`).

### 5.2 `move_issue` — step by step (fractional position + edge payloads)

Payload that each edge builds, translated into the single command:

| Edge | Request | `MoveIssue` |
|---|---|---|
| CLI `issue move` | `--before ENG-2` / `--after ENG-2` / neither | `position="before"\|"after"\|"last"` + `before_id`/`after_id` (SPEC-050 §2.5.3) |
| API `POST /issues/{ref}/move` | `{state, after?, before?, sort_order?}` (060 `IssueMove`) | `target_state=state`, `position="after"/"before"` according to the anchor, `sort_order` as is |
| Web `POST …/move` | `{state_id, before, after}` (070 R9/R10) | `target_state=state_id`, `position="before"/"after"` according to the single anchor sent with `before_id`/`after_id`, and `"last"` when the client sends **neither** anchor (SPEC-050 §2.5.3, `MoveIssue.position` default); the client sends no position and no `rebalance`, which stays the internal switch of R9 (D-052) |

`before_id` and `after_id` are **reference anchors** (`ENG-123` or ULID), never indexes nor
numeric positions: the client does not send the whole column (070 R9) and the server does not trust a
`sort_order` without neighbors to validate it against.

```
 1. with uow.write() as tx:
 2.     issue = tx.issues.require(cmd.issue)         # ULID or ENG-123; NotFound if missing
        issue.trashed                  => Validation(rule='ISSUE_TRASHED')
        issue.archived_at is not None  => InvalidTransition(rule='ISSUE_ARCHIVED')    # R20
 3.     current = tx.teams.get_state(issue.state_id)     # the source state, for R6 and R7
 4.     target = cmd.target_state  and (tx.teams.get_state_by_name(issue.team_id, cmd.target_state)
                                       or tx.teams.get_state(cmd.target_state))
        target is None and cmd.target_state is not None
                => NotFound(resource='state', key=cmd.target_state)
        target is None and cmd.target_state is None => target = current (reorder only)
 5.     open_children = tx.issues.count_open_children(issue.id) if target.type.is_terminal else 0
        rules.validate_transition(current, target, open_children)      # R6
                -> Validation(STATE_TEAM_MISMATCH | STATE_ARCHIVED | CLOSE_WITH_OPEN_CHILDREN)
                # nothing is written
 6.     column = tx.issues.positions(team_id=issue.team_id, scope="board", state_id=target.id)
        # positions sorted by board_order; the issue itself is excluded from the computation
        if cmd.rebalance or (cmd.sort_order is None and ranking.needs_rebalance(column)):
            column = _rebalance_column(tx, issue.team_id, target.id)      # R9, same transaction
 7.     according to cmd.position (R8); `first`/`last` are idempotent only in the target column:
          first  -> None if the issue already lives in the target column and is its first (R8)
                    else between(None, column[0].board_order) if column else ranking.last([])
          last   -> None if the issue already lives in the target column and is its last (R8)
                    else between(column[-1].board_order, None) if column else ranking.last([])
          before -> neighbor = require(before_id); neighbor.state_id == target.id or POSITION_NEIGHBOR
                    between(previous_to(neighbor), neighbor.board_order)
          after  -> neighbor = require(after_id);  neighbor.state_id == target.id or POSITION_NEIGHBOR
                    between(neighbor.board_order, next_to(neighbor))
        # `column` excludes the issue itself, so the column of a single issue is empty and `first`/`last`
        # on it give ranking.last([]) == 1024.0 (§5.1 step 13 uses the same value). `None` has a single
        # source: R8 idempotency, which applies only when the issue already lives in the target column
        # (target.id == issue.state_id) and is already its first (resp. last) element — nothing is written.
        # In a column where the issue does not live, `last` always appends.
 8.     if cmd.sort_order is not None:      # API edge shortcut (060 IssueMove): validated, not trusted (R8)
            prev, nxt = neighbors_of(column, cmd.sort_order)
            not (prev.board_order < cmd.sort_order < nxt.board_order)
                    => Validation(rule='POSITION_OUT_OF_ORDER')
            new_pos = cmd.sort_order
        else:
            new_pos = between(...)                       # step 7; None means "it is already there"
        if new_pos is not None and (new_pos - lo < 1e-6 or hi - new_pos < 1e-6):   # float gap exhausted
            column = _rebalance_column(tx, issue.team_id, target.id); recompute new_pos (once)
            if the gap is still < 1e-6 => HifaError(code='RANKING_DEGRADED')   # 6/500
 9.     now = uow.clock.now()
        milestones = rules.apply_milestones(current=current.type, target=target.type, issue=issue, now=now)
        # R7: same type => {} => no milestone column and no milestone row
        if target.id != issue.state_id:
            moved = tx.issues.set_state(issue.id, target.id, now=now)   # 030 §2.4: state_id + updated_at
            if milestones:
                moved = tx.issues.update(replace(moved, **milestones))
        else:
            moved = issue                                  # reorder only: no transition, no set_state
        if new_pos is not None:
            tx.issues.set_positions(issue.id, board_order=new_pos, now=now)
            moved = replace(moved, board_order=new_pos)   # set_positions returns None: the answer carries the new position
10.     changes = _text_rows(                              # R3: values converted to text before record
                ([("state_id", issue.state_id, target.id)] if target.id != issue.state_id else [])
                + ([("board_order", issue.board_order, new_pos)]
                   if new_pos is not None and new_pos != issue.board_order else [])
                + [(column, getattr(issue, column), value) for column, value in milestones.items()
                   if getattr(issue, column) != value])
        if changes:                                        # R3: nothing changed => no row at all
            tx.history.record(issue.id, changes, actor_id=actor.member_id, now=now)
11. return moved      # COMMIT on exit; the row as written, `board_order` included
```

Flow invariants:

- Steps 2-10 are **a single** transaction. Two concurrent `move_issue` calls on the same issue are
  serialized by the UoW write lock: the second reads the already updated `state_id` and its history
  records the real transition, not an invented one.
- A target state of another team is `Validation(STATE_TEAM_MISMATCH)` and an archived target state is
  `Validation(STATE_ARCHIVED)`: both are decided at step 5, before any position is read, and neither writes
  a column. They are `Validation` and not `InvalidTransition` because they break a composite FK of the schema
  (SPEC-010 R4) and a pure rule of SPEC-020 §2.5, not a transition of a state machine.
- `_rebalance_column` is a private function of `issues.py`: it reads the column, calls
  `ranking.rebalance(len)` and rewrites `board_order` with multiples of 1024 in the same transaction.
  It does not open its own transaction nor is it called from another module (`rebalance_board` is its public
  use case, for the web edge).
- The rebalance is **not** a visible error: if the gap was exhausted, the user sees the issue where they
  dropped it. It is only an error if after rebalancing there is still no gap (`RANKING_DEGRADED`, bug).
- Milestones are applied **after** validating the close and **before** writing: a rejected `move`
  does not leave a half-written `completed_at`.
- The returned `Issue` is the row **after** every write of step 9. `set_positions` returns `None`, so
  the new `board_order` is carried on the value that is returned (`replace(moved, board_order=new_pos)`):
  the answer a `--json` edge prints already has the new position and no edge re-reads it.

### 5.3 `list_issues` — keyset with opaque cursor (D-011)

```
 1. f = filters                       # ListFilters from SPEC-030 §2.6: limit, cursor, order, include_archived
    limit = f.limit or 50; 1 <= limit <= 200 otherwise => Validation(rule='LIMIT_RANGE')
    order = f.order or "manual"; order not in {manual,created,updated,priority,due}
            => Validation(rule='ORDER_INVALID')
 2. conn = db.ro_connection()                      # read-only connection, no BEGIN IMMEDIATE;
                                                   # the port takes the database, not a unit of work
    team_id = f.team_id
    ws_id = reads.workspace_id(conn)                 # 030 §2.4
    if team_id is not a 26-char ULID: team = reads.team_by_key(conn, ws_id, team_id)
            -> None => NotFound(resource='team', key=team_id); team_id = team.id
 3. dir = "desc" if f.reverse else "asc"           # the direction is 030 §2.6.1's, not this layer's;
                                                   # lowercase is the token's form (030 §2.6.2); the
                                                   # uppercase SQL keyword belongs to the adapter
 4. if f.cursor:
        (sort_key, last_id) = keyset.decode_cursor(f.cursor)   # base64url(order:dir|id), SPEC-030 §2.6.2
        sort_key != f"{order}:{dir}" => Validation(rule='INVALID_CURSOR')
        # exact string match against the canonical token: same order and same lowercase direction,
        # which is what the adapter encoded in 030 §2.6.2
        # the anchor must belong to the resolved team: reads.list_view raises INVALID_CURSOR when
        # `SELECT <SORT_KEYS[order]> FROM v_issue WHERE id = last_id AND team_id = :team_id` is empty
 5. page = reads.list_view(conn, ListFilters(team_id=team_id, <every other filter of f,
                                                     unchanged>, order=order, reverse=f.reverse,
                                                     cursor=f.cursor, limit=limit))
        # exact signature from 030 §2.6: list_view(conn, filters: ListFilters) -> IssuePage
        # q is a title filter inside ListFilters (D-025): LIKE '%term%' over title, ESCAPE
        # the adapter asks for limit + 1 itself; the caller passes the user's limit, never limit + 1
        # SQL-4: ORDER BY (<sort_key> IS NULL) ASC, <sort_key> <dir>, i.id <dir>   (D-044, 030 §2.6.1)
        # WHERE the keyset predicate of 030 §2.6.1, in one of its two forms: an anchor with a value
        #   (every absent row, or a later value, or the same value with a later id) or an anchor
        #   without one (key IS NULL AND i.id <dir> cursor_id). Never a tuple comparison against a
        #   NULL anchor — it returns no row — and never OFFSET.
 6. return page                       # items trimmed to limit, has_more by limit + 1, next_cursor
                                     # already encoded by the adapter (030 §2.6.2)
```

Flow rules:

- **The filter travels as one object and this layer does not reinterpret it.** `list_issues` forwards
  every family of `ListFilters` untouched (state, state type, priority, assignee, labels, project,
  cycle, parent, `q`, visibility); the OR inside the state/state-type/priority families and the AND of
  `label_ids` are decided in SPEC-030 §2.6, and folding or splitting a family here would give the CLI,
  the API and the dashboard three different meanings for the same flag.
- The cursor is **opaque**: the edge transports it as a string and does not interpret it; `app/` does not do
  `base64` (the codec belongs to SPEC-030) and never returns the `sort_key` in clear.
- `limit + 1` is requested by the adapter and trimmed there: `has_more` costs no `COUNT(*)` (D-011), and
  this layer passes the user's `limit` — asking for `limit + 1` here would make `limit=200` fail the
  1-200 range of `ListFilters`.
- The order is **total** (`sort_key`, `id`, same direction): without the `id` tie-break, two issues with
  the same priority can repeat or be lost between pages. It is total across the rows without a value
  for the same reason — `(<sort_key> IS NULL) ASC` puts them last in both directions and `id` orders
  them among themselves (D-044) — so the page boundary does not depend on which section it falls in.
- `order="manual"` uses `sort_order` (backlog) —the same column as `reorder_issue`—, not
  `board_order`: the listing and the board are two different orders of the same data.
- `q` is a **title filter, not search**: workspace search is SPEC-090 / `search_issues` (D-025).
  `ListFilters.q` is passed through untouched to `reads.list_view`, which translates it to a
  `LIKE '%term%'` over `title` with the term's `%`/`_`/`\` escaped; this layer neither reinterprets it
  nor rejects it. The search grammar (`field:value`, negation, ranking) never enters this path.
- **Nothing is counted.** `IssuePage` has `items`, `next_cursor` and `has_more` and no total (SPEC-030
  §2.6): no use case runs `COUNT(*)` over the filtered set, and the `total_estimate` key that the edges
  publish is a constant `null` they add themselves (REQ-N008).
- **The cursor is positional, and it is bound to its ordering.** Page 2 sees the rows that sort after
  the anchor; an issue created or closed in between changes the pages, not the validity of the cursor.
  A cursor whose `sort_key` names another `order` or the other direction is `INVALID_CURSOR`, never a
  silent restart at the first page, and so is one whose anchor no longer exists in the team.
- `list_board` reuses the same pipeline per column (`state_id`) and the same `has_more` per group.

### 5.4 `update_issue` — field diff and history

The order below is normative: it fixes which error wins when a command carries several invalid fields, and
it fixes the order of the history rows (R3).

```
 1. cmd already normalized by __post_init__; this layer adds no field of its own.
 2. with uow.write() as tx:
 3.     issue = tx.issues.require(cmd.issue)              # ULID or ENG-123; NotFound if missing
        issue.trashed                  => Validation(rule='ISSUE_TRASHED')
        issue.archived_at is not None  => InvalidTransition(rule='ISSUE_ARCHIVED')    # R20
 4.     # one resolution per field that is not UNSET, in this order (REQ-F040-31):
        title        -> rules.validate_title(cmd.title)               # TITLE_EMPTY | TITLE_TOO_LONG
        description  -> stored as given; None clears it (no strip, no format)
        priority     -> rules.validate_priority(cmd.priority)         # PRIORITY_OUT_OF_RANGE
        state        -> resolved as in §5.2 steps 3-5 (name or ULID of the issue's own team),
                        rules.validate_transition(current, target, open_children)
        assignee_id  -> tx.members.get(...); None => NotFound(member); is_active = 0 => MEMBER_INACTIVE
        project_id   -> tx.projects.get(...); None => NotFound(project);
                        other team and not cross-team => PROJECT_TEAM_MISMATCH
        milestone_id -> tx.projects.get_milestone(...); None => NotFound(milestone);
                        its project != the resulting project of the issue => MILESTONE_PROJECT_MISMATCH
        cycle_id     -> tx.cycles.get(...); None => NotFound(cycle);
                        other team => CYCLE_TEAM_MISMATCH; completed => CYCLE_COMPLETED
        parent       -> the resolution of §5.1 step 9, plus the height of the subtree the issue carries:
                        (PARENT_SELF | PARENT_TEAM_MISMATCH | PARENT_CYCLE | PARENT_DEPTH_EXCEEDED)
        estimate     -> rules.validate_estimate(cmd.estimate, team.issue_estimation_type)
        due_date     -> rules.validate_due_date(cmd.due_date)         # DUE_DATE_FORMAT
 5.     now = uow.clock.now()              # one clock, read before R7 derives any milestone
        # the diff: build the candidate row, then keep only the columns that differ
        candidate = replace(issue, **{field: value for each non-UNSET command field})
        if state changed:  candidate.state_id = target.id
                           candidate.board_order = <R8 "last" over the target column; empty column => ranking.last([])>
                           candidate milestones per R7 (apply_milestones(..., now=now))
        if title changed:  candidate.branch_name per R17 (only when the stored value was derived)
        changes = _text_rows([(column, getattr(issue, column), getattr(candidate, column))
                   for column in <the order of R3>
                   if getattr(issue, column) != getattr(candidate, column)])
 6.     if not changes: return issue       # no UPDATE, no history row; the clock read is discarded
 7.     saved = tx.issues.update(replace(candidate, updated_at=now))       # 1 UPDATE (SQL-3)
 8.     tx.history.record(issue.id, changes, actor_id=actor.member_id, now=now)
 9. return saved                           # COMMIT on exit; any error above => nothing written
```

Details that are part of the contract:

- **`state` on this path is a move.** `UpdateIssue` carries no position, so the issue is appended to the
  target column with `position="last"` (R8, including its idempotency): a caller that wants a specific place
  sends `MoveIssue`, not `UpdateIssue`. Both `state_id` and `board_order` are recorded when they change.
- **Ordering of the references.** `project_id` is resolved before `milestone_id` because the milestone is
  validated against the project the issue ends up with, not the one it had.
- **`parent=None` unparents.** The new parent must belong to the issue's team, must not create a cycle
  and must not take the tree past `MAX_SUBISSUE_DEPTH` (5 levels, root = 1) once the subtree the issue
  carries is counted (I4, SPEC-020 R6, D-047): `ancestors` is the `ancestor_chain` read of `create_issue`
  and `subtree_height` is the longest downward path below the issue, counted from
  `tx.issues.list_children` in the same transaction — so moving a chain of three levels under a level-3
  issue is `PARENT_DEPTH_EXCEEDED` and not a write that leaves a descendant at level 6.
  `sub_issue_sort_order` is **kept**
  as it is in both directions: it is not recalculated on reparent, so an unchanged column produces no
  history row (R3), and the value only changes through `create_issue` and `reorder_issue(scope="sub")`
  (§2.1).
- **`branch_name` is not a command field** (§2.1): it only changes through R17, and only when the stored
  value was derived from the previous title.
- **Labels are not here.** `IssueLabel` is written by `add_label`/`remove_label` (§2.2), one label per call.

### 5.5 `archive_issue` / `trash_issue` / `restore_issue` — the layered axis

```
 1. with uow.write() as tx:
 2.     issue = tx.issues.require(cmd.issue)              # NotFound if missing
 3.     archive:  issue.trashed                  => Validation(rule='ISSUE_TRASHED')
                  issue.archived_at is not None  => return issue          # no-op: no clock read, nothing written
                  rules.validate_close(CANCELED, tx.issues.count_open_children(issue.id))
                          -> Validation(rule='CLOSE_WITH_OPEN_CHILDREN')  # R6
                  now = uow.clock.now()                                   # one clock, after every guard
                  tx.issues.archive(issue.id, at=now)                     # stamps archived_at, not updated_at (R12)
                  changes = _text_rows([("archived_at", None, now)])
        trash:    issue.trashed                    => return issue        # no-op: no clock read
                  now = uow.clock.now()
                  tx.issues.trash(issue.id, at=now)                       # an archived issue can be trashed
                  changes = [("trashed", "0", "1")]
        restore:  changes = ([("archived_at", issue.archived_at, None)] if issue.archived_at else [])
                          + ([("trashed", "1", "0")] if issue.trashed else [])   # archived_at first
                  if not changes: return issue                            # nothing to restore: no-op, no clock read
                  now = uow.clock.now()
                  tx.issues.unarchive(issue.id, at=now) if it was archived
                  tx.issues.restore(issue.id, at=now)   if it was trashed
 4.     tx.history.record(issue.id, changes, actor_id=actor.member_id, now=now)
 5. return <the issue as read back inside the same transaction>   # COMMIT on exit
```

- **The clock is read once, after every guard and after the no-op branch has returned.** A call that
  changes nothing reads no clock and writes nothing; a call that writes stamps history, `archived_at`
  and/or `trashed` with the same `now`.
- `archive_issue` and the archive half of `restore_issue` write `archived_at` and leave `updated_at`
  where it was; `trash_issue` and the trash half of `restore_issue` move `updated_at` with the flag
  (SPEC-030 §2.4). The asymmetry is deliberate: `archived_at` is the timestamp of that layer, so it is
  the archive's own record, while `trashed` has no timestamp of its own.
- The three use cases return the entity **after** the write, so an edge renders `archived_at`, `trashed` and
  `updated_at` from the result and does not re-read.
- `archive_issue` is the only one that reads children, and it pays for that read on every call, not only when
  the issue has children: `count_open_children` is one indexed query (§3.1).
- `restore_issue` is the only write that accepts an archived issue (R20). It is also the `--undo` of
  `issue archive` at the edge (SPEC-050 §2.5.3): there is no second use case for undoing an archive.

### 5.6 `add_label` / `remove_label` — the link, the replacement and its history

```
 1. cmd already validated by its __post_init__ (and `color` required when `create_if_missing`).
 2. with uow.write() as tx:                       # a single write transaction
 3.     issue = tx.issues.get(ref) or tx.issues.get_by_identifier(ref)
        -> None => NotFound(resource='issue', key=cmd.issue)
        -> issue.trashed => Validation(rule='ISSUE_TRASHED')
        -> issue.archived_at is not None => InvalidTransition(rule='ISSUE_ARCHIVED', field='ref')
 4.     ws = tx.teams.workspace()
        label = tx.labels.get(cmd.label)                       # a ULID resolves directly
        if label is None:                                      # then the name, one level at a time
            team_set = [l for l in tx.labels.list(ws.id, team_id=issue.team_id,
                                                  include_retired=True)
                        if l.name.casefold() == cmd.label.casefold()]
            -> len(team_set) > 1 => Validation(rule='LABEL_AMBIGUOUS', field='ref',
                                               value=cmd.label)   # R22: never a silent pick
            label = team_set[0] if team_set else None
            if label is None:                                  # the workspace step, only if the team had none
                ws_set = [l for l in tx.labels.list(ws.id, team_id=None, include_retired=True)
                          if l.name.casefold() == cmd.label.casefold()]
                -> len(ws_set) > 1 => the same refusal
                label = ws_set[0] if ws_set else None
        if label is None and cmd.create_if_missing:             # R22: a team label, same tx
            # cmd.color is validated here: COLOR_FORMAT when it is not #RRGGBB
            label = tx.labels.insert(Label(workspace_id=ws.id, team_id=issue.team_id,
                                           name=cmd.label, color=cmd.color, description=None,
                                           parent_id=None, is_group=False, group_type=None,
                                           retired_at=None))
        -> None and the ref is a name => Validation(rule='LABEL_NOT_FOUND')  # add_label, exit 2 (§2.2)
        -> None and the ref is a ULID => NotFound(resource='label', key=cmd.label)
 5.     rules.validate_label_scope(issue.team_id, label)   # Conflict(LABEL_RETIRED), Validation(LABEL_TEAM_MISMATCH)
 6.     current  = tx.issues.label_ids(issue.id)           # ordered by label.name
        group    = tx.labels.get(label.parent_id) if label.parent_id else None
        replaced = []
        if group is not None and group.group_type is LabelGroupType.SINGLE_SELECT:
            replaced = [l for l in (tx.labels.get(i) for i in current)
                        if l.parent_id == label.parent_id and l.id != label.id]
                                                            # R10: the siblings, never the label itself
 7.     if label.id in current and not replaced:
            return AddLabelResult(issue, None)                 # no write, no clock (R10)
 8.     now = uow.clock.now()
        changes = [("label", l.name, None) for l in replaced]  # the detach rows first
        if label.id not in current:
            changes.append(("label", None, label.name))        # then the attach row
 9.     for l in replaced: tx.issues.remove_label(issue.id, l.id)
        tx.issues.add_label(issue.id, label.id)                # INSERT OR IGNORE
10.     tx.history.record(issue.id, _text_rows(changes), actor_id=actor.member_id, now=now)
11. return AddLabelResult(<the issue as read back inside the same transaction>,
                          replaced[0] if replaced else None)    # the first in `label.name` ASC
```

- **The name is read one level at a time, and a level that answers twice refuses.** Step 4 asks the
  issue's team first and the workspace only when the team held no match, so the team is a tie-breaker
  between **levels** and never between two rows of one level: two spellings of the name inside the
  issue's team are `Validation(rule='LABEL_AMBIGUOUS', field='ref')`, and so are two spellings inside
  the workspace when the team carried none (R22). The step reads the level's rows and compares them
  itself rather than asking the port for one row by name: a read that returns **one** row cannot report
  that there were two, and the silent pick of the wrong spelling is exactly the failure the refusal
  removes. `include_retired=True` is what keeps the behaviour the two verbs already had — a retired
  label stays resolvable, so `remove_label` can still take a retired chip off an issue (§5.6 below).
- **The order is the contract.** The layer refusals of step 3 come before any read of the label: a
  write to a parked issue answers `ISSUE_TRASHED`/`ISSUE_ARCHIVED` even when the label does not exist,
  the same order D-060 fixed for the comment. `LABEL_RETIRED` comes before the replacement, so a
  retired label never takes a sibling off an issue.
- **The sibling set of step 6 excludes the incoming label** (`l.id != label.id`). Without that clause
  the label would be its own replacement: re-adding a linked child would delete it, write a detach-only
  history row and answer `replaced=<itself>`, when R10 calls that case a no-op.
- **The no-op of step 7 is the only read-only exit** (R12's pattern): when the issue already links the
  label **and** no sibling of the group is present, it returns before the clock, writes nothing,
  records no history row and answers `AddLabelResult(issue, None)`.
- **A row set that is already inconsistent is cleaned, and `replaced` names the first sibling.** With
  two siblings on the issue, step 6 finds the one that is not the incoming label (`l.id != label.id`),
  step 7's guard therefore does not fire, step 9 removes it, step 8 emits the detach row alone (the
  attach row is skipped because `label.id in current`) and step 11 answers the first removed sibling in
  `label.name` ASC order. `INSERT OR IGNORE` makes the re-insert of the survivor free. This set is only
  reachable by editing the database by hand; stating it costs one clause and removes the question.
- **`remove_label` has its own steps, and one of them differs.** It opens the same transaction and runs
  step 3 unchanged (`ISSUE_TRASHED`, `ISSUE_ARCHIVED` before anything else), then resolves the ref the
  way step 4 does with no `create_if_missing` branch — a ULID with `LabelRepo.get`, a name in the
  issue's team and then in the workspace — and then:
  - `-> None` after both name lookups is `NotFound(resource='label', key=cmd.label)` — exit 3, where
    `add_label` answers the same input with `Validation(rule='LABEL_NOT_FOUND')`, exit 2. The
    asymmetry is the vocabulary of §2.2 and the §6 matrix, not an oversight.
  - `rules.validate_label_scope` is **not** called: taking a retired label off an issue has to stay
    possible, or a retire would strand the chips it left behind (SPEC-050 §2.5.3).
  - one DELETE: no row ⇒ `NotFound(resource='label_link')`; one row ⇒ `('label', <name>, NULL)`, and
    the DELETE stamps **nothing**: the row it deletes carries no timestamp — `issue_label` is the pair
    and nothing else (SPEC-010 §3) — so, unlike `trash_issue`, which moves `updated_at` on the issue it
    parks, detaching a label has no instant of its own to write. The call does read the clock, and it
    has to: the history row it records carries a `now`, and `HistoryRepo.record(…, *, now: datetime)`
    has no default (SPEC-030 §2.5, unchanged from base), so a use case that writes a history row cannot
    avoid reading one. What this bullet used to say — "and no clock read" — was unsatisfiable for that
    reason; the place where a call genuinely reads no clock is the no-op guard of step 7, which returns
    before it, and that sentence stands. It never removes a sibling, because detaching is one link and
    not a group decision.
- **One label per call.** The edge iterates (GAP-05, SPEC-050 §2.3): N labels are N transactions, and
  the CLI's answer is the exit code of the first failure.

## 6. Errors

`app/` does not translate to exit codes nor to HTTP (A7): it raises domain errors with stable `code` and `rule`.
Each edge maps them **by type**, not by message. The five buckets are those of D-014; `1` **does not
exist** in this layer (it is reserved for `hifa doctor`):

| Class | CLI exit | HTTP | Meaning |
|---|---|---|---|
| `Validation` | 2 | 422 | semantically invalid input; the user can fix it |
| `NotFound` | 3 | 404 | the referenced resource does not exist (or is not visible) |
| `Conflict` | 4 | 409 | uniqueness, state already applied, database busy or read-only |
| `InvalidTransition` | 5 | 409 | the state transition is not allowed |
| `HifaError` (internal) | 6 | 500 | broken program invariant, corrupt database or unusable environment |

`InvalidTransition` **has a single producer: this layer**, and the condition is R20 — an issue with
`archived_at` not null is not the source of a transition or of a field write it did not ask for. SPEC-020
exports the class reserved (no domain function raises it) and no other module raises it nor catches it as
control flow. A transition between two non-archived states of the same team is **not** forbidden: SPEC-020
§2.5 `validate_transition` allows every one of them, so `move_issue` and `update_issue` cannot produce exit 5
out of a state machine — the four conditions they do enforce are `Validation` (next table) and map to exit 2
/ 422. `SPEC-050 §2.6.1`, `SPEC-060 §6.1` and `SPEC-070 §5.4` publish the same map (D-042), so the
three edges answer `invalid_transition`/`5` for exactly one condition and `validation_error`/`2` for
`CLOSE_WITH_OPEN_CHILDREN`, `STATE_ARCHIVED`, `STATE_TEAM_MISMATCH` and `ISSUE_TRASHED`.

Codes owned by the application layer (those of SPEC-020 §6 remain valid and are not repeated):

| `rule` / `code` | Class | When | Use case | CLI | HTTP |
|---|---|---|---|---|---|
| `TEAM_ARCHIVED` | `Validation` | operating on a team with `archived_at` | `create_issue`, `update_issue`, `create_state`, `create_label` | 2 | 422 |
| `TEAM_WITHOUT_STATES` | `Validation` | team without `workflow_state` and without a requested state | `create_issue`, `create_team` | 2 | 422 |
| `TEAM_HAS_OPEN_ISSUES` | `Validation` | archiving a team with open issues | `archive_team` | 2 | 422 |
| `TEAM_ALREADY_ARCHIVED` | `Conflict` | archiving twice | `archive_team` | 4 | 409 |
| `TEAM_KEY_INVALID` | `Validation` | key that does not match `identifier.KEY_PATTERN` | `create_team`, `update_team` | 2 | 422 |
| `ISSUE_TRASHED` | `Validation` | operating on an issue with `trashed = 1` | `update_issue`, `move_issue`, `assign_issue`, `add_label`, `remove_label`, `comment_on_issue` | 2 | 422 |
| `CLOSE_WITH_OPEN_CHILDREN` | `Validation` | closing/canceling/archiving a parent with open sub-issues | `move_issue`, `update_issue`, `archive_issue` | 2 | 422 |
| `ISSUE_ARCHIVED` | `InvalidTransition` | writing an issue with `archived_at` not null (R20), `field='ref'` | `update_issue`, `assign_issue`, `set_priority`, `set_due_date`, `move_issue`, `reorder_issue`, `add_label`, `remove_label`, `comment_on_issue` | **5** | 409 |
| `POSITION_NEIGHBOR` | `Validation` | nonexistent anchor, from another team or from another state | `move_issue`, `reorder_issue` | 2 | 422 |
| `POSITION_OUT_OF_ORDER` | `Validation` | edge `sort_order` does not fall strictly between its neighbors | `move_issue` | 2 | 422 |
| `RANKING_EXHAUSTED` | `Validation` | no float gap left even after rebalancing once | `move_issue`, `reorder_issue` | 2 | 422 |
| `RANKING_DEGRADED` | `HifaError` | second consecutive failure after rebalancing: bug | `move_issue`, `rebalance_board` | **6** | 500 |
| `INVALID_CURSOR` | `Validation` | unreadable or truncated cursor, one from another `order` or the other direction, or one whose anchor does not exist in the team | `list_issues`, `list_board` | 2 | 422 |
| `LIMIT_RANGE` | `Validation` | `limit` outside 1-200 | `list_issues`, `list_board` | 2 | 422 |
| `ORDER_INVALID` | `Validation` | `order` outside the D-011 vocabulary | `list_issues`, `list_board` | 2 | 422 |
| `INCLUDE_INVALID` | `Validation` | `include` with a key outside `DETAIL_INCLUDE` — `{comments,attachments,history}`; `relations` and `children` are read on every call and are not `include` names | `issue_detail` | 2 | 422 |
| `LABEL_NOT_FOUND` | `Validation` | a **name** that resolves at neither level with `create_if_missing=False`, on either producer (exit 2). `unlabel` — `remove_label` — answers the same input with `NotFound(resource='label')` (exit 3, §5.6) and is **not** a producer of this code | `add_label`, `create_issue` (its `-l` path) | 2 | 422 |
| `LABEL_TEAM_MISMATCH` | `Validation` | label from another team | `add_label`, `create_issue` | 2 | 422 |
| `LABEL_RETIRED` | `Conflict` | attaching a label with `retired_at` not null, or retiring one (a state conflict, not a bad input: SPEC-020 §2.5) | `add_label`, `create_issue`, `retire_label` | 4 | 409 |
| `LABEL_IN_USE` | `Conflict` | retiring a label with at least one `issue_label` row, whatever layer the issue is in (`LabelRepo.count_uses > 0`) | `retire_label` | 4 | 409 |
| `LABEL_NOT_RETIRED` | `Conflict` | restoring a label whose `retired_at` is already NULL | `restore_label` | 4 | 409 |
| `LABEL_GROUP_INVALID` | `Validation` | a group with a parent, a group without `group_type`, or a `parent` that is not an existing group of the same level (`field` names `parent` or `group_type`) | `create_label` | 2 | 422 |
| `LABEL_NAME_EMPTY` | `Validation` | a label name that is blank after trimming (`field='name'`) | `create_label`, `update_label` | 2 | 422 |
| `LABEL_AMBIGUOUS` | `Validation` | a label **name** that fits more than one row of one scope step, retired rows included (`field='ref'`): the spellings travel in `message` (`label bug is ambiguous: 'Bug', 'bug'`) and in the exception's `exc.details` mapping (`labels`) when the rows share a level, the team keys when they sit in different levels (`teams`, D-061), and both keys when a set holds both shapes — the wire `details` is `null` (D-062) | `add_label`, `remove_label`, `create_label` (its `parent`), `create_issue`, `update_label`, `retire_label`, `restore_label`, `label_detail` | 2 | 422 |
| `UNIQUE_LABEL_NAME` | `Conflict` | repeated `(workspace_id, team_id, name)` on create or on rename, or a **second spelling** of it at that level (`Bug` beside `bug`, retired rows included; the exact repeat is the condition `LabelRepo.insert`/`update` reports as `DUPLICATE_LABEL`, which the use case translates into this name, and the case variant is the use case's own read — D-070); `restore_label` raises it for a **live** case variant at the restored label's level | `create_label`, `update_label`, `restore_label`, `add_label` (only under `create_if_missing`) | 4 | 409 |
| `COLOR_FORMAT` | `Validation` | color outside `#RRGGBB` | `create_label`, `update_label`, `add_label` (only under `create_if_missing`) | 2 | 422 |
| `UNIQUE_STATE_NAME` | `Conflict` | repeated state `(team_id, name)` | `create_state`, `update_state` | 4 | 409 |
| `STATE_TYPE_INVALID` | `Validation` | `state_type` outside the six types | `create_state`, `update_state` | 2 | 422 |
| `STATE_NAME_EMPTY` | `Validation` | blank state name | `create_state` | 2 | 422 |
| `STATE_TEAM_MISMATCH` | `Validation` | state from another team | `create_issue`, `move_issue`, `update_issue` | 2 | 422 |
| `STATE_ARCHIVED` | `Validation` | target `workflow_state` with `archived_at` not null (SPEC-020 REQ-F020-19) | `move_issue`, `update_issue` | 2 | 422 |
| `UNIQUE_MEMBER_EMAIL` | `Conflict` | email already registered | `create_member`, `update_member` | 4 | 409 |
| `MEMBER_EMAIL_INVALID` / `MEMBER_NAME_EMPTY` | `Validation` | email without `@` or blank name | `create_member`, `update_member` | 2 | 422 |
| `MEMBER_INACTIVE` | `Validation` | assigning to a member with `is_active = 0` | `assign_issue`, `create_issue` | 2 | 422 |
| `MEMBER_ALREADY_INACTIVE` | `Conflict` | deactivating twice | `deactivate_member` | 4 | 409 |
| `PRIORITY_OUT_OF_RANGE` / `DUE_DATE_FORMAT` / `ESTIMATE_*` | `Validation` | range and format (SPEC-020 §2.4) | `set_priority`, `set_due_date`, `create_issue`, `update_issue` | 2 | 422 |
| `COMMENT_PARENT_MISMATCH` | `Validation` | `parent_id` from another issue (`field='parent_id'`) | `comment_on_issue` | 2 | 422 |
| `BODY_EMPTY` | `Validation` | empty comment or only spaces (`field='body'`) | `comment_on_issue`, `update_comment` | 2 | 422 |
| `COMMENT_DEPTH_EXCEEDED` | `Validation` | the reply would sit deeper than `MAX_COMMENT_DEPTH` (`field='parent_id'`) | `comment_on_issue` | 2 | 422 |
| `ATTACHMENT_URL_INVALID` / `ATTACHMENT_URL_SCHEME` | `Validation` | empty URL or scheme outside `http/https/file` | `add_attachment` | 2 | 422 |
| `PROJECT_TEAM_MISMATCH` | `Validation` | project from another team (and not cross-team) | `create_issue`, `update_issue`, `create_project` | 2 | 422 |
| `MILESTONE_PROJECT_MISMATCH` | `Validation` | milestone from another project | `create_issue`, `update_issue`, `add_milestone` | 2 | 422 |
| `CYCLE_TEAM_MISMATCH` / `CYCLE_COMPLETED` | `Validation` | cycle from another team or already completed | `create_issue`, `update_issue`, `add_issues_to_cycle` | 2 | 422 |
| `CYCLE_ALREADY_COMPLETED` | `Conflict` | closing a cycle twice | `complete_cycle` | 4 | 409 |
| `DATE_RANGE_INVERTED` | `Validation` | `target < start`, `ends_at <= starts_at` | `create_project`, `add_milestone`, `create_cycle`, `agenda` | 2 | 422 |
| `DUPLICATE_MILESTONE` / `DUPLICATE_CYCLE_NUMBER` | `Conflict` | repeated milestone name or `(team_id, number)` | `add_milestone`, `create_cycle` | 4 | 409 |
| `RELATION_SELF` / `PARENT_SELF` / `PARENT_TEAM_MISMATCH` / `PARENT_CYCLE` / `PARENT_DEPTH_EXCEEDED` / `RELATION_WORKSPACE_MISMATCH` | `Validation` | invalid relation or hierarchy (SPEC-020 §2.5, D-047): an edge on one issue, a self-parent, a parent from another team, a tree past `MAX_SUBISSUE_DEPTH`, an edge across workspaces | `relate_issues`, `create_issue`, `update_issue` | 2 | 422 |
| `RELATION_DUPLICATE` | `Conflict` | the edge already exists: the same triple, or the symmetric pair stored in the opposite order (D-045) | `relate_issues` | 4 | 409 |
| `UNIQUE_IDENTIFIER` / `DUPLICATE_NUMBER` | `Conflict` | `identifier` / `(team_id, number)` collision | `create_issue` | 4 | 409 |
| `COMMAND_FIELD` / `ACTOR_SOURCE` | `Validation` | a command field or the actor's `source` does not convert | any use case (in `__post_init__`) | 2 | 422 |
| `DB_BUSY` / `DB_READONLY` | `Conflict` | SQLite busy or opened read-only (SPEC-030 §6) | any use case | 4 | 409 |
| `READ_ONLY_UOW` | `Conflict` | write on a read UoW (edge bug) | any write | 4 | 409 |
| `UOW_NESTED` / `HIFA_ERROR` | `HifaError` | nested transaction or broken invariant | any use case | **6** | 500 |
| `NOT_FOUND` | `NotFound` | nonexistent issue, team, state, label, label_link, member, project, milestone, cycle, comment, relation, attachment or neighbor | all | 3 | 404 |

**This row is the one statement of the nouns.** Each resource is spelled the same way on both edges and
in every `raises:` line of §2: `state`, never `workflow_state` — the latter is the table of SPEC-010 and
an implementation name, and it never reaches a client as a `field`. The list is closed: a raise site that
needs a noun here adds it in this cell, and no edge re-decides one (D-062).

**`q` is a title filter, not search: workspace search is SPEC-090 / `search_issues` (D-025).** With
`q` declared inside `ListFilters` (SPEC-030 §2.6) this layer has no filter left that it refuses to
translate, so the former rule that rejected `q` as an unsupported filter is **removed** from the
table and from the matrix below (D-025 records its name and its removal). A parameter that is not a
`ListFilters` field is not an application error: it is a shape error of the edge (unknown query string
/ CLI flag), rejected at the boundary with 422 / exit 2 before any use case runs (§5 step 1).

Use case → expected errors matrix (contract for the tests of §7):

| Use case | `NotFound` | `Validation` | `Conflict` | `InvalidTransition` |
|---|---|---|---|---|
| `create_issue` | team, parent, label, project, milestone, cycle, member | `TITLE_EMPTY`, `TITLE_TOO_LONG`, `PRIORITY_OUT_OF_RANGE`, `TEAM_ARCHIVED`, `STATE_TEAM_MISMATCH`, `LABEL_TEAM_MISMATCH`, `LABEL_NOT_FOUND`, `LABEL_AMBIGUOUS`, `PROJECT_TEAM_MISMATCH`, `MILESTONE_PROJECT_MISMATCH`, `CYCLE_TEAM_MISMATCH`, `CYCLE_COMPLETED`, `PARENT_SELF`, `PARENT_TEAM_MISMATCH`, `PARENT_CYCLE`, `PARENT_DEPTH_EXCEEDED`, `MEMBER_INACTIVE`, `ESTIMATE_*` | `UNIQUE_IDENTIFIER`, `DUPLICATE_NUMBER`, `LABEL_RETIRED` | — |
| `update_issue` | issue, state, project, milestone, cycle, parent, member | those of `create_issue` that its own fields reach — no `LABEL_*`: `UpdateIssue` carries no label — + `CLOSE_WITH_OPEN_CHILDREN`, `ISSUE_TRASHED`, `STATE_ARCHIVED` | — | `ISSUE_ARCHIVED` |
| `assign_issue` / `set_priority` / `set_due_date` | issue, member | `MEMBER_INACTIVE`, `ISSUE_TRASHED`, `PRIORITY_OUT_OF_RANGE`, `DUE_DATE_FORMAT` | — | `ISSUE_ARCHIVED` |
| `move_issue` | issue, workflow_state, neighbor | `STATE_TEAM_MISMATCH`, `STATE_ARCHIVED`, `CLOSE_WITH_OPEN_CHILDREN`, `POSITION_NEIGHBOR`, `POSITION_OUT_OF_ORDER`, `RANKING_EXHAUSTED`, `ISSUE_TRASHED` | — | `ISSUE_ARCHIVED` |
| `reorder_issue` | issue, neighbor | `POSITION_NEIGHBOR`, `POSITION_OUT_OF_ORDER`, `RANKING_EXHAUSTED` | — | `ISSUE_ARCHIVED` |
| `rebalance_board` | team, workflow_state | — | — | — |
| `archive_issue` | issue | `CLOSE_WITH_OPEN_CHILDREN`, `ISSUE_TRASHED` | — | — |
| `trash_issue` / `restore_issue` | issue | — | — | — |
| `add_label` | issue, label | `ISSUE_TRASHED`, `LABEL_TEAM_MISMATCH`, `LABEL_NOT_FOUND`, `LABEL_AMBIGUOUS`, `COLOR_FORMAT` | `LABEL_RETIRED`, `UNIQUE_LABEL_NAME` | `ISSUE_ARCHIVED` |
| `remove_label` | issue, label, label_link | `ISSUE_TRASHED`, `LABEL_AMBIGUOUS` | — | `ISSUE_ARCHIVED` |
| `relate_issues` | issue (×2) | `COMMAND_FIELD`, `RELATION_SELF`, `RELATION_WORKSPACE_MISMATCH` | `RELATION_DUPLICATE` | — |
| `unrelate_issues` | issue, relation | `COMMAND_FIELD` | — | — |
| `comment_on_issue` | issue, comment (parent) | `BODY_EMPTY`, `COMMENT_PARENT_MISMATCH`, `COMMENT_DEPTH_EXCEEDED`, `ISSUE_TRASHED` | — | `ISSUE_ARCHIVED` |
| `update_comment` / `resolve_comment` | comment | `BODY_EMPTY` | — | — |
| `add_attachment` | issue | `ATTACHMENT_URL_INVALID`, `ATTACHMENT_URL_SCHEME` | — | — |
| `create_team` | — | `TEAM_KEY_INVALID` | `UNIQUE_TEAM_KEY` | — |
| `update_team` | team | `TEAM_KEY_INVALID` | `UNIQUE_TEAM_KEY` | — |
| `archive_team` | team | `TEAM_HAS_OPEN_ISSUES` | `TEAM_ALREADY_ARCHIVED` | — |
| `create_state` / `update_state` | team, state | `STATE_TYPE_INVALID`, `STATE_NAME_EMPTY`, `TEAM_ARCHIVED` | `UNIQUE_STATE_NAME` | — |
| `create_label` | team | `LABEL_GROUP_INVALID`, `LABEL_NAME_EMPTY`, `LABEL_AMBIGUOUS`, `COLOR_FORMAT`, `TEAM_ARCHIVED` | `UNIQUE_LABEL_NAME` | — |
| `update_label` / `retire_label` / `restore_label` | label | `LABEL_AMBIGUOUS`, plus `LABEL_NAME_EMPTY` and `COLOR_FORMAT` on `update_label` | `UNIQUE_LABEL_NAME` (`update_label` and `restore_label`), `LABEL_RETIRED`, `LABEL_IN_USE`, `LABEL_NOT_RETIRED` | — |
| `create_member` / `update_member` / `deactivate_member` | member | `MEMBER_EMAIL_INVALID`, `MEMBER_NAME_EMPTY` | `UNIQUE_MEMBER_EMAIL`, `MEMBER_ALREADY_INACTIVE` | — |
| `create_project` | team, member | `DATE_RANGE_INVERTED`, `PROJECT_TEAM_MISMATCH` | — | — |
| `update_project` / `archive_project` | project, team, member | `DATE_RANGE_INVERTED` | — | — |
| `add_milestone` | project | `DATE_RANGE_INVERTED` | `DUPLICATE_MILESTONE` | — |
| `create_cycle` | team | `DATE_RANGE_INVERTED` | `DUPLICATE_CYCLE_NUMBER` | — |
| `complete_cycle` | cycle | — | `CYCLE_ALREADY_COMPLETED` | — |
| `add_issues_to_cycle` | cycle, issue | `CYCLE_COMPLETED`, `CYCLE_TEAM_MISMATCH` | — | — |
| `issue_detail` / `list_*` / `agenda` | issue, team, project, cycle, label, member | `INVALID_CURSOR`, `LIMIT_RANGE`, `ORDER_INVALID`, `INCLUDE_INVALID`, `DATE_RANGE_INVERTED` | — | — |
| `search_issues` | team (through `SearchFilters.team`) | the four of SPEC-090 §6 — `query_empty`, `query_too_long`, `invalid_limit`, `invalid_filter` — which are that section's codes and sentences, not rules of this table | — | — |
| `list_labels` | team | — | — | — |
| `label_detail` | label | `LABEL_AMBIGUOUS` | — | — |
| `list_blocked` | team | — | — | — |

The two issue label verbs differ on exactly one input, and the difference is the vocabulary §2.2
assigns: a **name** that resolves at neither level is `LABEL_NOT_FOUND` on `add_label` and on
`create_issue`'s `-l/--label` path (exit 2; those are its two producers — §5.1 step 10 is the same
resolution) and `NotFound(resource='label')` on `remove_label` (exit 3), which is also
what `add_label` and `remove_label` both answer for a ULID that exists nowhere.

`LABEL_AMBIGUOUS` is judged on the **reference**, so it appears in the `Validation` cell of every use
case that resolves a label by name and in no other cell: `add_label`, `remove_label`, `create_label`
(its `parent`), `create_issue` — `issue create -l` is one of the three attach paths of SPEC-050 §2.5 —
and the four catalogue references `update_label`, `retire_label`, `restore_label` and `label_detail`.
The rows that lack it say something too: `list_labels` resolves **no** label name (its one reference is
a team and the labels are what it returns, §2.2), `update_issue` carries no label at all, and a
**ULID** never reaches the rule on any verb, because it names one row.

`create_label` keeps a row of its own and its `NotFound` cell names **`team` alone**: it takes no `ref`,
and no path of R22 reaches a `NotFound(label)` — a `parent` that does not exist at the level it was
looked for is `LABEL_GROUP_INVALID(field='parent')`, not a 404. The `label` that cell used to list was a
404 this flow could not raise.

Payload shape: the envelope of the edge — SPEC-060 §6.3 for the API and SPEC-050 §2.4.5 for `--json` —
`code`, `message`, `field` and `details`, with `details` `null` or a list of `{field, message}`. What this
layer guarantees is the *accessor* those edges read: `NotFound.details` carries `resource`/`key`,
`Validation.details` `rule`/`field` — plus the keys a refusal names, `labels` and `teams` on
`LABEL_AMBIGUOUS` and `open_children` on `CLOSE_WITH_OPEN_CHILDREN`, which is the `details=` argument
SPEC-020 §2.6 already lets a raise site carry — and `Conflict.details` `rule` (SPEC-020 §2.6, §6), and no
member of that mapping is published as a nested payload. `LABEL_AMBIGUOUS` is the case worth spelling
out: both edges render `"details": null` and carry the names in `message` (D-062), because the message
is complete on its own and the mapping is for the domain consumer; a refusal whose `message` would be
ambiguous without the mapping is a message to fix, not an envelope to widen. The errors of this layer
carry no SQL, table names nor paths: that is REQ-S060-03 and it is verified with a forced-500 test.

**The accessor-to-wire conversion is one function per edge, and it changes.** `Validation` and
`Conflict` always merge `rule`, `field` and `value` into the mapping (SPEC-020 §2.6), so a naive
forwarding publishes a dict for every refusal the two classes raise; `cli/errors.py::error_details_for`
is where that stops: it publishes `null` for a refusal whose mapping is the single-detail triple and the
list of `{field, message}` only when several are reported (SPEC-050 §2.4.5). The three `--json` tests
that pin the dict shape today (`tests/e2e/cli/test_issue_create.py`,
`tests/e2e/cli/test_issue_relations.py`) move with it, in the same commit as the change. The API half of
this rule is **vacuous at this revision**: `src/hifa/api/` holds `__init__.py` and no handler, so there
is no second conversion to change and no test to move — the contract binds the day the edge exists.

## 7. Acceptance Criteria

```gherkin
@SPEC-040
Feature: Application use cases

  @REQ-F040-01
  Scenario: creating an issue writes issue, labels and history in one transaction
    Given the ENG team with a default state "Backlog" and the label "bug"
    When create_issue is run with title "Fix login" and labels ("bug",)
    Then an issue exists with identifier "ENG-1" and the label "bug"
    And a row exists in issue_history with field "created" and new_value NULL
    Given a forced failure in history.record
    When the same create_issue is run
    Then the issue does not exist
    And no row is left in issue_label for that issue

  @REQ-F040-02
  Scenario: the default state depends on the team configuration
    Given the ENG team with triage_enabled true and a "Triage" state of type triage
    When create_issue is run without state
    Then the issue stays in the "Triage" state
    Given the OPS team with triage_enabled false and "Backlog" as is_default
    When create_issue is run without state
    Then the issue stays in "Backlog"

  @REQ-F040-03
  Scenario: an invalid reference leaves no trace
    Given the ENG team and a label of the OPS team
    When create_issue is run with labels ("ops-only",)
    Then Validation is raised with rule "LABEL_TEAM_MISMATCH"
    And the ENG team still has 0 issues

  @REQ-F040-04
  Scenario: update distinguishes not touching from clearing
    Given an issue ENG-1 with description "hello" and assignee "mo"
    When update_issue is run with description UNSET and assignee_id None
    Then the description is still "hello"
    And the assignee_id is NULL
    And issue_history has exactly 1 row with field "assignee_id" and new_value NULL

  @REQ-F040-05
  Scenario: moving to started sets started_at and records the transition
    Given an issue ENG-1 in "Backlog" without started_at
    When move_issue is run toward "In Progress" of type started
    Then started_at is not NULL and completed_at is NULL
    And issue_history has one row with field "state_id", old_value the ULID of "Backlog" and
      new_value the ULID of "In Progress"
    When move_issue is run toward "Done" of type completed
    Then completed_at is not NULL and canceled_at is NULL
    And issue_history has one row with field "completed_at", old_value NULL

  @REQ-F040-06
  Scenario: moving with position before respects the neighbors
    Given the state "In Progress" with ENG-1 at 1024.0 and ENG-2 at 2048.0
    When move_issue of ENG-3 toward "In Progress" is run with position before and before_id ENG-2
    Then the board_order of ENG-3 is 1536.0
    And the order of the state is ENG-1, ENG-3, ENG-2

  @REQ-F040-07
  Scenario: a parent with open children cannot be completed
    Given ENG-1 with two open sub-issues
    When move_issue of ENG-1 toward "Done" is run
    Then Validation is raised with rule "CLOSE_WITH_OPEN_CHILDREN"
    And the state_id of ENG-1 did not change
    And no row was added to issue_history

  @REQ-F040-08
  Scenario: reordering rebalances when there is no gap
    Given three issues with board_order 1024.0, 1024.0000005 and 3072.0
    When reorder_issue is run inserting between the first two
    Then the three (plus the new one) have positions spaced by 1024.0
    And the previous relative order is kept

  @REQ-F040-09
  Scenario: adding a label twice is idempotent
    Given ENG-1 with the label "bug"
    When add_label is run with "bug" twice
    Then the issue has a single label "bug"
    And issue_history has a single row with field "label"

  @REQ-F040-37
  Scenario: a label of a singleSelect group replaces the sibling the issue carries
    Given the group "Severity" of type singleSelect with the children "High" and "Low"
    And ENG-1 with the label "High"
    When add_label is run on ENG-1 with "Low"
    Then AddLabelResult.replaced is the label "High"
    And ENG-1 carries "Low" and does not carry "High"
    And issue_history has two rows with field "label": first ("High", null) and then (null, "Low")
    And the row of "High" in label still exists and is not retired

  @REQ-F040-37
  Scenario: re-adding the child a singleSelect group already holds is a no-op
    Given the group "Severity" of type singleSelect with the children "High" and "Low"
    And ENG-1 with the label "High"
    When add_label is run on ENG-1 with "High"
    Then AddLabelResult.replaced is null
    And ENG-1 carries "High"
    And no row was added to issue_history
    And no clock was read

  @REQ-F040-37
  Scenario: a multiSelect group keeps every child
    Given the group "Area" of type multiSelect with the children "Back" and "Front"
    And ENG-1 with the label "Back"
    When add_label is run on ENG-1 with "Front"
    Then AddLabelResult.replaced is null
    And ENG-1 carries "Back" and "Front"
    And issue_history has a single row with field "label", (null, "Front")

  @REQ-F040-38
  Scenario: renaming a label keeps every link and changes no issue
    Given ENG-1 and ENG-2 with the label "bug"
    When update_label is run on "bug" with name "defect"
    Then the label reads "defect" and keeps its color
    And ENG-1 and ENG-2 still carry that label, found by its ULID
    And no row of issue_history was added

  @REQ-F040-38
  Scenario: a label in use is not retired
    Given ENG-1 with the label "bug", and ENG-1 archived
    When retire_label is run on "bug"
    Then Conflict is raised with rule "LABEL_IN_USE"
    And label.retired_at is still null

  @REQ-F040-38
  Scenario: a label that is already retired is not retired again
    Given the retired label "infra" with no link to any issue
    When retire_label is run on "infra"
    Then Conflict is raised with rule "LABEL_RETIRED"
    And label.retired_at is the instant it already carried
    And no row of label changed

  @REQ-F040-38
  Scenario: the undo of a retire clears retired_at and nothing else
    Given the retired label "infra" with no link to any issue
    When restore_label is run on "infra"
    Then label.retired_at is null
    And restore_label run again raises Conflict with rule "LABEL_NOT_RETIRED"

  @REQ-F040-38
  Scenario: a retired label is renamed by the name it resolves to
    Given the retired label "infra" with no link to any issue
    When update_label is run on "infra" with name "platform"
    Then the label reads "platform"
    And label.retired_at is the instant it already carried

  @REQ-F040-38
  Scenario: a name shared by two teams is ambiguous
    Given the label "Bug" of the ENG team and the label "Bug" of the OPS team
    When retire_label is run with the name "Bug"
    Then Validation is raised with rule "LABEL_AMBIGUOUS" and field "ref"
    And no row of label changed

  @REQ-F040-38
  Scenario: two spellings of one name inside one level are refused by every verb that resolves a name
    Given the labels "Bug" and "bug" of the ENG team, as a database written before D-070 may carry them
    And the issue ENG-1 carrying no label
    When add_label is run on ENG-1 with "bug"
    Then Validation is raised with rule "LABEL_AMBIGUOUS" and field "ref"
    And the exception's details name the labels "Bug" and "bug"
    And ENG-1 carries no label
    And no row was added to issue_history
    When remove_label is run on ENG-1 with "BUG"
    Then Validation is raised with rule "LABEL_AMBIGUOUS" and field "ref"
    When label_detail is run with the name "bug"
    Then Validation is raised with rule "LABEL_AMBIGUOUS" and field "ref"

  @REQ-F040-38
  Scenario: a case variant is refused on create and on rename, and a row may change its own case
    Given the workspace label "Bug" and the workspace label "Docs"
    When create_label is run in the workspace with name "bug"
    Then Conflict is raised with rule "UNIQUE_LABEL_NAME" and field "name"
    And the workspace carries exactly one label of that name
    When update_label is run on "Docs" with name "bug"
    Then Conflict is raised with rule "UNIQUE_LABEL_NAME"
    And the label still reads "Docs"
    When update_label is run on "Bug" with name "BUG"
    Then the label reads "BUG" and keeps its ULID

  @REQ-F040-38
  Scenario: a case variant at another level is a second label and not an ambiguity
    Given the workspace label "Bug" and the label "bug" of the ENG team
    And the issue ENG-1
    When add_label is run on ENG-1 with "BUG"
    Then ENG-1 carries the label "bug" of the ENG team
    And no Validation is raised

  @REQ-F040-38
  Scenario: restore refuses to bring back a second live spelling
    Given the workspace labels "Bug" and "bug", as a database written before D-070 may carry them
    And the label "Bug" is retired
    And the ULID of the retired "Bug"
    When restore_label is run with that ULID
    Then Conflict is raised with rule "UNIQUE_LABEL_NAME" and field "name"
    And the label "Bug" is still retired
    And the label "bug" is still live

  @REQ-F040-26
  Scenario: create_if_missing creates a label of the issue's team and links it
    Given the ENG team without the label "infra"
    When add_label is run on ENG-1 with "infra", create_if_missing true and color "#5E6AD2"
    Then one row of label exists with name "infra", team_id ENG and that color
    And ENG-1 carries "infra"

  @REQ-F040-26
  Scenario: create_label rejects a parent group from another team
    Given the ENG team with the group label "area" and the OPS team
    When create_label is run in the "OPS" team with parent "area" from the ENG team
    Then Validation is raised with rule "LABEL_GROUP_INVALID" and field "parent"
    And no row is inserted in label

  @REQ-F040-26
  Scenario: create_label refuses a parent whose name fits two spellings of its own level
    Given a workspace carrying the groups "Severity" and "SEVERITY", as a database written before D-070 may
    When create_label is run in the workspace with name "High" and parent "severity"
    Then Validation is raised with rule "LABEL_AMBIGUOUS" and field "ref"
    And no row is inserted in label

  @REQ-F040-10
  Scenario: blocked_by is persisted inverted
    Given the issues ENG-1 and ENG-2
    When relate_issues(issue=ENG-1, related=ENG-2, type="blocked_by") is run
    Then a relation exists with issue_id ENG-2, related_issue_id ENG-1 and type "blocks"
    And the inverse relation does not exist

  @REQ-F040-10
  Scenario: the same symmetric edge written from the other end is a duplicate
    Given the issues ENG-1 and ENG-2 with the relation "related" stored in the canonical order
    When relate_issues is run with the two references in the opposite order and type "related"
    Then Conflict is raised with rule "RELATION_DUPLICATE"
    And issue_relation holds exactly one row between ENG-1 and ENG-2

  @REQ-F040-11
  Scenario: unrelating something nonexistent is NotFound
    Given the issues ENG-1 and ENG-2 without a relation
    When unrelate_issues is run between them
    Then NotFound is raised with resource "relation"

  @REQ-F040-12
  Scenario: a comment cannot reply to an hifa from another issue
    Given the comment C1 of ENG-1
    When comment_on_issue is run on ENG-2 with parent_id C1
    Then Validation is raised with rule "COMMENT_PARENT_MISMATCH" and field "parent_id"
    And no comment is inserted

  @REQ-F040-35
  Scenario: a reply that would sit deeper than three is refused
    Given the issue ENG-1 with a comment thread three deep
    When comment_on_issue is run on ENG-1 with the deepest comment as parent
    Then Validation is raised with rule "COMMENT_DEPTH_EXCEEDED" and field "parent_id"
    And no comment is inserted

  @REQ-F040-35
  Scenario: the last accepted depth is the third
    Given the issue ENG-1 with a comment thread two deep
    When comment_on_issue is run on ENG-1 with the deepest comment as parent
    Then the comment is stored with parent_id naming that comment
    And comment depth of the stored comment is 3

  @REQ-F040-36
  Scenario: a parked issue takes no comment
    Given the issue ENG-1 in the trash
    When comment_on_issue is run on ENG-1
    Then Validation is raised with rule "ISSUE_TRASHED"
    And no comment is inserted

  @REQ-F040-36
  Scenario: an archived issue answers the transition and not the validation
    Given the issue ENG-1 archived
    When comment_on_issue is run on ENG-1
    Then InvalidTransition is raised with rule "ISSUE_ARCHIVED"
    And no comment is inserted

  @REQ-F040-13
  Scenario: resolving a comment is idempotent
    Given an unresolved comment of ENG-1
    When resolve_comment is run twice
    Then resolved_at is not NULL
    And resolved_at did not change between the first and the second call

  @REQ-F040-14
  Scenario: creating a team creates the workspace and the seven states
    Given a migrated database without workspace or teams
    When create_team is run with key "ENG" and name "Engineering"
    Then a workspace exists
    And the ENG team has 7 workflow_state covering the six types, with started twice
    And exactly one has is_default 1

  @REQ-F040-15
  Scenario: a team with open work is not archived
    Given the ENG team with 2 open issues
    When archive_team is run
    Then Validation is raised with rule "TEAM_HAS_OPEN_ISSUES"
    And team.archived_at is still NULL

  @REQ-F040-16
  Scenario: a project with inverted dates is rejected
    Given the ENG team
    When create_project is run with start_date 2026-12-01 and target_date 2026-11-01
    Then Validation is raised with rule "DATE_RANGE_INVERTED"
    And no project is inserted

  @REQ-F040-17
  Scenario: a milestone from another project is rejected
    Given the projects P1 and P2
    When add_milestone is run on P1 with a valid target_date and then it is assigned to an issue of P2
    Then the assignment raises Validation with rule "MILESTONE_PROJECT_MISMATCH"

  @REQ-F040-18
  Scenario: the cycle derives ends_at from duration_weeks
    Given the ENG team without cycles
    When create_cycle is run with starts_at 2026-11-09T00:00:00Z and duration_weeks 2
    Then the cycle has number 1
    And ends_at is 2026-11-23T00:00:00Z
    And ends_at is greater than starts_at

  @REQ-F040-19
  Scenario: issues are not added to a completed cycle
    Given a completed cycle of the ENG team
    When add_issues_to_cycle is run with an open issue
    Then Validation is raised with rule "CYCLE_COMPLETED"
    And the cycle_id of the issue is still NULL

  @REQ-F040-20
  Scenario: archiving and trashing do not delete
    Given an issue ENG-1
    When archive_issue and then trash_issue are run
    Then the row still exists with archived_at not NULL and trashed 1
    When restore_issue is run
    Then archived_at is NULL and trashed is 0
    And issue_history has 4 new rows, in order: "archived_at", "trashed", "archived_at", "trashed"

  @REQ-F040-21
  Scenario: the actor reaches the history and the comment
    Given an Actor with member_id "U1"
    When create_issue and comment_on_issue are run with that actor
    Then the "created" row of issue_history has actor_id "U1"
    And the comment has author_id "U1"
    Given an Actor without member_id
    When create_issue is run
    Then the "created" row has actor_id NULL

  @REQ-F040-22
  Scenario: application errors are domain errors
    Given a create_issue command with a nonexistent team
    When the use case is run
    Then NotFound is raised and not sqlite3.Error
    And the error is an instance of HifaError
    And its to_dict has code "NOT_FOUND"

  @REQ-F040-23
  Scenario: use cases do not print
    Given the modules of src/hifa/app
    When a static test looks for print, sys.stdout and json.dumps
    Then it finds no match
    And importing hifa.app writes nothing to stdout

  @REQ-F040-24
  Scenario: reads resolve the team by key
    Given the ENG team with key "ENG" and 3 issues
    When list_board is run with team "ENG"
    Then the Board has a team_id equal to the team's ULID
    And list_issues with a filter for "ENG" resolves the ULID and returns 3 items
    And neither of them opens a write transaction

  @REQ-F040-29
  Scenario: list_issues paginates with an opaque cursor and limit + 1
    Given the ENG team with 3 issues and a limit of 2
    When list_issues is run with limit 2 and order "created"
    Then the page returns 2 items and has_more is true
    And next_cursor does not contain "|" nor the ULID in clear
    When list_issues is run with that next_cursor
    Then the page returns 1 item and has_more is false
    And next_cursor is null

  @REQ-F040-29
  Scenario: a cursor from another order is Validation
    Given a cursor issued with order "created"
    When list_issues is run with order "priority" and that cursor
    Then Validation is raised with rule "INVALID_CURSOR"
    And the edge maps it to exit 2 and HTTP 422

  @REQ-F040-08
  Scenario: a gap smaller than 1e-6 rebalances without error
    Given two consecutive issues with board_order 1024.0 and 1024.0000001
    When move_issue is run with position before and the before_id of the second one
    Then the column is rewritten with multiples of 1024 in the same transaction
    And the issue lands between the two
    And no error is raised

  @REQ-F040-06
  Scenario: a sort_order out of range is rejected
    Given the state "Todo" with ENG-1 at 1024.0 and ENG-2 at 2048.0
    When move_issue is run with sort_order 4096.0
    Then Validation is raised with rule "POSITION_OUT_OF_ORDER"
    And the board_order of no issue is modified

  @REQ-F040-25
  Scenario: two members with the same email are Conflict
    Given a member with email "ana@example.com"
    When create_member is run with the same email
    Then Conflict is raised with rule "UNIQUE_MEMBER_EMAIL"
    And the edge maps it to exit 4 and HTTP 409

  @REQ-F040-30
  Scenario: branch_name comes from the identifier and the title
    When create_issue is run in the ENG team with title "Fix login flow"
    Then branch_name is "eng-1-fix-login-flow"
    When update_issue is run with a different title
    Then branch_name is regenerated with the new title
    And if the branch_name had been edited by hand, it is not touched

  @REQ-F040-27
  Scenario: an attachment with a disallowed scheme is Validation
    When add_attachment is run with url "javascript:alert(1)"
    Then Validation is raised with rule "ATTACHMENT_URL_SCHEME"
    And no row is inserted in attachment

  @REQ-F040-26
  Scenario: create_state rejects a type outside the state machine
    Given the ENG team
    When create_state is run with name "Blocked" and type "blocked"
    Then Validation is raised with rule "STATE_TYPE_INVALID"
    And no row is inserted in workflow_state

  @REQ-F040-26
  Scenario: add_label does not create labels unless create_if_missing
    Given the ENG team without the label "infra"
    When add_label is run on ENG-1 with name "infra" and create_if_missing false
    Then Validation is raised with rule "LABEL_NOT_FOUND"
    And no row is inserted in label

  @REQ-F040-28
  Scenario: update_comment does not reopen the issue nor write history
    Given a resolved comment on ENG-1 with body "ok" and non-null resolved_at
    When update_comment is run with body "ok, fixed"
    Then comment.body is "ok, fixed" and comment.edited_at is not null
    And comment.resolved_at and comment.parent_id did not change
    And no row was added to issue_history for that issue

  @REQ-F040-31
  Scenario: an invalid reference in an edit writes nothing
    Given an issue ENG-1 with title "Old" and no assignee
    And an inactive member "mo"
    When update_issue is run with title "New" and assignee_id "mo"
    Then Validation is raised with rule "MEMBER_INACTIVE"
    And the title of ENG-1 is still "Old"
    And no row was added to issue_history for that issue
    And updated_at of ENG-1 did not change

  @REQ-F040-32
  Scenario: an edit that changes the state appends the issue to the target column
    Given the issue ENG-1 in "Todo" and the issues ENG-2 at 1024.0 and ENG-3 at 2048.0 in "In Progress"
    When update_issue is run on ENG-1 with state "In Progress"
    Then the state_id of ENG-1 is the ULID of "In Progress"
    And the board_order of ENG-1 is greater than 2048.0
    And issue_history has one row per changed column: "state_id", "board_order" and "started_at"

  @REQ-F040-33
  Scenario: an archive is idempotent and a restore clears each layer once
    Given an archived issue ENG-1 with archived_at not NULL and trashed 0
    When archive_issue is run again
    Then no column of ENG-1 changed
    And no row was added to issue_history for that issue
    When restore_issue is run
    Then archived_at is NULL and trashed is 0
    And issue_history has 1 new row with field "archived_at" and new_value NULL

  @REQ-F040-34
  Scenario: an archived issue rejects an edit until it is restored
    Given an archived issue ENG-1 with title "Old"
    When update_issue is run with title "New"
    Then InvalidTransition is raised with rule "ISSUE_ARCHIVED"
    And the edge maps it to exit 5 and HTTP 409
    And the title of ENG-1 is still "Old"
    When restore_issue is run and then update_issue with title "New"
    Then the title of ENG-1 is "New"

  @REQ-F040-39
  @test(tests/e2e/web/test_team_resolution.py::test_one_entry_resolves_the_team_once)
  Scenario: an entry resolves the team once, however many reads it composes
    Given the HIFA and ENG teams and 140 issues in HIFA, HIFA-7 assigned to the member "mo"
    And the dashboard built by create_app over that database
    And hifa.adapters.sqlite.reads.team_by_ref wrapped in a counter
    When the client answers GET /HIFA/board
    Then the counter is 1
    And the page renders one column per non-archived state of HIFA
    And the counters read open 140, urgent 0 and total 140
    When the client answers GET /HIFA/board?assignee=mo
    Then the counter is 1
    And the board carries one card, HIFA-7, and no other
    When the client answers GET /HIFA/list
    Then the counter is 1
    And the page lists the 50 identifiers HIFA-1 to HIFA-50, in that order
    When the client answers GET /HIFA/issue/HIFA-1
    Then the counter is 1
    When the client answers GET /_/issues?view=list&team=HIFA with HX-Request: true
    Then the counter is 1
    When the client answers GET /NOPE/board
    Then the answer is 404
    And the counter is 1
    When list_board is called for ENG with the HIFA Team as `resolved`
    Then the counter is 1
    And the board carries ENG's columns and no issue of HIFA
```

**Every `Then the counter is 1` counts the calls its own `When` paid.** The counter is reset at
each `When`, so the scenario asserts six entries and one call of the read, of one resolution each,
and never a total; read accumulatively the steps would be 1, 2, 3, 4, 5, 6, 7. The convention is what
makes the failure R23 names detectable: a module-level memo of the last team — the shape A8 forbids
and the second bullet of R23 rejects — would answer the first `When` from the database and the next
four from the memo, so those steps would read **0** and fail. The last `When` is the misuse branch
of REQ-F040-39 and it is a call of the read, not of a route: no route of this layer can pass another
team's `resolved`, which is exactly why the guard needs its own step. It asserts both halves of the
fallback — one
`team_by_ref`, so the read went to the database, and ENG's own columns with no HIFA issue — because a
read that trusted the value it was handed would answer **zero** calls with HIFA's board.

**The scenario of REQ-F040-39 is a measurement at the edge and the only one of this section that
counts calls, so it names its own test.** R23 is asserted by
`tests/e2e/web/test_team_resolution.py::test_one_entry_resolves_the_team_once`: it wraps
`hifa.adapters.sqlite.reads.team_by_ref` in a counter, drives the real factory through
`TestClient` — the pattern of `tests/e2e/web/test_dashboard.py`, `TestClient(create_app(db,
default_team="HIFA"))` — and asserts `len(calls) == 1` after each entry, over a database seeded by
the CLI. The assertion is the number and not a range, on the unfiltered board, on the filtered one
(`resolve_filters` is the second of the four reads and the one a filter would otherwise re-resolve),
on the list, on the detail page, on the `HX-Request` fragment that SPEC-070 R26's poller reloads and
on a `404`; and every one of them keeps its content in the same test — the board's columns and its
`open`/`urgent`/`total` counters, the single card of the filtered board, the listing's first 50
identifiers — so a fix that reached `1` by dropping a read, or one that reached it by handing
`resolve_filters` an empty dict, fails on the content that follows. Run it alone with
`pytest tests/e2e/web/test_team_resolution.py -q`, and it runs with the rest under `pytest`. Before
the change the three composed entries answer **4**, so this scenario is red on the build this
revision was written against: it pins the rule and not the implementation. Its tag is
`@test(tests/e2e/web/test_team_resolution.py::test_one_entry_resolves_the_team_once)`, so it runs
with the suite. It was `@deferred(HIFA-17)` while that file did not exist — the corpus refuses a
`@test` pointer into thin air and `scripts/spec_claims_check.py` fails on one — and the deferral
closed when the test landed: the pointer and the test arrived together, and HIFA-17 is no longer
counted as debt.

**Two scenarios of this section are the target, not the current build.** `create_label`'s ambiguous
`parent` and `restore_label`'s refusal of a **live** case variant are the two requirements this delta
declares and the open label-implementation PR (`feat/labels-impl`, HIFA-14) lands in its next commit. The
build this revision was reviewed against still resolves a parent with `next(...)` — measured: exit 0,
`High` parented under `SEVERITY` where `Severity` and `severity` both existed — and restores a retired
row without reading its level. Every other scenario above was measured on that build; these two are the
contract it must meet.

## 8. Regeneration checklist

1. Read `SPEC-000` (§2 A1-A8), `SPEC-020` (§2.1-§2.6 in full) and `SPEC-030` (§2.2 `UnitOfWork`,
   §2.4 repos, §2.6 read models). Without SPEC-030 you cannot know the repo methods; without SPEC-020
   you cannot know what to validate.
2. Create the package and the seven empty modules; verify that it imports and that it does **not** drag
   in edge dependencies:
   ```bash
   mkdir -p src/hifa/app tests/integration/app
   for m in commands issues teams labels projects cycles boards; do : > src/hifa/app/$m.py; done
   printf '' > src/hifa/app/__init__.py
   python -c "import hifa.app, sys; assert 'fastapi' not in sys.modules and 'typer' not in sys.modules"
   ```
3. Implement in this order: `commands.py` (dataclasses + normalization) → `issues.py`
   (`create_issue` first; it is the one that defines the transaction pattern) → `labels.py` → `teams.py` →
   `projects.py` → `cycles.py` → `boards.py` (reads at the end, they hold no mystery).
4. Write `tests/integration/app/conftest.py` with three fixtures: `db` (migrated database in `tmp_path`),
   `uow` (with deterministic `FrozenClock` and `SeqIdGen`) and `actor`. Without a fixed clock, the asserts on
   `completed_at` are flaky.
   ```bash
   pytest tests/integration/app -q
   ```
5. Verify the atomicity of each use case with a wrapped repo that fails on the last write
   (`monkeypatch` on `uow.history.record`) and checking that the entity does not exist afterwards. It is the
   test that proves REQ-F040-01 and it cannot be simulated by reading the code.
6. Verify R1/REQ-N040-04 with `set_trace_callback` on the connection: the transaction opening counter
   must be exactly 1 per use case (the `BEGIN` literal belongs to SPEC-030, not
   to this layer: here only how many times it is opened is counted).
7. Verify R14/REQ-F040-23 with a static test (AST) over `src/hifa/app/**`: zero `print`, zero
   `sys.stdout`, zero `json.dumps`, zero strings starting with `SELECT`/`INSERT`/`UPDATE`.
8. Verify the graph and the contract:
   ```bash
   lint-imports     # app -> domain and app -> adapters (ports), never app -> cli/api/web
   python scripts/spec_contract_check.py --spec specs/040-application-services.md
   ```
   The check compares the signatures of §2.2, the fields of the dataclasses of §2.1 and the mandatory
   use case list against the symbols exported by each module.
9. Regeneration proof: `git rm -r src/hifa/app tests/integration/app`, reimplement only with
   SPEC-000 + SPEC-010 + SPEC-020 + SPEC-030 + this spec, and run
   `pytest tests/integration/app -q`. If you need to read `cli/` to understand a use case, the spec
   is incomplete.

## 9. Provenance

- **Command / use case / entity separation**: "command object → service function" pattern chosen
  by Ginkelte, 2026-11-08, so that the CLI, the API and the dashboard call exactly the same function
  and there are no two write paths (rule A6/A7 of SPEC-000).
- **`UNSET` vs `None` in update commands**: PATCH semantics (`null` clears, absent does not touch)
  carried over to the command; author's decision, 2026-11-08, so that `hifa issue edit`
  and `PATCH /issues/{id}` do not need two different DTOs.
- **Default state with `triage` first**: the order triage → default → first `unstarted` is
  Ginkelte's decision, 2026-11-08, so an incoming issue lands in the triage column when the team
  has one.
- **`started_at`/`completed_at`/`canceled_at` milestones independent of the state**: the temporal
  milestones are stored apart from the current state, so a report can answer "when did it start"
  without replaying history. Keeping `started_at` when reopening is the author's decision, 2026-11-08.
- **Directional `blocks` with `blocked_by` as a non-stored inverse**: `issue_relation.type` of
  SPEC-010, stored once and read backwards for the inverse.
- **Default state of a new team: the 7 `workflow_state` of SPEC-100 §2.5** (`Triage`, `Todo`,
  `Backlog`, `In Progress`, `In Review`, `Done`, `Canceled`): the names are Ginkelte's decision,
  2026-11-08, and this bullet no longer carries a copy of the list — the template has one owner, and the
  copy here had drifted from it (it had `In Review` and no `Triage`). `In Review` returns as one shared
  column for both review phases, seeded at `4.5` (D-058).
- **History per column instead of a change blob**: `issue_history` table of SPEC-010 §3.1;
  the `(field, old_value, new_value)` format is what makes "who changed what" queryable without
  parsing JSON.
- **One transaction per use case**: `SPEC-010` R1 and `SPEC-030` R3; the number of statements per
  use case (REQ-N040-03) comes from counting the operations of §3.1.
- **`comment` does not generate history**: author's decision, 2026-11-08: the comment is its own
  record; duplicating it in `issue_history` inflates the table without adding information.
- **A `singleSelect` group replaces the previous label, and the replacement travels in the result**:
  REQ-F024 of SPEC-001 asked for it from its first revision and this spec never carried it; the rule,
  the history rows and `AddLabelResult` are D-061. The result object exists because the replacement is
  an outcome of the *operation* and not a property of the issue: an edge that had to recompute it would
  hold a second copy of the rule (P4), and the CLI's `--json` answer is the only place REQ-F024 asks
  for it.
- **`retire_label` refuses what is in use, and `restore_label` is its undo**: a retire that leaves live
  issues carrying a label nothing can re-attach is the one state the catalogue cannot explain, and
  `--undo` without a use case was a verb promising a function that did not exist (D-031's lesson). Both
  halves are D-061.

- **A team resolution per entry, measured by a versioned probe**: R23 and REQ-F040-39 are measured by
  `scripts/count_team_by_ref.py`, which seeds a throwaway database with the real CLI (the teams HIFA
  and ENG and 140 issues), adds the member `mo` with `HIFA-7` assigned, wraps
  `hifa.adapters.sqlite.reads.team_by_ref` in a counter and drives the
  real factory through `TestClient`, one line per entry. Run on 2026-12-15 against the build of
  `5238e5c` — the tree this revision was written over, where the four reads do not take `resolved`
  yet:

  ```
  $ python scripts/count_team_by_ref.py --issues 140
  database: 140 issues seeded by the CLI, teams HIFA and ENG
  GET /HIFA/board                    status=200  team_by_ref=4    ['HIFA', 'HIFA', 'HIFA', 'HIFA']
  GET /HIFA/board?assignee=mo        status=200  team_by_ref=4    ['HIFA', 'HIFA', 'HIFA', 'HIFA']
  GET /HIFA/list                     status=200  team_by_ref=4    ['HIFA', 'HIFA', 'HIFA', 'HIFA']
  GET /HIFA/issue/HIFA-1             status=200  team_by_ref=1    ['HIFA']
  GET /_/issues?view=list&team=HIFA  status=200  team_by_ref=4    ['HIFA', 'HIFA', 'HIFA', 'HIFA']
  GET /NOPE/board                    status=404  team_by_ref=1    ['NOPE']
  hifa issue list --team HIFA        status=0    team_by_ref=1    ['01M9W1G48J2WKVEJM94C9YYS35']
  list_board(ENG, resolved=HIFA)     status=n/a  team_by_ref=n/a  []
  ```

  The last line is the misuse branch of the scenario: it answers `n/a` on that build because
  `list_board` has no `resolved` parameter yet, which is what makes the step assert the new
  signature and not the old behaviour. The probe is an instrument and not a gate — it exits 0 and a
  reader compares the numbers — so a later build that prints 1 for the first three entries and for
  the fragment is the acceptance the scenario formalises.

## 10. Out of scope

- Parsing of flags, JSON or forms: each edge builds the command (SPEC-050/060/070).
- Output format, tables, colors, `--json` (SPEC-050) and HTTP schemas (SPEC-060).
- FTS search (`app/search.py`, SPEC-090) and import/export (`app/transfer.py`, SPEC-080).
- Authentication, permissions and multi-user: `Actor` only identifies, it does not authorize.
- Undo/redo, navigable history as a feature, notifications, webhooks, subscriptions.
- Batch operations beyond `add_issues_to_cycle` (bulk edit, bulk move).
- Automatic rollover of issues when completing a cycle (`complete_cycle` only marks `completed_at`).
- Moving an issue across teams (it would change `identifier`; it requires its own use case with a product
  decision, nonexistent today).
- Retries at the level of an **individual use case** (per-function decorators, queues, custom backoff): the
  only retry is `with_write_retry` (§2.2), and it re-executes the complete transaction; `UnitOfWork.write()`
  of SPEC-030 does not retry (D-018).

## Notes

- spec_revision 44 (2026-12-15): **the spec review of revision 43 is closed, and the one finding this
  spec could not fix alone is settled with SPEC-070 (D-082).** `version` stays 15: no signature, enum,
  error or dataclass moves; what changes is the text of R23, of REQ-F040-39 and of §7, plus the probe
  §9 names. (1) **The conflict between the specs is recorded and the loser was adjusted in this same
  change.** R23 obliges an edge this spec does not govern — `implements: src/hifa/app/**` — so the
  border lives in SPEC-070 §2.1.4 and §5.1, which published `list_board`/`list_issues` **without**
  `resolved`; regenerating `web/` from that spec reproduced the four resolutions and left
  REQ-F040-39 unreachable. D-082 records the split — this spec owns the read contract and the rule,
  SPEC-070 owns the composition that passes the value — and SPEC-070's rows and flow now name the
  `Team` that travels, with `spec_revision` 46 → 47. Both specs point at D-082.
  (2) **The guard is the resolver's own comparison.** The first version folded and stripped the
  reference but upper-cased the caller's key — one side only; `team_by_ref` strips the reference and
  folds both sides in the parameter (`src/hifa/adapters/sqlite/reads.py`), so a reference with
  surrounding spaces or a key stored in another case declined a legitimate match and fell back to a
  silent second resolution. R23, REQ-F040-39 and the note of revision 43 now read
  `resolved.id == team` or `identifier.normalize_key(resolved.key) ==
  identifier.normalize_key(team)` (SPEC-020 §2.3), and §2.2 publishes the same comparison. Revision
  44 has not been integrated — the branch has not merged — so the correction to §2.2, which still
  carried the old guard when 44 was written, lands in the same 44 here instead of in a 45 that never
  existed in `main`.
  (3) **The scenario gained the fragment, the content and the misuse branch.** The fragment
  `GET /_/issues?view=list&team=HIFA` is an entry — the URL SPEC-070 R26's poller reloads on every
  refresh — and it paid four resolutions; it is a step now and R23 names it among the entries. The
  content assertions cover `board_counts` (the header counters) and `resolve_filters` (the single
  card of the filtered board) as well as the columns and the rows, because a `resolved` that
  short-circuited the filter read kept the counter at one and served the unfiltered board. The last
  step hands `list_board` another team's `resolved` and asserts the slow correct page, which is the
  half of REQ-F040-39 that had no observable. Each `Then the counter is 1` counts what its own `When`
  paid, and the prose beside the scenario says so, because the convention decides whether a
  module-level memo passes or fails.
  (4) **The numbers name their instrument.** `scripts/count_team_by_ref.py` seeds two teams and 140
  issues with the CLI, then adds the member `mo` and assigns `HIFA-7` through the repositories — the
  CLI has no member verb — so its `?assignee=mo` line measures a filtered board and not the
  unfiltered one; it wraps `reads.team_by_ref` in a counter and prints one line per entry. Its
  output is the table §9 carries (4, 4, 4, 1, 4, 1, 1): the probe measures the calls, not the
  content, and the content assertions — 140 open, `HIFA-7` the only card of `?assignee=mo`, the
  listing's first 50 identifiers — belong to the scenario's test over the same seed.
- spec_revision 43 (2026-12-15): **the team of an entry is resolved once (HIFA-17).** `version`
  14 → 15: four signatures of §2.2 gain a keyword-only, defaulted `resolved: Team | None`, and a
  keyword of a published signature is public contract, so the version moves even though no caller
  breaks.
  (1) **The defect is the composition, not the reads.** Measured with a counter on
  `reads.team_by_ref` over a copy of a 140-issue database: `GET /HIFA/board` and `GET /HIFA/list`
  resolve the team **four** times each — `require_team`, `resolve_filters`, the board or the listing
  read, and `board_counts`, each inside its own `ro_connection` — while `GET /HIFA/issue/HIFA-1` and
  `hifa issue list --team HIFA` resolve it **once**. Every read is right on its own: it takes a
  key or a ULID and cannot know that the entry already holds the entity, so it resolves again. Two
  pages pay four statements and four connections to answer one question.
  (2) **The smallest correction that reaches 1 is the argument, and it is the one taken.** The four
  reads an entry composes after `require_team` accept the team the entry already holds; the entry
  passes it and nothing else changes. The parameter is optional, so the CLI, the API, the fragments
  and every existing call keep the old behaviour and the old contract — which is what makes this a
  `version` bump and not a break. Its guard is pure (`resolved.id == team or
  identifier.normalize_key(resolved.key) == identifier.normalize_key(team)` — the one-sided
  comparison of revision 43, corrected at 44 below), so a value naming another team is ignored
  instead of trusted, and misuse degrades to the slow correct page. R23 states the rule,
  REQ-F040-39 the requirement and §7 the scenario that counts.
  (3) **The alternatives were evaluated and are named here, because the rejected ones are the ones
  a later revision will reach for again.** A memo of the last team on `Database` is wrong and not
  merely inelegant: `Database` (SPEC-030 §2.1) holds no pool and no connection, it is built by
  `create_app` and stored on `app.state`, so a memo there would answer a later request with an
  earlier request's team — the one failure a per-request object exists to prevent. A request-scoped
  read context object threading `(connection, team)` through the reads would need an ADR (A8 names
  the cache) and would replace the two call shapes of §2 with a third. Signatures that take only a
  ULID (`team_id: str`) would put the resolution in all three edges, give `list_board` a convention
  beside `list_issues`'s key-or-ULID `filters.team_id`, and turn a stale ULID into an empty page
  instead of `NotFound(team)` — a `404` lost in exchange for a query saved. A FastAPI dependency
  memoising the entity in `request.state`, with no change here, would leave the rule in one edge
  while the API keeps its own count (P2/P4) and is the same per-request cache one layer up.
  What the argument buys over all four is that it needs no new object, no new lifecycle and no new
  error, and that the once-per-entry fact lives exactly as long as the frame that owns it.
  (4) **Boundaries of this revision.** It declares the parameter and the rule; SPEC-070 owns the
  composition of `board_page` and `list_page`, and the count is measured at that edge, which is why
  the scenario of §7 is a web test and REQ-F040-39 names the entries and not a function. Revision 44
  closed that border: SPEC-070 §2.1.4 and §5.1 now name the `resolved` their routes pass (D-082), so
  the two specs state one rule and a `web/` regenerated from them pays one resolution. It does
  not remove the per-call connection, it does not add a request context and it does not touch
  `agenda`, `list_blocked`, `list_labels`, `list_projects`, `list_cycles`, `list_states` or
  `issue_detail`, which no entry calls twice. `specs/acceptance/` carries no `040-…feature` file
  (it holds `001-mvp-v1/` only), so §7 is the only home of the new scenario and the `acceptance:`
  pointer of the frontmatter stays what it was: the path a split would write.
- spec_revision 42 (2026-11-21): **the four forms are delegated and not restated, the edge's context
  resolution is named, and one public test of the number form moves here (HIFA-83, D-078).** `version`
  13 → 14: §2.2 gains `is_number_ref`, a public function of the layer, so the version moves.
  (1) **§2.2 keeps the delegation and what this layer owns, and nothing else.** It restated the case rule,
  the rotation rule and the number rule five words after saying the grammar was SPEC-050 §2.5.3.2's — and
  the restatement was incomplete (the tie of two rotations picks the *team*, whose `number` then picks the
  issue). Two statements of one grammar is how the documents came apart in the first place, so the
  restatement is gone: what is left is that `issue_detail` answers all four forms, that the rule of each
  is that section's, and that a rename is reported to the caller.
  (2) **The form is resolved before the read and the read is called once**, which §2.2 now says in one
  sentence and SPEC-030 §2.6 owns: the resolution this layer performs is a lookup by id, a lookup
  by previous key and a lookup by number, and the detail read is asked for an id.
  (3) **`is_number_ref` is public because the edge must ask it, and because there must be one copy.**
  SPEC-050 §2.2.2 puts context resolution at the edge, so the CLI decides whether the number form is in
  play before it resolves a team; it now calls this function instead of holding a second digit test.

- spec_revision 41 (2026-11-21): **`issue_detail`'s signature gains the team the number form needs, and
  the answer gains the one fact the warning prints (HIFA-83).** `version` 12 → 13: a keyword of a
  published signature and a field of the value it returns are public contract, so the version moves.
  Revision 40 declared that the read answers four reference forms and reports a rename, while the
  signature it published carried neither a team nor a way to report one; this revision closes that gap.
  (1) **`team` is keyword-only and defaulted**, so no caller moves: the CLI passes the leaf `--team` and
  the context resolution behind it, and the web passes nothing (it names issues by ULID or identifier).
  A number the call has no team for resolves to nothing, so that call is `NotFound(issue, key=ref)` like
  any reference that answers nowhere; the `missing_context` behind it is the edge's refusal to make, not
  this layer's. An unknown team is `NotFound(team, key=team)`, the same refusal `require_team` produces.
  (2) **`previous_identifier` is the reported rename**, declared with `IssueDetail` in SPEC-030 §2.6
  (revision 23): additive and defaulted, `None` unless the reference resolved through a key rotation, and
  never part of a JSON object of SPEC-050 §2.4.2. (3) **The resolution of the form stays here.** The
  lookups run in the adapter and the choice of form runs in this layer, so the edge resolves no form and
  writes no SQL (D-012); what the edge does own is the *context* of §2.2.2, and SPEC-050 §2.5.3.2 says so
  (corrected at spec_revision 42).

- spec_revision 40 (2026-11-21): **the losing side of the `REF` conflict is adjusted here, by reference
  rather than by restating it (HIFA-83, D-076 as corrected by D-077).** `version` 11 → 12: §2.2's
  `issue_detail` accepts four reference forms where it declared two, and that is the public signature of
  the read.
  (1) **What this section said, and why it was the losing text.** §2.2 stated as a closed convention that
  `issue_detail` "accepts `ENG-123` or a ULID". SPEC-050 §2.5.3.2 now contracts four forms, two of them —
  the previous identifier and the bare number — reads this layer does not produce. `AGENTS.md` §3 resolves
  a conflict between specs in `DECISIONS.md` **and** adjusts the losing spec with a `spec_revision` bump,
  not by writing code and not by a gap row, so the adjustment is here; GAP-09 of SPEC-050 §2.3.1 is only
  the record that the producer is still missing.
  (2) **The grammar is delegated, not copied.** The order of the four forms, the case-insensitive
  comparison, the rotation rule (`changed_at`), the `missing_context` of a number with no team and the
  wording of the warning are SPEC-050 §2.5.3.2's and are named here once, by reference: two statements of
  one grammar is how the two documents came apart in the first place. What this section states is what the
  layer it governs must do — answer all four forms and report a renamed reference to its caller.
  (3) **Nothing else moves.** No signature, no `include` name, no key, no error code of this spec changes:
  the four forms are inputs to the same function, which is why `version` moves and §6's table does not.

- spec_revision 37 (2026-11-20): **round two of review: the order and the visibility of `issue_detail`'s
  two unfetched collections are declared here, where they are produced (HIFA-49, D-072).** `version`
  8 → 9: §2.2's `issue_detail` gains a guarantee a caller may rely on — the order of `relations` and the
  rows `children` and `relations` may carry — which is part of the payload of the same return type; no
  signature, command, flag, error code or key moves.
  (1) **The order of `relations` had no producer and now has this layer as its producer.** SPEC-050
  §2.4.2 and §2.5.3 declared `relations` in `READS AS` order and then the far end's `identifier`, and
  cited SQL-7 row 9 — a statement that carries **no `ORDER BY`**, so the claim was unbacked and the two
  verbs printed whatever the table handed over. The order cannot come from SQL-7 row 9 as it stands:
  the statement returns rows from both ends (`issue_id = ? OR related_issue_id = ?`) and the reading —
  `name_as_seen` — is a function of the asking issue, so the sort belongs where the pair `(row, far
  end)` exists. §2.2 now says it: `issue_detail` sorts the tuple in Python on
  `(rank(name_as_seen(direction)), far_end.identifier)`. `issue relations` inherits it because it reads
  through this call, and SPEC-030's statements do not change (D-072 §1).
  (2) **`children` and `relations` had no visibility rule.** SQL-7 rows 8 and 9 bound no `trashed`
  predicate, so a trashed child was listed by `issue show --with children` and hidden by `issue list
  --parent`, and a trashed far end appeared in `relations` while a trashed `ref` was `NotFound`. §2.2
  now declares the rule: a row the trash layer holds is absent from `children`, from `relations` and
  from `parent`, the visibility `issue list --parent` already applies through SQL-4 — one sentence,
  stated in SPEC-030 §2.6 and pointed at here rather than restated. *(Corrected at `spec_revision` 38:
  the predicate is the **whole** of what the two readers share. `issue list --parent` also binds
  `is_open = 1` by default and this read has no open axis, so a **closed** child is listed by one and
  not the other; the earlier "so one level of the hierarchy reads the same set through both verbs" was
  false and is gone, and row 7 carries the same `AND i.trashed = 0` as rows 8 and 9.)* The filter is
  unconditional — it does not follow `include_trashed`, which is about the `ref` and not about its
  neighbours. `comments` and `history` need no rule: neither table has a `trashed` column (D-072 §2,
  amended in this file's D-072 block).
  (3) **The code this demands** is one rule in this layer and one in SPEC-030's adapter, and nothing is
  written by this revision: `src/hifa/app/boards.py` sorts `relations` on the key above before it
  returns, and `src/hifa/adapters/sqlite/reads.py` adds `AND i.trashed = 0` to the parent, the children
  and the far-end `WHERE` — never to the header's, which keeps `include_trashed` working. The sort is
  here because the pair `(row, far end)` is here; the predicate is there because the row is there.

- spec_revision 39 (2026-11-20): **the `created` row stops echoing the identifier, and the one
  formatter every edge renders history with is declared (HIFA-46, D-074).** `version` 10 → 11: §2.2
  gains a read function, its `HistoryRow` and the row→wire instant (`wire_instant`) that renders the
  element's `created_at`, which are signatures this spec publishes.
  (1) **`create_issue` wrote `("created", None, saved.identifier)`** and the identifier is the identity
  of the issue the timeline already names, so every rendering had to skip a value that carried nothing.
  Step 16 of §5.1 now writes `("created", None, None)`; the rows already written are normalised by
  `migrations/004_history_created_backfill.sql` (SPEC-010 §3.7), and §7's assertion moves with the
  writer — the `created` row of `ENG-1` has `new_value` `NULL`, which is the only value this use case
  can produce.
  (2) **No edge owned the history formatter, and P2/P4 need one owner named.** §2.2 declares
  `history_rows(rows, *, states, members, parents=None, priorities=PRIORITY_LABELS, due_dates=None) ->
  HistoryPage` in `src/hifa/app/history.py`: it resolves nothing (the read builds the maps of SPEC-030
  §2.4/§2.6), it sorts oldest-first, and it answers the shapes declared beside it — so the CLI, the API
  and the two web hosts project one row and neither a template nor a route composes a sentence. `domain/`
  is untouched by it: labels arrive as strings.
  (3) **The two shapes were named and never declared, and the answer was a bare list.** `HistoryRow`
  appeared in a signature and in a `#` paragraph that described it as a dict of eleven keys, and the web's
  element disagreed with the description (a different colour key, no `actor_id`, an added `created_label`)
  while `last_activity` — which two sections claimed — was produced by nobody. The `history.py` block now
  declares `HistoryRow` (eleven typed fields), `HistoryPage` (`rows`, `window_size`, `truncated`,
  `last_activity`) and `LastActivity` (`text`, `row_id`) in the voice `AddLabelResult` is declared in, and
  §2.2's symbol table lists all three; SPEC-070 §2.3.4 projects that row under one colour key instead of
  describing a second shape. The row's one type change gets the producer it lacked: `created_at` is a
  `datetime` in `HistoryRow` and a `…Z` string in every element, and `wire_instant` — declared beside the
  formatter and called by the serializer of SPEC-050 §2.4.2, the serializer of SPEC-060 §2.4.2 and the
  read model of SPEC-070 §2.3.4 — is the row→wire step, so no route, read model or template formats an
  instant of its own.
  (4) **`priority` and `due_date` rows reached the grammar without a producer.** The grammar renders
  `priority "2"` as `High` and `due_date "2026-11-20"` as `20 Nov 2026`, and the read handed the formatter
  three maps (`states`, `members`, `parents`) — so two of the eight non-printable kinds of SPEC-030 §2.4 had
  nothing to resolve them. The module declares `PRIORITY_LABELS` (the five of `v_priority`) and
  `DUE_DATE_FORMAT` (`20 Nov 2026`), and the signature says how each arrives — `priorities` is a default
  (`= PRIORITY_LABELS`), `due_dates` defaults to `None` and `DUE_DATE_FORMAT` is the format that branch
  builds from — so both kinds have a producer that costs no statement — and the split is now stated the
  way the code has it: **three maps come from the read** (`states`, `members`, `parents`) and **two from
  this module**, with SPEC-030 §2.6 declaring only what it builds (`members`, `history_parents`, and the
  `states` tuple the third is labelled from).
  (5) **Counts.** §7 does not move: the one assertion that changed is the value of a row, not the
  number of scenarios. No error code, `# raises:` line or command is added or removed.

- spec_revision 38 (2026-11-20): **the visibility this function inherits is one predicate, not a set
  equality (HIFA-49, round three).** `version` 9 → 10: §2.2's `issue_detail` guarantee changes for the
  third pointer of the same object — `parent` is now absent when the trash layer holds it — and a
  guarantee of a return payload is what this spec's `version` tracks (rev 37 went 8 → 9 for the first
  two). No signature, command, flag, error code or key moves.
  (1) **`parent` was the third pointer.** SQL-7 row 7 resolved `parent_id` with no predicate while rows
  8 and 9 hid the same row as a child and as a far end, so one object showed a parent and hid the same
  issue one key below. SPEC-030 §2.6's sentence now covers rows 7–9 and this comment points at it.
  (2) **The claim of set equality is withdrawn.** It read "one level of the hierarchy reads the same set
  through both verbs", and the two verbs differ by an axis this read does not have: `issue list --parent`
  binds `is_open = 1` in its default view (SPEC-050 §2.5.3), so a closed child is listed there and absent
  here. What is shared is the trash predicate alone.
  (3) **What this demands of the code:** the `AND i.trashed = 0` of row 7 in
  `src/hifa/adapters/sqlite/reads.py` — the same edit as rows 8 and 9 of rev 37, one `WHERE` further up.
  Nothing of this layer's own code changes: the sort of `relations` is unchanged and no dataclass gains or
  loses a field.

- spec_revision 36 (2026-11-20): **`include` is the constant this spec declared, and the gap this spec
  claimed to have closed had not (HIFA-49, D-071).** `version` stays 8: no signature, command, flag,
  payload, return type or exit code moves, and no refusal gains a producer — the two declarations below
  are corrected to the set `DETAIL_INCLUDE` has carried since §2.2 was written, which is also the set
  SPEC-030 §2.6 and the adapter enforce, so no caller that worked can break.
  (1) **`issue_detail`'s `raises:` line published five `include` names and the constant in the same §2.2
  block published three.** `relations` and `children` are not gated by `include` at all: SQL-7 rows 8 and 9
  run on **every** call, which is why the constant is `{comments, attachments, history}` and why the
  adapter answers any other name with `Validation(field="include", rule="INCLUDE_INVALID")`. The line and
  §6's `INCLUDE_INVALID` row now say the constant's three names and why the other two are not names. This
  mattered outside the two sentences: SPEC-050 §2.5.3.2 maps `issue show --with` onto that argument, and a
  mapping written against the inflated set would pass `relations` and raise on a read the CLI must support
  (rev 6's own note already said "`issue_detail` rejects any other `include` name").
  (2) **The `spec_revision` 2 block claimed GAP-01…GAP-06 were closed and GAP-06 was still open.** It
  asserted that all six gaps of 050 §2.3.1 were closed while that table still carried the GAP-06 row for
  `issue show --with`. Corrected in place with a pointer, not deleted: GAP-06 was the detail read
  (closed by the payloads 050 §2.5.3.2 declares), and the attachments half never was
  a read — `add_attachment` is declared here, implemented nowhere, and is the only writer of `attachment`
  (§3.1) — so 050 re-gaps it as GAP-07. Nothing of this spec's contract for `add_attachment` changes: it
  keeps its signature, its `# raises:` line, its §3.1 row and its §6 cells for the revision that
  implements it (the same ground rev 7 stood on for `archive_team`).
  §7 does not move, and the `.feature` corpus moves by **one prose comment** and nothing else:
  `specs/acceptance/001-mvp-v1/07-hierarchy-relations.feature` said `issue show --with children` was
  "staying GAP-06" and now points at SPEC-050 §2.5.3.2 (admitted in SPEC-050's note for this same
  revision). No scenario, step or expected value of this layer changes — the sentence here used to claim
  the corpus did not move at all, which was false the moment that comment was edited.

- spec_revision 35 (2026-11-20): **round three: the `replaced` rule covers a trailing no-op, the
  `LABEL_NOT_FOUND` row names its two producers, the edge conversion is stated, and the bump the
  refusals earned is taken (HIFA-14, D-070's third amendment).** `version` 7 → 8: §2.2's `restore_label`
  `raises:` line gains a refusal (rev 34), §6's `UNIQUE_LABEL_NAME` row and the `restore_label` matrix
  cell gain it and §7 a scenario, which is exactly the ground on which rev 33 went 6 → 7 — a refusal a
  use case can now produce is a member of the contract this layer publishes, not a detail of an existing
  one. Rev 34's "`version` stays 7" was wrong on that ground and is corrected here.
  (1) **`replaced` had two rules in one paragraph.** §2.2's `add_label` line, §5.6 and the code
  (`replaced[0] if replaced else None` per call) answer one `replaced` per `AddLabel`, and SPEC-050's
  envelope keeps the **last non-null** one across the call; the headline rev 34 wrote ("the sibling the
  last write took off") yields `null` for `issue label ENG-1 high other` on `Medium` while the code and
  the rest of the paragraph yield `Medium`. One rule now, in SPEC-050 §2.4.3: the last non-null
  `replaced` **of the call**, `null` only when no write of the call displaced anything, with the
  trailing no-op stated as its own case and a §7 scenario pinning it.
  (2) **§6's `LABEL_NOT_FOUND` row said "`add_label` only".** §2.2's line and §5.1 step 10 had given the
  code two producers since rev 33 and the matrix already listed it in `create_issue`'s cell, so rev 34's
  claim that all three agreed was wrong about the row: its producer column now names `add_label` and
  `create_issue`'s `-l` path and the row says `unlabel` (`remove_label`) answers `NotFound` instead.
  (3) **The accessor-to-wire conversion is named, with its scope.** §6's payload paragraph now says
  where the mapping stops being a mapping (`cli/errors.py::error_details_for` publishes `null` for a
  single-detail refusal and the list of `{field, message}` only when several are reported), which test
  files pin the old dict shape and move with the change, and that the API half is vacuous at this
  revision (`src/hifa/api/` holds `__init__.py` alone) — the promise of "the API's equivalent" is
  withdrawn.
  (4) **`ref`'s resolution paragraph pointed at the envelope.** §2.2's comment said "§4.1 R22 says which
  key the message and `details` carry"; it now says which key the **message** carries and which keys the
  exception's accessor merges, and that the wire `details` is `null`.
  §7 stays at 59 scenarios (rev 34's `restore_label` scenario already covers the refusal the bump is
  about); REQ-F040-38 still counts ten; the `.feature` corpus does not move — 17 files and 240
  scenarios.

- spec_revision 34 (2026-11-20): **round two of the label review: one wire shape for `details`, the
  `replaced` sibling, and the two writers round one missed (HIFA-14, D-070's amendment).** `version`
  stays 7: §2.2 keeps the `def`s it declares, and what changes is what they publish — a detail of R22's
  contract, not a new member of it.
  (1) **`details` had two shapes on the wire.** R22 described the ambiguity mapping as if an edge
  published it, while §6 and SPEC-060 §6.3 publish `details` as `null` or a list of `{field, message}`.
  The mapping is the exception's accessor (`exc.details`, SPEC-020 §2.6) and the wire `details` of a
  `LABEL_AMBIGUOUS` envelope is **`null`**; the names and, for a mixed set, the level keys live in
  `message`, which is complete on its own — the split D-062 fixed for `field`. R22, §6's row, REQ-F040-38
  and §6's payload paragraph say it once, the same way.
  (2) **`LABEL_NOT_FOUND` had two scopes.** §2.2's `add_label` line called it "this verb alone", §6's note
  "its only producer" and §6's matrix cell already gave it to `create_issue`. All three now say the same
  thing: `add_label` and `create_issue`'s `-l` path; `unlabel` answers `NotFound`.
  (3) **`restore_label` can create the pair R22 forbids.** "Every path that writes a `label` row" left
  out the one write that makes a row **live** again: restoring a retired `Bug` beside a live `bug`
  produces exactly the state §1 refuses. It now refuses with
  `Conflict(rule='UNIQUE_LABEL_NAME', field='name')` when its own level holds a live case variant, with a
  cell in §6 and a scenario in §7.
  (4) **`hifa import` was called a writer that already behaved.** SPEC-080 R10 preferred the
  `team_id IS NOT NULL` row across `(workspace) OR (team)` — a silent pick. It now reads one level at a
  time and rejects the row with `ambiguous_label`; §4.1's writer bullet says so instead of the false
  claim.
  (5) **`create_label`'s ambiguous `parent` is declared here and lands in the implementation PR**
  (`feat/labels-impl`, HIFA-14), in its next commit, as does `restore_label`'s refusal; §7 says which two
  scenarios are the target rather than the measured build.
  §7 goes 58 → **59** inline scenarios and REQ-F040-38 counts ten; the `.feature` corpus does not move —
  17 files and 240 scenarios.

- spec_revision 33 (2026-11-20): **a label name can be ambiguous inside one level, and this spec said it
  could not (HIFA-14, review of the label implementation, D-070).** `version` 6 → 7: §2.2's `raises:`
  lines gain a refusal on four more functions and §6's `LABEL_AMBIGUOUS` row, its matrix cells and its
  note are the contract §7 asserts.
  (1) **The false universal.** R22 said "`LABEL_AMBIGUOUS` always means two teams and never one team
  twice" and §6's note said the code "appears in two cells and nowhere else … no issue-scoped reference
  and no list can raise it". Both were false against the schema: `uq_label_team`/`uq_label_ws` compare
  **binary** while every resolution of a name compares case-insensitively, so `Bug` and `bug` coexist at
  one level — measured on a migrated database, `hifa issue label ENG-1 bug` attached `Bug` (the wrong
  row) and `hifa label show bug` answered `LABEL_AMBIGUOUS` while naming one team. Resolution is now one
  rule over **one scope step** (§4.1 R22): more than one matching row inside a step is the refusal, its
  `details` name the spellings, the team keys stand for a set that spans levels, and a **ULID** never
  reaches it. `add_label`, `remove_label`, `create_label` (its parent) and `create_issue` join the four
  catalogue references; §2.2, §4.1, §4.2 (REQ-F040-38), §5.6 step 4 and §6 say the same thing.
  (2) **The second spelling is refused at the write.** `create_label` and a rename answer
  `Conflict(rule='UNIQUE_LABEL_NAME', field='name')` for a case variant at the label's own level, retired
  rows included, while a row may change its own case and a variant at another level is a second label.
  Why it is a rule of the use case and not of the index — `COLLATE NOCASE` inside the two partial unique
  indexes is an applied migration — is stated once, in R22, and recorded in D-070.
  (3) **`init` is a writer of the `label` table, and R22 said it was not.** Its lead sentence named four
  writers; the seed is the fifth. §5.2 step 8 now resolves the four names case-insensitively
  (SPEC-100 R11bis), so a legal rename cannot make `init` write a second spelling.
  (4) **§5.6 promised a history row with no clock read.** `HistoryRepo.record(…, *, now: datetime)` has
  no default, so the sentence was unsatisfiable; it now says what it meant — the DELETE stamps nothing
  (`issue_label` carries no timestamp) and the one clock read of the call is the `now` that row needs —
  and the no-op guard's "no write, no clock" stays, because it is satisfiable.
  (5) **`create_label`'s row published a 404 its flow cannot raise.** `NotFound(label)` leaves §2.2's
  `raises:` line and §6's matrix cell; a parent that does not exist at its level is
  `LABEL_GROUP_INVALID(field='parent')`.
  (6) **`update_issue` inherited the new code by reference.** Its `raises:` line and its §6 cell said
  "those of `create_issue`", which would have added a refusal to a use case that carries no label at all;
  both now say so, in one clause.
  §7 goes 54 → **58** inline scenarios and REQ-F040-38 counts nine; the `.feature` corpus does not move —
  17 files and 240 scenarios.

- spec_revision 32 (2026-11-20): **`parse_query` is the application layer's, and the table of edge names
  said otherwise (HIFA-7, second review round).** `version` stays 6: §2.2 declares the same `def`s it
  declared, and the only change is to a classification of §4's reference table. `parse_query` sat in the
  list of "edge names that are NOT part of the port" as a "CLI/JS helper" while SPEC-090 §2.3 puts it in
  `app/search.py` and SPEC-070's route table calls `app.search.parse_query(q)` — an application symbol
  filed as edge code, which is the one direction A3 forbids the edges to move in. It is out of that table;
  a paragraph under it says where the function lives and why it gets no §2.2 row of its own; and the
  older bullet of this Notes section that repeated the mistake (the presentation-helper inventory) is
  corrected in place, because it is a claim about the contract and not a record of an event. The three
  edges' calls are unchanged, and so is the `search_issues` row of the same table.
- spec_revision 31 (2026-11-20): **`search_issues` takes the instant, and this is the only port of the
  read family that does** (HIFA-7 review round). `version` 5 → 6: §2.2's declaration gains
  `*, now: datetime`, `now` aware and in UTC, and the paragraph of §1 says why — a read use case has no
  unit of work to carry a clock, and a clock inside `app/` is what A2 forbids, so the edge that owns the
  clock passes the instant down and SPEC-090 R13 derives `today` from it in the query's timezone. The
  signature is the one SPEC-090 §2.3 declares, character for character, because a port two specs spell
  differently is two ports. Two smaller alignments in the same round: the `search_issues` row of §6's
  raise table now names the four codes SPEC-090 §6 owns (`query_empty`, `query_too_long`,
  `invalid_limit`, `invalid_filter`) instead of the `QUERY_EMPTY` this table would have spelled in its
  own vocabulary — one refusal, one code, and the owner is the section that publishes the sentences — and
  the row is split from the `issue_detail`/`list_*` one, which has no search refusal in it. No other
  signature, behaviour or envelope moves, and every other edge still calls the same functions it called.
- spec_revision 30 (2026-11-20): **one spelling for the noun a move cannot find, and one statement of the
  set (HIFA-14, D-062).** §5.2's declared raise for a `--state` that resolves to nothing spelled its noun
  after the SQL table, and the two `raises:` lines of §2 (`move_issue`, `rebalance_board`) spelled it the
  same way, while §2.2's `update_issue` line said `NotFound(issue|state|…)` for the same missing target,
  §6's `NOT_FOUND` row listed `state` among its nouns, and SPEC-050 §2.5.3 published `field: "state"` for
  that exact input — so one resource had two published spellings and the one a client would have read was
  an implementation name. All three sites now say `state`, the noun the flag itself names and both edges
  publish, and §6's row states that it is the one statement of the set: no edge and no `raises:` line
  re-decides a noun. The same revision fixes the sentence under §6's table, which called the payload "the
  one of SPEC-020 §6" and had that section list `resource`/`key` inside `details` — §6 now points at
  SPEC-060 §6.3 and SPEC-050 §2.4.5 for the envelope and keeps only the accessor this layer guarantees
  (D-062). `version` stays 5: no signature, no exception class, no rule and no envelope member of §2
  changes — the name of a resource is not a signature, and the two edges already published `state`.

- spec_revision 29 (2026-11-20): **the rename of a retired label has a scenario on this side too, and
  this file stops saying "5" (HIFA-14, D-061, D-062).** Revision 28 made a retired row reachable by
  name for the four catalogue verbs and stated it in §2.2, R22 and REQ-F040-38, but the only walks §7
  pinned were the repeated retire and the undo of one: the rename was the third verb of the same clause
  and had no step, so a rule of this layer rested on a count that said five and on a scenario of another
  layer. §7 gains it under `@REQ-F040-38` — `update_label` on the name `infra` of a retired row reads
  `platform` and leaves `retired_at` as it was — and REQ-F040-38 now counts six. The flag-level refusal
  of `--clear-description` with `-d/--description` gets no scenario here on purpose: it is an
  `InvalidOption` of SPEC-050 §2.5.4/§6, this layer never sees a flag, and §6 has no `rule` for it — the
  pair is pinned where it is declared (`09-labels.feature`). `version` stays 5: no signature, no
  exception class and no rule of §2 changes; a scenario and a count are §4.2 and §7.

- spec_revision 28 (2026-11-20): **a catalogue verb sees the retired label it was asked to act on
  (HIFA-14, D-061).** §4.1 R22, §2.2's `label_detail` comment and REQ-F040-38 said a catalogue-scoped
  name resolves with `LabelRepo.list` and "no team filter", which is the read default
  `include_retired=False` of §2.2 — that drops every retired row, so `label archive infra --undo` on a
  retired label resolved `None` and answered `NotFound`/exit 3 where SPEC-050 §2.5.4 and
  `09-labels.feature` say exit 0, and the double retire and the rename of a retired row were
  unreachable by name for the same reason. The four catalogue verbs now resolve with
  `LabelRepo.list(..., include_retired=True)`, stated identically in §2.2, R22 and REQ-F040-38, and
  `LABEL_AMBIGUOUS` is judged over that same set: a retired `Bug` of one team and a live one of
  another is ambiguous, while two rows with one name in the same team cannot exist because the partial
  indexes count retired rows (SPEC-010 R6, D-010). The display default does not move — `list_labels`
  still hides retired rows unless `--all`, and §2.2 now says in one sentence why a read that renders a
  catalogue and a write that acts on one reference need different visibility. Also here: R22's lead
  sentence names the three catalogue writes plus the read and keeps `create_label.parent` outside
  them; the §6 matrix rows `create_label` alone, because it cannot raise `LABEL_AMBIGUOUS`;
  `UNIQUE_LABEL_NAME`'s producer cell gains `add_label` under `create_if_missing`, which `# raises:`,
  the `add_label` Conflict cell and SPEC-050 §2.5.3 already said. `version` stays at 5: no signature,
  field or command changes — the four verbs already existed and their scope was always "the
  catalogue".

- spec_revision 27 (2026-11-20): **the label contract closes the loops revision 26 opened, and one of
  them was a bug (HIFA-14, D-061).** (1) The `singleSelect` replacement no longer treats the incoming
  label as its own sibling: §5.6 step 6 reads the group's rows with `l.id != label.id`, step 7 returns
  the no-op when the label is already linked **and** no sibling is present, and R10's second bullet keeps
  the cleanup case (an inconsistent row set writes the detach rows and answers the first sibling in
  `label.name` ASC). (2) `validate_label_scope` raises `Conflict(rule='LABEL_RETIRED')` — SPEC-020 §2.5,
  §6 and this §6 now say so, `create_issue`'s `Conflict` cell gains the code, and exit 4 / 409 is what
  §2.2's table and SPEC-050 §2.5.3 already promised. (3) `remove_label` stops inheriting `add_label`'s
  steps: a **name** that resolves nowhere is `NotFound(resource='label')` (exit 3) on `remove_label` and
  stays `Validation(rule='LABEL_NOT_FOUND')` (exit 2) on `add_label`, and the asymmetry is stated per
  verb in §2.2, §5.6 and the §6 matrix. (4) `ref` resolution is one rule per kind of reference —
  issue-scoped (the issue's team, then the workspace, never ambiguous), catalogue-scoped (the whole
  workspace, `LABEL_AMBIGUOUS` on two teams) and `create_label.parent` (resolved at the label's own
  level) — and §2.2, R22 and REQ-F040-38 say the same thing. (5) The §6 matrix moves `LABEL_AMBIGUOUS`
  off the reads that cannot raise it and gives `list_labels` and `label_detail` their own rows.
  (6) `AddLabelResult` is declared as a block, not only in prose. (7) The double-retire refusal
  (`Conflict(rule='LABEL_RETIRED')`) that REQ-F040-38 claimed now has the scenario §7 counts.
  `version` stays at 5: no symbol, field or command appears that revision 26 did not name — the
  corrections are the contract revision 26 meant.

- spec_revision 26 (2026-11-20): **the label surface becomes a contract the code can be written from
  (HIFA-14, D-061).** Every label function of §2.2 existed here and none of them could be implemented
  without guessing. `add_label` returned an `Issue` and therefore had nowhere to report the
  `singleSelect` replacement REQ-F024 has required since the first revision of the vertical: it now
  returns `AddLabelResult(issue, replaced)`, performs the replacement in the same transaction
  (detach rows first, then the insert, all in §5.6) and records it as its own `('label', <name>, NULL)`
  history row. `CreateLabel` gained `group_type` — the flag `hifa label add --group` had no field to
  land in, so a group could be created without the type the schema and the replacement rule both need —
  and its `__post_init__` rule was inverted (it *required* a parent for a group, which the DDL `CHECK`
  forbids); `UpdateLabel.color` stops accepting `None`, because the column cannot be NULL. `RestoreLabel`
  and `restore_label` are new: `hifa label archive --undo` was published in SPEC-050 with no use case
  behind it, the exact shape D-031 rejected for `team archive`. Four refusals joined §6 —
  `LABEL_IN_USE` (retiring something an issue wears), `LABEL_NOT_RETIRED` (the undo of that),
  `LABEL_NAME_EMPTY` and `LABEL_AMBIGUOUS` (a name two teams share, which the port has no team scope to
  narrow) — and R22 states the catalogue in one place: what `create_label` defaults, what
  `update_label` may and may not change, what "in use" means (`count_uses > 0`, any layer) and that
  `create_if_missing` creates in the **issue's team**. R10 keeps its idempotency and gains the
  replacement. Two smaller holes closed on the way: `add_label`/`remove_label` were declared under the
  `issues.py` block of §2.2 while §2's symbol table gives them `labels`, and both now carry the
  `ISSUE_TRASHED` refusal every other write of the row has. The §7 scenario that named a rule no table
  contains (`LABEL_SCOPE`) now names `LABEL_GROUP_INVALID`. `version` 5: a return type, a command field,
  a new command and four codes are the public contract. The dashboard half —
  `POST|DELETE /_/issues/{identifier}/labels` — is **not** in this revision: it is HIFA-61, and the
  parity rows that carry the debt are T-20.3's step.

- spec_revision 25 (2026-11-17): **a comment is a write, so it obeys the two rules a write obeys (D-060).**
  This spec declared `comment_on_issue` and then said nothing about the two things that decide whether
  it can run: the layer the issue is in, and how deep a thread may go. R20 excluded it by name from the
  archive rule — "the product has no declared semantics for them under archive yet" — while D-059 already
  asserted in prose that a trashed issue "cannot be edited, moved, commented or relabelled, because those
  writes refuse with `ISSUE_TRASHED`", a refusal this §6 did not carry. One of the two had to give. The
  comment now carries the same pair as every other write to the row: `Validation(rule='ISSUE_TRASHED')`
  for the trash and `InvalidTransition(rule='ISSUE_ARCHIVED')` for the archive, raised before the parent
  is resolved, and the dashboard stops rendering its composer for an issue in either layer — a page that
  says `Restore` and nothing else cannot also offer a box to type into. Depth was the other half:
  `REQ-F022` promised a thread "maximum depth 3" and no rule anywhere produced, counted or refused it.
  `comment_on_issue` now counts the chain with the parent it already reads, and refuses the reply that
  would sit deeper with `Validation(rule='COMMENT_DEPTH_EXCEEDED', field='parent_id')`, inserting nothing;
  a root comment is depth 1, so the deepest reply that lands is depth 3. `COMMENT_PARENT_MISMATCH` and
  `BODY_EMPTY` also gain the `field` the web's per-field refusal needs to key on. `spec_revision` 25;
  `version` stays 4, because no signature and no new use case moved — what a caller learns is that two
  refusals it could always have received are now declared.

- spec_revision 24 (2026-11-17): **the detail read can be asked to look through the trash, and that
  argument is the only thing that changed (D-059).** R21 said `issue_detail` "still answers `None` for an
  issue the trash layer hides", and drew a conclusion from it — `trashed` is "**always `False`** on a detail
  this read returns" — while SPEC-070 §2.6.9 promised that "the panel of an archived **or trashed** issue
  renders `Restore` and nothing else". Both sentences were in the corpus on the same day (rev 23 here,
  rev 22 there) and only one of them could be true. The dashboard's promise wins, because it is the one a
  reader is given an instruction for: the `422` `ISSUE_TRASHED` of §6 says `ENG-13 is in the trash; restore
  it first`, and a refusal whose instruction has no page behind it is a dead end. `issue_detail` therefore
  gains `include_trashed: bool = False` (§2.2) and R21 states what each value does: the default is
  statement 1's `i.trashed = 0` and the `NotFound` that follows from it — every caller in the tree, every
  listing, every count, the row and card fragments, and
  `tests/integration/db/test_reads_detail.py::test_a_trashed_issue_has_no_detail` keep it — and
  `include_trashed=True` drops that one predicate and nothing else. **The counts do not move:** SQL-7 is
  the same **12** statements with `DETAIL_INCLUDE` and the same **8** with an empty `include`, because a
  predicate is not a statement; what the keyword buys is the row, not a read. Its only consumer is
  SPEC-070 §2.1.1 (the detail page and the panel of a trashed issue), and the two specs' agreement on that
  one call is the point: a render of an issue is still one call on one connection (rev 23's rule), which a
  second `trashed_detail` read would have broken by construction. `version` moves 3 → 4 and not only
  `spec_revision`, because §2.2 is the public contract and a signature is what it declares: the keyword is
  additive and defaulted, but a caller that regenerated this layer from the spec has to write it. The
  reasoning, the rejected alternatives (a `/trash` listing; leaving the trash unreachable) and the price
  (the trash is reachable by identifier and is still enumerated only by `hifa issue list --trashed`) are
  D-059's, not repeated here.
- spec_revision 23 (2026-11-16): **a render of an issue is served by one read on one connection
  (HIFA-55).** R21 states it: `issue_detail` carries the archive flags and the team's non-archived
  states, so the page, the panel and the refusal that re-renders a write compose their model from the
  one call the route already makes. Before it, every one of those renders opened a second read of the
  same issue — measured on this tree with `set_trace_callback`: `_issue_detail_extras` added a
  connection and 6 statements per render, on top of the detail read's **11 → 12** with
  `DETAIL_INCLUDE` and **7 → 8** with an empty `include` (row 16 is the statement this revision
  adds), on top of the one a project, a cycle, a parent, an assignee or a creator adds when the row carries its
  id and the one each relation adds — and the issue could change between the two snapshots. The
  fields themselves are SPEC-030 §2.6's (rev 11) and the shape there is additive and defaulted; no
  signature, command field, envelope, exit code or HTTP status moves, so `version` stays at 3.
  **Why a revision and not a `D-0NN`:** this layer adds no rule and settles no
  conflict. R19 already says the read models are consumed as SPEC-030 declares them and P4/A1/A3
  already forbid an edge reading the database, so the helper was a violation of existing rules rather
  than a trade-off nobody had taken; the correction is one paragraph in the spec that was wrong and
  the fields are declared by their owner. A decision entry is for the day an edge needs a fact the
  read does not carry and the corpus has to choose between widening the read and moving the rule —
  not for a read that was simply incomplete.
- spec_revision 22 (2026-11-16): **the seed `create_team` writes is seven states wide (D-058).**
  REQ-F040-14 counts seven, and the §7 scenario stops claiming "one per type": the shared `In Review`
  carries `started`, the same type as `In Progress`, so a team seeded by this layer holds one type twice
  and the six types remain six. Nothing in this layer changes with it — `create_team` still iterates the
  tuple and writes it in one transaction — and §9's provenance bullet stops restating the list, which had
  drifted from SPEC-100 §2.5 for a year. The use cases of `state` are untouched: `create_state` already
  accepted a type that another state of the team carries, and no uniqueness rule on `type` exists in
  SPEC-010 or SPEC-020 to relax. `version` stays at 3: no signature, command field or error code moves.
- spec_revision 21 (2026-11-13): **the web edge does not send `rebalance`, and it was never able to
  (D-052).** The third row of §5.2 described the payload as `{state_id, sort_order, rebalance?}` and
  built `rebalance=true` "if the client's gap was `< 1e-4`": SPEC-070 R9/R10 declare
  `{state_id, before, after}` and forbid the client from sending `rebalance` or a position, so the row
  was wrong about the payload and about the number. It now names the two anchors and the single
  anchor the client sends. The two remaining attributions of `sort_order` to the web edge (R8 and step 8
  of §5.2) now name the edge that really sends it, the API (`IssueMove`, 060), and the corrected web row
  keeps the mapping it had lost: a drop with **neither** anchor is `position="last"` (SPEC-050 §2.5.3,
  `MoveIssue.position` default). R9 trigger 3 stops citing the web edge as the setter of
  `cmd.rebalance`: it is the internal forcing switch, with no edge setting it in v1. The threshold is
  the `MIN_GAP = 1e-6` of SPEC-020 §2.4 throughout; no other threshold is quoted anywhere else in this
  spec. No command field, signature or exit code changed — `MoveIssue.rebalance` stays — so `version`
  stays at 3.
- spec_revision 20 (2026-11-13): **the blocked read is declared, and its predicate is cited (D-048).**
  §2.2 gains `list_blocked(db, *, team=None) -> tuple[IssueListItem, ...]` — the read behind
  `hifa issue blocked` (SPEC-050 §2.5.3) — with `NotFound(team)` as its only refusal, `identifier` ASC
  as its order and no cursor, no limit and no total. The predicate is not written here: it is the
  derived verdict of SPEC-020 §4.1 R7 (`is_hard` + `WorkflowStateType.is_terminal` of the blocker,
  D-046) computed by `blocked_view` of SPEC-030 §2.6 (SQL-10), so this layer transports a read and
  decides no rule. `blocked_by` stays a name: no command, field or code of this layer carries it. §2.1
  exports the name and §6 gives the read its own matrix row with no `Validation` code — it is the one
  read that cannot raise `INVALID_CURSOR`, `LIMIT_RANGE` or `ORDER_INVALID`, because it has none of
  those knobs. No existing signature, envelope or exit code changed, so `version` stays at 3.

- spec_revision 19 (2026-11-13): **every code of D-047 appears in a `# raises:` list, and the lists match
  §5.1 and §6.** §2.2 says "what is not listed is not raised", but `create_issue` declared a bare
  `Validation`, which left `PARENT_SELF`, `PARENT_TEAM_MISMATCH`, `PARENT_CYCLE` and
  `PARENT_DEPTH_EXCEEDED` — the four refusals §5.1 step 9 raises — outside every `# raises:` line, and
  `update_issue` could inherit them only by reference. `create_issue` now names the four `PARENT_*` codes
  and the field/label/cross-reference rules of steps 4-11, `update_issue` names the four again inside
  "those of `create_issue`", and the rev-18 note that claimed both lines already listed them is corrected
  to describe what the file says. `unrelate_issues` keeps `COMMAND_FIELD` alone and says why: a delete
  validates neither the workspace nor the self-edge. The `create_issue` row of §6 picks up the five codes
  the step list already raised and the matrix was missing (`TITLE_EMPTY`, `TITLE_TOO_LONG`,
  `PRIORITY_OUT_OF_RANGE`, `LABEL_NOT_FOUND`, `CYCLE_TEAM_MISMATCH`), so the matrix and the signature
  agree. R11 also names `import_json` as the other caller of `canonical_pair` (D-045). No signature,
  exit bucket or HTTP mapping changed.
- spec_revision 18 (2026-11-13): **the relation and hierarchy writes follow the domain table and
  publish every code they can raise (D-045, D-046, D-047).** R11 stops saying that the symmetric types
  are stored "in the order they arrive": the pair reaches the repository normalised by
  `RelationType.canonical_pair`, so the reversed pair of an existing edge is the same triple and the
  `RELATION_DUPLICATE`; `blocked_by` is the input alias on `relate` **and** on `unrelate`, which
  addresses the row it created, and §2.1 declares that these two `type` fields are the one exception to
  the `__post_init__` normalisation, because `parse` answers the swap as well. `relate_issues` declares
  `COMMAND_FIELD|RELATION_SELF|RELATION_WORKSPACE_MISMATCH` and `unrelate_issues` declares
  `COMMAND_FIELD` (a delete validates neither the scope nor the self-edge, so it raises neither);
  `create_issue` declares the four `PARENT_*` codes next to its field and cross-reference rules and
  `update_issue` declares them again as part of "those of `create_issue`", §5.4 counts the height of the moved
  subtree with `list_children` (the reparent is bounded like a create) and §3.1/§3.2/§6 list the reads,
  the invariants and the codes once. No public signature changed; the exit and HTTP buckets are the
  ones SPEC-020 §6 and D-014 already declare.
- spec_revision 17 (2026-11-13): **the listing port has one shape.** `§2.3` and `§5.3`
  described the same function once as taking a unit of work and once as taking the database;
  `ListFilters` already carries `limit`, `cursor`, `order` and `reverse` (D-011), so the extra
  parameters had no content and the two forms would have built two listings.
- spec_revision 16 (2026-11-13): **the cursor is compared against the token the adapter encodes.** §5.3
  step 3 already derived `dir` in lowercase and step 4 already compared `f"{order}:{dir}"`, which is the
  canonical form of SPEC-030 §2.6.2; the steps now say so, so the validation cannot be read as accepting
  the uppercase SQL keyword. The encoder of SPEC-030 §2.6.2 emits the same lowercase form, which is the
  pair this step accepts. No signature, rule name or error code changed.
- spec_revision 15 (2026-11-13): **the position of the rows without a value is not a direction (D-044).**
  R18 stated that `NULL` goes to the end in both directions and SPEC-030 §2.6.1 built the `ORDER BY`
  from a single `dir` that inverted the key **and** the sentinel which carried the absence, which sent
  the undated rows and `No priority` to the top under `reverse`. D-044 keeps R18 and states the order
  in two parts — `(<sort_key> IS NULL) ASC` first, then the key and the `issue.id` tie-breaker in
  `dir` — so `reverse` inverts the sequence of values and never the treatment of the absence. R18
  drops the open point and points at the two forms of the keyset predicate that SPEC-030 §2.6.1 now
  declares; §5.3 stops publishing a tuple comparison against a possibly `NULL` anchor, which returned
  no row and ended the listing silently; the `total` flow rule says why the order stays total across
  the rows without a value. No signature changed.
- spec_revision 14 (2026-11-13): **`list_issues` is closed on the points an implementer had to
  invent.** (1) §5.3 stops deriving the page: the adapter asks for `limit + 1`, trims and encodes
  `next_cursor` (SPEC-030 §2.6.2), so the caller passes the user's `limit` — passing `limit + 1` from
  here made `limit=200` exceed the 1-200 range of `ListFilters` — and the step that read
  `items[-1].sort_key`, a field `IssueListItem` does not declare, is gone. (2) The cursor is validated
  against `f"{order}:{dir}"`: a cursor from another order **or from the other direction** is
  `INVALID_CURSOR`, and one whose anchor is absent from the team is rejected instead of restarting
  silently at page 1. (3) The flow rules say what this layer must **not** reinterpret — the family
  semantics of `ListFilters` (OR inside state/state-type/priority, AND for labels and across families,
  SPEC-030 §2.6), the direction of each order (SPEC-030 §2.6.1) and the absence of a total
  (`IssuePage` has no `total`; the `total_estimate` key is an edge constant, REQ-N008). R18 and the
  `INVALID_CURSOR` row of §6 carry the same readings. No public signature changed.
- spec_revision 13 (2026-11-13): **one table decides which milestone a state type stamps.**
  §3.2 declares `apply_milestones` for an issue that already exists and for one that does not,
  so the creation path and the move path read the same table instead of carrying a copy each.
- spec_revision 12 (2026-11-13): **every condition a write enforces is named by the function that
  enforces it.** `update_issue` publishes `TEAM_ARCHIVED` among its own conditions instead of
  inheriting it implicitly, so the list of refusals of the edit path is complete on the page
  the implementer reads.
- spec_revision 11 (2026-11-13): **the column check names the predicate the domain declares.**
  §5.2 step 6 calls `ranking.needs_rebalance`, so a move that would close the fractional gap
  rebalances the column in the same transaction instead of depending on a name the ranking
  module does not provide.
- spec_revision 10 (2026-11-13): **the position and `updated_at` rules have one reading each.** (1) §5.2
  step 7 states the only source of `None` — R8 idempotency, when the issue already is the first or the last
  element of the column it lives in — and leaves `ranking.last([])` for the empty column of a real move;
  step 10 records the `board_order` row only when the new position differs from the stored one, so a `move`
  to the current state appends nothing. (2) §2.1 lists in `UpdateIssue` the columns a `state` edit writes
  (`board_order` and the milestones) and stops calling `sort_order`/`sub_issue_sort_order` unwritable: they
  belong to `create_issue`, `reorder_issue` and `rebalance_board`. (3) §2.1 and R3 say what the archive axis
  does: `archive_issue` stamps `archived_at` and leaves `updated_at` alone, `trash_issue` writes `trashed`
  together with it. (4) §6 counts four `Validation` conditions behind a refused transition.
- spec_revision 9 (2026-11-13): **the write contract is closed on the points that still admitted two
  readings; `version` 3 because the behaviour of the write verbs and of their errors changes.** (1) R20
  gains `reorder_issue` — a drag inside a column is a write of the issue — and names the field it
  reports, `field='ref'`, the same identifier at every edge; the five use cases that raise it declare
  `InvalidTransition(ISSUE_ARCHIVED)` in `# raises:` and in the §6 matrix, which is the one place that
  rule is visible to a test. (2) R12 stops claiming that the layers are symmetric: an archived issue
  can be trashed, a trashed issue is restored before it is archived. (3) History values reach
  `HistoryRepo.record` as text, which is the type its signature takes: `_text`/`_text_rows` convert
  them when `changes` is built, so no flow hands the repo a `datetime` or a `float`. (4) §5.2 step 7
  seeds an empty target column with `ranking.last([])` and bounds the R8 idempotency to the column the
  issue already lives in — otherwise a move into a shorter column is a silent no-op that can repeat a
  `board_order`; the returned `Issue` carries the new position. (5) §5.4 reads the clock before R7
  derives a milestone, keeps `sub_issue_sort_order` on reparent, and §3.1 lists the two reads an update
  makes when it moves; §2.1 lists `ReorderIssue` and `RebalanceBoard` among the commands that write a
  position column. (6) `archive` and `restore` state what they do to `updated_at` (§5.5, R12) and §5.5
  reads the clock once, after the no-op branch returns. (7) The priority rule is
  `PRIORITY_OUT_OF_RANGE` everywhere — the name SPEC-020 §2.4 exports — and the error map §6 publishes
  is the one D-042 records for the three edges.
- spec_revision 8 (2026-11-13): **the three writes an issue was missing are declared.** §5.2
  fixes how the target state of a move is resolved and where the issue lands in the target
  column; §5.4 fixes the resolution order of an update, which error wins when a command carries
  several invalid fields, and the diff that decides which columns reach the history — a command
  that changes nothing writes nothing; §5.5 fixes the layered axis of archiving, trashing and
  restoring. The signatures of §2.2 are unchanged: this revision completes them.
- spec_revision 7 (2026-11-11): **`update_team` and `archive_team` are declared, not implemented
  (D-031).** §2.2 gains a status paragraph and an inline `# status:` comment on `archive_team`; the
  signature, its `# raises:` line, §3.1 and the §6 error rows are unchanged, because they are the
  contract of the function for the revision that implements it. The decision exists because SPEC-050
  declared a `team archive` command for this use case while this spec declared the opposite error
  classes for the same edge (`Validation` ⇒ 2 vs `Conflict` ⇒ 4 vs idempotent ⇒ 0). Deferring the
  function with `update_team` removes the command from the CLI surface and leaves one authority
  (this spec) for the day the semantics are settled.
- spec_revision 6 (2026-11-11): **the panel passes `DETAIL_INCLUDE` (D-029).** The §2.2 comment
  claimed that the panel and the row/card fragments both call `issue_detail(db, ref)` with no
  `include`; the panel renders the comments, so it is the detail page and the panel that pass the
  constant, and only the row/card fragments stay collection-free. `issue_detail` rejects any other
  `include` name with `Validation(field="include", rule="INCLUDE_INVALID")` (§2.2, §6). The
  frontmatter is set to 6 so the field agrees with the newest entry here (the previous one was
  written as 5 while the field still read 4).
- spec_revision 5 (2026-11-11): **the dashboard's contract, closed against SPEC-030 and SPEC-070
  (D-025, D-027).** (1) `q` stops being an unsupported filter: it is a **title filter** declared in
  `ListFilters` (SPEC-030 §2.6), so the three places that rejected it — the §5 pseudocode comment,
  the §5 flow rule and the §6 error-table row — are gone, and the rule also leaves the §6 use-case
  matrix because no use case can raise it any more. §5 now says what it should: "`q` is a title
  filter, not search: workspace search is SPEC-090 / `search_issues`". (2) §2.2 declares the edge
  helpers the dashboard shipped with no contract: `require_team`, `resolve_filters`,
  `board_counts` and the public constant `DETAIL_INCLUDE` (a constant, **not** the default of
  `include`, so that fragments keep the cheap path). (3) §2.2 states that `list_board`'s signature —
  `team` + `filters: ListFilters | None` — is the contract and that the six loose filter kwargs are
  not. **Housekeeping:** the frontmatter had stayed at `spec_revision: 3` while this section already
  recorded a `spec_revision 4` (the English translation); the field is now 4 and the entries below
  keep their original numbers, so this change is the 5.
- spec_revision 4 (2026-11-11): translated to English (repo-wide language convention).
- **`spec_revision` 3 (2026-11-08, Fix Agent, round 3).** Closes the blockers of
  `specs/reviews/spec-review-02-r2.md`:
  - **Retry (D-018).** `with_write_retry` is declared here as the owner of the only retry loop
    (`app/retry.py`, `attempts=3`, configurable `retry_on`) and all use cases are invoked
    wrapped; `UnitOfWork.write()` of SPEC-030 does not retry. `create_issue` retries
    `DUPLICATE_NUMBER` through the same helper (a single `next_number` strategy).
  - **`IssuePage` with a single owner.** The local dataclass is removed: it is imported from
    `hifa.adapters.sqlite.reads` (SPEC-030 §2.6), where it lives next to `ListFilters`.
  - **Symbols with a declared owner.** `slugify`, `branch_name`, `apply_milestones`,
    `validate_attachment_url` (`app/rules.py` / `app/validation.py`) and `exhausted`
    (`app/ranking.py`) are no longer attributed to SPEC-020 (R17 is no longer circular).
  - **`reads` contract respected.** §5.3 calls `list_view(conn, ListFilters(...))`, the real signature;
    `set_state` is used without `milestones=` (the milestones go through `update(issue)`, 030 §2.4).
  - **§7 complete.** `REQ-F040-26` and `REQ-F040-28` gain scenarios; 30/30 REQ with a tag and 0 orphans.
  - **`COMMENT_DELETED` removed**: `comment` has no soft delete in SPEC-010 and the only rejection
    of `update_comment` is `BODY_EMPTY`. `InvalidTransition` keeps an explicit producer (this layer).
- **`spec_revision` 2 (2026-11-08, Fix Agent, round 2).** §2 was completed so that it covers everything
  that 050/060/070 consume, with D-012 as the direction of the fix (040 rules; the edges adjust).
  - **Complete port (§2).** The following were added, with exact signature, return type and declared errors:
    `create_member`, `update_member`, `deactivate_member`, `list_members`, `member_detail`,
    `assign_issue`, `set_priority`, `set_due_date`, `add_attachment`, `list_attachments`,
    `list_comments`, `update_comment`, `create_label`, `update_label`, `retire_label`, `list_labels`,
    `label_detail`, `create_state`, `update_state`, `list_states`, `list_teams`, `team_detail`,
    `list_projects`, `project_detail`, `list_cycles`, `cycle_detail`, `rebalance_board`,
    `list_board`, `list_issues`, `issue_detail`, `agenda`, `search_issues`. The corresponding
    dataclasses were added (`AssignIssue`, `SetPriority`, `SetDueDate`, `RebalanceBoard`,
    `UpdateComment`, `AddAttachment`, `CreateMember`, `UpdateMember`, `DeactivateMember`,
    `CreateLabel`, `UpdateLabel`, `RetireLabel`, `CreateState`, `UpdateState`) as well as the returns
    `IssuePage`, `Board`, `BoardColumn`.
  - **Renames (single vocabulary).** `get_issue`→`issue_detail`, `get_board`→`list_board`,
    `get_agenda`→`agenda`; `<x>_detail` / `list_<plural>` as the only convention. `MoveIssue` replaced
    `relative_to` with `before_id`/`after_id` and gained `sort_order` (validated shortcut) and `rebalance`.
    `delete_issue` does **not** exist (D-015): deletion is `trash_issue`.
  - **Rules that live here (§4).** R6 composite close (`count_open_children` + `rules.validate_close`,
    not in 030's `set_state`); R7 milestones by `state.type` and R7bis on create; R8 reference anchoring and
    validation of the edge `sort_order`; R9 a single rebalance mechanism with a **1e-6** threshold and
    `RANKING_DEGRADED` as a bug; R17 `branch_name` (`eng-123-title-slug`, does not regenerate a
    manual value); R18 keyset (D-011) and R19 read models without shadowing (D-019, `visible`).
  - **§5 rewritten.** `create_issue` (with `branch_name` and R7bis), `move_issue` (payload of the three
    edges, fractional position, rebalance for gaps `< 1e-6`) and `list_issues` (keyset with opaque cursor,
    `limit + 1`, no `OFFSET`).
  - **§6 aligned to D-014.** `RANKING_DEGRADED`, `UOW_NESTED` and `HIFA_ERROR` move from **1** to **6**
    (`1` stays reserved for `hifa doctor`); `INVALID_CURSOR`, `LIMIT_RANGE`,
    `ORDER_INVALID`, the then-rejected-`q` rule (removed later, D-025), `INCLUDE_INVALID`,
    `POSITION_OUT_OF_ORDER`,
    `UNIQUE_MEMBER_EMAIL`, `MEMBER_INACTIVE`, `MEMBER_ALREADY_INACTIVE`,
    `ATTACHMENT_URL_*`, `UNIQUE_LABEL_NAME`, `UNIQUE_STATE_NAME`, `STATE_TYPE_INVALID`,
    `CYCLE_ALREADY_COMPLETED`, `READ_ONLY_UOW` and the use case → error matrix for the tests were added.
  - **§3.1 and §4.2** gained the rows for the new use cases (one row = one transaction) and
    REQ-F040-25…30.
- **Edge gaps that remain recorded (not touched here):**
  - 050/060/070 must rename `get_issue`/`get_board`/`get_agenda` to `issue_detail`/`list_board`/
    `agenda`, and `assign_issue`/`add_attachment`/`search_issues`/`rebalance` already have a use case.
    **Corrected at spec_revision 36 (HIFA-49, D-071):** this sentence said "GAP-01…GAP-06 of 050 §2.3.1
    are closed by this review", and GAP-06 was not — its row in 050 §2.3.1 still stood. What is true is
    narrower and it is now what the row says: GAP-06 was a **detail read** this spec had already
    declared (`issue_detail`'s `include`), so 050 §2.5.3.2 contracts the four `--with` payloads it answers
    (`comments`, `relations`, `history`, `children`); the attachment half is not a read at all —
    `AddAttachment` is declared here and implemented nowhere, and it is the only writer of `attachment`
    (§3.1) — so it is re-gapped in 050 as **GAP-07** and no payload is declared for it.
  - **060 R8 still offers `DELETE ?hard=true` ⇒ 204**, contradicting D-015; it is fixed in
    SPEC-060 (here there is no `delete_issue` nor physical deletion).
  - **060 `IssueMove.sort_order`** is kept as a shortcut, but the command validates it against the
    neighbors (R8): the edge cannot write an arbitrary position.
  - `create_relation`/`delete_relation` are not added as aliases of `relate_issues`/`unrelate_issues`:
    two write functions for the same table would duplicate validations (R1). If an edge insists
    on those names, the adapter goes in the edge.
  - The presentation helpers (`base64url`, `render`, `to_json`, `basename`, `fetch`, `board_vm`,
    `snippet`) are **not** part of the port: §2.3 documents why and where they live. (`parse_query` was
    listed here in error and is removed: it is the application-layer parser of SPEC-090 §2.3, rev 32.)

