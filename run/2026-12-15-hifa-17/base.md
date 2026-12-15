# base

- run: 2026-12-15-hifa-17
- repo: hifa (local issue tracker, CLI + SQLite + web)
- target branch: main
- base commit: a1bdca1 (`chore(release): 0.19.0 [skip ci]`)
- worktree: /home/vicen/worktrees/hifa-17, branch feat/hifa-17-team-resolution
- issue: HIFA-17 — "team_by_ref runs three to four times per request" (Medium, Improvement, In Progress)

## Adaptation of the protocol for this repo

`hifa` keeps its own corpus: `specs/0NN-component.md` with mandatory frontmatter, an acceptance
`.feature` per component and `specs/DECISIONS.md` (append-only, `D-0NN`). Its `AGENTS.md` says a spec
is written and approved before component code. Those rules win over the protocol's defaults, so:

- **P0 (intent) is the issue.** HIFA-17 already states the problem in the owner's words; a second
  intent artifact would be a paraphrase of it.
- **P1 (spec) is a revision of `specs/040-application-services.md`**, bumping `spec_revision`, not a
  new `spec/*.md` file in the protocol's shape.
- **The run journal is new to this repo.** `hifa` has never had `run/`; the HIFA-114 pilot worked in
  `specs/` only. It exists here so the retrospective phase has evidence to read.
