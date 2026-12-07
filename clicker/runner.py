"""Ejecución en hilos: motor, grabador y atajos globales.

Separado de tkinter para poder testearlo sin ventana.
"""

from __future__ import annotations

import threading
import time

from .engine import Engine, RunResult
from .hotkeys import HotkeyError, normalize
from .recorder import Recorder


class ClickWorker:
    """Corre el motor en un hilo daemon y expone el resultado de forma segura."""

    def __init__(self, backend, clock=time.monotonic, sleep=time.sleep):
        self._backend = backend
        self._clock = clock
        self._sleep = sleep
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._result = RunResult()
        self._live = RunResult()

    @property
    def running(self) -> bool:
        thread = self._thread
        return thread is not None and thread.is_alive()

    @property
    def result(self) -> RunResult:
        with self._lock:
            return self._result

    @property
    def progress(self) -> RunResult:
        """Conteo parcial mientras corre (lo que muestra la UI en vivo)."""
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return RunResult(clicks=self._live.clicks, actions=self._live.actions)
            return self._result

    def start(self, cfg) -> None:
        """Valida y lanza. Levanta ConfigError si la config no sirve."""
        cfg.validate()
        if self.running:
            raise RuntimeError("Ya hay una ejecución en curso.")
        self._stop.clear()
        with self._lock:
            self._result = RunResult()
            self._live = RunResult()
        self._thread = threading.Thread(target=self._run, args=(cfg,), daemon=True)
        self._thread.start()

    def _on_action(self, info: dict) -> None:
        with self._lock:
            self._live = RunResult(clicks=info.get("clicks", 0),
                                   actions=info.get("actions", 0))

    def _run(self, cfg) -> None:
        engine = Engine(self._backend, clock=self._clock, sleep=self._sleep,
                        on_action=self._on_action)
        result = engine.run(cfg, self._stop)
        with self._lock:
            self._result = result

    def stop(self, timeout: float = 1.5) -> RunResult:
        self._stop.set()
        thread = self._thread
        if thread is not None and thread.is_alive():
            thread.join(timeout)
        return self.result

    def wait(self, timeout: float | None = None) -> RunResult:
        thread = self._thread
        if thread is not None:
            thread.join(timeout)
        return self.result


class RecorderWorker:
    """Muestrea el mouse en un hilo y alimenta un Recorder."""

    def __init__(self, sampler, sample_interval_s: float = 0.010,
                 move_min_gap_ms: int = 12, clock=time.monotonic):
        self._sampler = sampler
        self._interval = sample_interval_s
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self.recorder = Recorder(clock=clock, move_min_gap_ms=move_min_gap_ms)

    @property
    def running(self) -> bool:
        thread = self._thread
        return thread is not None and thread.is_alive()

    def start(self) -> None:
        if self.running:
            raise RuntimeError("La grabación ya está activa.")
        self._stop.clear()
        self.recorder.start()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def _loop(self) -> None:
        while not self._stop.is_set():
            try:
                x, y, buttons = self._sampler()
                self.recorder.feed(x, y, buttons)
            except Exception:
                break
            self._stop.wait(self._interval)

    def stop(self, timeout: float = 1.0) -> list[dict]:
        self._stop.set()
        thread = self._thread
        if thread is not None and thread.is_alive():
            thread.join(timeout)
        return self.recorder.stop()


class HotkeyRouter:
    """Detector de flanco para atajos globales: dispara una vez por pulsación.

    Cada atajo admite alternativas separadas por coma ("SHIFT+SPACE,F7").
    """

    def __init__(self, toggle_key: str = "F6", abort_key: str = "SHIFT+SPACE,F7"):
        self.toggle_specs = self._specs(toggle_key)
        self.abort_specs = self._specs(abort_key)
        self._previous: frozenset = frozenset()

    @staticmethod
    def _specs(value: str) -> frozenset[str]:
        specs = set()
        for part in str(value).split(","):
            text = part.strip()
            if not text:
                continue
            try:
                specs.add(normalize(text))
            except HotkeyError:
                continue
        return frozenset(specs)

    @staticmethod
    def _normalize_pressed(pressed) -> frozenset[str]:
        current = set()
        for key in pressed:
            try:
                current.add(normalize(key))
            except HotkeyError:
                current.add(str(key).strip().upper())
        return frozenset(current)

    def poll(self, pressed: set[str]) -> list[str]:
        current = self._normalize_pressed(pressed)
        fresh = current - self._previous
        self._previous = current
        if fresh & self.abort_specs:
            return ["abort"]
        if fresh & self.toggle_specs:
            return ["toggle"]
        return []


class HotkeyThread(threading.Thread):
    """Sondea las teclas globales y entrega las acciones al callback."""

    def __init__(self, router: HotkeyRouter, pressed_fn, on_action, poll_s: float = 0.05):
        super().__init__(daemon=True)
        self._router = router
        self._pressed_fn = pressed_fn
        self._on_action = on_action
        self._poll_s = poll_s
        self._stop = threading.Event()

    def run(self) -> None:
        while not self._stop.is_set():
            try:
                actions = self._router.poll(self._pressed_fn())
            except Exception:
                actions = []
            for action in actions:
                try:
                    self._on_action(action)
                except Exception:
                    pass
            self._stop.wait(self._poll_s)

    def stop(self) -> None:
        self._stop.set()
        if self.is_alive():
            self.join(0.5)
