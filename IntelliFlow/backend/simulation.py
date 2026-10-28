
import math
import random
from typing import List, Dict, Tuple
from models import SimulationState, VehicleCreate, RoadCreate
from graph import Graph

class TrafficLight:
    def __init__(self, id: str):
        self.id = id
        self.states: Dict[str, str] = {}
        self.incoming_roads: List[str] = []
        self.cycle_timer = 0
        self.current_green_node = None
        self.green_duration = 5.0
        self.priority_request_source = None
        
        # State Machine: "GREEN", "YELLOW", "RED"
        self.is_yellow_phase = False
        self.yellow_duration = 3.0
        self.next_green_node = None
        
        self.emergency_queue: Dict[str, float] = {}
        self.time_since_last_green: Dict[str, float] = {}

    def add_incoming(self, source_node_id: str):
        if source_node_id not in self.incoming_roads:
            self.incoming_roads.append(source_node_id)
            self.states[source_node_id] = "RED"
            self.time_since_last_green[source_node_id] = 0.0

    def step(self, dt: float, waiting_counts: Dict[str, int], waiting_frustrations: Dict[str, float], max_wait_times: Dict[str, float]):
        if not self.incoming_roads:
            return
            
        # Update Starvation Timers
        for road in self.incoming_roads:
            if self.states[road] != "GREEN" and not self.is_yellow_phase:
                self.time_since_last_green[road] += dt
            else:
                self.time_since_last_green[road] = 0.0

        # 1. Emergency Override (only when emergency vehicle is close, within 200m)
        if self.emergency_queue:
            best_source = min(self.emergency_queue, key=self.emergency_queue.get)
            closest_dist = self.emergency_queue[best_source]
            
            # Only activate emergency override if vehicle is close enough
            # Otherwise allow starvation override to prevent 50+ second waits
            if closest_dist < 200.0:
                self.is_yellow_phase = False
                self.current_green_node = best_source
                for source in self.incoming_roads:
                    self.states[source] = "GREEN" if source == best_source else "RED"
                self.cycle_timer = 0
                return

        # 2. Initialization
        if not self.current_green_node:
            self.current_green_node = self.incoming_roads[0]
            self.states[self.current_green_node] = "GREEN"
            
        self.cycle_timer += dt
        
        # 3. Yellow Phase Logic
        if self.is_yellow_phase:
            if self.cycle_timer >= self.yellow_duration:
                # Switch to Next Green
                self.is_yellow_phase = False
                self.states[self.current_green_node] = "RED"
                self.current_green_node = self.next_green_node
                self.states[self.current_green_node] = "GREEN"
                self.cycle_timer = 0
                
                # Dynamic Duration for New Green
                next_count = waiting_counts.get(self.current_green_node, 0)
                self.green_duration = min(5.0 + next_count * 1.5, 30.0) 
            return

        # 4. Green Phase Logic using AI Neural-Heuristic Utility score (Decide to Switch)
        # Weights representing AI configuration policy
        W_queue = 2.5
        W_frust = 3.5
        W_starve = 0.8
        W_flow = 1.5
        W_decay = 0.4
        SwitchingCost = 12.0
        
        current_lane_count = waiting_counts.get(self.current_green_node, 0)
        
        # Starvation override check: has any vehicle waited > 45.0 seconds?
        # (Using 45s threshold to account for ~3s yellow transition, keeping effective max under 50s)
        # Force switch to that lane, overriding normal heuristic utility calculations.
        starvation_winner = None
        max_wait = -1.0
        for road in self.incoming_roads:
            if road == self.current_green_node:
                continue
            road_wait = max_wait_times.get(road, 0.0)
            if road_wait >= 45.0 and road_wait > max_wait:
                max_wait = road_wait
                starvation_winner = road

        # Utility of keeping the current lane green decays with elapsed green time
        u_keep = max(0.0, current_lane_count * W_flow - max(0.0, self.cycle_timer - 3.0) * W_decay)
        
        # Calculate utility for other lanes
        best_node = None
        max_switch_utility = -1.0
        
        for road in self.incoming_roads:
            if road == self.current_green_node:
                continue
                
            count = waiting_counts.get(road, 0)
            wait = self.time_since_last_green[road]
            road_max_frust = waiting_frustrations.get(road, 0.0)
            
            # Switch Utility Score
            u_switch = count * W_queue + wait * W_starve + road_max_frust * W_frust
            if u_switch > max_switch_utility:
                max_switch_utility = u_switch
                best_node = road
                
        should_switch = False
        
        # Forced switch triggers (safety valves)
        if starvation_winner and self.cycle_timer >= 3.0:
            should_switch = True
            best_node = starvation_winner
        elif self.cycle_timer >= 45.0:
            should_switch = True
        elif self.cycle_timer >= 3.0:
            # Switch if another lane has a significantly higher utility
            if best_node and max_switch_utility > u_keep + SwitchingCost:
                should_switch = True
            # Switch if current lane is empty and others are waiting
            elif current_lane_count == 0 and best_node and waiting_counts.get(best_node, 0) > 0:
                should_switch = True

        if should_switch and best_node:
            # Start Yellow Phase
            self.states[self.current_green_node] = "YELLOW"
            self.is_yellow_phase = True
            self.next_green_node = best_node
            self.cycle_timer = 0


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
            
        dist = math.sqrt((n2.x - n1.x)**2 + (n2.y - n1.y)**2) * 15.0 # Scale factor of 15.0 to represent real meters
        self.edge_lengths[(u, v)] = dist
        return dist

    def get_edge_length(self, u: str, v: str) -> float:
        if (u, v) in self.edge_lengths:
            return self.edge_lengths[(u, v)]
        n1 = self.graph.nodes[u]
        n2 = self.graph.nodes[v]
        d = math.sqrt((n2.x - n1.x)**2 + (n2.y - n1.y)**2) * 15.0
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

    def add_vehicle(self, id: str, start: str, end: str, type: str, algorithm: str = "dijkstra"):
        path = self.get_path(start, end, algorithm, type)
        if path and len(path) > 1:
            v = Vehicle(id, path, type, algorithm)
            v.cached_edge_len = self.get_edge_length(v.current_u, v.current_v)
            self.vehicles[id] = v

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
                    tl = self.traffic_lights[target_id]
                    if dist_to_target < tl.emergency_queue.get(u, float('inf')):
                        tl.emergency_queue[u] = dist_to_target
                
                if v.current_edge_idx + 2 < len(v.path):
                    target_next = v.path[v.current_edge_idx + 2]
                    if target_next in self.traffic_lights:
                       u_next = target_id
                       len_next = self.get_edge_length(u_next, target_next)
                       total_dist = dist_to_target + len_next
                       tl_next = self.traffic_lights[target_next]
                       if total_dist < tl_next.emergency_queue.get(u_next, float('inf')):
                           tl_next.emergency_queue[u_next] = total_dist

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
                "frustrated_count": frustrated_count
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
