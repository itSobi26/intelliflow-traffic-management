import random

import pytest

from simulation import Simulation, TrafficLight

DT = 0.1


def light(*roads):
    tl = TrafficLight("X")
    for r in roads:
        tl.add_incoming(r)
    return tl


def run(tl, seconds, requests=(), counts=None):
    """Step the light and return the list of states after each step."""
    history = []
    for _ in range(round(seconds / DT)):
        tl.emergency_queue = {}
        for r in requests:
            tl.request_priority(*r)
        tl.step(DT, counts or {}, {}, {})
        history.append(dict(tl.states))
    return history


def assert_safe(history):
    """At most one open approach, and a full yellow + all-red between greens."""
    last_green, clearance = None, 0.0
    previous = None
    for states in history:
        assert sum(s != "RED" for s in states.values()) <= 1
        if previous:
            for road, s in states.items():
                assert (previous[road], s) not in {("GREEN", "RED"), ("RED", "YELLOW"), ("YELLOW", "GREEN")}
        green = next((r for r, s in states.items() if s == "GREEN"), None)
        if green is None:
            clearance += DT
        else:
            if last_green is not None and green != last_green:
                needed = TrafficLight.YELLOW_DURATION + TrafficLight.ALL_RED_DURATION
                assert clearance >= needed - DT * 1.5
            last_green, clearance = green, 0.0
        previous = states


def test_preemption_goes_through_yellow_and_all_red():
    tl = light("A", "B")
    history = run(tl, 1, counts={"A": 3})
    history += run(tl, 8, [("B", "ambulance", 100)], {"A": 3})
    assert_safe(history)
    assert history[-1] == {"A": "RED", "B": "GREEN"}


@pytest.mark.parametrize("vip_distance", [10, 90, 190])
def test_ambulance_beats_a_closer_vip(vip_distance):
    tl = light("A", "B")
    run(tl, 1, [("A", "vip", vip_distance)])
    history = run(tl, 8, [("A", "vip", vip_distance), ("B", "ambulance", 195)])
    assert history[-1]["B"] == "GREEN"


def test_ambulance_beats_vip_on_the_same_road():
    tl = light("A")
    tl.request_priority("A", "vip", 10)
    tl.request_priority("A", "ambulance", 100)
    assert tl.emergency_queue["A"] == (0, 100)


def test_two_ambulances_do_not_make_the_light_flip():
    tl = light("A", "B")
    run(tl, 8, [("A", "ambulance", 100)])
    history = run(tl, 20, [("A", "ambulance", 100), ("B", "ambulance", 50)])
    assert all(s["A"] == "GREEN" for s in history)


def test_far_emergency_does_not_preempt():
    tl = light("A", "B")
    history = run(tl, 20, [("B", "ambulance", 500)])
    assert all(s["A"] == "GREEN" for s in history)


@pytest.mark.parametrize("seed", range(5))
def test_random_traffic_is_always_safe(seed):
    rng = random.Random(seed)
    random.seed(seed)
    sim = Simulation()
    for x in range(3):
        for y in range(3):
            sim.add_intersection(f"{x}{y}", x * 20.0, y * 20.0)
    for x in range(3):
        for y in range(3):
            for a, b in ((x + 1, y), (x, y + 1)):
                if a < 3 and b < 3:
                    sim.add_road(f"{x}{y}", f"{a}{b}")
                    sim.add_road(f"{a}{b}", f"{x}{y}")
    history = {k: [] for k in sim.traffic_lights}
    for i in range(4000):
        if i < 3000 and rng.random() < 0.15:
            a, b = rng.sample(list(sim.graph.nodes), 2)
            kind = rng.choices(["standard", "rickshaw", "ambulance", "vip"], [6, 2, 1, 1])[0]
            assert sim.add_vehicle(str(i), a, b, kind, "ai_hybrid")
        sim.step(DT)
        for k, tl in sim.traffic_lights.items():
            history[k].append(dict(tl.states))
    for h in history.values():
        assert_safe(h)
    assert sim.completed_vehicles > 300
    assert all(v.status != "arrived" for v in sim.vehicles.values())
