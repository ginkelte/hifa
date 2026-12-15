# Spec review r2 — HIFA-17 (`bd7b38f`)

**Commit:** `bd7b38f` — `docs(specs): an entry resolves the team once (HIFA-17)`
**Rama:** `feat/hifa-17-team-resolution`
**Archivos del commit:** `specs/040-application-services.md`, `specs/070-web-dashboard.md`,
`specs/DECISIONS.md`, `specs/INDEX.md`, `scripts/count_team_by_ref.py`
**Intérprete:** `env -u PYTHONPATH ~/hifa-audit/.venv/bin/python`
**Corpus para juzgar:** `AGENTS.md` §3/§4 (A8), `specs/README.md` (frontmatter, `version` vs
`spec_revision`, §9 Provenance), `specs/000-system-architecture.md` A8.

## Veredicto: **FAIL** — 1 BLOCKER, 3 MAJOR, 5 MINOR

El arreglo hace lo que la ronda anterior pedía: D-082 existe, es una decisión y no un acta, SPEC-070
publica el `resolved` en las dos filas y en §5.1, el escenario ganó el fragmento, los contadores, la
tarjeta filtrada y la rama de mal uso, y el probe reproduce la tabla de §9 dígito por dígito. Pero la
corrección del guard se aplicó en tres de los cuatro lugares donde la spec lo escribe: **§2.2 —
la sección normativa — sigue con `resolved.key == team.upper()`**, así que el mismo archivo publica
dos comparaciones distintas y la que un implementador regeneraría es la defectuosa. Además, el
párrafo nuevo de SPEC-070 §2.1.4 afirma algo sobre el detalle que SPEC-040 §2.2 niega, y §9 atribuye
al probe una semilla que el probe no siembra.

---

## 1. ¿Las dos specs dicen ahora lo mismo?

**Sí en las filas y en el flujo; no en dos frases nuevas, y no en la sección normativa de SPEC-040.**

Lo que quedó bien, verificado sobre el árbol:

```
$ git show bd7b38f --stat
 scripts/count_team_by_ref.py      | 149 ++++++++++
 specs/040-application-services.md | 147 ++++++----
 specs/070-web-dashboard.md        |  43 +++--
 specs/DECISIONS.md                |  51 +++++
 specs/INDEX.md                    |   4 +-
```

`specs/070-web-dashboard.md:317` publica ahora la tubería completa del tablero
(`resolve_filters` → `list_board(resolved=)` → `board_counts(resolved=)`), `:318` la del listado y del
fragmento (`resolve_filters` → `list_issues(resolved=)` → `board_counts(resolved=)`), y `:2858-2866`
(§5.1) hace de `require_team` «the one resolution of this entry» y pasa `resolved=entity` a los pasos
3 y 4. Es el mismo orden que el código (`src/hifa/web/app.py:462-477` para el tablero y `:381-412`
para el listado) y coherente con SPEC-040 §2.2 (`resolve_filters(db, team, *, …, resolved=None)`,
`board_counts(db, team, *, resolved=None)`, `list_issues(db, filters, *, resolved=None)`,
`list_board(db, *, team, resolved=None, …)`).

**Con sólo SPEC-070** un implementador reconstruye la entrada sin las cuatro resoluciones: una
`require_team` y tres lecturas que la reciben. Dos defectos, sin embargo, lo desvían:

- `specs/070-web-dashboard.md:339`: «Every route above that names a team hands the reads the entity
  it already resolved, as the keyword-only `resolved`». Falso para `GET /{team}/issue/{identifier}` y
  `…/panel`: `issue_detail` **no** tiene `resolved`, tiene `team`, y SPEC-040 lo dice explícitamente
  (`specs/040-application-services.md:1338-1341`: «on no other read: … and `issue_detail`»). El código
  tampoco lo pasa (`src/hifa/web/app.py:519`: `boards.issue_detail(db, ref, include=…,
  include_trashed=True)`). Un `web/` regenerado desde esa frase escribe `issue_detail(…, resolved=entity)`
  y recibe `TypeError`. La frase siguiente acota bien («A `board_page` or a `list_page`…»); la primera
  no.
- `specs/070-web-dashboard.md:2863-2866`: el paso 3 resuelve los ids de los filtros y el paso 4 llama
  `list_board(db, *, team=entity.key, resolved=entity, group_by="state", limit_per_group=N)` **sin
  `filters=`**, así que los ids recién resueltos no llegan a ninguna parte. La fila de §2.1.4 sí los
  pasa (`filters=ListFilters(...)`); §5.1 no. Regenerado desde §5.1, `?assignee=mo` devuelve las 140
  tarjetas (la omisión es anterior al commit, pero el paso 3 nuevo es justo el que ahora deja un valor
  colgando).

**Con sólo SPEC-040** las lecturas se reconstruyen, pero la regla del guard está escrita dos veces y
no dice lo mismo:

```
$ grep -n "team.upper()" specs/040-application-services.md
1346:  team — `resolved.id == team or resolved.key == team.upper()`, a pure comparison that costs no
3256:  (2) **The guard is the resolver's own comparison.** It was written `resolved.key == team.upper()`,
3293:  identifier.normalize_key(resolved.key) == identifier.normalize_key(team)` — `team.upper()` at
```

La 1346 está en **§2.2, «Return conventions, mandatory»** — la sección que `AGENTS.md` §3 declara
normativa. Las otras dos (R23 en `:1858`, REQ-F040-39 en `:1936`) y las notas (`:3261`) sí traen
`identifier.normalize_key` en ambos lados. Es el defecto que la revisión 44 dice haber corregido,
vivo en el único lugar donde el contrato es obligatorio.

## 2. ¿D-082 es una decisión?

**Sí, y está bien formada.** Decide quién gana: «**Wins:** SPEC-040 §4.1 (R23) y §4.2 (REQ-F040-39),
la regla y las firmas que publica», y nombra el reparto (040 las lecturas y el guard; 070 la
composición que pasa el valor), con el perdedor ajustado en el mismo cambio. No describe el commit:
describe qué spec manda sobre qué mitad del borde.

Formato y numeración, contra D-081:

```
$ grep -n "^## D-0" specs/DECISIONS.md | tail -2
5180:## D-081 — A written identifier is a link only through a mapping the read already made, …
5335:## D-082 — A team is resolved once per entry: SPEC-040 owns the read contract, SPEC-070 the composition that passes it

$ grep -c "^## D-" specs/DECISIONS.md
82

$ grep -o "^## D-0[0-9]*" specs/DECISIONS.md | sort | uniq -d
(vacío)
```

Cabecera idéntica a la de D-081 (`**Date:** … · **Wins:** … · **Touches:** …`), append puro (el diff
sólo agrega al final), sin duplicados, D-081 → D-082 consecutivo. Correcto.

Lo que D-082 **no** hace es actualizar el contador del índice, que es parte del mismo ritual (ver
punto 5).

## 3. ¿El escenario de §7 es ejecutable?

**El probe sí, y su tabla es exacta; el escenario muerde dos de las tres conductas que dice atacar, y
la tercera la describe mal.**

```
$ time env -u PYTHONPATH ~/hifa-audit/.venv/bin/python scripts/count_team_by_ref.py --issues 140
database: 140 issues seeded by the CLI, teams HIFA and ENG
GET /HIFA/board                    status=200  team_by_ref=4    ['HIFA', 'HIFA', 'HIFA', 'HIFA']
GET /HIFA/board?assignee=mo        status=200  team_by_ref=4    ['HIFA', 'HIFA', 'HIFA', 'HIFA']
GET /HIFA/list                     status=200  team_by_ref=4    ['HIFA', 'HIFA', 'HIFA', 'HIFA']
GET /HIFA/issue/HIFA-1             status=200  team_by_ref=1    ['HIFA']
GET /_/issues?view=list&team=HIFA  status=200  team_by_ref=4    ['HIFA', 'HIFA', 'HIFA', 'HIFA']
GET /NOPE/board                    status=404  team_by_ref=1    ['NOPE']
hifa issue list --team HIFA        status=0    team_by_ref=1    ['01M9W0XEZ35FWDD9VM9KJV20P0']
list_board(ENG, resolved=HIFA)     status=n/a  team_by_ref=n/a  []
real 0m5.570s
```

Idéntico a la tabla de `specs/040-application-services.md:3218-3226` (el ULID cambia con cada base; es
un transcript). El script corre, sale 0, no toca el repo y pasa `ruff check` (`All checks passed!`).

Paso por paso, contra las conductas que el escenario dice cazar:

- **`resolved` que cortocircuita `resolve_filters` a `{}`.** Lo ataja el paso `?assignee=mo` con «the
  board carries one card, HIFA-7, and no other»: sin filtro hay 140 tarjetas. ✅ — **pero sólo si la
  semilla tiene un miembro `mo` con HIFA-7 asignada**, y ahí es donde el escenario y su instrumento se
  separan (punto 3b).
- **Memo de módulo (lo que A8 prohíbe).** Lo ataja: con el contador reiniciado por `When`, los cuatro
  pasos HIFA siguientes darían 0. Y aun sin reinicio quedaría rojo en `/NOPE/board`. ✅ La convención
  está declarada en prosa (`:3082-3084`) y es lo que evita que el escenario premie al memo.
- **La prosa se equivoca en dos detalles** (`:3084-3088`): «seven entries of one resolution each»
  cuenta la última `When`, que la propia prosa describe como «a call of the read, not of a route»
  (no es una entry); y «the next six from the memo, so those steps would read 0» — de las seis
  siguientes, `/NOPE/board` y la llamada a ENG son *misses* de un memo por referencia. El memo muere
  igual, pero por cuatro pasos, no por seis. También «the first bullet of R23 rejects»: el argumento
  del memo está en el **segundo** bullet («Why the entry and not the read below it»); el primero es
  «The entries this binds».

### 3b. La semilla del probe no es la del escenario

```
$ env -u PYTHONPATH ~/hifa-audit/.venv/bin/python scripts/count_team_by_ref.py --issues 140 \
    --keep /tmp/hifa17.db
$ python - <<'PY'
... sqlite3 ...
PY
members: [{'display_name': 'vicen', 'initials': 'VI'}]
assigned: 0 of 140
resolve assignee=mo: {'state_id': None, 'assignee_id': None, 'label_id': None}
first: HIFA-1 ... HIFA-50 has_more: True n: 50
counts: {'open': 140, 'urgent': 0, 'total': 140}
```

`140 open / urgent 0 / total 140` y `HIFA-1…HIFA-50` son ciertos; **la tarjeta única de `?assignee=mo`
no**: el probe no crea ningún miembro (el `hifa init` siembra `getpass.getuser()`), no asigna HIFA-7,
y `resolve_filters` devuelve `assignee_id=None`, así que esa línea del probe es el tablero **sin
filtrar**. Por eso la nota de §9 («the scenario's concrete expectations — 140 open, `HIFA-7` the only
card of `?assignee=mo`, the listing's first 50 identifiers — are the seed it describes») es falsa
justo en la expectativa que ataja el cortocircuito de `resolve_filters`.

Tampoco hay verbo que lo arregle por CLI: `src/hifa/cli/main.py:59-63` registra `issue`, `label`,
`team`, `state` y `db`, y no hay `member`; `hifa init` no acepta `--member-name`. La prosa (`
:3093`: «over a database seeded by the CLI») describe un fixture que el CLI no puede producir.

## 4. ¿La rama de mal uso se puede ejercer?

**Sí desde un test, y el escenario lo dice con honestidad**: `app.boards.list_board(db, team="ENG",
resolved=hifa_team)` es una llamada pública y no necesita ninguna ruta que la produzca. El defecto
está en el probe, no en el escenario: mide esa llamada **dentro del mismo contador** que construye el
`resolved` equivocado.

```python
# scripts/count_team_by_ref.py:106-110
with counted() as calls:
    wrong = boards.require_team(database, "HIFA")  # ← 1 team_by_ref
    board = boards.list_board(database, team="ENG", resolved=wrong)  # ← 1 más
```

Sobre un build con `resolved`, esa fila imprime `team_by_ref=2`, mientras §7 asienta `Then the
counter is 1` para el mismo paso. El instrumento que §9 nombra no puede reproducir el número del
escenario que dice formalizar; un lector lo leería como un guard roto.

## 5. ¿Los bumps son los correctos?

**Sí.** `specs/040-application-services.md:5-7` → `version: 15`, `spec_revision: 44`; ninguna firma,
enum, error ni dataclass de §2.2 se movió en este commit (el `resolved` entró con 15 en la revisión
43), así que `version` quieto es correcto por `specs/README.md` («bumped when the public contract
changes»). `specs/070-web-dashboard.md:5-7` → `version: 14`, `spec_revision: 47`: cambian filas de
composición y un paso de flujo, no una ruta, un form, un header, una clave de read model ni un
template, y el único contrato que se mueve es de SPEC-040, que ya lo bumpeó. `updated: 2026-12-15` en
las dos.

`INDEX.md` quedó consistente con los dos frontmatter (`:161` «`version: 15`, `spec_revision: 44`»,
`:164` «`spec_revision: 47`»), y el resto de los chequeos mecánicos está en verde:

```
$ python scripts/spec_claims_check.py
spec claims: ok; 39 exemption(s) in force (producer 33, provenance 6); scenario: 104 accounted,
5 deferred by ticket (HIFA-105 4, HIFA-17 1), 612 unaccounted but accepted, 0 new, 0 broken of 721

$ python scripts/spec_contract_check.py --all   → no drift
$ python scripts/ci_drift_check.py              → no drift
$ python scripts/check_edge_parity.py           → edge parity OK: 32 capabilities, … 0 violations
$ ruff check scripts/count_team_by_ref.py       → All checks passed!
```

Lo que **no** quedó consistente es el contador de decisiones del mismo archivo que el commit editó:

```
$ sed -n '11p' specs/INDEX.md
Accepted debt P-01…P-09 in [`DECISIONS.md`](./DECISIONS.md) (**81 decisions: D-001 … D-081**, measured with

$ grep -c '^## D-' specs/DECISIONS.md
82
```

La frase se mantiene a mano desde D-073 («D-074 … to 74, D-075 to 75, … and D-081 … to 81») y este
commit la dejó atrás.

## 6. ¿El arreglo introdujo algo nuevo?

Cuatro cosas, todas en texto que este commit agregó o reescribió:

1. **§2.2 con el guard viejo** (BLOCKER, punto 1). Es la más grave: la revisión 44 se titula «the
   guard is the resolver's own comparison» y la sección normativa del mismo archivo dice lo
   contrario. Un implementador con sólo SPEC-040 implementa `team.upper()`, declina un match legítimo
   ante una referencia con espacios o una key guardada en otro caso, y vuelve a resolver en silencio
   — el defecto exacto que el commit dice cerrar (SPEC-040 `:3253-3262`, medido contra
   `src/hifa/adapters/sqlite/reads.py:651-657`, que hace `strip()` y pliega en el parámetro).
2. **«Every route above that names a team hands the reads … as `resolved`»** (`070:339`): promete más
   de lo que la regla da, y contradice a SPEC-040 §2.2 (MAJOR, punto 1).
3. **El paso 3/4 de §5.1** deja los ids de los filtros sin consumidor (MINOR, punto 1).
4. **`~/hifa-audit/.venv/bin/python` dentro de la spec** (`040:1870-1872`): el comando del probe
   publica la ruta del clon privado del revisor. La spec debe sostenerse con «el repo + su spec»
   (`specs/README.md`, golden rule); `~/hifa-audit` no está en el repo. El docstring del script
   repite la ruta (`scripts/count_team_by_ref.py:8`).

Y una que se lee como contradicción sin serlo (`040:1868`): «The page entry pays four of these calls,
`require_team` included; the fragment shares `list_page`'s pipeline and pays the same four», dentro
del bullet de R23 que enumera *entradas*, no llamadas. Es el número de antes del cambio, escrito en
presente en la regla que existe para bajarlo a uno.

---

## Lo que el arreglo hace bien

- D-082 es una decisión real, con formato, numeración y append correctos, y el perdedor fue ajustado
  en el mismo cambio como pide `AGENTS.md` §3.
- El escenario ganó los tres observables que faltaban: el fragmento, los contadores del tablero sin
  filtro y la tarjeta única del filtrado; la convención del contador por `When` está declarada.
- El probe es reproducible, no afirma nada, sale 0 y reproduce la tabla publicada.
- Los bumps `44/15` y `47/14` están bien puestos y `INDEX.md` coincide con los dos frontmatter.

## Hallazgos

```
FINDING | BLOCKER | specs/040-application-services.md:1346 | §2.2 («Return conventions, mandatory», la sección normativa) sigue publicando el guard viejo `resolved.id == team or resolved.key == team.upper()`, mientras R23 (:1858), REQ-F040-39 (:1936) y la nota (:3261) ya dicen `identifier.normalize_key(...)` en ambos lados: el archivo contiene dos comparaciones distintas y la que un implementador regeneraría desde §2 es la defectuosa, que declina un match legítimo ante espacios o una key guardada en otro caso y reintroduce la segunda resolución silenciosa que la revisión 44 dice cerrar | Escribir en :1346 `resolved.id == team or identifier.normalize_key(resolved.key) == identifier.normalize_key(team)` (SPEC-020 §2.3), como en :1858 y :1936, y subir `spec_revision` a 45 (o enmendar el 44 si la rama no se ha integrado) |
FINDING | MAJOR | specs/070-web-dashboard.md:339 | «Every route above that names a team hands the reads the entity it already resolved, as the keyword-only `resolved`» es falso para `GET /{team}/issue/{identifier}` y `…/panel`: `issue_detail` no tiene `resolved`, tiene `team` (SPEC-040 §2.2 :1338-1341, «on no other read: … and `issue_detail`»), y `src/hifa/web/app.py:519` lo llama sin ninguno de los dos; regenerar `web/` desde esa frase produce `issue_detail(…, resolved=entity)` y un `TypeError` | Acotar la frase a las tres composiciones cuyas lecturas aceptan `resolved` (`board_page`, `list_page` y el fragmento) y decir que la ruta de detalle pasa el equipo sólo cuando la referencia es un número (`team=`), como publica SPEC-040 §2.2 |
FINDING | MAJOR | specs/040-application-services.md:3273 | §Notes 44 (4) afirma que las expectativas del escenario («`HIFA-7` the only card of `?assignee=mo`») «are the seed it describes» del probe, y el probe no las siembra: su base tiene un miembro (`vicen`, de `getpass.getuser()` en `hifa init`), 0 issues asignadas y `resolve_filters(HIFA, assignee="mo")` devuelve `None`, o sea que su línea `?assignee=mo` mide el tablero sin filtrar; medido con `--keep /tmp/hifa17.db`. Tampoco hay verbo que lo siembre (`src/hifa/cli/main.py:59-63` no registra `member`), así que el «database seeded by the CLI» de :3093 no produce el `Given` del escenario | Sembrar el miembro `mo` y la asignación de HIFA-7 en `seed()` del probe (por repos, que es como lo hará el test) y corregir la nota para que nombre sólo lo que el probe mide, o retirar de la nota la expectativa que el instrumento no reproduce |
FINDING | MAJOR | specs/INDEX.md:11 | El contador de decisiones quedó en «**81 decisions: D-001 … D-081**» mientras DECISIONS.md tiene 82 (`grep -c '^## D-'` = 82, D-082 en :5335); la frase es una medición fechada que el propio archivo mantiene decisión por decisión («D-080 … to 80, and D-081 … to 81») y este commit, que editó INDEX.md, la dejó atrás | Llevarla a «**82 decisions: D-001 … D-082**» y agregar «y D-082 (HIFA-17), que decide qué spec posee la regla y cuál la composición, a 82» |
FINDING | MINOR | scripts/count_team_by_ref.py:106 | La fila de mal uso cuenta el `require_team` que construye el `resolved` equivocado dentro del mismo `counted()`, así que sobre un build con `resolved` imprime `team_by_ref=2` donde §7 asienta `Then the counter is 1`; el instrumento que §9 nombra no puede reproducir el número del escenario que dice formalizar | Construir el `Team` de HIFA fuera del bloque `with counted()` y medir sólo la llamada a `list_board` |
FINDING | MINOR | specs/040-application-services.md:1868 | «The page entry pays four of these calls, `require_team` included; the fragment … pays the same four» está dentro del bullet de R23 que enumera entradas, no llamadas; leído en presente, el número de antes del cambio se confunde con la regla que existe para bajarlo a uno | Decir «Antes del cambio cada una de las tres composiciones pagaba cuatro `team_by_ref` (…); después, una», o mover la frase al bullet «Measured, not assumed» |
FINDING | MINOR | specs/040-application-services.md:3084 | La prosa del escenario se equivoca en tres detalles: llama «seven entries» a seis entradas más una llamada suelta a la lectura (que ella misma describe como «not of a route»), dice que «the next six … would read 0» cuando un memo por referencia sólo acierta en las cuatro HIFA (`/NOPE/board` y ENG son misses), y atribuye al «first bullet of R23» el rechazo del memo, que está en el segundo («Why the entry and not the read below it») | Corregir a «seis entradas y una llamada de la lectura», «las cuatro siguientes» y «the second bullet of R23» |
FINDING | MINOR | specs/070-web-dashboard.md:2864 | El paso 3 de §5.1 resuelve los ids de `assignee`/`state`/`label` y el paso 4 llama `list_board` sin `filters=`, así que los ids no llegan a la lectura: un `board_page` regenerado desde §5.1 sirve el tablero sin filtrar y falla el paso `?assignee=mo` de §7, mientras la fila de §2.1.4 sí pasa `filters=ListFilters(...)` | Escribir el paso 4 con `filters=ListFilters(...)` (los ids que el paso 3 resolvió), igual que la fila del tablero en §2.1.4 |
FINDING | MINOR | specs/040-application-services.md:1870 | El comando del probe publica la ruta del clon privado del revisor (`env -u PYTHONPATH ~/hifa-audit/.venv/bin/python scripts/count_team_by_ref.py`), que no existe en el repo: la spec deja de sostenerse con «el repo + su spec» (golden rule de specs/README.md); el docstring del script la repite en scripts/count_team_by_ref.py:8 | Publicar `python scripts/count_team_by_ref.py --issues 140` (el intérprete del repo) y sacar la ruta del clon de la spec y del docstring |
```
