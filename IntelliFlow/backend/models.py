
from pydantic import BaseModel
from typing import List, Optional

class IntersectionCreate(BaseModel):
    id: str
    x: float
    y: float

class RoadCreate(BaseModel):
    start_node: str
    end_node: str
    capacity: int

class VehicleCreate(BaseModel):
    id: str
    start_node: str
    destination_node: str
    vehicle_type: str  # "standard", "ambulance", "vip"
    algorithm: Optional[str] = "dijkstra"

class SimulationState(BaseModel):
    intersections: List[IntersectionCreate]
    roads: List[RoadCreate]
    vehicles: List[VehicleCreate]
    time_step: int
