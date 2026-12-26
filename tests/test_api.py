import pytest
from fastapi.testclient import TestClient

import app as backend

KEY = {"X-API-Key": backend.ADMIN_KEY}
VEHICLE = {"id": "car-1", "start_node": "0,0", "destination_node": "300,200", "vehicle_type": "standard"}


@pytest.fixture
def client():
    c = TestClient(backend.app)  # no "with": the background clock stays off
    c.post("/config", json={"current_preset": "default", "is_paused": False}, headers=KEY)
    c.post("/reset", headers=KEY)
    return c


@pytest.mark.parametrize("path", [
    "/config", "/reset", "/add_vehicle", "/spawn_random_vehicle",
    "/spawn_batch", "/spawn_emergency_vehicle", "/spawn_vip_convoy",
])
def test_changes_need_the_key(client, path):
    assert client.post(path, json={}).status_code == 401
    assert client.post(path, json={}, headers={"X-API-Key": "wrong"}).status_code == 401


def test_changes_cannot_be_made_with_get(client):
    assert client.get("/spawn_emergency_vehicle", headers=KEY).status_code in (404, 405)
    assert client.get("/state").json()["stats"]["active_vehicles"] == 0


def test_reading_state_does_not_move_time(client):
    assert client.get("/state").json()["time"] == client.get("/state").json()["time"] == 0
    backend.advance()
    assert client.get("/state").json()["time"] == pytest.approx(0.1)


@pytest.mark.parametrize("change, status", [
    ({}, 200),
    ({"vehicle_type": "tank"}, 422),
    ({"start_node": "nowhere"}, 404),
    ({"destination_node": "0,0"}, 422),
    ({"id": "<script>"}, 422),
])
def test_add_vehicle_input(client, change, status):
    assert client.post("/add_vehicle", json=VEHICLE | change, headers=KEY).status_code == status


def test_duplicate_id_is_refused(client):
    assert client.post("/add_vehicle", json=VEHICLE, headers=KEY).status_code == 200
    assert client.post("/add_vehicle", json=VEHICLE, headers=KEY).status_code == 409


def test_limits(client):
    assert client.post("/spawn_batch?count=100000", headers=KEY).status_code == 422
    assert client.post("/config", json={"speed_multiplier": 1e9}, headers=KEY).status_code == 422
    for _ in range(5):
        client.post("/spawn_batch?count=500", headers=KEY)
    assert len(backend.sim.vehicles) <= backend.MAX_ACTIVE_VEHICLES


@pytest.mark.parametrize("preset", ["islamabad", "karachi", "rawalpindi"])
def test_city_presets_run(client, preset):
    client.post("/config", json={"current_preset": preset}, headers=KEY)
    assert client.post("/spawn_batch?count=50", headers=KEY).json()["spawned"] == 50
    for _ in range(100):
        backend.advance()
    assert client.get("/state").json()["stats"]["active_vehicles"] > 0
