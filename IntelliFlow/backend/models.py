from typing import Literal, Optional

from pydantic import BaseModel, Field

VehicleType = Literal["standard", "rickshaw", "ambulance", "vip"]
Algorithm = Literal["ai_hybrid", "congestion_aware", "astar", "dijkstra"]
Preset = Literal["default", "islamabad", "karachi", "rawalpindi"]


class VehicleCreate(BaseModel):
    id: str = Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")
    start_node: str = Field(max_length=64)
    destination_node: str = Field(max_length=64)
    vehicle_type: VehicleType
    algorithm: Optional[Algorithm] = None


class ConfigUpdate(BaseModel):
    is_paused: Optional[bool] = None
    speed_multiplier: Optional[float] = Field(default=None, ge=0.1, le=20)
    global_routing_algorithm: Optional[Algorithm] = None
    current_preset: Optional[Preset] = None
