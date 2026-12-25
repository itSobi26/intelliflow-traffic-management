import asyncio
import hmac
import logging
import os
import random
import secrets
import uuid
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from models import ConfigUpdate, VehicleCreate
from simulation import Simulation

log = logging.getLogger("uvicorn.error")

TICK_SECONDS = 0.1
MAX_ACTIVE_VEHICLES = 2000

# Everything that changes the simulation needs this key. Without the variable a
# new random key is made at each start and printed in the server log.
ADMIN_KEY = os.environ.get("INTELLIFLOW_ADMIN_KEY") or secrets.token_urlsafe(24)
KEY_IS_GENERATED = not os.environ.get("INTELLIFLOW_ADMIN_KEY")


def advance():
    """Move the simulation forward by one tick of real time."""
    if is_paused:
        return
    steps = max(1, int(speed_multiplier))
    dt = TICK_SECONDS * speed_multiplier / steps
    for _ in range(steps):
        sim.step(dt)


async def run_clock():
    while True:
        try:
            advance()
        except Exception:
            log.exception("Simulation step failed")
        await asyncio.sleep(TICK_SECONDS)


@asynccontextmanager
async def lifespan(_app):
    if KEY_IS_GENERATED:
        log.info("IntelliFlow admin key for this run: %s", ADMIN_KEY)
    clock = asyncio.create_task(run_clock())
    yield
    clock.cancel()


def require_key(x_api_key: str = Header(default="")):
    if not hmac.compare_digest(x_api_key.encode(), ADMIN_KEY.encode()):
        raise HTTPException(status_code=401, detail="Missing or wrong X-API-Key")


app = FastAPI(title="IntelliFlow", lifespan=lifespan)

# The dashboard is served from this same address, so other sites get no access
# unless they are listed, separated by commas, in INTELLIFLOW_ALLOWED_ORIGINS.
allowed_origins = [o.strip() for o in os.environ.get("INTELLIFLOW_ALLOWED_ORIGINS", "").split(",") if o.strip()]
if allowed_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type", "X-API-Key"],
    )

sim = Simulation()

# Global configuration states
is_paused = False
speed_multiplier = 1.0
global_routing_algorithm = "ai_hybrid"
current_preset = "default"

def get_random_vehicle_type() -> str:
    r = random.random()
    if r < 0.25:
        return "rickshaw"
    elif r < 0.30:
        return "vip"
    elif r < 0.32:
        return "ambulance"
    else:
        return "standard"

def setup_simulation():
    global current_preset
    
    if current_preset == "islamabad":
        # Islamabad Sectors Grid
        nodes = {
            "Centaurus": (300.0, 150.0),
            "Faisal_Junction": (200.0, 150.0),
            "F6": (100.0, 50.0),
            "F7": (300.0, 50.0),
            "F8": (500.0, 50.0),
            "Blue_Area_East": (100.0, 150.0),
            "Blue_Area_West": (500.0, 150.0),
            "G6": (100.0, 250.0),
            "G7": (300.0, 250.0),
            "G8": (500.0, 250.0),
            "Zero_Point": (200.0, 250.0)
        }
        for name, (x, y) in nodes.items():
            sim.add_intersection(name, x, y)
            
        roads = [
            ("Blue_Area_East", "Faisal_Junction"), ("Faisal_Junction", "Blue_Area_East"),
            ("Faisal_Junction", "Centaurus"), ("Centaurus", "Faisal_Junction"),
            ("Centaurus", "Blue_Area_West"), ("Blue_Area_West", "Centaurus"),
            ("F6", "F7"), ("F7", "F6"),
            ("F7", "F8"), ("F8", "F7"),
            ("G6", "G7"), ("G7", "G6"),
            ("G7", "G8"), ("G8", "G7"),
            ("F6", "Blue_Area_East"), ("Blue_Area_East", "F6"),
            ("Blue_Area_East", "G6"), ("G6", "Blue_Area_East"),
            ("F7", "Centaurus"), ("Centaurus", "F7"),
            ("Centaurus", "G7"), ("G7", "Centaurus"),
            ("F8", "Blue_Area_West"), ("Blue_Area_West", "F8"),
            ("Blue_Area_West", "G8"), ("G8", "Blue_Area_West"),
            ("Faisal_Junction", "Zero_Point"), ("Zero_Point", "Faisal_Junction")
        ]
        for u, v in roads:
            sim.add_road(u, v)

    elif current_preset == "karachi":
        # Karachi Expressway Shahrah-e-Faisal
        nodes = {
            "Metropole": (50.0, 150.0),
            "FTC": (150.0, 150.0),
            "Nursery": (250.0, 150.0),
            "Karsaz": (350.0, 150.0),
            "Drigh_Road": (450.0, 150.0),
            "Airport": (550.0, 150.0),
            "PECHS": (250.0, 50.0),
            "Gulshan": (350.0, 50.0),
            "Jauhar": (450.0, 50.0),
            "DHA": (150.0, 250.0),
            "Korangi": (350.0, 250.0),
            "Malir": (550.0, 250.0)
        }
        for name, (x, y) in nodes.items():
            sim.add_intersection(name, x, y)
            
        roads = [
            ("Metropole", "FTC"), ("FTC", "Metropole"),
            ("FTC", "Nursery"), ("Nursery", "FTC"),
            ("Nursery", "Karsaz"), ("Karsaz", "Nursery"),
            ("Karsaz", "Drigh_Road"), ("Drigh_Road", "Karsaz"),
            ("Drigh_Road", "Airport"), ("Airport", "Drigh_Road"),
            ("FTC", "DHA"), ("DHA", "FTC"),
            ("Nursery", "PECHS"), ("PECHS", "Nursery"),
            ("Karsaz", "Gulshan"), ("Gulshan", "Karsaz"),
            ("Karsaz", "Korangi"), ("Korangi", "Karsaz"),
            ("Drigh_Road", "Jauhar"), ("Jauhar", "Drigh_Road"),
            ("Airport", "Malir"), ("Malir", "Airport"),
            ("PECHS", "Gulshan"), ("Gulshan", "PECHS"),
            ("Gulshan", "Jauhar"), ("Jauhar", "Gulshan")
        ]
        for u, v in roads:
            sim.add_road(u, v)

    elif current_preset == "rawalpindi":
        # Rawalpindi Murree Road Bottlenecks
        nodes = {
            "Saddar": (50.0, 200.0),
            "Committee_Chowk": (150.0, 150.0),
            "Chandni_Chowk": (250.0, 110.0),
            "Rahmanabad": (350.0, 80.0),
            "Faizabad": (500.0, 50.0),
            "Raja_Bazar": (50.0, 100.0),
            "Liaquat_Bagh": (120.0, 100.0),
            "Commercial_Market": (280.0, 40.0),
            "Double_Road": (420.0, 120.0)
        }
        for name, (x, y) in nodes.items():
            sim.add_intersection(name, x, y)
            
        roads = [
            ("Saddar", "Liaquat_Bagh"), ("Liaquat_Bagh", "Saddar"),
            ("Liaquat_Bagh", "Committee_Chowk"), ("Committee_Chowk", "Liaquat_Bagh"),
            ("Committee_Chowk", "Chandni_Chowk"), ("Chandni_Chowk", "Committee_Chowk"),
            ("Chandni_Chowk", "Rahmanabad"), ("Rahmanabad", "Chandni_Chowk"),
            ("Rahmanabad", "Faizabad"), ("Faizabad", "Rahmanabad"),
            ("Saddar", "Raja_Bazar"), ("Raja_Bazar", "Saddar"),
            ("Raja_Bazar", "Liaquat_Bagh"), ("Liaquat_Bagh", "Raja_Bazar"),
            ("Commercial_Market", "Chandni_Chowk"), ("Chandni_Chowk", "Commercial_Market"),
            ("Commercial_Market", "Rahmanabad"), ("Rahmanabad", "Commercial_Market"),
            ("Double_Road", "Faizabad"), ("Faizabad", "Double_Road"),
            ("Double_Road", "Rahmanabad"), ("Rahmanabad", "Double_Road")
        ]
        for u, v in roads:
            sim.add_road(u, v)

    else:
        # Default Grid: 4x3 = 12 nodes
        for x in range(0, 400, 100):
            for y in range(0, 300, 100):
                sim.add_intersection(f"{x},{y}", float(x), float(y))
        
        # Roads horizontally
        for x in range(0, 300, 100):
            for y in range(0, 300, 100):
                sim.add_road(f"{x},{y}", f"{x+100},{y}")
                sim.add_road(f"{x+100},{y}", f"{x},{y}")
                
        # Roads vertically
        for x in range(0, 400, 100):
            for y in range(0, 200, 100):
                sim.add_road(f"{x},{y}", f"{x},{y+100}")
                sim.add_road(f"{x},{y+100}", f"{x},{y}")

setup_simulation()

def spawn(vehicle_type: str) -> dict:
    if len(sim.vehicles) >= MAX_ACTIVE_VEHICLES:
        raise HTTPException(status_code=429, detail="Too many active vehicles")
    start, end = random.sample(list(sim.graph.nodes), 2)
    vid = f"{vehicle_type.upper()}_{uuid.uuid4().hex[:12]}"
    sim.add_vehicle(vid, start, end, vehicle_type, global_routing_algorithm)
    return {"id": vid, "start": start, "end": end, "type": vehicle_type}


@app.post("/config", dependencies=[Depends(require_key)])
async def update_config(cfg: ConfigUpdate):
    global is_paused, speed_multiplier, global_routing_algorithm, current_preset, sim
    if cfg.is_paused is not None:
        is_paused = cfg.is_paused
    if cfg.speed_multiplier is not None:
        speed_multiplier = cfg.speed_multiplier
    if cfg.global_routing_algorithm is not None:
        global_routing_algorithm = cfg.global_routing_algorithm
    if cfg.current_preset is not None and cfg.current_preset != current_preset:
        current_preset = cfg.current_preset
        sim = Simulation()
        setup_simulation()
    return {"status": "updated"}


@app.get("/state")
async def get_state():
    state = sim.get_state()
    state["blockages"] = [
        {"u": u, "v": v} for (u, v), blocked in sim.road_blockages.items() if blocked
    ]
    state["config"] = {
        "is_paused": is_paused,
        "speed_multiplier": speed_multiplier,
        "global_routing_algorithm": global_routing_algorithm,
        "current_preset": current_preset
    }
    return state


@app.post("/reset", dependencies=[Depends(require_key)])
async def reset():
    global sim
    sim = Simulation()
    setup_simulation()
    return {"status": "reset"}


@app.post("/add_vehicle", dependencies=[Depends(require_key)])
async def add_vehicle(v: VehicleCreate):
    if v.start_node not in sim.graph.nodes or v.destination_node not in sim.graph.nodes:
        raise HTTPException(status_code=404, detail="Unknown intersection")
    if v.start_node == v.destination_node:
        raise HTTPException(status_code=422, detail="Start and destination are the same")
    if len(sim.vehicles) >= MAX_ACTIVE_VEHICLES:
        raise HTTPException(status_code=429, detail="Too many active vehicles")
    algo = v.algorithm or global_routing_algorithm
    if not sim.add_vehicle(v.id, v.start_node, v.destination_node, v.vehicle_type, algo):
        raise HTTPException(status_code=409, detail="Vehicle id already in use, or no route")
    return {"status": "added", "id": v.id}


@app.post("/spawn_random_vehicle", dependencies=[Depends(require_key)])
async def spawn_random_vehicle():
    return spawn(get_random_vehicle_type())


@app.post("/spawn_batch", dependencies=[Depends(require_key)])
async def spawn_batch(count: int = Query(default=10, ge=1, le=500)):
    count = min(count, MAX_ACTIVE_VEHICLES - len(sim.vehicles))
    for _ in range(count):
        spawn(get_random_vehicle_type())
    return {"status": "success", "spawned": count}


@app.post("/spawn_emergency_vehicle", dependencies=[Depends(require_key)])
async def spawn_emergency_vehicle():
    return spawn("ambulance")


@app.post("/spawn_vip_convoy", dependencies=[Depends(require_key)])
async def spawn_vip_convoy():
    return spawn("vip")


@app.get("/map")
async def get_map():
    return {
        "nodes": [
            {"id": k, "x": n.x, "y": n.y} 
            for k, n in sim.graph.nodes.items()
        ],
        "edges": [
            {"u": k, "v": e.v} 
            for k, edges in sim.graph.edges.items() 
            for e in edges
        ]
    }

# Mount static files
base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
frontend_dir = os.path.join(base_dir, "frontend")

if not os.path.exists(frontend_dir):
    print(f"Warning: Frontend directory not found at {frontend_dir}")
else:
    app.mount("/", StaticFiles(directory=frontend_dir, html=True), name="static")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="127.0.0.1", port=8000, reload=True)
