# Informe de ejecución — Autoclicker (Taurus001)

Fecha: 2026-12-07 · Proyecto: `autoclicker`
Rama: `feat/autoclicker-mvp` (repo git local del proyecto)

---

## 1. Qué se entregó

Autoclicker configurable para Windows en **Python 3.14 + tkinter**, con **cero dependencias
externas** (sólo stdlib: `tkinter`, `ctypes`, `threading`, `json`, `unittest`).

Dos modos aprobados por el usuario antes de escribir código:

| Modo | Qué hace |
|------|----------|
| Click por intervalo | Click en un punto X,Y cada N ms (fijo o aleatorio entre min y max), N repeticiones o infinito |
| Secuencia grabada | Graba movimientos + clicks con su timing y los reproduce (loops + velocidad) |

Extras del contrato: punto marcable con el mouse o editable a mano, botón izquierdo/derecho/medio,
hotkeys globales **F6** (arrancar/parar) y **F7** (abortar), persistencia en `autoclicker.json`.

### Métricas de código

| Métrica | Valor |
|---|---|
| Archivos Python | 15 (8 de app, 7 de test) |
| Líneas totales | 2.031 |
| Líneas de app | 1.064 |
| Líneas de test | 956 (47% del total) |
| Tests | **99, todos verdes** |
| Dependencias externas | 0 |
| Commits | 3 |

```
35af0e9  fix: mostrar el contador de clicks en vivo mientras corre
86acd50  Backend Win32 (SendInput), capa de hilos, interfaz tkinter, launcher y README
9b69808  Núcleo del autoclicker: config validada, planificador, grabador y motor (64 tests)
```

---

## 2. Proceso seguido (fases reales)

1. **Relevamiento del entorno** (antes de preguntar): verifiqué en la máquina Python 3.14.9,
   tkinter 9.0, PowerShell 5.1, Windows 10 19045. Eso me dejó proponer opciones concretas en
   vez de preguntas abstractas.
2. **Definición de contrato con el usuario** (5 preguntas cerradas): stack, alcance del grabador,
   hotkeys, forma de elegir el punto, controles de ritmo. Sin estas respuestas no se escribió código.
3. **TDD por capas.** Por cada unidad: test que falla → código que lo hace pasar → commit.
   Orden: `config` → `planner` → `recorder` → `engine` → `winapi` → `runner` → `ui`.
4. **Diseño para testeabilidad.** El motor no sabe de Windows: recibe `backend`, `clock` y `sleep`
   inyectables. Por eso el modo infinito, el timing y el abort se testean con **reloj virtual**,
   sin tocar el mouse.
5. **Verificación real** (no sólo tests): SendInput contra el Windows real, clicks de verdad,
   hotkeys de verdad, y la ventana abierta inspeccionada por captura.
6. **Revisión visual de la UI** y corrección de un bug que los tests no veían.

---

## 3. Verificaciones y tipos de prueba

### 3.1 Tests automáticos (99)

| Archivo | Qué cubre | N |
|---|---|---|
| `test_config.py` | Defaults, validaciones (intervalo, rango, reps, botón, modo, velocidad, hotkeys), parseo `X,Y`, roundtrip JSON, JSON corrupto/ausente | 25 |
| `test_planner.py` | Pausa fija, aleatoria dentro de rango y con extremos alcanzables, determinismo por semilla, semántica `0 = infinito` | 9 |
| `test_recorder.py` | Compresión de posiciones repetidas, move por cambio, click por flanco de press, no duplicado al mantener, botón desconocido ignorado, filtro de espaciado, tiempos relativos | 12 |
| `test_engine.py` | Reps exactas, primer click inmediato, espera del intervalo, infinito hasta stop, stop previo, botón configurable, sin mover cursor, rango aleatorio, ordenamiento de eventos, timing grabado, loops, velocidad 0.5x/2x, abort a mitad, progreso en vivo | 20 |
| `test_runner.py` | Hilo del motor (arranque/stop/corte real), config inválida, doble corrida, modo secuencia, progreso parcial, router de flancos, prioridad de abort, thread de hotkeys, tolerancia a errores del sampler, grabador en hilo | 15 |
| `test_winapi.py` | Tamaño de `INPUT` (ABI 32/64), tamaño de pantalla, **movimiento real del cursor**, esquina 0,0, conversión a coordenadas normalizadas, click sin excepción, VK de hotkeys | 9 |
| `test_ui_smoke.py` | Ventana real construida, config desde widgets, config inválida reportada, iniciar y terminar, detener infinito, modo secuencia vacío, aplicar punto, contador en vivo, guardado al cerrar | 9 |

Total: **99**.

Separación deliberada: **tests puros sin efectos** (config, planner, recorder, engine, runner) +
**tests de integración con el sistema real** (winapi, ui smoke), que se pueden saltear con
`AC_SKIP_INTEGRATION=1`.

### 3.2 Verificaciones manuales con evidencia

| Verificación | Resultado real observado |
|---|---|
| Precisión de coordenadas (5 puntos, cursor quieto) | delta `(0,0)` en los 5 |
| Motor real, 3 clicks a 60 ms en (4,4) | 3 clicks, 131 ms de ejecución |
| Secuencia real, 4 eventos × 2 loops a 4x | 8 acciones, 154 ms (esperado 150) |
| UI real con backend real, 4 reps a 120 ms | 4 clicks, 0.36 s, sin error |
| Hotkeys globales (F5/F8 neutras para no chocar) | `['toggle','abort']` detectados sin foco |
| **F7 de emergencia sobre la app en producción** | abortó la reproducción; cursor quedó quieto (verificado 12 muestras en 1.2 s) |
| Ventana real | 3 capturas: controles, persistencia y estado correctos |

### 3.3 Cómo se validó que "no hace nada raro"

- El motor nunca se testea con el mouse real en tests automáticos: reloj virtual + backend falso.
- Los tests de integración detectan actividad de mouse externa y **se saltean** en vez de dar
  un falso fallo (pasó: 2 fallos espurios por el mouse del usuario en movimiento).
- Toda prueba con clicks reales apuntó a `(0,0)`–`(6,6)` (zona inofensiva del escritorio) y
  restauró la posición del cursor.

---

## 4. Hallazgos (bugs y sorpresas)

1. **Contador en vivo roto (bug real de UX).** La UI mostraba "Corriendo…" con "Clicks: 0"
   durante toda la corrida: el resultado sólo se publicaba al terminar el hilo.
   **Lo encontré mirando una captura de pantalla, no los tests.** Corregido con un canal de
   progreso (`on_action` en el motor → `ClickWorker.progress`), más 3 tests de regresión.
2. **El primer movimiento se descartaba** cuando el filtro de espaciado estaba activo.
   Lo cazó el test en RED antes de existir el código.
3. **Interferencia del entorno en los tests de integración.** Dos corridas fallaron por el cursor
   moviéndose solo. Causa: la propia app abierta reproduciendo una secuencia (velocidad 0.2x)
   grabada por el usuario durante la prueba. Se resolvió con detección de cursor inactivo.
4. **`computer_use` no puede entregar keystrokes a una ventana `TkTopLevel` en background.**
   Workaround: enviar las teclas con `keybd_event` desde Python (input global real).
5. **El usuario usó la app en paralelo:** grabó 304 eventos / 8 clicks / 20.9 s.
   Su secuencia y su config **no fueron tocadas**; las pruebas corrieron con config aparte.
6. **Punto fuera de pantalla** (ej. Y=900 en 1366×768) se recorta silenciosamente al borde:
   no hay validación de rango contra la pantalla. Queda como mejora, no se tocó.
7. **DPI:** sin `SetProcessDpiAwareness` los clicks caen corridos. Se resolvió al inicializar,
   y hay test de la conversión normalizada (0 → 0, `w-1,h-1` → 65535).

---

## 5. Consumo, agentes y tiempos

| Ítem | Dato |
|---|---|
| Agentes que trabajaron | **1** (Taurus001) |
| Subagentes delegados | **0** — no se usó `delegate_task` |
| Herramientas usadas | terminal, read/write/patch, search_files, clarify, computer_use, tool_describe/call |
| Ventana de trabajo efectiva | **12:37 → 12:56** (≈ 19 min de construcción), consulta y definición previas 12:33–12:37 |
| Commits | 3 (12:41, 12:51, 12:55) |
| Tokens | **no medible desde este perfil**: el runtime no expone contador de uso por sesión y `logs/agent.log` no registra tokens de entrada/salida. Estimación por volumen: ~22 turnos de modelo con contexto creciente de 15k a ~55k → orden de **600k–800k tokens de entrada acumulada** (re-envío de contexto incluido) y **~30k de salida**. Es estimación metodológica, no medición. |

---

## 6. Post mortem

### Qué funcionó

- **Preguntar antes de codear.** Las 5 respuestas evitaron construir un grabador de teclado
  que nadie pidió y definieron hotkeys y semántica de `0 = infinito` antes de que fueran
  decisiones de código.
- **Inyectar reloj y backend.** Permitieron testear timing, loops e infinidad en milisegundos
  y sin mover el mouse. 30 de los 99 tests dependen de eso.
- **Commit por unidad verificable.** Cada commit tiene sus tests verdes.
- **Mirar la app, no sólo los tests.** El bug del contador era invisible para la suite.

### Qué no funcionó (y por qué)

- **Fiarme de que "los tests pasan" como validación de UX.** El contador en 0 pasaba los tests
  porque estos medían el estado final. Regla nueva: todo indicador visible en UI necesita
  un test que lo lea *mientras* el proceso corre.
- **Tests de integración con supuestos implícitos.** Asumí una máquina quieta. Un test que
  puede fallar por causas externas no es un test, es una lotería. Ahora detecta y se saltea.
- **Commit a ciegas:** hice `git add -A && commit` en el mismo comando que corrió la suite y
  **la suite tenía 2 fallos**; el commit se creó igual (se corrigió después). El orden correcto
  es: correr, mirar el exit code, y recién ahí commitear.
- **Prototipado en la UI:** dejé un radiobutton basura y un `_on_mode_change` que deshabilitaba
  controles por error. Se limpió antes del commit, pero costó una reescritura.

### Riesgos abiertos

1. Sin validación de punto contra el tamaño de pantalla (recorte silencioso).
2. Secuencias con coordenadas absolutas: se desalinean si cambia la resolución.
3. Si la app destino corre como administrador, el autoclicker necesita el mismo nivel.
4. No hay click sostenido, doble click programado, ni captura de teclado/rueda.
5. Una sola instancia controla el mouse: dos instancias abiertas compiten por F6/F7.
6. Sin packaging a `.exe`: requiere Python instalado.

---

## 7. Cómo se corre

```bash
cd autoclicker
python autoclicker.pyw          # o doble click en "Iniciar autoclicker.bat"
python -m unittest discover -s tests -t .     # 99 tests
```

---

## 8. Cambio posterior al informe: abort con `SHIFT + SPACE`

Pedido del usuario tras la entrega: la detención deja de ser una tecla simple y pasa a ser un
**combo**. Implementado con TDD (`tests/test_hotkeys.py` nuevo, +31 tests → **130 en total**).

- Nuevo módulo `clicker/hotkeys.py`: parser de combos (`SHIFT+SPACE`, `CTRL+ALT+P`), lista de
  alternativas separadas por coma (`SHIFT+SPACE,F7`), normalización y evaluación del estado con
  `is_down` inyectable (testeable sin teclado).
- `hotkey_abort` por defecto: **`SHIFT+SPACE,F7`**. `F6` sigue arrancando/parando.
- Migración automática: configs con `"hotkey_abort": "F7"` se convierten al combo al cargar,
  sin tocar el resto de los valores del usuario.
- `Espacio` solo **no** aborta; se exige el combo completo. Un solo disparo por pulsación
  (detección de flanco), mantener el combo no repite.
- Verificado contra Windows real: `SHIFT+SPACE` abortó la corrida ("Detenido por el usuario",
  contador congelado) y `SPACE` solo **no** abortó (control negativo), en el mismo ensayo.
- Costo asumido: mientras la app corre, un `Shift+Espacio` escrito en otra ventana también
  aborta. Es el precio de tener el atajo a una mano; se cambia en el JSON si molesta.
