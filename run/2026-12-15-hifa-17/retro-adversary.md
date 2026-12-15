# Retro adversarial — run `2026-12-15-hifa-17` (HIFA-17, PR ginkelte/hifa#52)

Leí el journal, los tres gates, `retro/evidence.json` y `retro/rounds.jsonl`, y los contrasté contra
`~/.hermes/state.db`, el repo en `/home/vicen/worktrees/hifa-17`, el PR vivo en GitHub y una copia
del repo en `/tmp/adv-hifa17/repo` donde corrí el instrumento del propio PR. No leí la sección de
puntos ciegos del retrospector. Lo que sigue es lo que el run no dice de sí mismo.

## Lo que el run no dice de sí mismo

### 1. G8 certificó un PR que en ese momento no existía

**Cargo.** El gate de cierre (`GATE | P7 | G8`) asienta «6 commits, 9 archivos, +816/-44» como la
descripción del entregable. El PR que se mergea tiene **14 archivos y +1580/-44**. La diferencia son
exactamente los cinco artefactos de `run/` (764 líneas), que se commitearon *después* de medir: el
orquestador midió a las 02:51:06, commiteó `run/` a las 02:51:08, y el número quedó congelado en el
estado anterior. La aritmética cierra al dígito: 816 + 764 = 1580 y 9 + 5 = 14.

**Contrafactual.** Si G8 se hubiera medido sobre el SHA final — o si el gate hubiera declarado
«esto es el PR antes de su propio diario» — el dueño habría visto que **el 48,4% de las líneas que
está aprobando son el acta del run**, no el cambio. Con el número del gate, el PR parece 2× más
chico de lo que es.

**Evidencia.**
```
$ grep "G8" /tmp/adv-hifa17/journal.jsonl
GATE | P7 | G8 | orchestrator | pull request ginkelte/hifa#52 | ok | PR abierto, 6 commits, 9 archivos, +816/-44; mergea el dueño
$ gh pr view 52 --repo ginkelte/hifa --json changedFiles,additions,deletions
{"changedFiles":14,"additions":1580,"deletions":44}
$ gh pr view 52 --repo ginkelte/hifa --json files --jq '.files[] | "\(.additions)+ \(.path)"' | grep run/
21+ run/2026-12-15-hifa-17/base.md
27+ run/2026-12-15-hifa-17/journal.jsonl
274+ run/2026-12-15-hifa-17/review-r2.md
114+ run/2026-12-15-hifa-17/review.md
328+ run/2026-12-15-hifa-17/verify.md
```
El propio orquestador lo midió antes de commitear (`state.db`, mensaje `692287`, 02:51:06):
`origin/main: a1bdca1 | base: a1bdca1 | detras: 0 / commits: 5 / 9 files changed, 816 insertions(+), 44 deletions(-)`.

### 2. El acta que el PR publica no contiene el cierre, y su mensaje de commit es falso

**Cargo.** El commit `bf9c2c7` se llama `run: journal of the HIFA-17 run, with the cost of each
dispatch`. El journal que ese commit agrega **no tiene un solo número de costo**: 27 líneas, cero
tokens, y termina en `GATE | P5 | G7` — no menciona el PR que acompaña ni la fase P8 que lo lee. Los
dos eventos finales (G8 y el despacho de P8) existen solo en `72714ee`, un commit **local que nunca
se pusheó**: GitHub tiene `bf9c2c7` (27 líneas), el worktree local tiene `72714ee` (29 líneas).

**Contrafactual.** El journal es el único argumento del run para que exista una retroalimentación:
`base.md` lo dice («existe aquí para que la fase de retrospectiva tenga evidencia que leer»). Un
lector del repo recibe un diario que termina antes de su propio cierre y que no permite reconstruir
ni el costo ni hacia dónde apuntan los `sid`. Con el push del último commit — o con el costo escrito
en el journal, como el mensaje promete — el acta sería verificable desde el PR.

**Evidencia.**
```
$ cd /home/vicen/worktrees/hifa-17
$ git ls-remote origin refs/heads/feat/hifa-17-team-resolution
bf9c2c72626d039e074f8dbad1552ef5c7137621	refs/heads/feat/hifa-17-team-resolution
$ git rev-parse HEAD ; git rev-list --left-right --count origin/feat/hifa-17-team-resolution...HEAD
72714ee3eadfc5b772678b9b02dac1572f5353be
0	1
$ git show --stat --oneline 72714ee
72714ee run: HIFA-17 closed with the pull request
 run/2026-12-15-hifa-17/journal.jsonl | 2 ++
$ gh api repos/ginkelte/hifa/contents/run/2026-12-15-hifa-17/journal.jsonl?ref=feat/hifa-17-team-resolution --jq .content | base64 -d | wc -l
27
$ grep -cE "[0-9]{4,}" run/2026-12-15-hifa-17/journal.jsonl
14        # todas son spec_revision / REQUISITO; ninguna es un token
```
Además el journal tiene un informe huérfano: `grep -c "^REPORT"` = 8 y `grep -c "^DISPATCH"` = 6,
porque `REPORT | P4-fix` no tiene `DISPATCH` ni `FIXROUND` que lo abra.

### 3. El 1.336.162 no es el costo de nada: no es la suma de 9 despachos ni la del run

**Cargo.** La cifra que el run reporta — y que la retro repite — sale de siete rondas medidas, no de
nueve despachos. `rounds.jsonl` marca `P4-fix` con `tokens: null` y `duracion: null`, pero en
`state.db` esa sesión existe y midió **21.424 tokens y 159 s**. Sumando lo que sí hay: 9 despachos =
**1.357.586**; agregando la fase P8 que produjo la retro (**157.146**) el run completo = **1.514.732**,
13,4% sobre lo declarado. Y la `duracion: 4610` tampoco cierra: es menor que el lapso entre el primer
y el último despacho (01:28:24 → 02:50:53 = **4.949 s**), porque le falta justamente `P4-fix`. Por
último, la unidad no está declarada en ninguna parte: el número suma `input_tokens + output_tokens` y
deja fuera **46.521.178 tokens de `cache_read`** que esas mismas sesiones sí pagaron — 35,8× el
volumen declarado si se cuenta todo lo que el modelo leyó.

**Contrafactual.** Con el denominador explícito («tokens de entrada+salida, sin caché, sin
orquestador») y las nueve sesiones resueltas por `session_model_usage`, el run podría responder la
pregunta que el dueño hace en serio: cuánto leyó el sistema para cambiar 55 líneas. Tal como está, el
número parece una medición y es un subconjunto elegido por comodidad de la consulta.

**Evidencia.**
```
$ cd /home/vicen && sqlite3 -header -column ~/.hermes/state.db \
  "SELECT id, input_tokens+output_tokens tok, cache_read_tokens cr FROM sessions WHERE id LIKE '20261215%' ORDER BY started_at"
20261215_012824_836a9a  268862   7710340
20261215_022154_44f39c   21424    286892     <- el "sin-medir"
20261215_022456_0f600b  264563  10131482
20261215_025424_99e3f7  157146   2252972     <- la fase P8, fuera del total
$ tail -1 /tmp/adv-hifa17/retro/rounds.jsonl
{"rondas":8,"sin-medir":1,"tokens":1336162,...}
```

### 4. El trabajo del orquestador no tiene costo en ningún registro

**Cargo.** Las 15 verificaciones mecánicas, los 4 commits, la corrida final de la suite, el cuerpo del
PR y las escrituras al issue las hizo la **sesión del orquestador**, que no aparece en `evidence.json`,
ni en `rounds.jsonl`, ni en ninguna línea del journal. Esa sesión acumula 2.924.444 tokens de entrada
y 379.624 de salida (96M de caché); en la ventana del run hizo **116 de sus 593 turnos de asistente**
(19,6%), lo que la pone en el orden de **0,65M de tokens** — la mitad del total declarado — sin que
ningún artefacto lo mencione. Es una asignación proporcional, no una medición: `state.db` no guarda
tokens por mensaje.

**Contrafactual.** Un `REPORT | P0-orchestrator` con su `sid` habría hecho el gasto auditable y habría
mostrado que casi la mitad del costo del run no está en las fases que la retro analiza. Sin eso, la
retro está midiendo la mitad del sistema y llamándolo «el run».

**Evidencia.**
```
$ sqlite3 ~/.hermes/state.db "SELECT count(*), sum(role='assistant') FROM messages
   WHERE session_id='20261214_172141_90cdf649'
     AND timestamp BETWEEN strftime('%s','2026-12-15 04:20:00') AND strftime('%s','2026-12-15 06:05:00')"
241|116
$ sqlite3 ~/.hermes/state.db "SELECT input_tokens, output_tokens, cache_read_tokens, api_call_count
   FROM sessions WHERE id='20261214_172141_90cdf649'"
2924444|379624|95905687|497
```

### 5. El «no drift» del PR es un chequeo que no mira los dos archivos que el run cambió

**Cargo.** El cuerpo del PR lista bajo *Verified*: `scripts/ci_drift_check.py → no drift`. Ese script
llama a `spec_contract_check.py` con `specs/010-data-model.md` **hardcodeado**; su única salida es
`OK: 010-data-model.md matches … / no drift`. No abre SPEC-040 ni SPEC-070. Y hay algo que ese gate
—el que el repo declara para esto— habría tenido que ver: `AGENTS.md:31` y `specs/README.md:38` dicen
que `spec_revision` **se sube en cualquier corrección**, y la SPEC-040 del PR tiene **tres textos
distintos bajo `spec_revision: 44`** (`bd7b38f`, `03c89ac`, `534ceda`), uno de ellos corrigiendo un
BLOCKER. SPEC-070 quedó igual: 47 en tres versiones.

**Contrafactual.** Un gate que comparara el contenido de cada spec contra su `spec_revision` habría
obligado a 45 (o a declarar «enmiendo el 44 porque nadie lo consumió»). Lo que hay es un chequeo que
pasa siempre y un número de versión que dejó de identificar una versión: la próxima regeneración de
`app/` no puede saber cuál de los tres «44» es la norma.

**Evidencia.**
```
$ cd /tmp/adv-hifa17/repo && grep -n "010-data-model" scripts/ci_drift_check.py
36:                str(ROOT / "specs" / "010-data-model.md"),
$ PYTHONPATH=src ~/hifa-audit/.venv/bin/python scripts/ci_drift_check.py
OK: 010-data-model.md matches /home/vicen/.hermes/cache/scratch/tmpj7_6hv4e/drift.db
no drift
$ for c in bd7b38f 03c89ac 534ceda HEAD; do git show $c:specs/040-application-services.md | grep -m1 ^spec_revision:; done
spec_revision: 44
spec_revision: 44
spec_revision: 44
spec_revision: 44
$ git diff --stat bd7b38f..HEAD -- specs/040-application-services.md
 specs/040-application-services.md | 76 +++++---
```

### 6. Después de la última review, entraron 112 líneas de spec y toda la implementación sin que nadie las leyera

**Cargo.** `review-r2.md` revisa `bd7b38f`. Desde ahí hasta el PR: 76 líneas de SPEC-040, 29 de
SPEC-070, 7 de INDEX (**112 líneas cambiadas en las dos specs que gobiernan el cambio**), más las 55
líneas de `src/`, el test nuevo de 214 y el probe de 61. Ninguna de esas líneas fue leída por un
revisor: la ronda 3 la cerró el **autor** y la atestiguó el **orquestador** corriendo cinco greps que
el autor eligió (y un `git log`). De los 9 hallazgos de la r2, cuatro —tres de prosa y la ruta privada—
no tenían ningún instrumento en ese cierre; los verifiqué a mano y estaban arreglados, pero el run no
tenía cómo saberlo. El journal lo declara sin rodeos: «no hay tercera ronda de review (…) el conteo
subió 8→9».

**Contrafactual.** Una tercera pasada del reviewer acotada al diff (`bd7b38f..03c89ac`) habría costado
una fracción de lo que costaron las dos anteriores y habría cubierto el único artefacto que ningún rol
miró. El gate de control no es un gate de review, y el run lo escribió así: la última revisión de las
specs en el PR es contra un commit que ya no es el que se entrega.

**Evidencia.**
```
$ git diff --stat bd7b38f..HEAD -- specs/ scripts/ src/ tests/
 specs/040-application-services.md                  |  76 +++++---
 specs/070-web-dashboard.md                         |  29 +--
 specs/INDEX.md                                     |   7 +-
 src/hifa/app/boards.py                             |  55 ++++--
 src/hifa/web/app.py                                |  23 ++-
 tests/e2e/web/test_team_resolution.py              | 214 +++++++++++++++++++++
```
Salida del gate G3 tal como quedó registrada (`state.db`, mensaje `691790`): cinco líneas numeradas
(guard viejo 0, decisiones 82, INDEX 82, `normalize_key` 8, frase falsa 0) y «6) commit: 03c89ac».
El journal lo resume como «verificación mecánica de las seis cifras».

### 7. El entregable de P8 existe solo en `/tmp`, y la copia que circula está mutilada

**Cargo.** `retro.md` (184 líneas) y su `retro/` fueron escritos en `run/2026-12-15-hifa-17/` y después
**movidos a `/tmp/retro-hifa17/`**; el `run/` del worktree quedó con cinco archivos y sin `retro.md`
ni `retro/`. Nada en git, en el PR ni en el journal dice dónde vive la retro. La versión que se reparte
para el control adversarial (`/tmp/adv-hifa17/retro-sin-ciegos.md`) es una copia de 142 líneas con la
sección de puntos ciegos cortada con `sed`. Un reinicio o la poda de `/tmp` borra la fase que el run
entero existía para producir.

**Contrafactual.** Un `run/<run>/retro.md` commiteado en una rama de evidencia (o copiado al scratch
versionado del protocolo, como se hizo con `s01`…`s19`) habría hecho la retro citable y comparable con
las otras. Lo que hay es el único artefacto del run que no tiene ninguna copia durable, y encima dos
copias divergentes.

**Evidencia.**
```
$ ls /home/vicen/worktrees/hifa-17/run/2026-12-15-hifa-17/
base.md  journal.jsonl  review.md  review-r2.md  verify.md
$ ls -la /tmp/retro-hifa17/retro.md ; wc -l /tmp/retro-hifa17/retro.md /tmp/adv-hifa17/retro-sin-ciegos.md
33386 /tmp/retro-hifa17/retro.md      184
142 /tmp/adv-hifa17/retro-sin-ciegos.md
$ ls /home/vicen/sdd-v3/.scratch/retro/ | grep -c hifa
0
```
Restos del run que quedaron sueltos: `/tmp/app.py.bak` (95 KB, 02:15, copia del `app.py` post-change
durante las mutaciones) y `/home/vicen/.hermes/cache/scratch/hifa-probe.db`.

### 8. El PR es 48,4% su propio diario, y la tesis se prueba en 4,7 segundos

**Cargo.** De 1580 líneas agregadas, 764 (48,4%) son acta del run; el cambio de producto son **55
líneas** en `src/` (+214 de test, +192 de probe, +355 de specs). Contra el gasto declarado: **24.294
tokens por línea de fuente cambiada**. Y el instrumento que el PR publica como prueba
(`scripts/count_team_by_ref.py`) corre en **4,7 s** y reproduce exacto las dos columnas de la tabla,
incluso la de «antes» haciendo checkout de `a1bdca1`. Es decir: la parte verificable del resultado no
necesitaba 1,3M de tokens de argumentación.

**Contrafactual.** Si el run hubiera partido midiendo con el probe (4,7 s) y hubiera reservado las
fases caras para lo que la medición no resuelve —el conflicto entre dos specs—, el gasto se habría
concentrado en la única fase que produjo algo que un script no produce. En cambio, la fase que más
costó (P2, 637.783 tokens, 47,7% del total) fue tres rondas de prosa sobre nueve hallazgos, y la
segunda review encontró un BLOCKER que el arreglo de la primera ronda había introducido.

**Evidencia.**
```
$ cd /tmp/adv-hifa17/repo && git checkout a1bdca1 -- src/hifa \
  && PYTHONPATH=src ~/hifa-audit/.venv/bin/python scripts/count_team_by_ref.py --issues 140
GET /HIFA/board                  team_by_ref=4  ['HIFA','HIFA','HIFA','HIFA']
GET /HIFA/board?assignee=mo     team_by_ref=4  ['HIFA','HIFA','HIFA','HIFA']
GET /HIFA/list                  team_by_ref=4  ['HIFA','HIFA','HIFA','HIFA']
GET /HIFA/issue/HIFA-1          team_by_ref=1
GET /_/issues?view=list&team=HIFA team_by_ref=4
GET /NOPE/board                 team_by_ref=1
real 0m4.724s
$ git checkout HEAD -- src/hifa && PYTHONPATH=src … --issues 140
GET /HIFA/board … 1 / 1 / 1 / 1 / 1 / 1
```

## Lo que defendería y lo que no

**Defendería, sin reservas.** La tesis central está medida y la reproduje yo: 4/4/4/1/4/1 antes,
1/1/1/1/1/1 después, con el script del propio PR, en 4,7 s, sobre 140 issues sembradas por la CLI.
El hallazgo que originó el cambio más caro también es real y no obvio: SPEC-070 §2.1.4 publicaba **una**
de las **tres** llamadas que hace cada ruta, o sea una spec desde la cual regenerar el componente
regenera el bug; y la cura es la correcta para ese repo (D-082 reparte la regla y la composición entre
dos specs en vez de duplicarla). La suite final se midió de verdad, con el intérprete correcto
(`2077 passed, 1 skipped`, `PYTHONPATH=src`, verificado con `import hifa; hifa.__file__` apuntando al
worktree), y el PR publica la trampa del `.pth` de `~/hifa-audit` para quien venga después. Y el
verificador independiente con 11 mutantes propios —6 supervivientes, todos MINOR— es el único gasto
del run que produjo hallazgos que el autor de los artefactos no habría encontrado solo.

**No defendería.** Los **637.783 tokens de P2** (47,7% del total): tres rondas y dos reviews para
cerrar nueve hallazgos, donde la segunda review encontró un BLOCKER dentro del arreglo que la primera
había aprobado, y donde cuatro de los nueve cierres no tuvieron instrumento. Los **164.954 de P4** por
55 líneas de fuente. Los **1.336.162 presentados como «el costo del run»**, que no son ni la suma de
sus despachos ni el run, y que además no tienen precio: las nueve sesiones están con
`cost_status=unknown` y `estimated_cost_usd=0.0`, así que el gasto no es convertible a pesos por nadie,
ni para defenderlo ni para atacarlo. El **48,4% del diff que es el acta del run** —y que encima llega
al PR truncada y sin el cierre—. Y el gate G8, que certificó con un número (816/9) un entregable que
era otro (1580/14): un gate cuyo número no describe lo que se mergea no es un gate, es una foto.
