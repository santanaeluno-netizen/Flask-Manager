"""Temporizadores monotónicos sin cola de pulsaciones."""
from math import floor


class Scheduler:
    def __init__(self):
        self.deadlines = {}

    def clear(self):
        self.deadlines.clear()

    def resume(self, now, slots):
        for index, slot in enumerate(slots):
            if index in self.deadlines and self.deadlines[index] <= now:
                self.deadlines[index] = now + slot.interval

    def utility_due(self, index, now, interval):
        deadline = self.deadlines.get(index)
        if deadline is None:
            self.deadlines[index] = now + interval
            return True
        if now < deadline:
            return False
        periods = floor((now - deadline + 1e-9) / interval) + 1
        self.deadlines[index] = deadline + periods * interval
        return True

    def resource_due(self, index, now, interval):
        if now < self.deadlines.get(index, now):
            return False
        self.deadlines[index] = now + interval
        return True
