"""Interfaz tkinter del autoclicker (stdlib puro)."""

from __future__ import annotations

import queue
import threading
import time
import tkinter as tk
from tkinter import messagebox, ttk

from . import winapi
from .config import AppConfig, ConfigError, default_config_path
from .hotkeys import HotkeyError, normalize
from .runner import ClickWorker, HotkeyRouter, HotkeyThread, RecorderWorker

TITLE = "Autoclicker de secuencias"
REFRESH_MS = 120


class AutoClickerApp:
    def __init__(self, root: tk.Tk, backend=None, config_path: str | None = None,
                 autostart_hotkeys: bool = True):
        self.root = root
        self.config_path = config_path or default_config_path()
        self.cfg = AppConfig.load(self.config_path)
        self.backend = backend if backend is not None else winapi.Win32Backend()
        self.worker = ClickWorker(self.backend)
        self.recorder: RecorderWorker | None = None
        self._actions: queue.Queue = queue.Queue()
        self._hotkey_thread: HotkeyThread | None = None
        self._was_running = False

        self.root.title(TITLE)
        self.root.minsize(430, 0)
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

        self._build_vars()
        self._build_ui()
        self._load_into_widgets()
        if autostart_hotkeys:
            self._start_hotkeys()
        self.root.after(REFRESH_MS, self._poll)

    # ------------------------------------------------------------ widgets
    def _build_vars(self) -> None:
        cfg = self.cfg
        self.var_mode = tk.StringVar(value=cfg.mode)
        self.var_x = tk.StringVar(value=str(cfg.x))
        self.var_y = tk.StringVar(value=str(cfg.y))
        self.var_button = tk.StringVar(value=cfg.button)
        self.var_move = tk.BooleanVar(value=bool(cfg.move_to_point))
        self.var_random = tk.BooleanVar(value=bool(cfg.interval_random))
        self.var_fixed = tk.StringVar(value=str(cfg.interval_fixed_ms))
        self.var_min = tk.StringVar(value=str(cfg.interval_min_ms))
        self.var_max = tk.StringVar(value=str(cfg.interval_max_ms))
        self.var_reps = tk.StringVar(value=str(cfg.repetitions))
        self.var_speed = tk.StringVar(value=str(cfg.speed))
        self.var_status = tk.StringVar(value="Detenido")
        self.var_counter = tk.StringVar(value="Clicks: 0")
        self.var_seq = tk.StringVar(value=self._sequence_summary(cfg.sequence))
        self.var_hint = tk.StringVar(value=f"{self._pretty(cfg.hotkey_toggle)} arranca/para · "
                                          f"{self._pretty(cfg.hotkey_abort)} aborta de emergencia")

    @staticmethod
    def _pretty(value: str) -> str:
        return str(value).replace(",", " o ").strip()

    def _build_ui(self) -> None:
        outer = ttk.Frame(self.root, padding=10)
        outer.grid(row=0, column=0, sticky="nsew")
        self.root.columnconfigure(0, weight=1)
        outer.columnconfigure(0, weight=1)

        # --- modo
        mode_box = ttk.LabelFrame(outer, text="Modo", padding=8)
        mode_box.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        ttk.Radiobutton(mode_box, text="Click por intervalo", value="interval",
                        variable=self.var_mode, command=self._on_mode_change
                        ).grid(row=0, column=0, sticky="w")
        ttk.Radiobutton(mode_box, text="Secuencia grabada", value="sequence",
                        variable=self.var_mode, command=self._on_mode_change
                        ).grid(row=0, column=1, sticky="w", padx=(16, 0))

        # --- intervalo
        self.box_interval = ttk.LabelFrame(outer, text="Click por intervalo", padding=8)
        self.box_interval.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        self.box_interval.columnconfigure(1, weight=1)

        ttk.Label(self.box_interval, text="Punto X").grid(row=0, column=0, sticky="w")
        ttk.Entry(self.box_interval, textvariable=self.var_x, width=7
                  ).grid(row=0, column=1, sticky="w")
        ttk.Label(self.box_interval, text="Y").grid(row=0, column=2, sticky="w", padx=(8, 0))
        ttk.Entry(self.box_interval, textvariable=self.var_y, width=7
                  ).grid(row=0, column=3, sticky="w")
        ttk.Button(self.box_interval, text="Marcar punto",
                   command=self._mark_point).grid(row=0, column=4, sticky="e", padx=(8, 0))

        ttk.Label(self.box_interval, text="Botón").grid(row=1, column=0, sticky="w", pady=(6, 0))
        ttk.Combobox(self.box_interval, textvariable=self.var_button, width=8,
                     state="readonly", values=("left", "right", "middle")
                     ).grid(row=1, column=1, sticky="w", pady=(6, 0))
        ttk.Checkbutton(self.box_interval, text="Mover el cursor al punto antes de clickear",
                        variable=self.var_move).grid(row=1, column=2, columnspan=3,
                                                     sticky="w", pady=(6, 0))

        ttk.Radiobutton(self.box_interval, text="Fijo", value=False,
                        variable=self.var_random).grid(row=2, column=0, sticky="w",
                                                      pady=(6, 0))
        ttk.Entry(self.box_interval, textvariable=self.var_fixed, width=7
                  ).grid(row=2, column=1, sticky="w", pady=(6, 0))
        ttk.Label(self.box_interval, text="ms").grid(row=2, column=2, sticky="w",
                                                     pady=(6, 0))
        rnd = ttk.Frame(self.box_interval)
        rnd.grid(row=2, column=3, columnspan=2, sticky="w", pady=(6, 0))
        ttk.Radiobutton(rnd, text="Aleatorio entre", value=True,
                        variable=self.var_random).grid(row=0, column=0)
        ttk.Entry(rnd, textvariable=self.var_min, width=6).grid(row=0, column=1, padx=(4, 0))
        ttk.Label(rnd, text="a").grid(row=0, column=2, padx=2)
        ttk.Entry(rnd, textvariable=self.var_max, width=6).grid(row=0, column=3)
        ttk.Label(rnd, text="ms").grid(row=0, column=4, padx=(2, 0))

        ttk.Label(self.box_interval, text="Repeticiones").grid(row=3, column=0, sticky="w",
                                                               pady=(6, 0))
        ttk.Entry(self.box_interval, textvariable=self.var_reps, width=7
                  ).grid(row=3, column=1, sticky="w", pady=(6, 0))
        ttk.Label(self.box_interval, text="(0 = infinito hasta Detener)").grid(
            row=3, column=2, columnspan=3, sticky="w", pady=(6, 0))

        # --- secuencia
        self.box_sequence = ttk.LabelFrame(outer, text="Secuencia grabada", padding=8)
        self.box_sequence.grid(row=2, column=0, sticky="ew", pady=(0, 8))
        self.box_sequence.columnconfigure(3, weight=1)
        self.btn_record = ttk.Button(self.box_sequence, text="● Grabar",
                                     command=self._toggle_recording)
        self.btn_record.grid(row=0, column=0, sticky="w")
        ttk.Label(self.box_sequence, text="Repeticiones").grid(row=0, column=1, sticky="w",
                                                               padx=(12, 0))
        ttk.Entry(self.box_sequence, textvariable=self.var_reps, width=7
                  ).grid(row=0, column=2, sticky="w")
        ttk.Label(self.box_sequence, text="Velocidad").grid(row=1, column=0, sticky="w",
                                                            pady=(6, 0))
        ttk.Entry(self.box_sequence, textvariable=self.var_speed, width=6
                  ).grid(row=1, column=1, sticky="w", pady=(6, 0), padx=(12, 0))
        ttk.Label(self.box_sequence, text="x  (0.5 = mitad de velocidad)").grid(
            row=1, column=2, columnspan=2, sticky="w", pady=(6, 0))
        ttk.Label(self.box_sequence, textvariable=self.var_seq).grid(
            row=2, column=0, columnspan=4, sticky="w", pady=(6, 0))

        # --- ejecución
        run_box = ttk.Frame(outer)
        run_box.grid(row=3, column=0, sticky="ew")
        run_box.columnconfigure(2, weight=1)
        self.btn_toggle = ttk.Button(run_box, text="▶ Iniciar", command=self.toggle)
        self.btn_toggle.grid(row=0, column=0, sticky="w")
        ttk.Button(run_box, text="■ Detener", command=self.stop).grid(row=0, column=1,
                                                                      padx=(8, 0))
        ttk.Label(run_box, textvariable=self.var_status,
                  font=("Segoe UI", 10, "bold")).grid(row=0, column=2, sticky="w", padx=(12, 0))
        ttk.Label(run_box, textvariable=self.var_counter).grid(row=0, column=3, sticky="e")
        ttk.Label(outer, textvariable=self.var_hint, foreground="#666").grid(
            row=4, column=0, sticky="w", pady=(8, 0))

    # ------------------------------------------------------------ config <-> UI
    def _load_into_widgets(self) -> None:
        self._on_mode_change()

    def _on_mode_change(self) -> None:
        """El modo sólo decide qué corre al apretar Iniciar: todo queda editable."""
        self.btn_toggle.configure(text="⏸ Detener" if self.worker.running else "▶ Iniciar")

    def _collect_config(self) -> AppConfig:
        def _int(var: tk.StringVar, label: str) -> int:
            raw = str(var.get()).strip().replace(",", ".")
            if not raw:
                raise ConfigError(f"Falta completar {label}.")
            try:
                return int(float(raw))
            except ValueError:
                raise ConfigError(f"{label} debe ser un número entero.") from None

        def _float(var: tk.StringVar, label: str) -> float:
            raw = str(var.get()).strip().replace(",", ".")
            try:
                return float(raw)
            except ValueError:
                raise ConfigError(f"{label} debe ser un número.") from None

        cfg = AppConfig(
            mode=self.var_mode.get(),
            x=_int(self.var_x, "la coordenada X"),
            y=_int(self.var_y, "la coordenada Y"),
            button=self.var_button.get(),
            move_to_point=bool(self.var_move.get()),
            interval_random=bool(self.var_random.get()),
            interval_fixed_ms=_int(self.var_fixed, "el intervalo fijo"),
            interval_min_ms=_int(self.var_min, "el mínimo aleatorio"),
            interval_max_ms=_int(self.var_max, "el máximo aleatorio"),
            repetitions=_int(self.var_reps, "las repeticiones"),
            speed=_float(self.var_speed, "la velocidad"),
            sequence=list(self.cfg.sequence),
            hotkey_toggle=self.cfg.hotkey_toggle,
            hotkey_abort=self.cfg.hotkey_abort,
        )
        cfg.validate()
        return cfg

    # ------------------------------------------------------------ acciones
    def toggle(self) -> None:
        if self.worker.running:
            self.stop()
        else:
            self.start()

    def start(self) -> None:
        if self.worker.running:
            return
        if self.recorder is not None and self.recorder.running:
            self._set_status("Terminá la grabación primero")
            return
        try:
            cfg = self._collect_config()
        except ConfigError as exc:
            self._set_status(f"Revisá la config: {exc}", error=True)
            return
        if cfg.mode == "sequence" and not cfg.sequence:
            self._set_status("No hay secuencia grabada todavía", error=True)
            return
        try:
            self.worker.start(cfg)
        except (ConfigError, RuntimeError) as exc:
            self._set_status(str(exc), error=True)
            return
        self.cfg = cfg
        self._was_running = True
        self.btn_toggle.configure(text="⏸ Detener")
        self._set_status("Corriendo…")

    def stop(self) -> None:
        if not self.worker.running and not self._was_running:
            self._set_status("Detenido")
            return
        result = self.worker.stop()
        self._was_running = False
        self.btn_toggle.configure(text="▶ Iniciar")
        msg = "Detenido"
        if result.error:
            msg = f"Error: {result.error}"
        elif result.aborted:
            msg = "Detenido por el usuario"
        self._set_status(msg)
        self.var_counter.set(f"Clicks: {result.clicks}")

    def _mark_point(self) -> None:
        """Oculta la ventana y toma la posición del próximo click del usuario."""
        self._set_status("Hacé click donde querés que clickee (Esc cancela)…")
        self.root.withdraw()

        def capture() -> None:
            lbutton = winapi.VK_BUTTONS["left"]
            esc = winapi.VK_HOTKEYS["ESC"]
            deadline = time.monotonic() + 15.0
            # esperar que suelte el click con el que apretó "Marcar punto"
            while winapi.is_down(lbutton) and time.monotonic() < deadline:
                time.sleep(0.01)
            pos = None
            while time.monotonic() < deadline:
                if winapi.is_down(esc):
                    break
                if winapi.is_down(lbutton):
                    pos = winapi.get_position()
                    break
                time.sleep(0.01)
            self._actions.put(("point", pos))

        threading.Thread(target=capture, daemon=True).start()

    def _apply_point(self, pos) -> None:
        self.root.deiconify()
        self.root.lift()
        if pos is None:
            self._set_status("No se capturó ningún punto")
            return
        self.var_x.set(str(pos[0]))
        self.var_y.set(str(pos[1]))
        self._set_status(f"Punto marcado en {pos[0]},{pos[1]}")

    def _toggle_recording(self) -> None:
        if self.recorder is not None and self.recorder.running:
            events = self.recorder.stop()
            self.cfg.sequence = events
            self.var_seq.set(self._sequence_summary(events))
            self.btn_record.configure(text="● Grabar")
            self._set_status(f"Secuencia guardada: {len(events)} eventos")
            return
        if self.worker.running:
            self._set_status("Pará la ejecución antes de grabar", error=True)
            return
        sampler = lambda: (winapi.get_position()[0], winapi.get_position()[1],
                           winapi.pressed_buttons())
        self.recorder = RecorderWorker(sampler)
        self.recorder.start()
        self.btn_record.configure(text="■ Detener grabación")
        self._set_status("Grabando… movete y clickeá; después apretá Detener grabación")

    # ------------------------------------------------------------ hotkeys
    def _start_hotkeys(self) -> None:
        specs = set()
        try:
            for value in (self.cfg.hotkey_toggle, self.cfg.hotkey_abort):
                for part in str(value).split(","):
                    if part.strip():
                        specs.add(normalize(part))
        except HotkeyError as exc:
            self._set_status(f"Atajo inválido: {exc}", error=True)
            return
        router = HotkeyRouter(self.cfg.hotkey_toggle, self.cfg.hotkey_abort)
        self._hotkey_thread = HotkeyThread(
            router,
            lambda: {spec for spec in specs if winapi.combo_down(spec)},
            lambda action: self._actions.put(("hotkey", action)),
        )
        self._hotkey_thread.start()

    # ------------------------------------------------------------ loop
    def _poll(self) -> None:
        try:
            while True:
                kind, payload = self._actions.get_nowait()
                if kind == "hotkey":
                    if payload == "abort":
                        self.stop()
                    else:
                        self.toggle()
                elif kind == "point":
                    self._apply_point(payload)
        except queue.Empty:
            pass

        result = self.worker.progress
        self.var_counter.set(f"Clicks: {result.clicks}")
        if self._was_running and not self.worker.running:
            self._was_running = False
            self.btn_toggle.configure(text="▶ Iniciar")
            if result.error:
                self._set_status(f"Error: {result.error}", error=True)
            else:
                self._set_status(f"Terminado ({result.clicks} clicks)")
        elif self.recorder is not None and self.recorder.running:
            events = len(self.recorder.recorder.events)
            self.var_seq.set(f"Grabando… {events} eventos")
        self.root.after(REFRESH_MS, self._poll)

    def _set_status(self, text: str, error: bool = False) -> None:
        self.var_status.set(("⚠ " if error else "") + text)

    @staticmethod
    def _sequence_summary(events: list) -> str:
        if not events:
            return "Secuencia: vacía (usá Grabar)"
        duration = max((float(e.get("t", 0)) for e in events), default=0.0)
        clicks = sum(1 for e in events if e.get("a") == "click")
        return f"Secuencia: {len(events)} eventos · {clicks} clicks · {duration / 1000:.1f} s"

    # ------------------------------------------------------------ cierre
    def on_close(self) -> None:
        try:
            if self.recorder is not None and self.recorder.running:
                self.recorder.stop()
            self.worker.stop(0.5)
            if self._hotkey_thread is not None:
                self._hotkey_thread.stop()
            try:
                self.cfg = self._collect_config()
            except ConfigError:
                pass
            self.cfg.save(self.config_path)
        finally:
            self.root.destroy()


def main() -> None:
    winapi.enable_dpi_awareness()
    root = tk.Tk()
    try:
        ttk.Style().theme_use("vista")
    except tk.TclError:
        pass
    AutoClickerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
