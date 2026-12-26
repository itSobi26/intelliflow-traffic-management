
import heapq
import math
from typing import List, Dict, Tuple

METERS_PER_UNIT = 15.0      # one map unit in metres
FREE_FLOW_SPEED = 60 / 3.6  # m/s, used to turn distance into travel time

class Node:
    """Represents an intersection."""
    def __init__(self, id: str, x: float, y: float):
        self.id = id
        self.x = x
        self.y = y
        self.connections = [] # Adjacency list: (neighbor data)

class Edge:
    """Represents a road between intersections."""
    def __init__(self, u: str, v: str, capacity: int = 10):
        self.u = u
        self.v = v
        self.capacity = capacity
        # Travel time in seconds. add_edge sets the free-flow value.
        self.congestion_cost = 1.0

class Graph:
    """
    Weighted Graph implementation with Adjacency Lists.
    Supports Dijkstra's Pathfinding.
    """
    def __init__(self):
        self.nodes: Dict[str, Node] = {}
        self.edges: Dict[str, List[Edge]] = {}

    def add_node(self, id: str, x: float, y: float):
        if id not in self.nodes:
            self.nodes[id] = Node(id, x, y)
            self.edges[id] = []

    def add_edge(self, u: str, v: str, capacity: int = 10):
        if u in self.nodes and v in self.nodes:
            edge = Edge(u, v, capacity)
            edge.congestion_cost = self.free_flow_time(u, v)
            self.edges[u].append(edge)
            # Directed graph? Roads are usually two way but modeled as separate directed edges.
            # Assuming one way for simplicity unless added twice.
    
    def free_flow_time(self, u: str, v: str) -> float:
        """Straight-line travel time in seconds with no traffic."""
        a, b = self.nodes[u], self.nodes[v]
        return math.hypot(a.x - b.x, a.y - b.y) * METERS_PER_UNIT / FREE_FLOW_SPEED

    def heuristic(self, node_id: str, end_node: str) -> float:
        """A* estimate in the same unit as edge costs (seconds).

        It never exceeds the real cost, so A* returns an optimal path. The tiny
        factor guards against floating-point rounding.
        """
        return self.free_flow_time(node_id, end_node) * (1 - 1e-9)

    def update_congestion(self, u: str, v: str, cost: float):
        """Update the cost of an edge based on real-time data."""
        if u in self.edges:
            for edge in self.edges[u]:
                if edge.v == v:
                    # Below free flow, the A* heuristic would overestimate.
                    edge.congestion_cost = max(cost, self.free_flow_time(u, v))
                    break

    def get_neighbors(self, node_id: str) -> List[Tuple[str, float]]:
        """Return list of (neighbor_id, cost)."""
        if node_id not in self.edges:
            return []
        return [(edge.v, edge.congestion_cost) for edge in self.edges[node_id]]

    def dijkstra_shortest_path(self, start_node: str, end_node: str) -> List[str]:
        """
        Dijkstra's Pathfinding Algorithm using Priority Queue.
        Returns the optimal path as a list of node IDs.
        """
        if start_node not in self.nodes or end_node not in self.nodes:
            return []
        
        # Priority Queue: (cost, node_id)
        pq = [(0.0, start_node)]
        
        # Distances map
        distances = {node: float('inf') for node in self.nodes}
        distances[start_node] = 0.0
        
        # Previous map for path reconstruction
        previous = {node: None for node in self.nodes}
        
        while pq:
            current_cost, current_node = heapq.heappop(pq)
            
            if current_node == end_node:
                break
            
            if current_cost > distances[current_node]:
                continue
            
            for neighbor, weight in self.get_neighbors(current_node):
                distance = current_cost + weight
                
                if distance < distances[neighbor]:
                    distances[neighbor] = distance
                    previous[neighbor] = current_node
                    heapq.heappush(pq, (distance, neighbor))
        
        # Reconstruct path
        path = []
        current = end_node
        if previous[current] is None and current != start_node:
             return [] # No path found
             
        while current is not None:
            path.append(current)
            current = previous[current]
        
        return path[::-1] # Reverse list

    def astar_shortest_path(self, start_node: str, end_node: str) -> List[str]:
        """
        A* Search Algorithm using Priority Queue and Euclidean Distance Heuristic.
        Returns the optimal path as a list of node IDs.
        """
        if start_node not in self.nodes or end_node not in self.nodes:
            return []
        
        # Priority Queue: (f_score, current_node)
        g_scores = {node: float('inf') for node in self.nodes}
        g_scores[start_node] = 0.0
        
        heuristic = lambda node_id: self.heuristic(node_id, end_node)
            
        pq = [(heuristic(start_node), start_node)]
        previous = {node: None for node in self.nodes}
        
        while pq:
            current_f, current_node = heapq.heappop(pq)
            
            if current_node == end_node:
                break
                
            if current_node not in self.edges:
                continue
                
            for edge in self.edges[current_node]:
                neighbor = edge.v
                tentative_g = g_scores[current_node] + edge.congestion_cost
                
                if tentative_g < g_scores[neighbor]:
                    g_scores[neighbor] = tentative_g
                    previous[neighbor] = current_node
                    f_score = tentative_g + heuristic(neighbor)
                    heapq.heappush(pq, (f_score, neighbor))
                    
        # Reconstruct path
        path = []
        current = end_node
        if previous[current] is None and current != start_node:
             return [] # No path found
             
        while current is not None:
            path.append(current)
            current = previous[current]
        
        return path[::-1]

    def congestion_aware_shortest_path(self, start_node: str, end_node: str, congestion_weights: Dict[Tuple[str, str], float]) -> List[str]:
        """
        Dijkstra variant that considers dynamic edge congestion.
        congestion_weights maps (u, v) -> total edge cost in seconds.
        """
        if start_node not in self.nodes or end_node not in self.nodes:
            return []
        
        pq = [(0.0, start_node)]
        distances = {node: float('inf') for node in self.nodes}
        distances[start_node] = 0.0
        previous = {node: None for node in self.nodes}
        
        while pq:
            current_cost, current_node = heapq.heappop(pq)
            
            if current_node == end_node:
                break
            
            if current_cost > distances[current_node]:
                continue
                
            if current_node not in self.edges:
                continue
                
            for edge in self.edges[current_node]:
                neighbor = edge.v
                weight = congestion_weights.get((current_node, neighbor), edge.congestion_cost)
                
                distance = current_cost + weight
                if distance < distances[neighbor]:
                    distances[neighbor] = distance
                    previous[neighbor] = current_node
                    heapq.heappush(pq, (distance, neighbor))
                    
        path = []
        current = end_node
        if previous[current] is None and current != start_node:
             return []
             
        while current is not None:
            path.append(current)
            current = previous[current]
        
        return path[::-1]

    def ai_hybrid_shortest_path(self, start_node: str, end_node: str, edge_costs: Dict[Tuple[str, str], float]) -> List[str]:
        """
        Congestion-aware A* (called "ai_hybrid" in the API; no trained model).
        Combines A* heuristic (Euclidean distance to target) with Dijkstra's structure.
        Uses dynamic edge costs (weights) passed from the simulation which capture
        distance, real-time congestion, vehicle frustration, and slow vehicle delays.
        """
        if start_node not in self.nodes or end_node not in self.nodes:
            return []
            
        g_scores = {node: float('inf') for node in self.nodes}
        g_scores[start_node] = 0.0
        
        heuristic = lambda node_id: self.heuristic(node_id, end_node)
            
        pq = [(heuristic(start_node), start_node)]
        previous = {node: None for node in self.nodes}
        
        while pq:
            current_f, current_node = heapq.heappop(pq)
            
            if current_node == end_node:
                break
                
            if current_node not in self.edges:
                continue
                
            for edge in self.edges[current_node]:
                neighbor = edge.v
                cost = edge_costs.get((current_node, neighbor), edge.congestion_cost)
                tentative_g = g_scores[current_node] + cost
                
                if tentative_g < g_scores[neighbor]:
                    g_scores[neighbor] = tentative_g
                    previous[neighbor] = current_node
                    f_score = tentative_g + heuristic(neighbor)
                    heapq.heappush(pq, (f_score, neighbor))
                    
        # Reconstruct path
        path = []
        current = end_node
        if previous[current] is None and current != start_node:
             return [] # No path found
             
        while current is not None:
            path.append(current)
            current = previous[current]
        
        return path[::-1]
