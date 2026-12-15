## Medición
baseline: 2026-12-15-hifa-17 cuenta=no
board: omitido
cierre: ok
evidencia: ok
costo-retro: sin medir
fraccion: sin medir

## Lo que costó y qué compró

| fase | ronda | tokens | % del run | duración | qué compró |
|---|---|---|---|---|---|
| P1 spec | 1 | 268.862 | 19,8 | 8m20 | R23 + REQ-F040-39 + escenario diferido; los cuatro números y el bump 43/15. Cero líneas de código |
| P2 gate r1 | 2 | 177.950 | 13,1 | 6m32 | 8 hallazgos: 1 BLOCKER (040 manda sobre un borde que no gobierna) + 3 MAJOR |
| P2 corrección 2 | 3 | 164.327 | 12,1 | 10m28 | los 8 cerrados + D-082 + probe de 192 líneas; y 4 defectos nuevos |
| P2 gate r2 | 4 | 188.029 | 13,9 | 7m36 | 9 hallazgos: el conteo sube 8→9, el BLOCKER ahora está en §2.2 |
| P2 corrección 3 | 5 | 107.477 | 7,9 | 6m22 | los 9 cerrados en 03c89ac; `spec_revision` se queda en 44 |
| P4 implementación | 6 | 164.954 | 12,2 | 11m35 | +55/−23 de fuente, +214 de test, 6 mutantes propios |
| P4 retouche | 7 | 21.424 | 1,6 | 2m39 | la prosa del deferral (104→105 accounted, 5→4 deferred) |
| P5 verificación | 8 | 264.563 | 19,5 | 25m57 | 37 checks, 11 mutantes, 6 supervivientes, 4 MINOR, PASS |
| **total** | **8** | **1.357.586** | 100 | 1h19m29 | 9 archivos de producto (14 contando `run/`), +816/−44 |

Las siete cifras del recolector suman 1.336.162 y la octava ronda venía como `null`. No faltaba la medición: faltaba el join. El `sid` truncado `20261215_022154` resuelve por prefijo a `20261215_022154_44f39c` en `state.db`, y esa sesión tiene **21.424 tokens y 159 s** (`select input_tokens+output_tokens, ended_at-started_at from sessions where id like '20261215_022154%'`). Con ella el run costó **1.357.586 tokens**, no 1.336.162. La diferencia es 1,6%: pequeña, pero es la ronda que el run no sabía que había pagado.

**La forma del gasto.** 66,8% (906.645 tokens) se fue en el contrato; 12,2% (164.954) en las 55 líneas de código que resuelven el defecto; 19,5% (264.563) en verificar esas 55 líneas. Por línea: 2.554 tokens por línea de spec añadida (355 líneas entre 040, 070, DECISIONS e INDEX) y 3.000 por línea de código. El costo no lo explica el tamaño del cambio — 78 líneas de fuente en un repo de 2.077 tests — sino dos cosas: el contrato vive en un corpus que se contradice (F05) y cada ronda reconstruyó su propio instrumento (F02).

**Los ratios que sirven para decidir.** P2 costó 37.517 tokens por hallazgo (17 hallazgos en dos gates). P5 costó 66.141 por MINOR, y esos cuatro MINOR no movieron el veredicto. P1 fue la ronda más cara del run (268.862) y produjo una spec cuyo único test está diferido.

**Reloj.** De 01:25:35 a 02:54:32 hay 89m; las ocho sesiones de subagente suman 4.769 s (79m29). La diferencia, ~9m31, es tiempo de turno del orquestador, que no se mide en tokens (F26).

### Fase por fase

**P-1 · base — 0 tokens de subagente.** PART + GATE G-1 sobre 21 líneas: base `a1bdca1`, árbol limpio, worktree `/home/vicen/worktrees/hifa-17`. La adaptación al repo está bien hecha: P0 es el issue (HIFA-17), P1 es una revisión de SPEC-040 en vez de una spec nueva, y `run/` existe para que la retro tenga qué leer. Faltaron tres líneas que el run pagó después: con qué intérprete se importa este árbol (F01), qué campos obliga un evento del journal (F19) y si `run/` viaja en el PR (F23). Mejor: esas tres líneas en base.md, y un G-1 que verifique `hifa.__file__` bajo el worktree antes del primer despacho.

**P1 · spec — 268.862 · 8m20.** Un despacho a `spec-author`, REPORT con `5238e5c`, R23 + REQ-F040-39 + escenario `@deferred(HIFA-17)`, 2.076 tests verdes. Lo bueno: midió en vez de creer — el brief decía tres llamadas, el autor contó cuatro y lo dejó escrito con su script (journal 5) — y la deferral es el mecanismo sancionado, amarrada al ticket que cierra el defecto. Lo que faltó: leer la spec que gobierna el borde. 040 declara `implements: src/hifa/app/**` y obliga a `web/**` a pasar `resolved`; 070 §2.1.4 publicaba las llamadas sin `resolved`. Un `grep -n "list_board" specs/070-web-dashboard.md` mostraba el conflicto antes de escribir la regla. Además publicó 4/4/1/1 sin comando (lo cobró r1) y dejó sin escenario la segunda mitad del REQ (lo cobró P5 con tres mutantes vivos). Mejor: la spec que se toca no basta; se lee la que gobierna el borde que la regla cruza, y todo número trae su script.

**P2 · gate r1 — 177.950 · 6m32.** FAIL: 1 BLOCKER, 3 MAJOR, 4 MINOR. Reprodujo los cuatro números uno por uno y midió el build base con un contador propio. Lo bueno: el BLOCKER es el correcto — regenerar 070 reconstruye el bug — y verificó que la deferral está en la lista que autoriza (`tickets`, no `clusters`). Lo que faltó: su instrumento vivió en `/tmp/hifa17_count.py` (review.md:48) y murió con la sesión, y midió todo con `env -u PYTHONPATH ~/hifa-audit/.venv/bin/python`, receta válida sólo para el árbol base y que después se copió a la spec. Mejor: el contador se versiona en el commit que lo usa.

**P2 · corrección 2 — 164.327 · 10m28.** Los ocho cerrados, D-082 registrado, 040 y 070 revisadas, probe de 192 líneas. Y cuatro defectos nuevos: el guard viejo sobrevivió en §2.2, 070:339 quedó más ancha que el código, INDEX se quedó en 81, y el seed del probe no produce el `Given` del escenario. Lo que faltó: un cuadro de cierre por hallazgo (sitio + grep que lo prueba). "Los ocho cerrados" es una afirmación del que arregla; r2 gastó parte de sus 188.029 en reencontrar uno y en encontrar cuatro que el arreglo trajo.

**P2 · gate r2 — 188.029 · 7m36.** FAIL, y el conteo sube 8→9. Verificó el probe dígito por dígito (5,570 s), validó D-082 contra el formato de D-081 y leyó el diff en busca de lo nuevo — eso es lo que trajo los cuatro defectos del arreglo. Lo que costó: +10.079 tokens (+5,7%) sobre r1 para +1 hallazgo. Lo que faltó: actuar sobre el "el conteo sube" en ese momento. Los greps de cierre llegaron tres rondas después.

**P2 · corrección 3 — 107.477 · 6m22.** Los nueve cerrados, empezando por §2.2; `grep -n 'team.upper()' specs/040-application-services.md` da 0 en `03c89ac`. Es la ronda más barata del ciclo de spec: el reviewer ya había escrito los sitios y el texto. Lo que faltó: nadie revisó `03c89ac`. El cierre fueron seis greps del orquestador (journal 18) y es el único estado de la spec que se mergeó sin pasar por un reviewer.

**P4 · implementación — 164.954 · 11m35.** `035844f`; el probe pasa de 4/4/4/1/4/1 a 1/1/1/1/1/1; suite 2.077; seis mutaciones propias, todas mueren. Lo bueno: el implementador midió contra el brief en vez de creerle y encontró tres cosas que el brief no sabía — el `.pth` del venv, que el tablero no imprime `total`, y la colisión de basenames. Lo que faltó: los seis mutantes quedaron en prosa y el brief seguía recomendando el comando que mide otro checkout.

**P4 · retouche — 21.424 · 2m39.** `534ceda`: la prosa del deferral pasa a decir lo cierto (105 accounted, 4 deferred). Es la ronda más barata del run (1,6%). Falla dos veces como registro: el `sid` quedó sin sufijo (F18) y es el único REPORT de ocho sin DISPATCH ni FIXROUND, etiquetado con una fase que no es la que trabaja — es prosa de spec, rol `spec-author`, ejecutada en P4 (F19).

**P5 · verificación — 264.563 · 25m57.** 37 checks, 16 de 18 requisitos verificados, 11 mutantes nuevos, 6 supervivientes, 0 BLOCKER, 0 MAJOR, 4 MINOR, PASS por K-13. Lo bueno: atacó invariantes que ningún gate había tocado — un `Team` con key de un equipo e id de otro sirve el equipo equivocado, o sea que la promesa de R23 falla abierto — y midió que la suite completa no caza 6 de 11 mutantes. Es la única ronda que produjo información sobre lo que puede romperse en silencio. Lo que faltó: que esa información cambiara algo. Los seis supervivientes y la guarda laxa quedaron como MINOR "trabajo siguiente en el issue" (journal 27) y el PR mergea igual.

**P7 · PR — 0 tokens de subagente.** PR #52 abierto; G8 publica "6 commits, 9 archivos, +816/-44" y "mergea el dueño". `gh pr view 52 --json commits,files,additions,deletions` da 6 commits, **14 archivos**, **+1580/−44**: el conteo de commits es del head del PR y las líneas son de `534ceda`. Los cinco archivos que la línea no cuenta son el corpus del propio run, y no hay `reviewDecision`: el run termina antes de que el entregable se acepte.

## Hallazgos

Clases tocadas: `01`×1 · `02`×1 · `03`×2 · `04`×1 · `05`×6 · `06`×5 · `07`×2 · `08`×2 · `09`×3 · `10`×1 · `11`×2 — 26 hallazgos. El peso está en `05` y `06`: números escritos a mano y afirmaciones sobre el repo que nadie midió. Es el patrón del run: el texto del contrato creció más rápido que la capacidad de comprobarlo.

- **F01 · `09` · P-1** — El run nunca fija su intérprete. base.md nombra worktree y commit pero no el comando que importa *este* árbol, y tres artefactos publican `env -u PYTHONPATH ~/hifa-audit/.venv/bin/python` (review.md:6, review-r2.md:7, 040:1870-1872 + docstring del probe:8), que mide `/home/vicen/hifa-audit/src` porque el venv tiene un `.pth` editable (journal 21). Verificado: `env PYTHONPATH=src ~/hifa-audit/.venv/bin/python -c "import hifa; print(hifa.__file__)"` → `/home/vicen/worktrees/hifa-17/src/hifa/__init__.py` (verify.md:11). Arreglo: base.md fija `PYTHONPATH=src <venv>/bin/python` y G-1 asienta `hifa.__file__` bajo el worktree. Trade-off: una línea atada a la ruta de un host (una por host que corra el protocolo); compra que el brief de P4 no pueda volver a recomendar un comando que mide otro checkout.

- **F02 · `08` · P-1** — Cuatro instrumentos de medición, cero en el repo al cerrar: el contador de r1 (`/tmp/hifa17_count.py`, review.md:48), las seis mutaciones del implementador (sólo prosa, journal 20), la sonda de 37 checks de P5 (`<scratch>/probe.py`, verify.md:85) y sus 11 mutantes. Sólo el probe llegó a la rama (+192 líneas). Consecuencia medida: los 6 supervivientes no se pueden volver a correr hoy, y los 4/4/1/1 de r1 no se reproducen sin reescribir el contador. Arreglo: el instrumento se versiona en el commit que lo usa, y la ronda siguiente lo reusa; la independencia del oráculo se preserva escribiendo mutantes nuevos contra el mismo arnés. Trade-off: suma ~240 líneas al PR (el muro de 1.580 se acerca a 1.800) y acopla rondas que el protocolo quiere independientes.

- **F03 · `03` · P-1** — El protocolo declara una cosecha de puntos ciegos y ningún brief la pide: `blind.jsonl` no existe y los ocho despachos de subagente no reportaron ninguno. La causa no es el recolector, es que el brief no lo pide. Arreglo: el brief cierra con una línea que exige un punto ciego con el comando que lo muestra. Trade-off: ~40 tokens por despacho; riesgo de que el subagente rellene con conjeturas, que es justo lo que el campo "con el comando" desactiva.

- **F04 · `06` · P1** — El brief traía "tres a cuatro" del título del issue y el autor midió cuatro, contando `_list_filters` y `list_issues` (journal 5). La corrección está bien; el problema es que el brief afirmó un número sobre el repo sin comando, y esa afirmación viajó hasta el PR. Arreglo: todo número de un brief nombra el comando que lo produce; sin comando, el brief dice "medir" en vez de un número. Trade-off: ~50 tokens y 5 s de corrida por número; evita que un número falso se propague a tres artefactos.

- **F05 · `01` · P1** — 040 obliga un borde que no gobierna (`implements: src/hifa/app/**`) mientras 070 §2.1.4 y §5.1 publican la composición sin `resolved`; regenerar la entrada desde 070 reproduce las cuatro resoluciones y deja el REQ inalcanzable (review.md:88). Es el BLOCKER, y costó dos rondas: r1 + corrección 2 = 342.277 tokens, 17m. Arreglo: antes de escribir una regla que cruza un componente, `grep -n "list_board\|list_issues" specs/070-web-dashboard.md`; si discrepa, D-082 en el mismo commit. Trade-off: leer la spec ajena cuesta tokens en P1 (070 son ~2.900 líneas); no leerla costó 342.277.

- **F06 · `05` · P1** — El REQ publicó 4/4/1/1 con "against a copy of a 140-issue database" y "a counter on `reads.team_by_ref`" (040:1866), sin comando; r1 lo marcó MINOR y la corrección 2 escribió el probe. Arreglo: el número y el script en el mismo commit. Trade-off: el probe se escribió igual (+192 líneas, 5,570 s de corrida); publicarlo una ronda antes ahorraba un MINOR y una re-medición.

- **F07 · `04` · P1** — La segunda mitad de REQ-F040-39 ("a value naming another team, and the default `None`, fall back to resolving `team` as before", 040:1922) no tiene paso en §7. Consecuencia medida: M8, M10 y M11 sobreviven a las 2.077 pruebas (verify.md:174-176), o sea que tres de las cuatro lecturas pueden perder su guarda sin que nada avise. Arreglo: un paso por lectura en la rama de mal uso, o borrar la cláusula. Trade-off: ~40 líneas de test contra una cláusula que el código implementa y nada fija.

- **F08 · `02` · P2-fix2** — El guard se arregló en tres de cuatro sitios: §2.2, la sección normativa, conservó `resolved.key == team.upper()` (040:1346) mientras R23, el REQ y la nota ya decían `normalize_key` en ambos lados (review-r2.md:70-79). El archivo publica dos comparaciones y la que un implementador regeneraría es la defectuosa. Arreglo: escribir la regla una vez — §2.2 la enuncia, R23 y la nota la citan por nombre — y correr `grep -c 'team.upper()'` después de cada corrección, no sólo en G3. Trade-off: el lector de R23 tiene que saltar a §2.2 (el corpus acostumbra una repetición por regla); a cambio, no hay dos textos que sincronizar a mano, que es lo que falló dos veces.

- **F09 · `05` · P2-fix2** — `specs/INDEX.md:11` decía "81 decisions: D-001 … D-081" con `grep -c '^## D-' specs/DECISIONS.md` = 82 (review-r2.md:218-226): un contador mecanografiado dentro de un archivo append-only queda un número atrás por decisión. Arreglo: `spec_claims_check.py` deriva el número y falla si INDEX no coincide. Trade-off: ~10 líneas en un check que ya parsea el archivo; mantenerlo a mano ya costó un MAJOR y la atención de un reviewer.

- **F10 · `06` · P2-fix2** — `070:339` afirma "Every route above that names a team hands the reads the entity it already resolved, as the keyword-only `resolved`", falso para `GET /{team}/issue/{identifier}`: `issue_detail` recibe `team`, no `resolved` (040:1338-1341; `src/hifa/web/app.py:519`), y regenerar desde esa frase produce `TypeError` (review-r2.md:266). Arreglo: acotar la frase a las tres composiciones cuyas lecturas aceptan `resolved`. Trade-off: un calificativo; el costo de la universal falsa es un error de compilación en cualquier regeneración.

- **F11 · `09` · P2-fix2** — El seed del probe no puede producir el `Given` del escenario: `hifa init` siembra `getpass.getuser()` (`vicen`), 0 de 140 issues asignadas, `resolve_filters(HIFA, assignee="mo")` → `None`, así que la línea `?assignee=mo` del probe midió el tablero sin filtrar; y el CLI registra `issue,label,team,state,db` sin verbo `member` (`src/hifa/cli/main.py:59-63`), así que "a database seeded by the CLI" (:3093) es un fixture que el CLI no puede construir (review-r2.md:267). Arreglo: sembrar el miembro y la asignación por los repositorios en `seed()`, como hace el test. Trade-off: el probe deja de ser "lo que un usuario hace a mano" y pasa a ser lo que ya es, un fixture.

- **F12 · `11` · P2-fix2** — Por F11, el paso que la corrección 2 agregó para cazar un `resolved` que cortocircuita `resolve_filters` a `{}` no puede fallar sobre el seed que el instrumento provee; el test publicado lo asienta sobre seis entradas y ese caso sólo aparece en M8 (verify.md:174). Arreglo: la aserción de `?assignee=mo` se afirma sobre un seed que de verdad tiene a `mo` asignado. Trade-off: una línea de fixture; sin ella la aserción más cara del test es decorativa.

- **F13 · `09` · P2-fix2** — El probe cuenta el `require_team` que construye el `resolved` equivocado dentro del mismo bloque `counted()` (`scripts/count_team_by_ref.py:106-110`), así que sobre un build con `resolved` imprime 2 donde §7 asienta "Then the counter is 1" (review-r2.md:269). Arreglo: construir el `Team` fuera del `with`. Trade-off: un dedent; dejarlo significa que el instrumento que §9 nombra contradice el escenario que dice formalizar, y el próximo lector lo lee como guard roto.

- **F14 · `06` · P2-r2/P2-fix3** — Los nueve hallazgos de r2 los cerró el mismo rol que los escribió y el cierre lo verificó el orquestador con seis greps propios (journal 18: `team.upper()` 0, decisiones 82, INDEX 82, `normalize_key` 8, frase falsa 0). Nadie revisó `03c89ac`, que es el único estado de la spec que se mergeó. Arreglo: correr los seis greps después de *cada* corrección (cuestan segundos) y dejar escrito que el último estado no tuvo reviewer, en vez de que el registro lo insinúe. Trade-off: una tercera review costaría ~188.000 (el precio de r2) y sólo compraría prosa; no comprarla es defendible, pero entonces el gate no puede llamarse de review. (Ya está propuesto como SDD-1/SDD-3: no lo duplico.)

- **F15 · `05` · P2-fix3** — Tres rondas de corrección y un solo bump: 43→44 y después plano, "porque la rama no esta integrada" (journal 17). El frontmatter no puede contar revisiones *ni* rondas, y 040 creció +254/−10 líneas bajo un mismo número. Arreglo: el journal registra `SPEC-BUMP | archivo | 43→44 | commit` por ronda, y la regla del corpus se escribe (un bump por ronda aceptada, o uno por integración) en vez de dejarla al autor. Trade-off: una línea por bump; a cambio, el número deja de significar "entre una y tres correcciones".

- **F16 · `06` · P4** — §7 pedía que el tablero imprimiera "total 140" y `board.html` sólo imprime `open` y `urgent` (journal 22; verify.md:287-290): el escenario asentaba un observable que ninguna superficie publica. Arreglo: el escenario nombra la superficie con su plantilla y línea (`list.html:21`), no sólo el número. Trade-off: ata el escenario a una plantilla, que cambia más seguido; hoy obligó al implementador a decidir número por número y a P5 a re-verificar tres filas.

- **F17 · `10` · P4** — pytest importa los módulos de test por nombre base (sin `__init__.py`), así que el nuevo `tests/e2e/web/test_team_resolution.py` chocó con el existente `tests/e2e/cli/test_team_resolution.py` y rompió la colección; el arreglo renombró el viejo (journal 23; diff `{test_team_resolution.py => test_cli_team_resolution.py}`). Arreglo: nombrar el nuevo por comportamiento y componente (`test_web_team_resolution.py`), o agregar `__init__.py` para que no colisionen. Trade-off: renombrar un archivo existente es un diff de 0 líneas que los reviewers saltan y que rompe ramas locales; `__init__.py` son tres archivos nuevos que cambian el modo de import de toda la suite.

- **F18 · `07` · P4-fix** — El REPORT escribió `sid=20261215_022154` sin el sufijo `_44f39c` (journal 24) y nada lo rechazó: el recolector publicó `null` en tokens y duración y lo contó como `sin-medir: 1` (evidence.json:106-108). La sesión existe y resuelve por prefijo: 21.424 tokens, 159 s. Arreglo: validar `^[0-9]{8}_[0-9]{6}_[0-9a-f]{6}$` al escribir y resolver por prefijo + ventana de tiempo; `sin-medir > 0` es falla de gate, no nota al pie. Trade-off: un join por prefijo puede colisionar en teoría (con el timestamp y una ventana de 10 minutos, no); fallar el gate por una ronda inmedible cuesta un turno de corrección (~20.000, el tamaño de la ronda que ocultaba).

- **F19 · `08` · P4-fix** — Es el único REPORT de ocho sin DISPATCH ni FIXROUND, y el único etiquetado con una fase que no es la que trabaja: el trabajo fue prosa de spec (rol `spec-author`) y quedó bajo P4. Arreglo: el escritor del journal exige un evento de despacho por sesión, y la etiqueta es la fase que se trabaja, no la que está abierta. Trade-off: una línea por despacho (~8 por run).

- **F20 · `11` · P5** — Seis de once mutantes sobreviven a las 2.077 pruebas: M4 (el fragmento `view=board` pierde `resolved`), M5/M6 (el pliegue y la rama ULID del guard), M8/M10/M11 (`resolve_filters`, `board_counts`, `list_issues` confiando en cualquier `resolved`) — verify.md:170-177. El test publicado fija una lectura de cuatro y un fragmento de dos. Arreglo: cuatro aserciones — una llamada directa por lectura con la entidad del otro equipo, el fragmento `view=board`, y las ramas de pliegue y ULID del guard. Trade-off: ~40 líneas en un archivo que ya tiene 214; la alternativa es mergear un PR cuya regla la sostienen tests que no pueden fallar ante seis mutaciones.

- **F21 · `05` · P5** — El journal asienta "16/19 verified" (journal 26) y `verify.md` §2 tiene **18** filas: "16 verified, 2 unverified" (filas 5 y 18). El denominador del journal no sale de ningún artefacto. Arreglo: el conteo del REPORT se copia de la tabla del gate, o el gate emite la línea. Trade-off: ninguna; es el mismo defecto de F09 y F22 en el registro de la fase que mide.

- **F22 · `05` · P7** — G8 publicó "6 commits, 9 archivos, +816/-44". `gh pr view 52 --json commits,files,additions,deletions` → 6 commits, **14** archivos, **+1580/−44**: el conteo de commits es del head del PR (con el commit del journal) y las líneas son de `534ceda`. Dos puntos distintos de la rama en una línea, que ningún comando produce. Arreglo: la línea del gate es la salida de un comando, pegada. Trade-off: ninguno; hoy el dueño abre un PR cuya descripción no cuenta 5 de sus 14 archivos.

- **F23 · `06` · P7** — El PR lleva cinco archivos de `run/` (base.md, journal.jsonl, review.md, review-r2.md, verify.md — 766 líneas) que ni el cuerpo del PR ni la línea de G8 mencionan: el corpus del proceso entra al repo del producto como alcance no declarado. Arreglo: base.md decide si `run/` viaja y el cuerpo del PR lo dice. Trade-off: dejar el corpus fuera deja la retro sin evidencia en el repo; dejarlo dentro obliga a que el reviewer humano lea 766 líneas de proceso junto a 78 de producto.

- **F24 · `05` · P8** — El brief de esta retro declara 27 líneas en `journal.jsonl`; el archivo tiene 29 y `evidence.json` midió 29 (`journal.lineas: 29`). Las 27 eran el conteo en `bf9c2c7`, antes de que se agregaran GATE P7 y DISPATCH P8. Arreglo: el brief trae el conteo del artefacto, o no lo trae. Trade-off: ninguno; es el mismo defecto que F09/F21/F22 en la fase que los juzga.

- **F25 · `07` · P8** — `blind.jsonl` no existe y el recolector publica `blind: {despachos: 0, ok: 0, estado: "faltante", faltante: 0}`: un archivo ausente se lee como cero puntos ciegos, no como una cosecha que no ocurrió. Arreglo: `faltante` cuenta los despachos sin archivo (8 aquí) y `estado: faltante` es falla de evidencia, no un dato. Trade-off: un run sin cosecha pasa a no cerrar; es lo que se quiere, pero obliga a escribir el brief que la pide (F03).

- **F26 · `03` · P8** — `messages.token_count` está declarado en el esquema y es `NULL` en **292.687 de 292.687** filas (`select count(*), sum(token_count is null) from messages`): el costo por turno no existe, y el único número del orquestador cubre una sesión de 9h30 (2.829.301 tokens) que no se puede atribuir a este run. Arreglo: poblarlo donde el gateway ya conoce el usage, o registrar un evento `ORCH | fase | tokens`. Trade-off: una escritura por mensaje contra un run cuyo costo total es 1.357.586 medido y una parte desconocida.

### puntos ciegos

### punto ciego
pregunta: ¿cuántos tokens gastó el orquestador en sus 74 turnos del run, que hoy no caen en ninguna fase?
fuente: state.db
instrumentacion: `messages.token_count`, hoy NULL en 292.687/292.687 filas; o un evento `ORCH | fase | tokens` por turno en el journal
desbloquea: el costo total real del run (1.357.586 medido + X) y si conviene que el orquestador lea los tres gates completos (review.md 114 líneas, review-r2.md 274, verify.md 328) o sólo sus tablas de hallazgos
costo: una escritura por mensaje, o un `update` al cerrar cada fase
arreglo: poblar `token_count` donde el gateway ya recibe el usage, y que evidence.json publique `orchestrator_tokens` por fase

### punto ciego
pregunta: ¿cuántas mediciones se repitieron, y cuánto de r1 y de P5 compró información nueva?
fuente: journal
instrumentacion: evento `MEASURE | fase | comando | sha256(salida)`, y la retro cuenta digests repetidos
desbloquea: la tabla 4/4/1/1 se midió en r1, otra vez en la corrección 2 vía probe y dos veces en P5; saber si el probe versionado habría bastado para las tres
costo: una línea por comando medido (~10 por run)
arreglo: el rol que mide escribe el evento con el comando y el digest de su salida

### punto ciego
pregunta: ¿los seis mutantes supervivientes siguen vivos en el head del PR, y sobrevivirían al merge?
fuente: git log
instrumentacion: `MUTANTS | 11 | 6 vivos | <commit>` en el journal, más el arnés en `scripts/`
desbloquea: si el PR puede regresar en silencio — la única pregunta que importa para mergear, y hoy se puede responder sólo reescribiendo los 11 mutantes
costo: ~40 líneas de arnés y 116 s de suite por corrida (medido, verify.md:21)
arreglo: versionar el arnés y un chequeo de CI que falle si un mutante conocido sobrevive

### punto ciego
pregunta: ¿el PR se aceptó, y los cuatro MINOR se cerraron después?
fuente: git log
instrumentacion: `state`, `reviewDecision` y `mergedAt` en la línea de G8, más `ISSUE | HIFA-17 | closed-by | sha`
desbloquea: cerrar el ciclo costo→resultado; hoy la retro no puede decir si 1.357.586 tokens compraron un merge o un PR abandonado
costo: una llamada a `gh pr view` al cerrar el run
arreglo: G8 registra el estado del PR y no sólo su tamaño; la retro lo vuelve a leer

### punto ciego
pregunta: ¿a qué commit y a qué ronda corresponde cada `spec_revision`?
fuente: journal
instrumentacion: `SPEC-BUMP | archivo | 43→44 | <commit> | ronda`
desbloquea: contar rondas por revisión y detectar una spec que creció 254 líneas bajo un solo número (F15)
costo: una línea por bump (una en este run)
arreglo: el autor escribe el evento en el mismo commit del bump; la retro cruza revisión ↔ rondas

## Triaje

**1. Arreglar los seis mutantes supervivientes (F20, F12).** Es la única batalla que cambia lo que se mergea: hoy el PR afirma que la regla la sostiene un test, y ese test no falla ante seis mutaciones que rompen la guarda o tres de las cuatro lecturas. Se gana que la regla quede fijada para las cuatro lecturas y los dos fragmentos; se pierde ~40 líneas de test en un archivo de 214 y una corrida de suite (116 s medidos), y el PR deja de ser "9 archivos". No es cosmético: es la diferencia entre "el código está bien" y "el código no puede derivar en silencio". Costo en tokens del arreglo: no lo medí; la ronda más parecida es la corrección 3 (107.477) y el retouche (21.424, pero sólo prosa).

**2. Cerrar el registro del despacho (F18, F19, F25, F03).** Forma del sid + join por prefijo + un evento de despacho por sesión + cosecha de puntos ciegos + `faltante` que cuenta. Se gana que la medición deje de perder rondas (21.424 en este run) y que la próxima retro no tenga que reconstruir un join; se pierde la posibilidad de que un `sid` mal escrito pase en silencio, que es exactamente el punto. No baja tokens: los hace verdaderos. Es la batalla más barata de todas y la que más cambia la calidad del corpus.

**3. Fijar el intérprete en base.md y en G-1 (F01, F13).** Se gana que la familia de falsos verdes desaparezca: el brief de P4 no puede recomendar un comando que mide otro checkout, y la spec no publica la ruta del clon privado del reviewer. Se pierde una línea atada a la ruta del venv en el host, y un gate que puede fallar antes del primer despacho (falla barata, pero falla). Trampa a evitar: no "ahorrar" dejando de correr el probe (F13) — el probe es lo que hizo reproducibles los números de r1. Medido: el probe corre en 5,570 s.

**4. Correr los greps de cierre después de cada corrección (F08, F09, F14, F21).** Se gana que §2.2 se caiga en la corrección 2 en vez de la 3: el `grep -n 'team.upper()'` que hoy da 0 en `03c89ac` habría dado 1 en `bd7b38f`, y con él la ronda 4 (r2, 188.029) habría gastado su atención en lo nuevo en vez de reencontrar lo viejo. Se pierde nada: son one-liners. El límite es real y hay que decirlo: un grep caza la redacción, no el defecto nuevo — F10 y F11 los encontró un reviewer leyendo el diff, no un patrón. Esta batalla es un gate barato, no un sustituto de la review. Su versión sistémica ya está en el board como SDD-3.

**5. Versionar los instrumentos (F02).** Se gana que los 6 supervivientes sean re-ejecutables y que la próxima ronda no reconstruya la sonda; se pierde ~240 líneas en el diff y algo de independencia del oráculo (se mitiga escribiendo mutantes nuevos contra el mismo arnés, que es lo que P5 ya hizo a mano). Sin esta batalla, la 1 no se puede verificar después del merge.

**6. Derivar los contadores en vez de tipearlos (F06, F09, F15, F21, F22, F24).** Se gana un MAJOR menos por ronda y tres números menos mal en las líneas de gate. Se pierde un check que falla por un número que casi nadie lee, y algo de la prosa del journal (que se escribe a mano por diseño). Es la batalla más "cosmética" de las seis y la incluyo por frecuencia: seis hallazgos, todos del mismo tipo, todos con arreglo mecánico.

**Se descarta, por cosmético o por fuera de alcance:**
- Los tres errores de prosa de §7 ("seven entries", "the next six", "the first bullet") — ningún consumidor los lee, ningún test los ejecuta. No vale una ronda.
- La ruta `~/hifa-audit` en 040:1870 (MINOR de r2) — cosmético por sí solo; viaja gratis con la batalla 3 y no merece una propia.
- El doble lookup de `POST /{team}/issue` (`team_by_ref` + `get_by_key`, verify.md §5) — fuera del alcance de R23, una lectura extra en un camino de escritura. No se toca.
- Una tercera ronda de review — no. Cuesta ~188.000 y su última ronda produjo 4 defectos nuevos sobre 9 hallazgos: compra prosa, y lo que mergea es código. Se pierde que `03c89ac` quede sin reviewer; se acepta y se paga la batalla 1 en su lugar.
- El alcance del PR (`run/` dentro del diff, F23) — no es una batalla del protocolo: es decisión del dueño si el corpus vive en `main`. Se propone, no se pelea.

**La trampa del ahorro.** Bajar la compactación o recortar el contexto de los briefs habría ahorrado tokens en el lugar equivocado: r1 encontró el BLOCKER porque leyó 070 §2.1.4 y §5.1 completas, y P5 encontró la guarda que falla abierto porque leyó el esquema de `Team` y las seis composiciones. El ahorro real está en menos rondas (batalla 4) y en no reconstruir instrumentos (batalla 5), no en menos contexto.

## Issues propuestos

Duplicados buscados primero con `env -u PYTHONPATH ~/hifa-live/.venv/bin/hifa issue list --team SDD` (el `--team` es obligatorio; sin él la búsqueda vuelve vacía con error). Existentes: SDD-1 "Two gates demand knowledge their phase can never receive" (High, 2026-12-28), SDD-2 "The spec cap moves on every collision, so it is not a cap" (Medium, 2027-01-04), SDD-3 "The orchestrator verifies by grepping its own wording, and no check is reusable" (High, 2027-01-04).

1. **P5 files six surviving mutants as MINOR, so a PASS can rest on tests that cannot fail** — High · Bug · 2026-12-22. No duplica: SDD-3 es el gate del orquestador (greps de su propia redacción); este es el mapeo de severidad del verificador y la cobertura del test publicado. Evidencia: verify.md:170-177, journal 26-27.
2. **The dispatch id is joined without a shape check, so one round is measured as null** — High · Bug · 2026-12-22. Incluye: validar la forma al escribir, resolver por prefijo, y que `sin-medir > 0` falle el gate. Evidencia: journal 24, evidence.json:106-108, `state.db` (`20261215_022154_44f39c` = 21.424 tokens).
3. **The blind-spot harvest is declared, never requested, and its absence reads as zero** — Medium · Bug · 2026-12-29. Dos caras de una batalla: el brief que no pide (F03) y el recolector que publica `faltante: 0` para un archivo ausente (F25). Evidencia: evidence.json:10-15.
4. **The run pins no interpreter, so three artifacts measure another checkout** — Medium · Bug · 2026-12-29. Evidencia: journal 21, review.md:6, 040:1870-1872, docstring de `scripts/count_team_by_ref.py:8`. Prioridad Media y no Alta por daño observado cero (r1 usó el clon de auditoría a propósito, sobre `a1bdca1`); el riesgo de falso verde en P5 es lo que la sube a Media.
5. **Every count in the run is typed by hand: 81 decisions, 9 files, 27 journal lines** — Medium · Improvement · 2027-01-05. Frontera con SDD-3 anotada: ese issue pide checks reusables para los gates; este pide que los números publicados en artefactos se deriven del artefacto (F06, F09, F21, F22, F24). Si el dueño prefiere fusionarlo como criterio de aceptación de SDD-3, el hallazgo se queda sin issue propio y no se pierde nada.

No se proponen issues para F05 (el conflicto 040/070) ni para F14 (el cierre sin reviewer): el primero lo cerró D-082 en el run, el segundo ya es SDD-1 y SDD-3.
