# Spec review — SPEC-040 `spec_revision 43` (HIFA-17)

**Commit:** `5238e5c` — `spec(040): la resolucion del equipo es una vez por entrada`
**Rama:** `feat/hifa-17-team-resolution`
**Archivos del commit:** `specs/040-application-services.md`, `specs/INDEX.md`, `scripts/spec_claims_debt.json`
**Intérprete:** `env -u PYTHONPATH ~/hifa-audit/.venv/bin/python` (el clon de auditoría está en `a1bdca1`, el mismo árbol base que la spec dice haber medido).

## Veredicto: **FAIL** — 1 BLOCKER, 3 MAJOR, 4 MINOR

La regla es correcta y el bump está bien puesto, pero la revisión declara una obligación sobre `web/**` que la spec que gobierna `web/**` sigue publicando al revés, y el único observable del REQ no mide ni el fragmento que más se llama ni la lectura que el propio texto señala como crítica.

---

## Corpus leído

| Archivo | Qué se usó |
|---|---|
| `AGENTS.md` §2, §3, §4 (A8), §5 (P8) | orden de lectura; "specs son la fuente de verdad"; conflicto entre specs ⇒ `DECISIONS.md` + `spec_revision` del perdedor; A8 |
| `specs/README.md` | frontmatter obligatorio, `version` vs `spec_revision`, §9 Provenance |
| `specs/000-system-architecture.md` §4.1 | A8 — "no ORM, no event bus, no DI container, no queues, no cache" |
| `specs/070-web-dashboard.md` §2.1.4, §5.1, R26 | la composición de `board_page`/`list_page` y el `refresh_url` que el poller recarga |
| `specs/040-application-services.md` | el archivo revisado, en el diff del commit |

## Evidencia por punto

### 1. ¿El REQ-F040-39 es falsificable?

Sí en su cláusula principal: nombra el observable (`no team_by_ref`), el medio (un keyword-only `resolved: Team | None`), la comparación exacta (`resolved.id == team or resolved.key == team.upper()`) y el borde de la inversión (4 antes, 1 después). Un test que envuelva `reads.team_by_ref` lo pone rojo si se invierte. La columna de verificación dice "2 entries measured", y el comando del test aparece en la prosa de §7: `pytest tests/e2e/web/test_team_resolution.py -q`.

Lo que **no** es falsificable es la segunda mitad del REQ (línea 1922): «a value naming another team, and the default `None`, fall back to resolving `team` as before». Ningún paso de §7 y ningún párrafo del test nombrado la ejercitan. Un `resolved` que se confiara a ciegas —tablero de otro equipo— pasa todos los pasos del escenario.

### 2. ¿El escenario de §7 muerde?

**La deferral es honesta.** Verificado con el propio verificador del corpus:

```
$ env -u PYTHONPATH ~/hifa-audit/.venv/bin/python scripts/spec_claims_check.py --quiet
spec claims: ok; 39 exemption(s) in force (producer 33, provenance 6); scenario: 104 accounted,
5 deferred by ticket (HIFA-105 4, HIFA-17 1), 612 unaccounted but accepted, 0 new, 0 broken of 721 in 31 document(s)
exit=0
```

`HIFA-17` está registrado en `scripts/spec_claims_debt.json` → `tickets` (no en `clusters`), que es la lista que autoriza una deferral. La alternativa —un `@test` apuntando a un archivo inexistente— habría fallado. Honesto y con el dueño correcto: el ticket que cierra el defecto es el que apaga la deferral.

**Muerde contra el build base.** Medí el build de `a1bdca1` con un contador sobre `reads.team_by_ref`, 140 issues sembradas por la CLI:

```
$ cd ~/hifa-audit && env -u PYTHONPATH ~/hifa-audit/.venv/bin/python /tmp/hifa17_count.py
"/HIFA/board":                        status=200  team_by_ref=4   ['HIFA','HIFA','HIFA','HIFA']
"/HIFA/board?assignee=mo":            status=200  team_by_ref=4   ['HIFA','HIFA','HIFA','HIFA']
"/HIFA/list":                         status=200  team_by_ref=4   ['HIFA','HIFA','HIFA','HIFA']
"/HIFA/issue/HIFA-1":                 status=200  team_by_ref=1   ['HIFA']
"/NOPE/board":                        status=404  team_by_ref=1   ['NOPE']
hifa issue list --team HIFA:          status=0    team_by_ref=1   ['01M9W00W…']
```

Los cuatro números publicados (4, 4, 1, 1) son correctos, incluido el del CLI.

**El «1 por borrar una lectura» sí muerde, pero sólo a medias.** Llegar a 1 borrando no es posible (borrar `board_counts` da 3, no 1), así que la red de contenido sólo tiene que atajar el atajo que hace desaparecer tres resoluciones a la vez. Las dos aserciones de contenido cubren `list_board` (columnas) y `list_issues` (filas). No cubren `board_counts` ni `resolve_filters`: en `GET /HIFA/board?assignee=mo` el único observable es «the counter is 1». Un `resolved` que cortocircuite `resolve_filters` a `{}` mantiene el contador en 1, deja las mismas columnas y **pasa**, con el tablero filtrado sirviendo el tablero completo. Eso es exactamente la lectura que la prosa de §7 señala como la crítica («`resolve_filters` is the second of the four reads and the one a filter would otherwise re-resolve»).

Además, los cinco `Then the counter is 1` seguidos no dicen si el contador se reinicia: leídos acumulativamente son 1, 2, 3, 4, 5. La convención decide si un memo de módulo (lo que A8 prohíbe) pasa o falla el escenario.

### 3. ¿La comparación de identidad puede servir los datos de otro equipo?

**No por la vía del guard, y falla cerrado.** El razonamiento, con el esquema en la mano:

- `team.key` está gobernado por `KEY_PATTERN = ^[A-Z][A-Z0-9]{1,9}$` (`specs/020-domain-core.md:508`): 2 a 10 caracteres. Un ULID tiene 26. Las dos ramas del guard no se cruzan: `resolved.id == team` sólo puede acertar contra un id, `resolved.key == team.upper()` sólo contra una key.
- `UNIQUE (workspace_id, key)` es sensible a mayúsculas (`specs/010-data-model.md:139`), pero la única vía de escritura pasa por `validate_key`, que normaliza a mayúsculas; dos keys que difieran sólo en caso no son alcanzables por el camino documentado.
- El guard no sustituye: si no coincide, la lectura resuelve otra vez y contesta la página lenta. Un `resolved` equivocado nunca se traduce en `resolved.id` dentro de la query.

Verificado en el árbol que las tres lecturas usan `resolved.id` **después** del guard y para nada más (`src/hifa/app/boards.py:198-204`, `212-219`, `136-139`), y que el único sitio donde un id ajeno podría entrar sería un guard que aceptara de más.

Dos grietas menores: (a) el guard no normaliza igual que el resolvedor —`team_by_ref` hace `strip()` y compara `key = upper(:ref)` (`src/hifa/adapters/sqlite/reads.py:651-656`), el guard hace `team.upper()` sin `strip()` ni fold del lado almacenado—, así que una referencia con espacios o una key guardada en otro caso declinan un match legítimo y la lectura vuelve a resolver, en silencio y sin que nada lo note; (b) la rama «otro equipo se ignora» no tiene observable (§7 no la toca).

### 4. ¿El bump es el correcto?

Correcto y completo. Las cuatro firmas de §2.2 cambian de contrato público —`resolve_filters` (línea 854), `board_counts` (863), `list_issues` (1045), `list_board` (1055)—, todas keyword-only y con default, así que ninguna rompe llamadas y todas justifican `version: 14 → 15` (`specs/README.md`, "bumped when the public contract changes").

- ¿Sobra alguna? No: las cuatro resuelven `team` hoy (`src/hifa/app/boards.py:117`, `136`, `173`, `198`, `216`).
- ¿Falta alguna? No: la composición medida es exactamente `require_team` + esas tres por página (`src/hifa/web/app.py:462-478` y `409-412`), y `issue_detail` resuelve una vez.
- `resolve_filters` ya tenía `*`; las otras tres lo ganan, lo que no rompe ninguna llamada posicional existente.
- `INDEX.md:161` quedó consistente con el frontmatter: `version: 15`, `spec_revision: 43` en ambos, y la fila encadena el `spec_revision: 42` anterior como hace el resto del índice.

### 5. ¿Choca con SPEC-070 o con A8?

**Con A8, no.** Pasar un `Team` por la pila de la entrada no es un cache: nada sobrevive a la llamada, nada se comparte entre requests, y el valor lo produce el llamador. Las alternativas que la Nota (3) rechaza están bien rechazadas: un memo en `Database` —que `create_app` guarda en `app.state` y comparten todos los requests— sería el bug, no la solución. P8 tampoco exige ADR aquí porque A8 no tiene excepción.

**Con SPEC-070, sí.** `specs/070-web-dashboard.md:317` publica, como *actual call* del borde, `app.boards.list_board(db, *, team=key, filters=ListFilters(...), group_by="state", limit_per_group=N)` y `:318` publica `app.boards.list_issues(db, ListFilters(...))`; `:2851` repite lo mismo en el flujo de §5.1. Ninguna de las dos lleva `resolved`, y `grep -n "resolved" specs/070-web-dashboard.md` no devuelve ninguna firma. `040` declara `implements: src/hifa/app/**` — la obligación de pasar el `resolved` cae fuera de lo que la spec gobierna, en la spec que dice lo contrario. Regenerar 070 desde su propia spec reproduce la entrada de 4 llamadas, y REQ-F040-39 queda inalcanzable desde el corpus. `AGENTS.md` §3 exige, para un conflicto entre specs, una entrada en `DECISIONS.md` y el ajuste del perdedor con su bump; el último número es D-081 y este commit no agrega D-082.

### 6. ¿La medición está bien reportada?

El número está bien y lo reproduje. Los bordes están en la prosa de R23 (las dos páginas, detalle y CLI) y el comando del *test* está en §7 (`pytest tests/e2e/web/test_team_resolution.py -q`). Lo que no está es el comando que produce el 4: «against a copy of a 140-issue database» y «a counter on `reads.team_by_ref`» no son reproducibles por un lector, y el test que lo daría está diferido. `specs/README.md` §9 pide que el Provenance nombre de dónde sale el número. El verificador mecánico no lo atrapa porque su regla de provenance sólo dispara con sustantivos de filas (`ROW_NOUN`, `scripts/spec_claims_check.py:128`) y «four times each» no lo es.

---

## Hallazgos

```
FINDING | BLOCKER | specs/040-application-services.md:1851 | R23 obliga a un borde que esta spec no gobierna (`implements: src/hifa/app/**`) y la spec que sí lo gobierna publica lo contrario: `specs/070-web-dashboard.md:317-318` y `:2851` declaran las llamadas de board/list sin `resolved`, sin entrada en `DECISIONS.md` (ultima D-081). Regenerar 070 desde su spec reproduce la entrada de 4 resoluciones y REQ-F040-39 queda inalcanzable | Aterrizar la revision de SPEC-070 en este mismo cambio (las dos filas de §2.1.4, el paso 4 de §5.1 y su `spec_revision`) o registrar la decision como D-082 y apuntar ambas specs a ella
FINDING | MAJOR | specs/040-application-services.md:1851 | R23 cuantifica sobre "one HTTP entry", pero el unico observable de §7 mide solo las dos rutas de pagina; el fragmento `/_/issues?view=list&team=HIFA` —la URL que el poller de SPEC-070 R26 recarga en cada refresco— es una entrada y resuelve el equipo 4 veces (medido: `team_by_ref=4`), y no aparece en el escenario ni en la lista de entradas de R23 | Agregar el paso del fragmento al escenario de §7 (`When the client answers /_/issues?view=list&team=HIFA` con `HX-Request`, `Then the counter is 1`) y nombrarlo en R23
FINDING | MAJOR | specs/040-application-services.md:3046 | Las aserciones de contenido cubren `list_board` (columnas) y `list_issues` (filas) y ninguna cubre `board_counts` ni `resolve_filters`: un `resolved` que cortocircuite `resolve_filters` a `{}` mantiene el contador en 1, deja las mismas columnas y pasa el escenario con el tablero de `?assignee=mo` sin filtrar | Asertar tambien el contenido del tablero filtrado (solo las tarjetas de `mo`) y una celda de `board_counts` (los contadores open/urgent/total) en el tablero sin filtro
FINDING | MAJOR | specs/040-application-services.md:1922 | El REQ publica una clausula sin observable en ninguna parte: "a value naming another team, and the default `None`, fall back to resolving `team` as before". Ningun paso de §7 ni la descripcion del test nombrado ejercitan la rama de mal uso, asi que un `resolved` confiado a ciegas —tablero de otro equipo— pasa el escenario completo | Agregar un paso que pase un `resolved` de otro equipo y asierte la pagina lenta y correcta (el conteo de `team_by_ref` de antes del cambio y el contenido del equipo pedido), o quitar la clausula del REQ
FINDING | MINOR | specs/040-application-services.md:3046 | Los cinco `Then the counter is 1` seguidos no declaran si el contador se reinicia: leidos acumulativamente son 1,2,3,4,5. La convencion decide si un memo de modulo (lo que A8 prohibe) pasa o falla el escenario | Declarar en el escenario o en su prosa que el contador cuenta las llamadas desde el `When` anterior
FINDING | MINOR | specs/040-application-services.md:1858 | El guard normaliza un solo lado: `team_by_ref` resuelve con `strip()` y `key = upper(:ref)` (`src/hifa/adapters/sqlite/reads.py:651-656`), mientras `resolved.key == team.upper()` no hace `strip()` ni pliega la key almacenada, asi que una referencia con espacios o una key guardada en otro caso declina un match legitimo y la lectura vuelve a resolver en silencio | Escribir la comparacion como `normalize_key(resolved.key) == normalize_key(team)` (SPEC-020 §2.3) mas el `resolved.id == team` exacto
FINDING | MINOR | specs/040-application-services.md:1866 | Los numeros publicados (4/4/1/1) no nombran una fuente ejecutable: "against a copy of a 140-issue database" y "a counter on `reads.team_by_ref`" no son un comando, y el test que los daria esta diferido; `specs/README.md` §9 pide que el Provenance diga como se obtuvo | Nombrar con backticks el script o el one-liner del contador y el seed que usa, o dejar el probe versionado bajo `scripts/`
FINDING | MINOR | specs/040-application-services.md:3054 | "the page still lists the same rows as before the change" no nombra un estado que un test pueda leer: un test no tiene "before the change" | Reemplazarlo por la expectativa concreta (los primeros 50 identificadores de las 140 issues sembradas, o el conjunto exacto)
```

## Lo que la revisión hace bien

- El bump `version: 14 → 15` / `spec_revision: 42 → 43` es correcto y `INDEX.md` quedó consistente.
- La deferral `@deferred(HIFA-17)` es el mecanismo sancionado del corpus, está registrada contra el ticket que cierra el defecto y el verificador pasa en verde.
- El rechazo de las cuatro alternativas en la Nota (3) es el argumento correcto, sobre todo el memo en `Database`.
- El escenario es rojo en el build que la spec dice haber medido, y los cuatro números publicados (4/4/1/1) son exactos: los reproduje uno por uno.
