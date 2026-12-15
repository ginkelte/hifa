# verify — HIFA-17 · one team resolution per HTTP entry (R23)

- Worktree: `/home/vicen/worktrees/hifa-17`, branch `feat/hifa-17-team-resolution`, `origin/main..HEAD` → `534ceda`
  (base `a1bdca1`), 9 files, +816/−44.
- Specs read: `specs/040-application-services.md` §2.2, R23, REQ-F040-39, §7, §9;
  `specs/070-web-dashboard.md` §2.1.4, §5.1; `specs/DECISIONS.md` D-082.
- Every measurement below ran with `PYTHONPATH=src` from the worktree (the audit venv's `.pth` points at
  `/home/vicen/hifa-audit/src`, so an unqualified run would measure another checkout):

```
$ env PYTHONPATH=src ~/hifa-audit/.venv/bin/python -c "import hifa; print(hifa.__file__)"
/home/vicen/worktrees/hifa-17/src/hifa/__init__.py
```

## 1. Comandos y salida real

### 1.1 Suite completa

```
$ cd /home/vicen/worktrees/hifa-17 && env PYTHONPATH=src ~/hifa-audit/.venv/bin/python -m pytest tests/ -q
2077 passed, 1 skipped, 1 warning in 116.48s (0:01:56)
```

### 1.2 El test nuevo solo

```
$ env PYTHONPATH=src ~/hifa-audit/.venv/bin/python -m pytest tests/e2e/web/test_team_resolution.py -q
1 passed, 1 warning in 4.43s
```

### 1.3 La sonda de la spec, sobre este build

```
$ env PYTHONPATH=src ~/hifa-audit/.venv/bin/python scripts/count_team_by_ref.py --issues 140
database: 140 issues seeded by the CLI, teams HIFA and ENG
GET /HIFA/board                        status=200  team_by_ref=1    ['HIFA']
GET /HIFA/board?assignee=mo            status=200  team_by_ref=1    ['HIFA']
GET /HIFA/list                         status=200  team_by_ref=1    ['HIFA']
GET /HIFA/issue/HIFA-1                 status=200  team_by_ref=1    ['HIFA']
GET /_/issues?view=list&team=HIFA      status=200  team_by_ref=1    ['HIFA']
GET /NOPE/board                        status=404  team_by_ref=1    ['NOPE']
hifa issue list --team HIFA            status=0    team_by_ref=1    ['01M9W2MBEK09CH1AWD3S0GBFTA']
list_board(ENG, resolved=HIFA) -> ENG  status=ENG  team_by_ref=1    ['ENG']
```

Seis entradas, seis unos, y la rama de mal uso ignorada con una lectura propia.

### 1.4 La misma sonda contra el build anterior (`origin/main`, `a1bdca1`)

`git archive origin/main | tar -x -C <copia>`, más el script copiado del cambio (no existe en la base):

```
GET /HIFA/board                        status=200  team_by_ref=4    ['HIFA', 'HIFA', 'HIFA', 'HIFA']
GET /HIFA/board?assignee=mo            status=200  team_by_ref=4    ['HIFA', 'HIFA', 'HIFA', 'HIFA']
GET /HIFA/list                         status=200  team_by_ref=4    ['HIFA', 'HIFA', 'HIFA', 'HIFA']
GET /HIFA/issue/HIFA-1                 status=200  team_by_ref=1    ['HIFA']
GET /_/issues?view=list&team=HIFA      status=200  team_by_ref=4    ['HIFA', 'HIFA', 'HIFA', 'HIFA']
GET /NOPE/board                        status=404  team_by_ref=1    ['NOPE']
hifa issue list --team HIFA            status=0    team_by_ref=1    ['01M9W2TJGCMG6HFMFMP3NJ7KRE']
list_board(ENG, resolved=HIFA)         status=n/a  team_by_ref=n/a  []
```

La tabla “antes” que §9 y D-082 publican (4, 4, 4, 1, 4, 1, 1) se reproduce exacta.

### 1.5 Los gates del repo

```
$ env PYTHONPATH=src ~/hifa-audit/.venv/bin/python scripts/spec_claims_check.py
spec claims: ok; 39 exemption(s) in force (producer 33, provenance 6); scenario: 105 accounted,
4 deferred by ticket (HIFA-105 4), 612 unaccounted but accepted, 0 new, 0 broken of 721 in 31 document(s)
exit=0

$ env PYTHONPATH=src ~/hifa-audit/.venv/bin/python scripts/ci_drift_check.py
OK: 010-data-model.md matches /home/vicen/.hermes/cache/scratch/tmpt_nvp8em/drift.db
no drift
exit=0

$ ~/hifa-audit/.venv/bin/ruff check .
All checks passed!
```

### 1.6 Mi sonda (37 checks, la que se usa en todo lo que sigue)

```
$ cd <árbol bajo prueba> && env PYTHONPATH=src ~/hifa-audit/.venv/bin/python <scratch>/probe.py
PASS resolution count GET /HIFA/board                              status=200 calls=1 refs=['HIFA']
PASS resolution count GET /hifa/board (lowercase)                  status=200 calls=1 refs=['hifa']
PASS resolution count GET /HIFA/board?assignee=mo                  status=200 calls=1 refs=['HIFA']
PASS resolution count GET /HIFA/list                               status=200 calls=1 refs=['HIFA']
PASS resolution count GET /_/issues?view=list&team=HIFA            status=200 calls=1 refs=['HIFA']
PASS resolution count GET /_/issues?view=board&team=HIFA           status=200 calls=1 refs=['HIFA']
PASS resolution count GET /_/counts?team=HIFA                      status=200 calls=1 refs=['HIFA']
PASS resolution count GET /HIFA/issue/HIFA-1                       status=200 calls=1 refs=['HIFA']
PASS resolution count GET /HIFA/board (ULID)                       status=200 calls=1 refs=['01M9W3RA7H86SC6QSZ5K6CFN8W']
PASS resolution count GET /NOPE/board                              status=404 calls=1 refs=['NOPE']
PASS resolution count hifa issue list --team HIFA                  exit=0 calls=1
PASS content /HIFA/board carries no ENG row                        ENG- present=False
PASS content /ENG/board carries no HIFA row                        HIFA- present=False
PASS content /HIFA/list totals are HIFA's                          looked for '<n> open' and 'of <n> issues'
PASS guard accepts legitimate list_board key                       calls=0 []
PASS guard accepts legitimate list_board ULID                      calls=0 []
PASS guard accepts legitimate list_board spaces                    calls=0 []
PASS guard accepts legitimate list_board lower                     calls=0 []
PASS guard accepts legitimate board_counts lower                   calls=0 []
PASS guard accepts legitimate resolve_filters lower                calls=0 []
PASS guard accepts legitimate list_issues key form                 calls=0 []
PASS list_issues answers the key-form team                         items=10
PASS control resolve_filters(HIFA, assignee=mo) finds mo           ids={'state_id': None, 'assignee_id': '01M9…', 'label_id': None} calls=0
PASS control ?assignee=mo carries exactly one card                 cards=1
PASS attack1 list_board(ENG, resolved=HIFA) answers ENG            team_id=01M9… calls=1
PASS attack1 list_issues(ENG, resolved=HIFA) answers ENG           items=['ENG-1', 'ENG-2', 'ENG-3'] calls=1
PASS attack1 board_counts(ENG, resolved=HIFA) counts ENG           counts={'open': 3, 'urgent': 0, 'total': 3} calls=1
PASS attack1 resolve_filters(ENG, resolved=HIFA) keeps the state of ENG  ids={'state_id': None, ...} calls=1
PASS attack4 list_board(HIFA, resolved=ghost) answers HIFA         team_id=01M9… calls=1
PASS attack4 resolve_filters(HIFA, resolved=ghost) is not refused  ids={'state_id': '01M9…', ...} calls=1
INFO attack2 key=HIFA,id=ENG             list_board=ENG (leak) list_issues=ENG (leak) board_counts=ENG (leak) resolve_filters=None (correct)
INFO attack3 key=' hifa ',id=ENG         list_board=ENG (leak) list_issues=ENG (leak) board_counts=ENG (leak) resolve_filters=None (correct)
PASS signature resolve_filters takes a keyword-only resolved=None  resolved: 'Team | None' = None
PASS signature list_issues takes a keyword-only resolved=None      resolved: 'Team | None' = None
PASS signature list_board takes a keyword-only resolved=None       resolved: 'Team | None' = None
PASS signature board_counts takes a keyword-only resolved=None     resolved: 'Team | None' = None
PASS signature issue_detail takes no resolved                      ['db', 'ref', 'include', 'include_trashed', 'team']
summary: 37 checks, 0 failed
```

Sembrado propio: dos equipos por CLI, 12 issues en HIFA y 3 en ENG, el miembro `mo` de HIFA asignado a
`HIFA-1` por los repositorios (el CLI no tiene verbo `member`). El contador envuelve
`hifa.adapters.sqlite.reads.team_by_ref` y se resetea en cada entrada. En el bloque de arriba los ULID
van abreviados con `…` y las líneas `INFO` van resumidas; el resto es la salida literal, y el resumen
final (`37 checks, 0 failed`) es el del build prístino.

## 2. Requisitos: veredicto por ítem

| # | Requisito (spec) | Veredicto | Evidencia |
|---|---|---|---|
| 1 | REQ-F040-39: `resolve_filters`, `list_issues`, `list_board`, `board_counts` toman `resolved: Team \| None` keyword-only, default `None` | **verified** | `inspect.signature` en la sonda (§1.6); `src/hifa/app/boards.py:142,162,203,233` |
| 2 | R23: una lectura que recibe un `resolved` que nombra el mismo equipo no emite `team_by_ref` | **verified** | sonda: las siete lecturas directas → `calls=0` (no `team_by_ref`); las seis entradas → `1` (§1.3, §1.6) |
| 3 | R23: la guarda es la comparación pura `resolved.id == team or normalize_key(key) == normalize_key(team)`, sin sentencia | **verified** | `boards.py:114-128`; `_names_the_team` no abre conexión ni importa `reads` |
| 4 | R23: un `resolved` de otro equipo se ignora, se resuelve `team` de nuevo y se responde el equipo pedido | **verified** | ataque 1 sobre las cuatro lecturas: `calls=1` y contenido de ENG (§1.6); el paso de mal uso del test publicado |
| 5 | R23: “nunca la página rápida del equipo equivocado” para **cualquier** valor de `resolved` | **unverified** | ataque 2/3: un `Team` con `key` de HIFA e `id` de ENG se acepta como coincidencia y la lectura responde ENG (§4). No alcanzable por HTTP; ver hallazgo 1 |
| 6 | R23: `resolved=None` conserva el comportamiento anterior (una resolución por lectura) | **verified** | las 2077 pruebas; CLI y `GET /_/counts?team=` (sin `resolved`) miden 1; el build anterior mide 4 y este 1 con el mismo script (§1.4) |
| 7 | §7: `GET /{team}/board` → contador 1, una columna por estado no archivado, contadores 140/0/140 | **verified** | test publicado (1 passed) + sonda: `calls=1`, contenido sin filas de ENG, `140 open` / `0 urgent` / `of 140 issues` en el build de 140 issues |
| 8 | §7: `GET /{team}/board?assignee=mo` → 1 y una sola tarjeta, `HIFA-7` | **verified** | test publicado; sonda: `cards=1` en un sembrado propio |
| 9 | §7: `GET /{team}/list` → 1, los 50 primeros identificadores, `50 of 140 issues` | **verified** | test publicado; `list.html:21` imprime `vm.counts.total`, que viene de `board_counts`; sonda: totales propios |
| 10 | §7: `GET /_/issues?view=list&team=` → 1, comparte el pipeline de `list_page` | **verified** | test publicado; `_list_page` es una sola función para los dos (`app.py:409-434`) |
| 11 | R23: `GET /{team}/issue/{identifier}` → 1, y `issue_detail` **no** recibe `resolved` | **verified** | firma `['db','ref','include','include_trashed','team']`; el diff no toca `issue_page` ni `issue_detail` (`git diff … | grep -c 'issue_page\|issue_detail'` → 0) |
| 12 | R23: `hifa issue list --team {team}` → 1 y el CLI no cambia de contrato | **verified** | sonda y `scripts/count_team_by_ref.py`: `1`; el CLI llama `list_issues(db, filters)` posicional (`cli/commands/issue.py:1287`), el keyword nuevo no lo afecta |
| 13 | D-082: el CLI, el detalle y `GET /NOPE/board` no se mueven | **verified** | 1, 1 y 404/1 en ambas campañas (§1.3, §1.4) |
| 14 | §7: los contadores del tablero sin filtro y el total, donde el escenario dice | **verified** | `board.html:6-7` (`open`, `urgent`), `list.html:21` (`shown` de `counts.total`); `_list_page` pasa `counts` de `board_counts` (`app.py:417`) |
| 15 | §9 / D-082: la tabla “antes” de la sonda es 4, 4, 4, 1, 4, 1, 1 | **verified** | reproducida sobre `origin/main` (§1.4) |
| 16 | R23: la sonda imprime los números y sale 0 | **verified** | §1.3 |
| 17 | SPEC-070 §11 / D-082: `spec_revision` 44 y 47, `version` 15 y 14 | **verified** | frontmatter de ambos archivos |
| 18 | R23: la enumeración de entradas cubre todas las que nombran equipo | **unverified** | `GET /_/issues?view=board&team=` existe, nombra equipo y compone las tres lecturas, y no está en R23, en §2.1.4, en el escenario ni en el test — el código sí lo hace bien (sonda: `calls=1`); ver hallazgo 2 |

**16 verified, 2 unverified** (filas 5 y 18; las dos son hallazgos MINOR, no defectos del camino
lento).

## 3. Mi oráculo: 11 mutantes nuevos

No repetí ninguna de las seis del implementador. Cada mutante es un reemplazo exacto de texto sobre una
copia del árbol (nunca sobre el worktree), y cada uno trae una sonda que **pasa en el prístino (37/37) y
falla en el mutante**. La columna “test publicado” es `pytest tests/e2e/web/test_team_resolution.py`;
cuando el test no lo caza, corrí la suite completa de 2077 sobre el mutante.

| # | Mutante | Qué debía romperse | Mi sonda | Test publicado | Suite 2077 completa |
|---|---|---|---|---|---|
| M1 | `board_page` deja de pasar `resolved` a `list_board` | el tablero vuelve a 2 | **cazado** (4 checks: `/HIFA/board` 2, `?assignee` 2, `hifa` 2, ULID 2) | cazado | — |
| M2 | `board_page` deja de pasar `resolved` a `board_counts` | el tablero vuelve a 2 | **cazado** (4: los mismos cuatro tableros) | cazado | — |
| M3 | `_list_filters` deja de pasar `resolved` a `resolve_filters` | tablero, lista y los dos fragmentos a 2 | **cazado** (7) | cazado | — |
| M4 | el **fragmento `view=board`** deja de pasar `resolved` a su `list_board` | ese fragmento a 2 | **cazado** (1: `/_/issues?view=board` 2) | **sobrevive** | **sobrevive** |
| M5 | la guarda no pliega: `resolved.key.strip() == ref.strip()` | una referencia `hifa` o `" hifa "` cuesta una resolución | **cazado** (5: espacios, minúsculas ×3, key-form) | **sobrevive** | **sobrevive** |
| M6 | la guarda pierde la rama ULID y compara sólo `key` | una lectura pedida por ULID cuesta una resolución | **cazado** (1: `list_board(team=<ULID>)`) | **sobrevive** | **sobrevive** |
| M7 | la guarda confía en cualquier `resolved` no nulo | el mal uso sirve el equipo equivocado | **cazado** (6: los cuatro ataques 1 + ataque 4) | cazado | — |
| M8 | `resolve_filters` confía en cualquier `resolved` | filtra el equipo ajeno sin resolver | **cazado** (2) | **sobrevive** | **sobrevive** |
| M9 | `list_issues` olvida reescribir el filtro con el ULID resuelto | un `team_id` en forma de key responde vacío | **cazado** (2: `items=0`) | cazado | — |
| M10 | `board_counts` confía en cualquier `resolved` | cuenta el equipo ajeno | **cazado** (1: `counts` de 12 sobre ENG) | **sobrevive** | **sobrevive** |
| M11 | `list_issues` confía en cualquier `resolved` | lista el equipo ajeno | **cazado** (1: 12 filas `HIFA-*` pedidas para ENG) | **sobrevive** | **sobrevive** |

**11 mutantes, 11 cazados por mi sonda; 5 cazados por el test del cambio (y por la suite completa),
6 supervivientes de las 2077 pruebas.**

Líneas de fallo de los supervivientes (salida real, recortada):

```
M4  FAIL resolution count GET /_/issues?view=board&team=HIFA   status=200 calls=2 refs=['HIFA', 'HIFA']
M5  FAIL guard accepts legitimate list_board spaces            calls=1 [' hifa ']
    FAIL guard accepts legitimate list_board ULID              calls=1 ['01M9W3SZ03WKARE2XEJKT41XY9']
M6  FAIL guard accepts legitimate list_board lower             calls=1 ['hifa']
M8  FAIL attack1 resolve_filters(ENG, resolved=HIFA) keeps the state of ENG
        ids={'state_id': '01M9W3T1H6YHSAPE72MGAA8A5R', ...} calls=0
M10 FAIL attack1 board_counts(ENG, resolved=HIFA) counts ENG
        counts={'open': 12, 'urgent': 0, 'total': 12} calls=0
M11 FAIL attack1 list_issues(ENG, resolved=HIFA) answers ENG
        items=['HIFA-1', … 'HIFA-12'] calls=0
```

Lo que enseña cada superviviente:

- **M4** — la entrada `GET /_/issues?view=board&team=` no está en el escenario; el test mide `view=list`
  y la suite entera no vuelve a mirar ese fragmento. Un build que dejara ese trozo sin arreglar pasa
  los 2077 tests.
- **M5 y M6** — las dos ramas de la guarda que el escenario no ejerce: por HTTP la entrada siempre pasa
  `entity.key` (canónico, mayúsculas, sin espacios) y `_list_filters` pone `team_id=team.key`, así que
  la comparación es `"HIFA" == "HIFA"` y ni el pliegue ni la rama ULID se tocan nunca. Son correctas en
  el código y ninguna prueba las fija: un cambio que las rompa no se nota.
- **M8, M10 y M11** — el paso de mal uso del escenario llama sólo `list_board`. Las otras tres
  lecturas pueden perder su guarda y las 2077 pruebas siguen verdes (la entrada sigue pagando 1 por
  `require_team`, así que el contador tampoco las delata): `resolve_filters` filtra un estado de HIFA
  pedido para ENG, `board_counts` cuenta 12 sobre ENG y `list_issues` lista 12 filas de HIFA para ENG.
  Sólo una lectura llamada de frente las ve.

Ninguno de los once deja el contador en 2 sin que mi sonda lo note: la sonda mide las cuatro rutas del
tablero (key, minúsculas, ULID, con filtro) y no sólo la del escenario.

## 4. Aislamiento entre equipos

Sembrado: HIFA con 12 issues (HIFA-1 con `mo`), ENG con 3. Las cuatro lecturas se llaman de frente con
`team` del equipo pedido y un `resolved` ajeno.

| Ataque | `list_board` | `list_issues` | `board_counts` | `resolve_filters` |
|---|---|---|---|---|
| 1. `resolved` = equipo ENG, `team` = `"HIFA"` (y al revés) | correcto: ignora, 1 `team_by_ref`, responde ENG | correcto: 3 filas `ENG-*`, 1 lectura | correcto: `{open 3, urgent 0, total 3}` | correcto: el estado de HIFA pasado como valor no resuelve en ENG |
| 2. `resolved` con `key="HIFA"` e `id` de ENG | **sirve ENG** (`team_id` de ENG, 0 lecturas) | **sirve ENG** (todas las filas `ENG-*`) | **cuenta ENG** (`total 3`) | sin contenido ajeno (la consulta de estado va por `held.id` y el equipo no coincide) |
| 3. `resolved` con `key=" hifa "` e `id` de ENG | **sirve ENG** | **sirve ENG** | **cuenta ENG** | sin contenido ajeno |
| 4. `resolved` inventado (`id` ULID que no existe, `key="ZZZ"`, `team="HIFA"`) | correcto: una lectura, tablero de HIFA | correcto | correcto | correcto: resuelve HIFA |

Lectura de los resultados:

- **El ataque 1 no filtra nada por ninguna vía.** La guarda falla la comparación y la lectura cae al
  camino lento, que es exactamente lo que R23 promete.
- **El ataque 4 tampoco.** Un `resolved` que no existe se trata como ajeno; la lectura resuelve `team`
  y responde lo pedido.
- **El ataque 2 y el 3 sí sirven el tablero de otro equipo**, y no es un fallo del camino lento: la
  guarda compara **sólo la `key`** cuando el `id` no coincide, acepta el valor como “este es el
  equipo”, y después la lectura usa `resolved.id`, que es de ENG. La promesa “nunca la página rápida
  del equipo equivocado” sólo vale para un `Team` coherente.
- **No es alcanzable por HTTP.** Recorrí las seis composiciones: todas pasan el `Team` que devolvió
  `require_team`/`_team_or_default` (`app.py:391,415,475,483,613,620`), y ese objeto viene de la misma
  fila. Para llegar al ataque 2 hay que construir el `Team` a mano, en código.
- **El ataque 3 con `key` en minúsculas o con espacios no añade nada al 2**: el pliegue de la guarda
  hace que `" hifa "` también coincida; el efecto es el mismo que el del `id` ajeno.
- Un detalle medido que no es de este cambio: `reads.resolve_filters` busca `assignee` y `label` en
  todo el workspace (`reads.py:802-812`), no por equipo. Sólo el `state` está acotado por `team_id`.
  Viene de antes y no lo toca el diff; lo dejo anotado porque mi primera sonda se equivocó con eso.

## 5. Barrida del borde: toda entrada HTTP que nombra un equipo

Con el contador de `reads.team_by_ref` por entrada (y, para los POST, también `TeamRepo.get_by_key`):

| Entrada | Resoluciones del equipo | Cómo |
|---|---|---|
| `GET /` | 0 (redirige; la entrada real es la siguiente) | `list_teams`, sin `team_by_ref` |
| `GET /{team}/board` (key, minúsculas, ULID) | **1** | `require_team`, y las tres lecturas con `resolved` |
| `GET /{team}/list` | **1** | `require_team` + `_list_page` |
| `GET /{team}/issue/{ref}` | **1** | `require_team` + `issue_detail` (que no resuelve equipo para una referencia con identificador) |
| `GET /_/issues?view=list&team=` | **1** | `_team_or_default` + `_list_page` |
| `GET /_/issues?view=board&team=` | **1** | `_team_or_default` + `list_board`/`board_counts` con `resolved` |
| `GET /_/counts?team=` | **1** | `board_counts` sin `resolved` (no hay `require_team`) |
| `POST /HIFA/issue` | **2** | `team_by_ref(HIFA)` en `require_team` + `get_by_key(HIFA)` dentro de `create_issue` |
| `POST /{team}/issue/{identifier}` (y `/archive`, `/delete`, `/restore`, `/comment`, `/move`) | **1** | `require_team`; la escritura resuelve el issue, no el equipo |
| `POST /_/issues?team=` | **1** | `create_issue` resuelve por repositorio |
| `GET /_/issues/{identifier}/row`, `/card`, `/panel`, `/history`, `/_/comments/{identifier}` | 0 | no nombran equipo |

```
$ env PYTHONPATH=src … python posts2.py       # cuenta team_by_ref + TeamRepo.get_by_key
GET /HIFA/board                    status=200  lookups=1 ['team_by_ref(HIFA)']
POST /HIFA/issue                   status=303  lookups=2 ['team_by_ref(HIFA)', 'get_by_key(HIFA)']
POST /HIFA/issue/HIFA-1            status=303  lookups=1 ['team_by_ref(HIFA)']
POST /HIFA/issue/HIFA-1/comment    status=303  lookups=1 ['team_by_ref(HIFA)']
POST /_/issues?team=HIFA           status=201  lookups=1 ['get_by_key(HIFA)']
```

Conclusión del borde: **ninguna entrada de lectura que nombre un equipo lo resuelve dos veces**. La
única que sí lo hace es `POST /{team}/issue` (dos búsquedas de la misma `key`, por dos funciones
distintas), que es una escritura y queda fuera de la enumeración de R23 — pero contradice su primera
frase (hallazgo 4). El fragmento `view=board` está bien hecho y no está en ninguna lista (hallazgo 2).

## 6. Las afirmaciones de la spec contra el código, una por una

1. **`issue_detail` no acepta `resolved` y la ruta de detalle sigue igual** — cierto. Firma:
   `(db, ref, *, include=frozenset(), include_trashed=False, team: str | None = None)`; el diff no
   toca `issue_page` ni `issue_detail` (0 coincidencias en el diff) y la entrada mide 1.
2. **La comparación es `normalize_key` y no `team.upper()`** — cierto: `boards.py:126-128` usa
   `identifier.normalize_key` en los dos lados (strip + fold), la misma pareja que `team_by_ref`
   aplica al resolver (`reads.py:651,656`: `strip()` y `key = upper`). Medido: `" hifa "` y `"hifa"`
   coinciden con 0 lecturas.
3. **El total de contadores está donde el escenario dice** — cierto: `_list_page` pasa
   `counts=boards.board_counts(...)` (`app.py:417`) a `build_list_vm`, y `list.html:21` imprime
   `{{ vm.shown }} of {{ vm.counts.total }} issues`; el tablero imprime `open`/`urgent` en
   `board.html:6-7`. En el build de 140: `50 of 140 issues`, `140 open`, `0 urgent`.
4. **Las seis entradas del escenario miden 1** — cierto (§1.3, §1.6).
5. **`resolved` es keyword-only y defaulted en las cuatro y en ninguna otra lectura** — cierto por
   `inspect.signature`; `agenda`, `list_blocked`, `list_labels`, `issue_detail` no lo tienen.
6. **Ninguna lectura guarda el equipo** — cierto: no hay atributo de módulo ni campo en `Database`;
   `_names_the_team` es una función pura y `resolved` viaja por la pila de la entrada. La prueba: en la
   misma sesión de `TestClient` la sonda pide `/HIFA/board` (mide 1) y `/ENG/board`, y cada tablero trae
   sólo sus propias filas (`ENG-` ausente en el de HIFA y `HIFA-` ausente en el de ENG).
7. **“no `NotFound(team)` cuando `resolved` nombra `team`”** — cierto en las cuatro: con el valor
   legítimo no hay lectura y por lo tanto no hay 404; el 404 de `/NOPE/board` lo da `require_team`
   antes de cualquier lectura (sonda: 404 y 1).

## 7. Lado CLI

- `hifa issue list --team HIFA` → 1 `team_by_ref`, exit 0 (sonda y `count_team_by_ref.py`).
- El cambio no toca el CLI: `src/hifa/cli/**` no aparece en el diff; el único archivo de tests tocado
  es el renombre `test_cli_team_resolution.py` (0 líneas de contenido cambiadas) y el test nuevo.
- `list_issues` conserva su forma posicional `(db, filters)` y el `resolved` es keyword-only, así que
  `cli/commands/issue.py:1287` sigue llamando igual y sigue resolviendo una vez, por su cuenta — que
  es lo que R23 pide de esa entrada.
- El CLI no usa ninguno de los cuatro reads con `resolved`, así que no gana ni pierde nada por el
  cambio: la columna del CLI en la sonda es 1 antes y después.

## 8. Hallazgos

```
FINDING | MINOR | src/hifa/app/boards.py:114-128 | La guarda acepta un `resolved` cuya `key` coincide aunque su `id` sea de otro equipo, y la lectura responde con `resolved.id`: un `Team` con `key="HIFA"` e `id` de ENG sirve el tablero, la lista y los contadores de ENG (medido). No es alcanzable por HTTP — las seis composiciones pasan el `Team` coherente que devolvió `require_team`/`_team_or_default` — pero la promesa de R23 ("nunca la página rápida del equipo equivocado") y el docstring ("a value that names another team ... answers the slow, correct page") son falsos para un valor que nombra dos equipos. | Declarar la invariante donde vive el contrato: en el docstring de `_names_the_team` y en SPEC-040 §2.2/R23, "`resolved` es la entidad que resolvió la entrada; un valor cuyo `id` y cuya `key` no coinciden no se detecta y la lectura usa el `id`". No hay forma de verificarlo sin una sentencia, que es justo lo que la regla prohíbe.
FINDING | MINOR | specs/040-application-services.md:1865-1871 | La lista de entradas que R23 obliga omite `GET /_/issues?view=board&team={team}`, que nombra un equipo y compone las mismas tres lecturas que el tablero; el escenario de §7 (líneas 3059-3082), el test publicado y SPEC-070 §2.1.4 tampoco la nombran. El código la hace bien (sonda: 1), pero el mutante M4 —ese fragmento sin `resolved`— pasa los 2077 tests. | Agregar la entrada a la lista de R23 y un paso `When … view=board …` / `Then el contador es 1` al escenario de §7 (o un segundo test), para que la regla sea ejecutable sobre esa entrada y no sólo sobre `view=list`.
FINDING | MINOR | tests/e2e/web/test_team_resolution.py:201-214 | El paso de mal uso fija el aislamiento de `list_board` y de ninguna otra lectura: un `resolve_filters` (M8), un `board_counts` (M10) o un `list_issues` (M11) que confíen en cualquier `resolved` no nulo pasan las 2077 pruebas, porque la entrada sigue pagando su única resolución en `require_team` y el contador no los ve. Sólo una llamada directa los delata. | Llamar cada una de las cuatro lecturas una vez con el `Team` del otro equipo y afirmar las dos mitades del fallback —una `team_by_ref` y la respuesta del equipo pedido—, no sólo `list_board`.
FINDING | MINOR | specs/040-application-services.md:1852-1854 | R23 abre con "Within one HTTP entry the team reference is resolved once", pero `POST /{team}/issue` la resuelve dos veces: `team_by_ref("HIFA")` en `require_team` y `get_by_key("HIFA")` dentro de `create_issue` (`app/issues.py:92`), medido con los dos contadores a la vez. La enumeración que sigue cubre sólo lecturas, así que la frase es más ancha que la regla que publica. | Acotar la frase a lo que la regla manda ("every read the entry composes after `require_team`") o nombrar en R23 las entradas de escritura como fuera de alcance, para que nadie lea la primera línea como una obligación sobre los POST.
```

Veredicto: **PASS** — la implementación cumple R23 y REQ-F040-39 en todas las entradas que la regla
nombra y en todas las que el borde tiene (una resolución por entrada de lectura, sin contenido de otro
equipo por ninguna vía alcanzable), con cuatro hallazgos MINOR, ninguno BLOCKER ni MAJOR: una invariante
implícita en la guarda, una entrada que la spec y su escenario no nombran, tres lecturas cuyo
aislamiento no está fijado por ninguna prueba, y una frase de R23 más ancha que su propia enumeración.

No modifiqué código, specs, tests ni `run/journal.jsonl`.
