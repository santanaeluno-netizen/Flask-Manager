from dataclasses import dataclass
from math import isfinite

from core.scheduler import Scheduler
from core.session_manager import Status


@dataclass(frozen=True)
class State:
    status: Status
    running: bool
    remaining: tuple[float | None, ...]


@dataclass
class Turn:
    previous: int
    interval: float
    deadline: float


class FlaskController:
    """Motor sin dependencias de Qt, captura o Windows."""

    def __init__(self, slots, keyboard):
        self.slots = slots
        self.keyboard = keyboard
        self.scheduler = Scheduler()
        self.target = None
        self.focused = False
        self.turns = {}
        self.configure(slots)

    @property
    def running(self):
        return self.target is not None

    def stop(self):
        self.target = None
        self.focused = False
        self.scheduler.clear()
        self.turns.clear()

    def toggle(self, target):
        if self.running:
            self.stop()
        elif target is not None:
            self.target = target.identity

    def configure(self, slots):
        for index, (previous, current) in enumerate(zip(self.slots, slots)):
            if previous != current:
                self.scheduler.deadlines.pop(index, None)
        self.slots = slots
        self.members = {}
        for index, slot in enumerate(slots):
            if slot.enabled and slot.kind == "utility" and slot.group:
                self.members.setdefault(slot.group, []).append(index)
        self.turns = {group: turn for group, turn in self.turns.items() if group in self.members}

    def resume(self, now):
        self.scheduler.resume(now, self.slots)
        for turn in self.turns.values():
            if turn.deadline <= now:
                turn.deadline = now + turn.interval

    def next_member(self, group):
        members = self.members[group]
        turn = self.turns.get(group)
        if turn is None:
            return members[0]
        return next((index for index in members if index > turn.previous), members[0])

    def utility_due(self, index, now, slot):
        if not slot.group:
            return self.scheduler.utility_due(index, now, slot.interval)
        turn = self.turns.get(slot.group)
        return (turn is None or now >= turn.deadline) and index == self.next_member(slot.group)

    def tick(self, now, target, focused, sample=None):
        if not self.running or target is None or target.identity != self.target:
            self.stop()
            return self.state(Status.OFF, now)
        if not focused:
            self.focused = False
            return self.state(Status.SUSPENDED, now)
        if not self.focused:
            self.resume(now)
            self.focused = True

        for index, slot in enumerate(self.slots):
            if not slot.enabled:
                continue
            if slot.kind == "utility":
                due = self.utility_due(index, now, slot)
            else:
                value = None if sample is None or sample.error else getattr(sample, slot.kind)
                due = (
                    isinstance(value, (int, float)) and not isinstance(value, bool)
                    and isfinite(value) and 0 <= value < slot.threshold
                    and self.scheduler.resource_due(index, now, slot.interval)
                )
            if not due:
                continue
            self.dispatch_slot = index + 1
            if not self.keyboard.send(target, slot.key):
                self.focused = False
                return self.state(Status.SUSPENDED, now)
            if slot.kind == "utility" and slot.group:
                self.turns[slot.group] = Turn(index, slot.interval, now + slot.interval)

        status = Status.ERROR if sample and sample.error else Status.ON
        return self.state(status, now)

    def state(self, status, now):
        remaining = [
            max(0.0, self.scheduler.deadlines[index] - now)
            if slot.enabled and index in self.scheduler.deadlines else None
            for index, slot in enumerate(self.slots)
        ]
        for group, turn in self.turns.items():
            remaining[self.next_member(group)] = max(0., turn.deadline - now)
        return State(status, self.running, tuple(remaining))
