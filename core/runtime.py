from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, replace
from queue import Empty, SimpleQueue
from threading import Event, Thread
from time import monotonic, perf_counter

from core.flask_controller import FlaskController, State
from core.keyboard_controller import GlobalHotkey, TargetKeyboard
from core.session_manager import Sample, Status, Target
from core.window_detector import WindowDetector
from games import ADAPTERS
from vision.capture import grab, sample_window
from vision.numeric_reader import locate
from vision.ocr_runtime import self_test


@dataclass(frozen=True)
class Dashboard:
    state: State
    detected: bool = False
    sample: Sample | None = None
    notice: str = ""
    target: Target | None = None
    focused: bool = False
    closed: bool = False
    panel_sequence: int = 0
    interacting: bool = False
    dependency: str = ""
    monitoring: bool = False


class PassiveKeys:
    def change(self, *_):
        return ""

    def poll(self):
        return 0, 0

    def close(self):
        pass


class Runtime:
    def __init__(self, settings, monitor_only=False):
        self.monitor_only = monitor_only
        self.commands = SimpleQueue()
        self.cancel = Event()
        self.read_cancel = Event()
        self.dashboard = Dashboard(State(Status.OFF, False, (None,) * len(settings.slots)))
        self.thread = Thread(target=self._run, args=(settings,), name="FlaskManager")
        self.thread.start()

    def request(self, command, payload=None):
        self.commands.put((command, payload))

    def screenshot(self):
        future = Future()
        self.request("screenshot", future)
        return future

    def close(self):
        self.cancel.set()
        self.read_cancel.set()
        self.request("close")
        self.thread.join()

    def _run(self, settings):
        hotkey = None
        try:
            window = WindowDetector(ADAPTERS[settings.profile])
            hotkey = PassiveKeys() if self.monitor_only else GlobalHotkey(window.user)
            with ThreadPoolExecutor(max_workers=1, thread_name_prefix="FM-Visión") as visual:
                self._loop(window, hotkey, None if self.monitor_only else TargetKeyboard(window), visual, settings)
        except Exception as exc:
            self.dashboard = Dashboard(State(Status.DEPENDENCY, False, (None,) * len(settings.slots)),
                                       dependency=f"Integración con Windows detenida: {exc}")
        finally:
            if hotkey:
                hotkey.close()

    def _loop(self, window, hotkey, keyboard, visual, settings):
        controller = FlaskController(settings.slots, keyboard)
        notice = hotkey.change(settings.hotkey, settings.panel_key)
        target = pending = sample = last_context = None
        next_search = next_sample = sample_expiry = 0
        generation = panel_sequence = 0
        executable = locate()
        validation = visual.submit(self_test, self.cancel)
        dependency = ""
        locked = interacting = seen = simulator_open = keys_paused = False
        monitoring = self.monitor_only
        while not self.cancel.is_set():
            toggles = 0
            discard_hotkeys = False
            try:
                command, payload = self.commands.get(timeout=0.015 if controller.running else 0.04)
                while True:
                    if command == "close":
                        controller.stop()
                        return
                    if command == "settings":
                        if (settings.hotkey, settings.panel_key) != (payload.hotkey, payload.panel_key):
                            if not keys_paused:
                                notice = hotkey.change(payload.hotkey, payload.panel_key)
                            discard_hotkeys = True
                        settings = payload
                        controller.configure(settings.slots)
                    elif command == "simulator":
                        simulator_open = bool(payload)
                        discard_hotkeys = True
                    elif command == "monitor":
                        controller.stop()
                        monitoring = bool(payload)
                        discard_hotkeys = True
                        toggles = 0
                    elif command == "toggle":
                        toggles += 1
                    elif command == "interaction":
                        interacting = payload
                    elif command == "lock":
                        locked = True
                        discard_hotkeys = True
                    elif command == "unlock":
                        locked = False
                        discard_hotkeys = True
                    elif command == "ui_handles":
                        window.ui_handles = payload
                    elif command == "overlay_handle":
                        window.overlay = payload
                    elif command == "screenshot":
                        self._screenshot(window, visual, payload, target, self.cancel)
                    command, payload = self.commands.get_nowait()
            except Empty:
                pass
            now = monotonic()
            if target is not None:
                target = window.refresh(target)
            if now >= next_search and target is None and not controller.running:
                target = window.search()
                next_search = now + 0.5
            if validation and validation.done():
                dependency = validation.result()
                validation = None
                if dependency:
                    executable = False

            pause_keys = simulator_open or getattr(window, "simulator_foreground", lambda: False)()
            if pause_keys != keys_paused:
                hotkey.close()
                hotkey.poll()
                keys_paused = pause_keys
                if not pause_keys:
                    notice = hotkey.change(settings.hotkey, settings.panel_key)
                discard_hotkeys = True
            requested_toggles, panels = hotkey.poll()
            if not locked and not discard_hotkeys:
                if panels % 2 and (target and target.bounds or interacting):
                    panel_sequence += 1
                    interacting = True
                toggles += requested_toggles
            if toggles and not self.monitor_only and not locked and not monitoring and not discard_hotkeys and not keys_paused:
                if target is None and not controller.running:
                    target = window.search()
                for _ in range(toggles):
                    controller.toggle(target)
                sample = None
                generation += 1
                next_sample = 0

            focused = bool(target and target.bounds and window.is_foreground(target))
            blocked = locked or interacting or keys_paused
            context = (target, focused, blocked, settings, controller.running, monitoring)
            if context != last_context:
                self.read_cancel.set()
                generation += 1
                sample = None
                last_context = context
                next_sample = 0

            if pending and pending.done():
                result_generation, result_expiry, result = pending.result()
                if generation == result_generation and now < result_expiry:
                    sample, sample_expiry = result, result_expiry
                pending = None
            if sample is not None and now >= sample_expiry:
                sample = None
            if self.cancel.is_set():
                break
            readers = {kind: getattr(settings, kind) for kind in ("life", "mana")
                       if monitoring or any(slot.enabled and slot.kind == kind for slot in settings.slots)}
            if (focused and not blocked and (controller.running or monitoring) and validation is None
                    and pending is None and now >= next_sample and readers):
                self.read_cancel = Event()
                pending = visual.submit(
                    self._sample, generation, window, target, readers, executable, self.read_cancel)
                next_sample = now + 0.4
            if monitoring:
                # La rama visual nunca invoca tick ni tiene acceso a un emisor de teclas.
                status = Status.MONITOR if focused else Status.SUSPENDED
                state = State(status, False, (None,) * len(settings.slots))
            else:
                state = controller.tick(now, target, focused and not blocked, sample)
            if blocked:
                state = replace(state, status=Status.CONFIG)
            elif state.status is Status.ON and sample and any(getattr(sample, k) is None for k in readers):
                state = replace(state, status=(Status.DEPENDENCY if dependency else Status.VISION))
            seen |= target is not None
            self.dashboard = Dashboard(state, target is not None, sample, notice, target, focused,
                                       seen and target is None, panel_sequence, blocked, dependency, monitoring)
        controller.stop()
        self.read_cancel.set()

    @staticmethod
    def _sample(generation, window, target, readers, executable, cancel):
        started = monotonic()
        before_read = perf_counter()
        result = sample_window(window, target, readers, executable, cancel=cancel)
        duration_ms = (perf_counter()-before_read)*1000
        if monotonic() - started >= 0.9 and not result.error:
            result = Sample(error="La lectura visual tardó demasiado.")
        result = replace(result, observed=started, duration_ms=duration_ms)
        return generation, max(started + 0.95, monotonic() + 0.15), result

    @staticmethod
    def _screenshot(window, visual, future, target, cancel):
        def capture():
            if not future.set_running_or_notify_cancel():
                return
            try:
                if cancel.is_set() or not target or not target.bounds or not window.is_foreground(target):
                    raise OSError("Pon el juego del perfil seleccionado en primer plano antes de la captura.")
                image = grab(target.bounds)
                if window.foreground_bounds(target) != target.bounds:
                    raise OSError("La ventana cambió durante la captura.")
                future.set_result(image)
            except Exception as exc:
                future.set_exception(exc)
        visual.submit(capture)
