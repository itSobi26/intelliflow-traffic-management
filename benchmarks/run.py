"""Compare adaptive signals with fixed 30-second signals in the simulator.

    python benchmarks/run.py

Both controllers get the same vehicles and the same yellow and all-red times.
The simulator has no car-following or road capacity, so treat the numbers as a
comparison inside this model, not as a forecast for a real road.
"""
import random
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "IntelliFlow" / "backend"))
from simulation import Simulation, TrafficLight  # noqa: E402

DT = 0.1
SPAWN_SECONDS = 600
MAX_SECONDS = 3600
SEEDS = range(5)


def fixed_step(self, dt, *_):
    """Round-robin controller that ignores demand and emergencies."""
    self.clock = getattr(self, "clock", 0.0) + dt
    if not self.incoming_roads:
        return
    slot = 30 + self.YELLOW_DURATION + self.ALL_RED_DURATION
    index, t = divmod(self.clock % (slot * len(self.incoming_roads)), slot)
    for i, road in enumerate(self.incoming_roads):
        on = i == int(index)
        self.states[road] = "GREEN" if on and t < 30 else "YELLOW" if on and t < 30 + self.YELLOW_DURATION else "RED"


def build():
    sim = Simulation()
    for x in range(4):
        for y in range(3):
            sim.add_intersection(f"{x},{y}", x * 100.0, y * 100.0)
    for x in range(4):
        for y in range(3):
            for a, b in ((x + 1, y), (x, y + 1)):
                if a < 4 and b < 3:
                    sim.add_road(f"{x},{y}", f"{a},{b}")
                    sim.add_road(f"{a},{b}", f"{x},{y}")
    return sim


def run(seed, per_minute):
    random.seed(seed)
    demand = random.Random(seed)
    sim = build()
    nodes = list(sim.graph.nodes)
    everyone = []
    for i in range(round(MAX_SECONDS / DT)):
        if i * DT < SPAWN_SECONDS:
            if demand.random() < per_minute / 60 * DT:
                a, b = demand.sample(nodes, 2)
                kind = demand.choices(["standard", "rickshaw", "ambulance"], [73, 25, 2])[0]
                sim.add_vehicle(str(i), a, b, kind, "dijkstra")
                everyone.append(sim.vehicles[str(i)])
        elif not sim.vehicles:
            break
        sim.step(DT)
    waits = [v.cumulative_wait_time for v in everyone]
    ambulance = [v.cumulative_wait_time for v in everyone if v.vehicle_type == "ambulance"]
    return waits, ambulance, len(sim.vehicles)


def main():
    adaptive = TrafficLight.step
    print("| Demand | Signals | Vehicles | Mean wait | Ambulances | Mean ambulance wait |")
    print("|---|---|---|---|---|---|")
    for per_minute in (30, 90):
        for name, step in (("Fixed 30 s", fixed_step), ("Adaptive", adaptive)):
            TrafficLight.step = step
            waits, ambulance, stuck = [], [], 0
            for seed in SEEDS:
                w, a, s = run(seed, per_minute)
                waits += w
                ambulance += a
                stuck += s
            assert stuck == 0, "some vehicles never arrived"
            print(f"| {per_minute}/min | {name} | {len(waits)} | {statistics.mean(waits):.1f} s "
                  f"| {len(ambulance)} | {statistics.mean(ambulance):.1f} s |")
    TrafficLight.step = adaptive


if __name__ == "__main__":
    main()
