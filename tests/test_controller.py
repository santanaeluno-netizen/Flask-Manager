from dataclasses import replace

import pytest

from config.settings import Settings
from core.flask_controller import FlaskController
from core.session_manager import Sample, Status, Target
from simulator.model import Simulation

TARGET = Target(43, 751, (0, 0, 800, 600))
OTHER = Target(70, 11, (0, 0, 800, 600))


class Sink:
    def __init__(self):
        self.calls = []
        self.accept = True

    def send(self, target, key):
        self.calls.append((target, key))
        return self.accept

    @property
    def keys(self):
        return [key for _, key in self.calls]


@pytest.fixture
def system():
    sink = Sink()
    return FlaskController(Settings().slots, sink), sink


def test_starts_inactive_and_presses_three_utilities_on_activation(system):
    motor, sink = system
    assert motor.tick(0, TARGET, True, Sample(0, 0)).status is Status.OFF
    assert sink.keys == []
    motor.toggle(TARGET)
    assert motor.tick(0.1, TARGET, True, Sample(100, 100)).status is Status.ON
    assert sink.keys == ["3", "4", "5"]


def test_deactivation_cancels_and_fresh_session_starts_again(system):
    motor, sink = system
    motor.toggle(TARGET)
    motor.tick(0, TARGET, True)
    motor.toggle(TARGET)
    assert motor.tick(100, TARGET, True, Sample(0, 0)).remaining == (None,) * 5
    assert sink.keys == ["3", "4", "5"]
    motor.toggle(TARGET)
    motor.tick(101, TARGET, True)
    assert sink.keys == ["3", "4", "5"] * 2


def test_activation_without_target_is_ignored(system):
    motor, sink = system
    motor.toggle(None)
    assert not motor.tick(0, TARGET, True).running
    assert sink.keys == []


@pytest.mark.parametrize("sample, keys", [
    (Sample(54.9, 100), ["1"]), (Sample(100, 34.9), ["2"]),
    (Sample(55, 35), []), (Sample(100, 100), []),
    (Sample(-1, 101), []), (Sample(None, float("nan")), []),
    (Sample(True, "20"), []), (Sample(0, 0), ["1", "2"]),
])
def test_resource_threshold_validation(system, sample, keys):
    motor, sink = system
    motor.toggle(TARGET)
    motor.tick(0, TARGET, True, sample)
    assert sink.keys == keys + ["3", "4", "5"]


def test_resource_retries_respect_individual_cooldowns_and_changed_keys():
    slots = list(Settings().slots)
    slots[0] = replace(slots[0], key="Q", interval=0.6)
    slots[1] = replace(slots[1], key="W", interval=1.5)
    slots[2:] = [replace(slot, enabled=False) for slot in slots[2:]]
    sink = Sink()
    motor = FlaskController(slots, sink)
    motor.toggle(TARGET)
    for now in (0, 0.2, 0.6, 1.0, 1.3, 1.5):
        motor.tick(now, TARGET, True, Sample(10, 10))
    assert sink.keys == ["Q", "W", "Q", "Q", "W"]


def test_independent_decimal_timers_keep_phase_and_never_catch_up():
    slots = list(Settings().slots)
    slots[2] = replace(slots[2], interval=4.5)
    sink = Sink()
    motor = FlaskController(slots, sink)
    motor.toggle(TARGET)
    for now in (0, 4.49, 4.7, 6.1, 8, 9):
        motor.tick(now, TARGET, True)
    assert sink.keys == ["3", "4", "5", "3", "4", "5", "3"]
    state = motor.tick(39, TARGET, True)
    assert sink.keys[-3:] == ["3", "4", "5"]
    assert len(sink.keys) == 10
    assert state.remaining[2:] == (1.5, 3, 1)
    motor.tick(39, TARGET, True)
    assert len(sink.keys) == 10


def test_focus_loss_and_recovery_skip_expired_deadlines(system):
    motor, sink = system
    motor.toggle(TARGET)
    motor.tick(0, TARGET, True)
    assert motor.tick(2, TARGET, False).status is Status.SUSPENDED
    motor.tick(7, TARGET, False, Sample(0, 0))
    assert sink.keys == ["3", "4", "5"]
    motor.tick(7, TARGET, True, Sample(100, 100))
    assert sink.keys == ["3", "4", "5"]
    motor.tick(8, TARGET, True)
    motor.tick(10, TARGET, True)
    motor.tick(13, TARGET, True)
    assert sink.keys == ["3", "4", "5", "5", "3", "4"]


def test_decimal_rounding_does_not_schedule_an_extra_press_after_a_stall():
    from core.scheduler import Scheduler

    scheduler = Scheduler()
    assert scheduler.utility_due(1, 0, 0.1)
    assert scheduler.utility_due(1, 0.3, 0.1)
    assert not scheduler.utility_due(1, 0.301, 0.1)
    assert scheduler.deadlines[1] == pytest.approx(0.4)


def test_activation_while_unfocused_waits_for_first_focus(system):
    motor, sink = system
    motor.toggle(TARGET)
    assert motor.tick(0, TARGET, False).status is Status.SUSPENDED
    motor.tick(50, TARGET, False)
    assert not sink.keys
    motor.tick(51, TARGET, True)
    assert sink.keys == ["3", "4", "5"]


@pytest.mark.parametrize("replacement", [None, OTHER, Target(43, 99, TARGET.bounds)])
def test_close_and_replacement_stop_session(system, replacement):
    motor, sink = system
    motor.toggle(TARGET)
    motor.tick(0, TARGET, True)
    assert motor.tick(20, replacement, True).status is Status.OFF
    assert motor.tick(21, TARGET, True).status is Status.OFF
    assert all(target == TARGET for target, _ in sink.calls)
    assert sink.keys == ["3", "4", "5"]


def test_capture_error_suppresses_resources_and_recovers(system):
    motor, sink = system
    motor.toggle(TARGET)
    assert motor.tick(0, TARGET, True, Sample(0, 0, error="fallo")).status is Status.ERROR
    assert sink.keys == ["3", "4", "5"]
    assert motor.tick(0.5, TARGET, True, Sample(1, 1)).status is Status.ON
    assert sink.keys[-2:] == ["1", "2"]


def test_focus_race_rejection_stops_remaining_dispatches(system):
    motor, sink = system
    motor.toggle(TARGET)
    sink.accept = False
    assert motor.tick(0, TARGET, True).status is Status.SUSPENDED
    assert sink.keys == ["3"]


def test_simulator_records_and_stops_without_external_input():
    now = [100.0]
    events = []
    sim = Simulation(Settings(), events.append, clock=lambda: now[0])
    sim.toggle()
    sim.life = 42
    sim.tick()
    assert [line[-1] for line in events] == ["1", "3", "4", "5"]
    sim.toggle()
    now[0] += 50
    sim.tick()
    assert len(events) == 4


def test_group_turns_coexist_with_resource_thresholds_and_independent_utility():
    slots = list(Settings().slots)
    slots[2] = replace(slots[2], group="D", interval=2)
    slots[3] = replace(slots[3], group="D", interval=3)
    slots[4] = replace(slots[4], interval=4)
    sink = Sink()
    motor = FlaskController(slots, sink)
    motor.toggle(TARGET)
    for now, sample, expected in [
        (0, Sample(54, 34), ["1", "2", "3", "5"]),
        (.5, Sample(10, 10), []),
        (1, Sample(55, 34), ["2"]),
        (2, Sample(54, 35), ["1", "4"]),
        (4, Sample(None, None), ["5"]),
        (5, Sample(100, 100), ["3"]),
    ]:
        before = len(sink.calls)
        motor.tick(now, TARGET, True, sample)
        assert sink.keys[before:] == expected
