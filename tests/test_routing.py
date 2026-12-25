import random

import pytest

from graph import Graph


def grid():
    g = Graph()
    for x in range(4):
        for y in range(3):
            g.add_node(f"{x},{y}", x * 100.0, y * 100.0)
    for x in range(4):
        for y in range(3):
            for a, b in ((x + 1, y), (x, y + 1)):
                if a < 4 and b < 3:
                    g.add_edge(f"{x},{y}", f"{a},{b}")
                    g.add_edge(f"{a},{b}", f"{x},{y}")
    return g


def cost(path, weights):
    return sum(weights[e] for e in zip(path, path[1:]))


def test_hybrid_route_is_as_good_as_dijkstra_under_congestion():
    rng = random.Random(1)
    g = grid()
    for _ in range(1000):
        w = {(e.u, e.v): e.congestion_cost + 4 * rng.randint(0, 60) for es in g.edges.values() for e in es}
        a, b = rng.sample(list(g.nodes), 2)
        fast = cost(g.ai_hybrid_shortest_path(a, b, w), w)
        assert fast == pytest.approx(cost(g.congestion_aware_shortest_path(a, b, w), w))


def test_route_avoids_a_jammed_road():
    g = grid()
    w = {(e.u, e.v): e.congestion_cost for es in g.edges.values() for e in es}
    w[("1,0", "2,0")] += 1000
    path = g.ai_hybrid_shortest_path("0,0", "3,0", w)
    assert ("1,0", "2,0") not in list(zip(path, path[1:]))


def test_unknown_node_has_no_route():
    g = grid()
    assert g.ai_hybrid_shortest_path("0,0", "nowhere", {}) == []
