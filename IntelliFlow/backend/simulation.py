import math
import random
from typing import List, Dict, Tuple
from graph import Graph, METERS_PER_UNIT

class TrafficLight:
    """Signal controller for one intersection; one approach is green at a time.

    Every change of green goes GREEN -> YELLOW -> all RED -> GREEN, including
    emergency preemption, so conflicting traffic always has time to clear.
    """
    YELLOW_DURATION = 3.0
    ALL_RED_DURATION = 2.0
    MIN_GREEN = 3.0
    MAX_GREEN = 45.0
    MAX_WAIT = 45.0
    PREEMPT_DISTANCE = 200.0  # metres
    PRIORITY = {"ambulance": 0, "vip": 1}  # lower wins

    def __init__(self, id: str):
        self.id = id
        self.states: Dict[str, str] = {}
        self.incoming_roads: List[str] = []
        self.phase = "GREEN"  # "GREEN", "YELLOW" or "ALL_RED"
        self.phase_timer = 0.0
        self.current_green_node = None
        self.next_green_node = None
        # approach -> (priority rank, distance in metres)
        self.emergency_queue: Dict[str, Tuple[int, float]] = {}
        self.time_since_last_green: Dict[str, float] = {}

    def add_incoming(self, source_node_id: str):
        if source_node_id not in self.incoming_roads:
            self.incoming_roads.append(source_node_id)
            self.states[source_node_id] = "RED"
            self.time_since_last_green[source_node_id] = 0.0

    def request_priority(self, source: str, vehicle_type: str, distance: float):
        request = (self.PRIORITY[vehicle_type], distance)
        if source not in self.emergency_queue or request < self.emergency_queue[source]:
            self.emergency_queue[source] = request

    def _priority_target(self):
        """Approach that should be preempted for, or None."""
        near = {s: r for s, r in self.emergency_queue.items() if r[1] < self.PREEMPT_DISTANCE}
        if not near:
            return None
        best = min(near, key=near.get)
        current = self.current_green_node
        # Do not flip between two vehicles of equal rank; let the first one clear.
        if self.phase == "GREEN" and current in near and near[current][0] == near[best][0]:
            return current
        return best

    def _start_clearance(self, next_green: str):
        self.states[self.current_green_node] = "YELLOW"
        self.next_green_node = next_green
        self.phase = "YELLOW"
        self.phase_timer = 0.0

    def step(self, dt: float, waiting_counts: Dict[str, int], waiting_frustrations: Dict[str, float], max_wait_times: Dict[str, float]):
        if not self.incoming_roads:
            return

        for road in self.incoming_roads:
            if self.states[road] == "GREEN":
                self.time_since_last_green[road] = 0.0
            else:
                self.time_since_last_green[road] += dt

        target = self._priority_target()

        # First step: everything is red, so any approach can safely go green.
        if self.current_green_node is None:
            self.current_green_node = target or self.incoming_roads[0]
            self.states[self.current_green_node] = "GREEN"

        self.phase_timer += dt

        # 1. Clearance. An emergency may change who is next, never the timing.
        if self.phase != "GREEN":
            if target:
                self.next_green_node = target
            if self.phase == "YELLOW" and self.phase_timer >= self.YELLOW_DURATION:
                self.states[self.current_green_node] = "RED"
                self.phase = "ALL_RED"
                self.phase_timer = 0.0
            elif self.phase == "ALL_RED" and self.phase_timer >= self.ALL_RED_DURATION:
                self.current_green_node = self.next_green_node
                self.states[self.current_green_node] = "GREEN"
                self.phase = "GREEN"
                self.phase_timer = 0.0
            return

        # 2. Emergency preemption: hold the green, or clear towards the vehicle.
        if target:
            if target != self.current_green_node:
                self._start_clearance(target)
            return

        # 3. Normal operation: hand-tuned utility score decides when to switch.
        W_queue = 2.5
        W_frust = 3.5
        W_starve = 0.8
        W_flow = 1.5
        W_decay = 0.4
        SwitchingCost = 12.0

        if self.phase_timer < self.MIN_GREEN:
            return

        others = [r for r in self.incoming_roads if r != self.current_green_node]
        if not others:
            return

        # A vehicle that waited too long overrides the utility score.
        longest = max(others, key=lambda r: max_wait_times.get(r, 0.0))
        if max_wait_times.get(longest, 0.0) >= self.MAX_WAIT:
            self._start_clearance(longest)
            return

        def utility(road):
            return (waiting_counts.get(road, 0) * W_queue
                    + self.time_since_last_green[road] * W_starve
                    + waiting_frustrations.get(road, 0.0) * W_frust)

        # Only roads with traffic can win; an empty road never needs a green.
        demand = [r for r in others if waiting_counts.get(r, 0) > 0]
        if not demand:
            return
        best = max(demand, key=utility)
        current_count = waiting_counts.get(self.current_green_node, 0)
        u_keep = max(0.0, current_count * W_flow - max(0.0, self.phase_timer - 3.0) * W_decay)

        if (self.phase_timer >= self.MAX_GREEN
                or current_count == 0
                or utility(best) > u_keep + SwitchingCost):
            self._start_clearance(best)


class Vehicle:
    def __init__(self, id: str, path: List[str], vehicle_type: str = "standard", routing_algorithm: str = "dijkstra"):
        self.id = id
        self.path = path 
        self.current_edge_idx = 0 
        self.position_on_edge = 0.0
        
        # Heterogeneous vehicle speed limits (converted to m/s) representing Pakistani scenario
        self.patient_severity = None
        if vehicle_type == "rickshaw":
            # Rickshaws/Qingqis: 35 km/h limit
            self.speed = 9.72 + random.uniform(-1.5, 1.5)
        elif vehicle_type == "vip":
            # VIP Security Convoys: 100 km/h limit
            self.speed = 27.78 + random.uniform(-3.0, 3.0)
        elif vehicle_type == "ambulance":
            # Emergency vehicles: Patient dependent (30 km/h to 90 km/h)
            self.patient_severity = random.choice(["critical", "moderate", "stable_trauma"])
            if self.patient_severity == "critical":
                # Critical patient: 90 km/h
                self.speed = 25.0 + random.uniform(-2.0, 2.0)
            elif self.patient_severity == "moderate":
                # Moderate patient: 50 km/h
                self.speed = 13.89 + random.uniform(-1.5, 1.5)
            else:
                # Stable trauma / cardiac patient: 30 km/h steady ride
                self.speed = 8.33 + random.uniform(-1.0, 1.0)
        else:
            # Normal vehicles: 60 km/h limit
            self.speed = 16.67 + random.uniform(-2.0, 2.0)
            
        self.vehicle_type = vehicle_type
        self.routing_algorithm = routing_algorithm
        self.status = "moving" 
        self.lane_offset = random.uniform(-3.0, 3.0) 
        
        self.current_u = path[0] if path else None
        self.current_v = path[1] if len(path) > 1 else None
        self.cached_edge_len = -1.0 
        self.wait_time = 0.0
        self.frustration = 0.0
        self.cumulative_wait_time = 0.0 

class Simulation:
    def __init__(self):
        self.graph = Graph()
        self.vehicles: Dict[str, Vehicle] = {}
        self.traffic_lights: Dict[str, TrafficLight] = {}
        self.time = 0.0
        self.completed_vehicles = 0
        self.completed_wait_time = 0.0
        self.edge_lengths: Dict[Tuple[str, str], float] = {}
        self.road_blockages: Dict[Tuple[str, str], bool] = {} # Pakistan: frustration blockages

    def add_intersection(self, id: str, x: float, y: float):
        self.graph.add_node(id, x, y)
        self.traffic_lights[id] = TrafficLight(id)

    def add_road(self, u: str, v: str, capacity: int = 10):
        n1 = self.graph.nodes[u]
        n2 = self.graph.nodes[v]
        self.graph.add_edge(u, v, capacity)
        if v in self.traffic_lights:
            self.traffic_lights[v].add_incoming(u)
            
        dist = math.sqrt((n2.x - n1.x)**2 + (n2.y - n1.y)**2) * METERS_PER_UNIT
        self.edge_lengths[(u, v)] = dist
        return dist

    def get_edge_length(self, u: str, v: str) -> float:
        if (u, v) in self.edge_lengths:
            return self.edge_lengths[(u, v)]
        n1 = self.graph.nodes[u]
        n2 = self.graph.nodes[v]
        d = math.sqrt((n2.x - n1.x)**2 + (n2.y - n1.y)**2) * METERS_PER_UNIT
        self.edge_lengths[(u, v)] = d
        return d

    def get_congestion_weights(self, vehicle_type: str = "standard") -> Dict[Tuple[str, str], float]:
        weights = {}
        counts = {}
        total_frustration = {}
        rickshaw_counts = {}
        emergency_edges = set()
        
        for v in self.vehicles.values():
            if v.status != "arrived" and v.current_u and v.current_v:
                edge = (v.current_u, v.current_v)
                counts[edge] = counts.get(edge, 0) + 1
                total_frustration[edge] = total_frustration.get(edge, 0.0) + v.frustration
                if v.vehicle_type == "rickshaw":
                    rickshaw_counts[edge] = rickshaw_counts.get(edge, 0) + 1
                if v.vehicle_type in ["ambulance", "vip"]:
                    emergency_edges.add(edge)
                    if v.current_edge_idx + 1 < len(v.path) - 1:
                        u_next = v.path[v.current_edge_idx + 1]
                        v_next = v.path[v.current_edge_idx + 2]
                        emergency_edges.add((u_next, v_next))
        
        # Loop through all nodes & edges to assign dynamic cost weights
        for u_node in self.graph.edges:
            for edge in self.graph.edges[u_node]:
                edge_tup = (edge.u, edge.v)
                count = counts.get(edge_tup, 0)
                frust = total_frustration.get(edge_tup, 0.0)
                rickshaws = rickshaw_counts.get(edge_tup, 0)
                is_blocked = self.road_blockages.get(edge_tup, False)
                
                if vehicle_type in ["ambulance", "vip"]:
                    # Emergency / VIP vehicles can lane-split and bypass standard jams
                    weights[edge_tup] = edge.congestion_cost + (count * 0.4) + (is_blocked * 2.0)
                else:
                    # Standard vehicles take full congestion penalty, slow rickshaws, blockages & emergency avoidance
                    block_penalty = 50.0 if is_blocked else 0.0
                    emergency_avoid_penalty = 25.0 if edge_tup in emergency_edges else 0.0
                    weights[edge_tup] = (
                        edge.congestion_cost 
                        + (count * 4.0) 
                        + (frust * 0.6) 
                        + (rickshaws * 2.5) 
                        + block_penalty 
                        + emergency_avoid_penalty
                    )
        return weights

    def get_path(self, start: str, end: str, algorithm: str, vehicle_type: str = "standard") -> List[str]:
        if algorithm == "ai_hybrid":
            weights = self.get_congestion_weights(vehicle_type)
            return self.graph.ai_hybrid_shortest_path(start, end, weights)
        elif algorithm == "congestion_aware":
            weights = self.get_congestion_weights(vehicle_type)
            return self.graph.congestion_aware_shortest_path(start, end, weights)
        elif algorithm == "astar":
            return self.graph.astar_shortest_path(start, end)
        else:
            return self.graph.dijkstra_shortest_path(start, end)

    def add_vehicle(self, id: str, start: str, end: str, type: str, algorithm: str = "dijkstra") -> bool:
        """Add a vehicle. Returns False if the id is taken or there is no route."""
        if id in self.vehicles:
            return False
        path = self.get_path(start, end, algorithm, type)
        if path and len(path) > 1:
            v = Vehicle(id, path, type, algorithm)
            v.cached_edge_len = self.get_edge_length(v.current_u, v.current_v)
            self.vehicles[id] = v
            return True
        return False

    def step(self, dt: float):
        self.time += dt
        
        # Reset Lights Queues
        for tl in self.traffic_lights.values():
            tl.emergency_queue = {}
            
        counts = {tid: {} for tid in self.traffic_lights}
        frustrations = {tid: {} for tid in self.traffic_lights}
        
        active_vehicles = [v for v in self.vehicles.values() if v.status != "arrived"]
        
        # 1. Update status and waiting timers for each vehicle based on pre-step states
        for v in active_vehicles:
            dist_remaining = v.cached_edge_len - v.position_on_edge
            is_at_intersection = dist_remaining < 15.0
            should_wait = False
            
            if is_at_intersection:
                tl = self.traffic_lights.get(v.current_v)
                if tl:
                    state = tl.states.get(v.current_u)
                    if state == "RED":
                        should_wait = True
                    elif state == "YELLOW":
                        if v.vehicle_type != "ambulance":
                            should_wait = True
            
            if should_wait:
                v.status = "waiting"
                v.wait_time += dt
                # Non-linear frustration growth for Pakistani impatiency model
                if v.wait_time <= 15.0:
                    v.frustration = v.wait_time
                else:
                    v.frustration = 15.0 + ((v.wait_time - 15.0) ** 1.5)
                v.cumulative_wait_time += dt
            else:
                v.status = "moving"
                v.wait_time = 0.0
                # Slowly decay frustration when moving rather than instant reset to feel more realistic
                v.frustration = max(0.0, v.frustration - dt * 2.0)
        
        # 2. Update Dynamic Road Blockages based on driver frustration levels
        road_frustrations = {}
        road_counts = {}
        for v in active_vehicles:
            if v.current_u and v.current_v:
                edge = (v.current_u, v.current_v)
                if v.status == "waiting":
                    road_frustrations[edge] = road_frustrations.get(edge, 0.0) + v.wait_time
                    road_counts[edge] = road_counts.get(edge, 0) + 1
                    
        # Apply blockage triggers (Impatience causing gridlocks)
        # Blockage persists if frustration remains high; clears when frustration drops
        for edge, total_frust in road_frustrations.items():
            count = road_counts[edge]
            avg_wait = total_frust / count
            if avg_wait > 25.0:
                self.road_blockages[edge] = True
            elif avg_wait < 10.0:
                self.road_blockages[edge] = False

        # Clear blockages on roads that have no waiting vehicles anymore
        for edge in list(self.road_blockages.keys()):
            if edge not in road_frustrations:
                self.road_blockages[edge] = False

        # Collect counts, max frustrations and max wait times for traffic lights
        max_wait_times = {tid: {} for tid in self.traffic_lights}
        for v in active_vehicles:
            target_id = v.current_v
            u = v.current_u
            
            if target_id and target_id in counts:
                if u not in counts[target_id]:
                    counts[target_id][u] = 0
                    frustrations[target_id][u] = 0.0
                    max_wait_times[target_id][u] = 0.0
                counts[target_id][u] += 1
                if v.status == "waiting":
                    frustrations[target_id][u] = max(frustrations[target_id][u], v.frustration)
                    max_wait_times[target_id][u] = max(max_wait_times[target_id][u], v.wait_time)
            
            # Emergency/VIP override registration
            if v.vehicle_type in ["ambulance", "vip"] and target_id:
                dist_to_target = v.cached_edge_len - v.position_on_edge
                if target_id in self.traffic_lights:
                    self.traffic_lights[target_id].request_priority(u, v.vehicle_type, dist_to_target)

                # Also warn the next intersection on the route (green wave).
                if v.current_edge_idx + 2 < len(v.path):
                    target_next = v.path[v.current_edge_idx + 2]
                    if target_next in self.traffic_lights:
                        total_dist = dist_to_target + self.get_edge_length(target_id, target_next)
                        self.traffic_lights[target_next].request_priority(target_id, v.vehicle_type, total_dist)

        # 3. Step Lights
        for tid, tl in self.traffic_lights.items():
            tl.step(dt, counts.get(tid, {}), frustrations.get(tid, {}), max_wait_times.get(tid, {}))
            
        # 4. Move Vehicles and handle edge transition / re-routing
        for v in active_vehicles:
            # Recheck movement eligibility based on post-step traffic light states
            should_move = True
            dist_remaining = v.cached_edge_len - v.position_on_edge
            
            if dist_remaining < 15.0:
                tl = self.traffic_lights.get(v.current_v)
                if tl:
                    state = tl.states.get(v.current_u)
                    if state == "RED":
                        should_move = False
                    elif state == "YELLOW":
                        if v.vehicle_type != "ambulance":
                            should_move = False

            if should_move:
                v.status = "moving"
                # Squeeze speed factor if the road is blocked
                speed_factor = 1.0
                if self.road_blockages.get((v.current_u, v.current_v), False) and v.vehicle_type not in ["ambulance", "vip"]:
                    speed_factor = 0.25 # 75% speed reduction due to gridlock
                v.position_on_edge += v.speed * speed_factor * dt
            else:
                v.status = "waiting"
            
            if v.position_on_edge >= v.cached_edge_len:
                if v.current_edge_idx + 1 == len(v.path) - 1:
                     v.status = "arrived"
                     v.wait_time = 0.0
                     v.frustration = 0.0
                     self.completed_vehicles += 1
                     self.completed_wait_time += v.cumulative_wait_time
                     del self.vehicles[v.id]  # keeps memory flat on long runs
                     continue
                
                # Dynamic Re-routing (using vehicle type specific costs)
                start_node = v.current_v
                end_node = v.path[-1]
                new_path = self.get_path(start_node, end_node, v.routing_algorithm, v.vehicle_type)
                if new_path and len(new_path) > 1:
                    v.path = v.path[:v.current_edge_idx + 2] + new_path[1:]
                
                v.current_edge_idx += 1
                v.position_on_edge = 0.0
                v.current_u = v.path[v.current_edge_idx]
                v.current_v = v.path[v.current_edge_idx + 1]
                v.cached_edge_len = self.get_edge_length(v.current_u, v.current_v)
                v.wait_time = 0.0
                v.frustration = 0.0

    def get_state(self):
        active = [v for v in self.vehicles.values() if v.status != "arrived"]
        active_count = len(active)
        congestion_metric = min((active_count / 1500.0) * 100, 100.0)
        
        # Calculate new stats
        max_wait_time = max([v.wait_time for v in active], default=0.0)
        frustrated_count = sum(1 for v in active if v.wait_time > 5.0)
        
        return {
            "time": self.time,
            "stats": {
                "active_vehicles": active_count,
                "congestion_level": congestion_metric,
                "max_wait_time": max_wait_time,
                "frustrated_count": frustrated_count,
                "completed_vehicles": self.completed_vehicles,
                "average_wait_time": self.completed_wait_time / self.completed_vehicles if self.completed_vehicles else 0.0
            },
            "vehicles": [
                self.get_vehicle_state(v) for v in active
            ],
            "lights": [
                {"id": k, "states": l.states} for k, l in self.traffic_lights.items()
            ]
        }

    def get_vehicle_state(self, v: Vehicle):
        x, y = 0.0, 0.0
        n1 = self.graph.nodes[v.current_u]
        n2 = self.graph.nodes[v.current_v]
        
        total_dist = v.cached_edge_len
        ratio = 0.0
        if total_dist > 0:
            ratio = v.position_on_edge / total_dist
            if ratio > 1.0: ratio = 1.0
            x = n1.x + (n2.x - n1.x) * ratio
            y = n1.y + (n2.y - n1.y) * ratio
        else:
            x, y = n1.x, n1.y
            
        if v.lane_offset != 0:
             dx = n2.x - n1.x
             dy = n2.y - n1.y
             mag = math.sqrt(dx*dx + dy*dy)
             if mag > 0:
                 perp_x = -dy / mag
                 perp_y = dx / mag
                 x += perp_x * v.lane_offset
                 y += perp_y * v.lane_offset

        return {
            "id": v.id,
            "x": x,
            "y": y,
            "type": v.vehicle_type,
            "status": v.status,
            "u": v.current_u,
            "v": v.current_v,
            "path": v.path,
            "algorithm": v.routing_algorithm,
            "wait_time": v.wait_time,
            "cumulative_wait_time": v.cumulative_wait_time,
            "patient_severity": v.patient_severity
        }
