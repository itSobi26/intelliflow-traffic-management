# IntelliFlow: AI-Driven Emergency Prioritization & Tactical Traffic Management System

[![Python](https://img.shields.io/badge/Python-3.8%2B-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.100%2B-009688.svg)](https://fastapi.tiangolo.com/)
[![License: All Rights Reserved](https://img.shields.io/badge/License-Proprietary-red.svg)](#license)

An intelligent, real-time urban traffic management solution engineered to modernize municipal transit corridors and eliminate emergency response bottlenecks. By combining **Graph Theory**, **heuristic pathfinding**, and **dynamic signal preemption**, IntelliFlow transforms static, fixed-timer intersections into an adaptive, demand-driven network.

---

## 📌 Problem Overview

Urban metropolitan centers face critical delays in emergency transit due to legacy, static traffic signaling. Standard timer-based traffic lights cannot detect real-time congestion spikes or prioritize vital responder vehicles (ambulances, fire engines, emergency logistics). 

**IntelliFlow** solves this through:
- **Emergency Vehicle Preemption (EVP):** Automatically detects high-priority vehicles and clears travel corridors using dynamic "Green-Wave" signal overrides.
- **Demand-Driven Signal Optimization:** Dynamically adjusts signal timing based on real-time vehicle queue density rather than arbitrary clock cycles.
- **Congestion Mitigation:** Employs graph algorithms to route traffic around bottlenecks and reduce vehicle idling time.

---

## 🚀 Key Features

* **Real-Time Priority Queueing:** Prioritizes transit for emergency services and authorized convoys.
* **Dynamic "Green-Wave" Passage:** Pre-emptively synchronizes consecutive green signals along the emergency vehicle's calculated route.
* **Graph-Theoretic Modeling:** Represents urban intersections as weighted network nodes with dynamic edge costs based on live vehicle density.
* **Interactive Web Simulation Dashboard:** A live visual simulation interface built with HTML5, CSS3, and JavaScript demonstrating real-time traffic flow, signal state changes, and emergency routing.
* **RESTful Simulation Backend:** Built on FastAPI for high-throughput, low-latency state updates.

---

## 🏗️ System Architecture

`
┌────────────────────────────────────────────────────────┐
│                   Web Dashboard                        │
│         (HTML5 / CSS3 / JavaScript Simulation UI)      │
└──────────────────────────▲─────────────────────────────┘
                           │ WebSocket / REST APIs
┌──────────────────────────▼─────────────────────────────┐
│                 FastAPI Backend Engine                 │
│  ┌───────────────────────┬───────────────────────────┐ │
│  │   Weighted Graph      │  Emergency Preemption     │ │
│  │   Dijkstra's Router   │  Signal Controller        │ │
│  └───────────────────────┴───────────────────────────┘ │
│  ┌───────────────────────────────────────────────────┐ │
│  │            Traffic Simulation Loop                │ │
│  └───────────────────────────────────────────────────┘ │
└────────────────────────────────────────────────────────┘
`

1. **Detection & Ingestion:** Simulates vehicle arrivals and tracks priority tags at each junction.
2. **Intelligence Engine:** Computes optimal route costs and overrides signal states dynamically using weighted shortest-path algorithms.
3. **Execution & Visualization:** Visualizes signal phases (Red, Yellow, Green) and vehicle movements across the network in real-time.

---

## 🛠️ Tech Stack

- **Backend:** Python 3.8+, FastAPI, Uvicorn, Pydantic
- **Frontend / Visualization:** Vanilla JavaScript (ES6+), Modern CSS3, HTML5 Canvas / DOM
- **Algorithms & Data Structures:** Weighted Adjacency Lists, Priority Queues (Min-Heaps), Dijkstra's Shortest Path Algorithm

---

## ⚡ Quickstart Guide

### 1. Prerequisites
- Python 3.8 or higher installed on your machine.
- Modern web browser (Chrome, Edge, Firefox).

### 2. Backend Setup
1. Open your terminal and navigate to the backend directory:
   `ash
   cd IntelliFlow/backend
   `
2. Create and activate a virtual environment:
   `ash
   # Windows:
   python -m venv .venv
   .venv\Scripts\activate
   `
3. Install required dependencies:
   `ash
   pip install -r requirements.txt
   `
4. Start the FastAPI server:
   `ash
   uvicorn app:app --reload
   `
   *The API will be live at http://127.0.0.1:8000.*

### 3. Frontend Visualization
1. Open IntelliFlow/frontend/index.html in your web browser (or use VS Code / Antigravity Live Server).
2. Use the interactive controls to simulate vehicle spawns, trigger emergency preemption, and observe real-time signal adjustments.

---

## 📄 License & Attribution

Copyright (c) 2026. All rights reserved.  
This project is made available for evaluation, academic review, and portfolio demonstration purposes. No unauthorized commercial redistribution or uncredited reuse is permitted.
