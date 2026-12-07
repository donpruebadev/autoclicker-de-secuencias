# Autoclicker de secuencias

Autoclicker configurable para Windows, en **Python + tkinter**, sin ninguna dependencia
externa (sólo la librería estándar: `tkinter`, `ctypes`, `threading`, `json`).

Dos modos: **clicks por intervalo** en un punto fijo de la pantalla, y **secuencias grabadas**
de movimientos + clicks que se reproducen con su timing original.

## Cómo se usa

1. Doble click en **`Iniciar autoclicker.bat`** (o en `autoclicker.pyw`).
2. Elegí el modo arriba: **Click por intervalo** o **Secuencia grabada**.
3. Apretá **▶ Iniciar** o la tecla **F6**.

| Tecla | Acción |
|-------|--------|
| `F6` | Arranca / para (funciona con la ventana minimizada o de fondo) |
| **`Shift + Espacio`** | **Aborta de emergencia** (corta aunque esté en medio de un intervalo) |
| `F7` | Aborta también (alias de respaldo) |
| `Esc` | Cancela el "Marcar punto" |

Los atajos se configuran en el JSON (`hotkey_toggle` / `hotkey_abort`) y **aceptan combos**:
`SHIFT+SPACE`, `CTRL+ALT+P`, y alternativas separadas por coma (`SHIFT+SPACE,F7`).
Teclas disponibles: F1–F12, ESC, SPACE, ENTER, TAB, BACKSPACE, INSERT, DELETE, HOME, END,
PAGEUP, PAGEDOWN, flechas, y los modificadores SHIFT / CTRL / ALT / WIN.

Nota: el abort tiene un solo flanco por pulsación (mantener Shift+Espacio no repite) y
`Espacio` solo **no** aborta: hace falta el combo completo. Configs viejas con `"F7"` se
migran solas al combo al abrir la app.

## Modo "Click por intervalo"

- **Punto X / Y**: coordenadas donde clickea. Se escriben a mano o con **Marcar punto**
  (la ventana se oculta y toma la posición del próximo click que hagas).
- **Mover el cursor al punto antes de clickear**: si está tildado, mueve el cursor a X,Y
  antes de cada click. Si lo destildás, clickea donde esté el mouse en ese momento.
- **Fijo / Aleatorio entre**: pausa fija en ms, o un valor al azar dentro de un rango.
- **Repeticiones**: cantidad de clicks. `0` = infinito hasta que lo pares.

El **primer click es inmediato**: la espera empieza después del click, no antes.

## Modo "Secuencia grabada"

- **● Grabar**: empieza a muestrear el mouse (posición + clicks) cada 10 ms.
  Movete y clickeá como quieras; después apretá **■ Detener grabación**.
- Se guardan los movimientos y los clicks con su timing real.
- **Repeticiones** (`0` = infinito) y **Velocidad** (`1.0` = tiempo real, `2.0` = al doble,
  `0.5` = a la mitad).
- La secuencia queda guardada en `autoclicker.json` (al lado del programa) y sobrevive
  al cierre.

La grabación **no captura teclado**: sólo movimientos y clicks del mouse.

## Requisitos

- Windows (probado en Windows 10 22H2 / Python 3.14 / tkinter 9.0).
- Python 3.10 o superior con tkinter (viene en el instalador oficial de python.org).
- Permisos normales de usuario. Si la app destino corre **como administrador**, hay que
  lanzar el autoclicker también como administrador (Windows bloquea el input sintético
  entre niveles de integridad distintos).

## Tests

```bash
python -m unittest discover -s tests -t .
```

- `test_config` / `test_planner` / `test_recorder` / `test_engine` / `test_runner`:
  lógica pura, sin efectos sobre el sistema (reloj virtual y backend falso).
- `test_winapi`: integración real — **mueve el cursor** y lo restaura. Se salta con
  `AC_SKIP_INTEGRATION=1`.
- `test_ui_smoke`: construye la ventana real y recorre iniciar/detener/guardar.

## Archivos

```
autoclicker.pyw            lanzador sin consola
Iniciar autoclicker.bat    doble click en Windows
clicker/config.py          configuración + validación + JSON
clicker/planner.py         cálculo de pausas y repeticiones
clicker/recorder.py        muestras de mouse -> eventos de secuencia
clicker/engine.py          motor (no sabe de Windows, por eso es testeable)
clicker/winapi.py          SendInput / GetCursorPos / GetAsyncKeyState con ctypes
clicker/runner.py          hilos: motor, grabador y atajos globales
clicker/ui.py              interfaz tkinter
autoclicker.json           config + secuencia grabada (se crea sola)
```

## Límites conocidos

- Un click por vez: no hay click sostenido ni doble click programado.
- La secuencia usa posiciones absolutas de pantalla (si cambiás de resolución, la
  secuencia queda desalineada).
- No graba teclado ni rueda del mouse.
