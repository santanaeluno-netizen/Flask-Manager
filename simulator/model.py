from time import perf_counter
from datetime import datetime

from core.flask_controller import FlaskController
from core.session_manager import Sample, Target


class Simulation:
    def __init__(self, settings, log, clock=perf_counter):
        self.clock = clock
        self.log = log
        self.started = clock()
        self.controller = FlaskController(settings.slots, self)
        self.target = Target(1, 1, (0, 0, 1280, 720))
        self.present = True
        self.focused = True
        self.capture_error = False
        self.life = self.mana = 100

    def event(self, detail):
        stamp = self.clock()
        wall = datetime.now().strftime("%H:%M:%S.%f")[:-3]
        return f"{wall} · +{stamp-self.started:.3f} s · t={stamp:.6f} · {detail}"

    def send(self, target, key):
        if not self.present or not self.focused or target != self.target:
            return False
        index = self.controller.dispatch_slot
        slot = self.controller.slots[index - 1]
        membership = f" · {slot.group_label}" if slot.kind == "utility" else ""
        self.log(self.event(f"Simulación activa · Ranura {index}{membership} · Tecla {key}"))
        return True

    def toggle(self):
        self.controller.toggle(self.target if self.present else None)

    def tick(self):
        sample = (Sample(error="Error simulado de captura") if self.capture_error
                  else Sample(self.life, self.mana))
        state = self.controller.tick(
            self.clock(), self.target if self.present else None, self.focused, sample
        )
        return state, sample
