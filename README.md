# IntelliFlow

[![License: Apache 2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)

A traffic signal simulator that adapts to demand and clears the way for ambulances. It runs on an ordinary laptop and includes simplified maps of Islamabad, Rawalpindi and Karachi.

**Status: simulation only.** IntelliFlow has not been connected to real signals or tested on a real road. Do not use it to control traffic.

## What it does

- **Adaptive signals.** Each junction picks its next green from queue length, waiting time and driver frustration, using a hand-tuned formula.
- **Ambulance priority.** An ambulance within 200 m gets a green, and the next junction on its route is warned early. Ambulances always rank above VIP convoys.
- **Safe changes.** Every change of green passes through 3 s of yellow and 2 s of all-red, including for emergencies.
- **Congestion-aware routing.** Vehicles re-route at each junction with A* or Dijkstra over live travel-time estimates.
- **Mixed traffic.** Cars, rickshaws, ambulances and convoys move at different speeds.
- **Protected controls.** Anyone who can reach the server can view the simulation; changing it needs an admin key.

There is no trained AI model in the project yet. The `ai_hybrid` option is A* search with congestion costs.

## Results

Simulated on a 12-junction grid, 10 minutes of arriving traffic, 5 random seeds, same vehicles for both controllers:

| Demand | Signals | Vehicles | Mean wait | Ambulances | Mean ambulance wait |
|---|---|---|---|---|---|
| 30/min | Fixed 30 s | 1513 | 64.1 s | 33 | 61.8 s |
| 30/min | Adaptive | 1513 | 17.3 s | 33 | 0.1 s |
| 90/min | Fixed 30 s | 4525 | 65.2 s | 89 | 58.0 s |
| 90/min | Adaptive | 4525 | 21.7 s | 89 | 0.2 s |

Waits are the total time stopped at signals per trip. The simulator has no car-following or road-capacity limits, and a fixed 30 s timer is a simple baseline, so real-world gains would differ. Reproduce the table with `python benchmarks/run.py`.

## Run it

Needs Python 3.10 or newer.

```bash
cd IntelliFlow/backend
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app:app
```

Open http://127.0.0.1:8000. The server log shows an admin key; the page asks for it the first time you change something. See [HOW_TO_RUN.md](HOW_TO_RUN.md) for settings.

## Test it

From the project's main folder:

```bash
pip install -r requirements-dev.txt
pytest
```

## Roadmap

- Count vehicles from recorded video, then from a low-cost camera device
- Compare against SUMO, a standard traffic simulator
- Fall back to a fixed-time plan when a sensor or the server fails

## Contributing

Issues and pull requests are welcome. Please add a test for any change to signal behaviour, and keep `pytest` passing. To report a security problem, see [SECURITY.md](SECURITY.md).

## License

Copyright 2026 Soban Abbasi

Licensed under the Apache License, Version 2.0. See [LICENSE](LICENSE).
