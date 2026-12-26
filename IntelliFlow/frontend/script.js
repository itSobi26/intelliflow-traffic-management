const canvas = document.getElementById('simulation-canvas');
const ctx = canvas.getContext('2d');

let mapData = { nodes: [], edges: [] };
let simulationState = { vehicles: [], lights: [], stats: { active_vehicles: 0, congestion_level: 0 }, config: {} };
let scale = 1.0;
let offsetX = 50;
let offsetY = 50;
const LANE_OFFSET = 6; // Pixel offset for lanes from center

// Selection points
let selectedStartNode = null;
let selectedEndNode = null;

// Elements
const timeEl = document.getElementById('stat-time');
const vehicleCountEl = document.getElementById('stat-vehicles');
const maxWaitEl = document.getElementById('stat-max-wait');
const frustratedEl = document.getElementById('stat-frustrated');
const emergencyEl = document.getElementById('stat-emergency');
const congestionEl = document.getElementById('stat-congestion');
const congestionBar = document.getElementById('congestion-bar');

const selectStartEl = document.getElementById('select-start');
const selectEndEl = document.getElementById('select-end');
const customSpawnBtn = document.getElementById('custom-spawn-btn');
const clearSelectionBtn = document.getElementById('clear-selection-btn');

const presetSelect = document.getElementById('preset-select');
const algorithmSelect = document.getElementById('algorithm-select');
const playPauseBtn = document.getElementById('play-pause-btn');
const speedSelect = document.getElementById('speed-select');

// Sends a change to the server with the admin key. The key is asked for once and
// kept only for this browser tab.
function savedKey() {
    try { return sessionStorage.getItem('intelliflow-key') || ''; } catch (e) { return ''; }
}

async function apiPost(path, body) {
    let key = savedKey();
    for (let attempt = 0; attempt < 2; attempt++) {
        const res = await fetch(path, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', 'X-API-Key': key },
            body: body ? JSON.stringify(body) : undefined
        });
        if (res.status !== 401) {
            if (res.ok) {
                try { sessionStorage.setItem('intelliflow-key', key); } catch (e) { /* not kept */ }
            } else {
                console.error(path, res.status, await res.text());
            }
            return res.ok;
        }
        if (attempt === 0) {
            // Header values must be plain ASCII, or fetch throws.
            key = (window.prompt('Admin key (shown in the server log):') || '').replace(/[^\x21-\x7E]/g, '');
            if (!key) return false;
        }
    }
    window.alert('Wrong admin key.');
    return false;
}

async function init() {
    resizeCanvas();
    window.addEventListener('resize', resizeCanvas);

    // Click handler for node selection
    canvas.addEventListener('click', handleCanvasClick);

    // Fetch Map and Config initially
    await loadMap();
    
    // Loop
    setInterval(update, 100);
}

function resizeCanvas() {
    const parent = canvas.parentElement;
    const computedStyle = window.getComputedStyle(parent);
    const paddingLeft = parseFloat(computedStyle.paddingLeft) || 0;
    const paddingRight = parseFloat(computedStyle.paddingRight) || 0;
    const paddingTop = parseFloat(computedStyle.paddingTop) || 0;
    const paddingBottom = parseFloat(computedStyle.paddingBottom) || 0;

    canvas.width = parent.clientWidth - paddingLeft - paddingRight;
    canvas.height = parent.clientHeight - paddingTop - paddingBottom;
    autoScale();
}

async function loadMap() {
    const mapRes = await fetch('/map');
    mapData = await mapRes.json();
    autoScale();
}

function autoScale() {
    if (mapData.nodes.length > 0) {
        const xs = mapData.nodes.map(n => n.x);
        const ys = mapData.nodes.map(n => n.y);
        const minX = Math.min(...xs);
        const maxX = Math.max(...xs);
        const minY = Math.min(...ys);
        const maxY = Math.max(...ys);

        const width = maxX - minX;
        const height = maxY - minY;

        const margin = 80;
        const scaleX = (canvas.width - margin * 2) / (width || 1);
        const scaleY = (canvas.height - margin * 2) / (height || 1);
        scale = Math.min(scaleX, scaleY);

        // Center the graph
        offsetX = canvas.width / 2 - (minX + width / 2) * scale;
        offsetY = canvas.height / 2 - (minY + height / 2) * scale;
    }
}

async function update() {
    try {
        const res = await fetch('/state');
        simulationState = await res.json();
        
        // Update configuration controls in real time if changed from elsewhere
        if (simulationState.config) {
            const cfg = simulationState.config;
            playPauseBtn.innerText = cfg.is_paused ? "▶ Play" : "⏸ Pause";
            playPauseBtn.className = cfg.is_paused ? "btn secondary" : "btn icon-btn";
            speedSelect.value = cfg.speed_multiplier;
            presetSelect.value = cfg.current_preset;
            algorithmSelect.value = cfg.global_routing_algorithm;
        }

        render();
        updateStats();
    } catch (e) {
        console.error("Error fetching state:", e);
    }
}

function handleCanvasClick(event) {
    const rect = canvas.getBoundingClientRect();
    const mx = event.clientX - rect.left;
    const my = event.clientY - rect.top;

    // Find clicked node within threshold
    const clickThreshold = 18;
    let clickedNode = null;

    mapData.nodes.forEach(node => {
        const nx = node.x * scale + offsetX;
        const ny = node.y * scale + offsetY;
        const dist = Math.sqrt((nx - mx) ** 2 + (ny - my) ** 2);
        if (dist <= clickThreshold) {
            clickedNode = node;
        }
    });

    if (clickedNode) {
        if (!selectedStartNode) {
            selectedStartNode = clickedNode;
            selectStartEl.innerText = clickedNode.id;
            selectStartEl.style.color = "#539eff";
            selectStartEl.style.fontWeight = "bold";
        } else if (!selectedEndNode && clickedNode.id !== selectedStartNode.id) {
            selectedEndNode = clickedNode;
            selectEndEl.innerText = clickedNode.id;
            selectEndEl.style.color = "#ff9f43";
            selectEndEl.style.fontWeight = "bold";
            customSpawnBtn.disabled = false;
        } else {
            // Reset and make clicked node the start node
            selectedStartNode = clickedNode;
            selectedEndNode = null;
            selectStartEl.innerText = clickedNode.id;
            selectStartEl.style.color = "#539eff";
            selectEndEl.innerText = "None (Click map)";
            selectEndEl.style.color = "";
            customSpawnBtn.disabled = true;
        }
        render();
    }
}

function render() {
    // Background Grid
    ctx.fillStyle = '#06080b';
    ctx.fillRect(0, 0, canvas.width, canvas.height);

    ctx.strokeStyle = 'rgba(255,255,255,0.015)';
    ctx.lineWidth = 1;
    const gridSize = 40;
    for (let x = 0; x < canvas.width; x += gridSize) {
        ctx.beginPath();
        ctx.moveTo(x, 0);
        ctx.lineTo(x, canvas.height);
        ctx.stroke();
    }
    for (let y = 0; y < canvas.height; y += gridSize) {
        ctx.beginPath();
        ctx.moveTo(0, y);
        ctx.lineTo(canvas.width, y);
        ctx.stroke();
    }

    // Draw Selected Vehicle Paths First (as underlays)
    simulationState.vehicles.forEach(v => {
        if (!v.path || v.path.length <= 1) return;

        ctx.strokeStyle = v.type === 'ambulance' ? 'rgba(59, 130, 246, 0.35)' : 
                          v.type === 'vip' ? 'rgba(255, 215, 0, 0.35)' : 
                          v.type === 'rickshaw' ? 'rgba(16, 185, 129, 0.25)' : 
                          'rgba(78, 204, 163, 0.12)';
        ctx.lineWidth = v.type === 'standard' ? 3 : 5;
        ctx.setLineDash([6, 6]);

        ctx.beginPath();
        v.path.forEach((nodeId, idx) => {
            const node = mapData.nodes.find(n => n.id === nodeId);
            if (node) {
                const nx = node.x * scale + offsetX;
                const ny = node.y * scale + offsetY;
                if (idx === 0) ctx.moveTo(nx, ny);
                else ctx.lineTo(nx, ny);
            }
        });
        ctx.stroke();
        ctx.setLineDash([]);
    });

    // Draw Roads (Edges)
    mapData.edges.forEach(edge => {
        const u = mapData.nodes.find(n => n.id === edge.u);
        const v = mapData.nodes.find(n => n.id === edge.v);

        if (u && v) {
            const uPos = { x: u.x * scale + offsetX, y: u.y * scale + offsetY };
            const vPos = { x: v.x * scale + offsetX, y: v.y * scale + offsetY };

            const off = LANE_OFFSET;
            const dx = vPos.x - uPos.x;
            const dy = vPos.y - uPos.y;
            const len = Math.sqrt(dx * dx + dy * dy);
            const nx = dy / len;
            const ny = -dx / len;

            const startX = uPos.x + nx * off;
            const startY = uPos.y + ny * off;
            const endX = vPos.x + nx * off;
            const endY = vPos.y + ny * off;

            // Check if road is blocked due to Pakistani gridlock
            const isRoadBlocked = simulationState.blockages && simulationState.blockages.some(b => b.u === edge.u && b.v === edge.v);
            if (isRoadBlocked) {
                // Impatient blockage: draw glowing red warning outline underneath road
                ctx.strokeStyle = 'rgba(239, 68, 68, 0.55)';
                ctx.lineWidth = 18;
                ctx.beginPath();
                ctx.moveTo(startX, startY);
                ctx.lineTo(endX, endY);
                ctx.stroke();
            }

            // Base Road Fill
            ctx.strokeStyle = 'rgba(15, 23, 42, 0.6)';
            ctx.lineWidth = 14;
            ctx.beginPath();
            ctx.moveTo(startX, startY);
            ctx.lineTo(endX, endY);
            ctx.stroke();

            // Lane divider
            ctx.strokeStyle = '#1e293b';
            ctx.lineWidth = 4;
            ctx.beginPath();
            ctx.moveTo(startX, startY);
            ctx.lineTo(endX, endY);
            ctx.stroke();

            // Flow Direction Indicator
            const arrowSize = 5;
            const midX = (startX + endX) / 2;
            const midY = (startY + endY) / 2;
            const angle = Math.atan2(dy, dx);
            ctx.fillStyle = '#475569';
            ctx.beginPath();
            ctx.moveTo(midX + Math.cos(angle) * arrowSize, midY + Math.sin(angle) * arrowSize);
            ctx.lineTo(midX + Math.cos(angle + 2.5) * arrowSize, midY + Math.sin(angle + 2.5) * arrowSize);
            ctx.lineTo(midX + Math.cos(angle - 2.5) * arrowSize, midY + Math.sin(angle - 2.5) * arrowSize);
            ctx.fill();
        }
    });

    // Draw Intersections
    mapData.nodes.forEach(node => {
        const x = node.x * scale + offsetX;
        const y = node.y * scale + offsetY;

        // Visual selection indicator
        const isStart = selectedStartNode && selectedStartNode.id === node.id;
        const isEnd = selectedEndNode && selectedEndNode.id === node.id;

        if (isStart || isEnd) {
            ctx.fillStyle = isStart ? 'rgba(83, 158, 255, 0.2)' : 'rgba(255, 159, 67, 0.2)';
            ctx.beginPath();
            ctx.arc(x, y, 22, 0, Math.PI * 2);
            ctx.fill();
            ctx.strokeStyle = isStart ? '#539eff' : '#ff9f43';
            ctx.lineWidth = 2;
            ctx.stroke();
        }

        ctx.fillStyle = '#0f172a';
        ctx.beginPath();
        ctx.arc(x, y, 10, 0, Math.PI * 2);
        ctx.fill();
        ctx.strokeStyle = isStart ? '#539eff' : isEnd ? '#ff9f43' : '#334155';
        ctx.lineWidth = isStart || isEnd ? 2 : 1.5;
        ctx.stroke();

        // Node ID label
        ctx.fillStyle = '#94a3b8';
        ctx.font = '9px JetBrains Mono';
        ctx.textAlign = 'center';
        ctx.fillText(node.id, x, y - 14);
    });

    // Draw Lights
    simulationState.lights.forEach(light => {
        const node = mapData.nodes.find(n => n.id === light.id);
        if (!node) return;

        const nodePos = { x: node.x * scale + offsetX, y: node.y * scale + offsetY };

        if (light.states) {
            Object.entries(light.states).forEach(([incomingId, state]) => {
                const incomingNode = mapData.nodes.find(n => n.id === incomingId);
                if (incomingNode) {
                    const incPos = { x: incomingNode.x * scale + offsetX, y: incomingNode.y * scale + offsetY };

                    const dx = nodePos.x - incPos.x;
                    const dy = nodePos.y - incPos.y;
                    const len = Math.sqrt(dx * dx + dy * dy);

                    if (len > 0) {
                        const nx = dy / len;
                        const ny = -dx / len;

                        const backOff = 20;
                        const laneOff = LANE_OFFSET + 4;

                        const lx = nodePos.x - (dx / len) * backOff + nx * laneOff;
                        const ly = nodePos.y - (dy / len) * backOff + ny * laneOff;

                        // Light Backing
                        ctx.fillStyle = '#020617';
                        ctx.beginPath();
                        ctx.arc(lx, ly, 5, 0, Math.PI * 2);
                        ctx.fill();
                        ctx.strokeStyle = '#1e293b';
                        ctx.lineWidth = 1;
                        ctx.stroke();

                        // Inner Colored Light
                        ctx.fillStyle = mapLightColor(state);
                        
                        if (state === 'GREEN') {
                            ctx.shadowBlur = 8;
                            ctx.shadowColor = '#4ecca3';
                        } else if (state === 'RED') {
                            ctx.shadowBlur = 6;
                            ctx.shadowColor = '#ff5252';
                        }

                        ctx.beginPath();
                        ctx.arc(lx, ly, 2.5, 0, Math.PI * 2);
                        ctx.fill();
                        ctx.shadowBlur = 0; // reset
                    }
                }
            });
        }
    });

    // Draw Vehicles
    simulationState.vehicles.forEach(v => {
        const u = mapData.nodes.find(n => n.id === v.u);
        const w = mapData.nodes.find(n => n.id === v.v);

        let vx = v.x * scale + offsetX;
        let vy = v.y * scale + offsetY;

        if (u && w) {
            const uPos = { x: u.x * scale + offsetX, y: u.y * scale + offsetY };
            const wPos = { x: w.x * scale + offsetX, y: w.y * scale + offsetY };

            const dx = wPos.x - uPos.x;
            const dy = wPos.y - uPos.y;
            const len = Math.sqrt(dx * dx + dy * dy);
            const nx = dy / len;
            const ny = -dx / len;

            vx += nx * LANE_OFFSET;
            vy += ny * LANE_OFFSET;
        }

        const wait = v.wait_time || 0;

        // Vehicle glow
        ctx.fillStyle = v.type === 'ambulance' ? 'rgba(59, 130, 246, 0.45)' : 
                        v.type === 'vip' ? 'rgba(255, 215, 0, 0.45)' :
                        v.type === 'rickshaw' ? 'rgba(16, 185, 129, 0.35)' :
                        (wait > 18.0 ? 'rgba(255, 82, 82, 0.5)' :
                         wait > 10.0 ? 'rgba(255, 159, 67, 0.45)' :
                         wait > 5.0 ? 'rgba(255, 215, 0, 0.4)' : 'rgba(78, 204, 163, 0.25)');
        
        ctx.beginPath();
        // Emergency flashing pulse size
        let pulseSize = 9;
        if (v.type === 'ambulance') {
            pulseSize = 9 + Math.sin(Date.now() / 80) * 3;
        } else if (v.type === 'vip') {
            pulseSize = 8 + Math.sin(Date.now() / 150) * 1.5;
        } else if (v.type === 'rickshaw') {
            pulseSize = 7.5 + Math.sin(Date.now() / 200) * 1.0;
        }
        ctx.arc(vx, vy, pulseSize, 0, Math.PI * 2);
        ctx.fill();

        // Vehicle core
        ctx.fillStyle = getVehicleColor(v);
        
        ctx.beginPath();
        ctx.arc(vx, vy, 4.5, 0, Math.PI * 2);
        ctx.fill();

        // Small design lines inside vehicle dots
        if (v.type === 'ambulance') {
            ctx.fillStyle = '#ff5252';
            ctx.fillRect(vx - 1, vy - 2.5, 2, 5);
            ctx.fillRect(vx - 2.5, vy - 1, 5, 2);
            
            // Draw patient condition and speed status above ambulance
            ctx.fillStyle = '#ffffff';
            ctx.font = 'bold 8px sans-serif';
            ctx.textAlign = 'center';
            let label = '🟢 Stable (30 km/h)';
            if (v.patient_severity === 'critical') label = '🔴 CRITICAL (90 km/h)';
            else if (v.patient_severity === 'moderate') label = '🟡 Moderate (50 km/h)';
            ctx.fillText(label, vx, vy - 10);
        } else if (v.type === 'vip') {
            ctx.fillStyle = '#000000';
            ctx.font = 'bold 7px sans-serif';
            ctx.textAlign = 'center';
            ctx.textBaseline = 'middle';
            ctx.fillText('★', vx, vy);
        } else if (v.type === 'rickshaw') {
            ctx.fillStyle = '#000000';
            ctx.font = '6px sans-serif';
            ctx.textAlign = 'center';
            ctx.textBaseline = 'middle';
            ctx.fillText('🛺', vx, vy);
        }

        // Draw frustration indicators
        if ((v.type === 'standard' || v.type === 'rickshaw') && wait > 5.0) {
            ctx.fillStyle = '#ffffff';
            ctx.font = '10px sans-serif';
            ctx.textAlign = 'center';
            const emoji = wait > 18.0 ? '😫' : '⏳';
            ctx.fillText(emoji, vx, vy - 9);
        }
    });
}

function mapLightColor(state) {
    if (state === 'RED') return '#ff5252';
    if (state === 'GREEN') return '#4ecca3';
    if (state === 'YELLOW') return '#ffd700';
    return '#475569';
}

function getVehicleColor(v) {
    if (v.type === 'ambulance') {
        // Flash blue/red siren lights for ambulance
        return Math.floor(Date.now() / 150) % 2 === 0 ? '#3b82f6' : '#ef4444';
    }
    if (v.type === 'vip') return '#ffd700';
    if (v.type === 'rickshaw') return '#10b981'; // Cab green for rickshaws
    
    const wait = v.wait_time || 0;
    if (wait <= 0.5) return '#4ecca3'; // Normal green
    if (wait < 5.0) return '#a2e2b9'; // Light green-yellow
    if (wait < 10.0) return '#ffd700'; // Yellow
    if (wait < 18.0) return '#ff9f43'; // Orange
    return '#ff5252'; // Frustrated Red!
}

function updateStats() {
    timeEl.innerText = (simulationState.time || 0).toFixed(1) + 's';

    let count = 0;
    let congestion = 0;
    let maxWait = 0.0;
    let frustratedCount = 0;

    if (simulationState.stats) {
        count = simulationState.stats.active_vehicles;
        congestion = simulationState.stats.congestion_level;
        maxWait = simulationState.stats.max_wait_time || 0.0;
        frustratedCount = simulationState.stats.frustrated_count || 0;
    } else {
        count = simulationState.vehicles.length;
    }

    vehicleCountEl.innerText = count;

    // Update Max Driver Wait
    if (maxWaitEl) {
        maxWaitEl.innerText = maxWait.toFixed(1) + 's';
        if (maxWait > 15.0) {
            maxWaitEl.className = "value mono text-red";
        } else if (maxWait > 5.0) {
            maxWaitEl.className = "value mono text-yellow";
        } else {
            maxWaitEl.className = "value mono text-green";
        }
    }

    // Update Frustrated Drivers Count
    if (frustratedEl) {
        frustratedEl.innerText = frustratedCount;
        if (frustratedCount > 0) {
            frustratedEl.className = "value mono status-on";
        } else {
            frustratedEl.className = "value mono status-off";
        }
    }

    // Check emergency vehicle activity
    const hasEmergency = simulationState.vehicles.some(v => v.type === 'ambulance' || v.type === 'vip');
    if (hasEmergency) {
        emergencyEl.innerText = "ACTIVE";
        emergencyEl.className = "value status-on";
    } else {
        emergencyEl.innerText = "Inactive";
        emergencyEl.className = "value status-off";
    }

    // Congestion indicator text & color
    let label = "Low";
    let textClass = "text-green";
    
    if (congestion > 30) { label = "Moderate"; textClass = "text-yellow"; }
    if (congestion > 65) { label = "High"; textClass = "text-red"; }
    if (congestion > 85) { label = "Critical"; textClass = "text-red"; }

    congestionEl.innerText = `${label} (${Math.round(congestion)}%)`;
    congestionEl.className = `value ${textClass}`;

    // Fill congestion progress bar
    congestionBar.style.width = `${congestion}%`;
    if (congestion > 65) {
        congestionBar.style.backgroundColor = '#ff5252';
    } else if (congestion > 30) {
        congestionBar.style.backgroundColor = '#ffd700';
    } else {
        congestionBar.style.backgroundColor = '#4ecca3';
    }
}

// Config modifiers
async function updateConfig(configObj) {
    return apiPost('/config', configObj);
}

// Core Simulation Controls
playPauseBtn.addEventListener('click', async () => {
    const nextPaused = playPauseBtn.innerText.includes("Pause") ? true : false;
    await updateConfig({ is_paused: nextPaused });
});

speedSelect.addEventListener('change', async () => {
    await updateConfig({ speed_multiplier: parseFloat(speedSelect.value) });
});

presetSelect.addEventListener('change', async () => {
    const selectedPreset = presetSelect.value;
    await updateConfig({ current_preset: selectedPreset });
    
    // Clear selections on map change
    clearPoints();
    
    // Fetch new map details
    await loadMap();
});

algorithmSelect.addEventListener('change', async () => {
    await updateConfig({ global_routing_algorithm: algorithmSelect.value });
});

// Spawn Buttons
document.getElementById('spawn-single-btn').addEventListener('click', async () => {
    await apiPost('/spawn_random_vehicle');
});

document.getElementById('spawn-btn').addEventListener('click', async () => {
    const count = document.getElementById('spawn-count').value;
    await apiPost(`/spawn_batch?count=${count}`);
});

document.getElementById('emergency-btn').addEventListener('click', async () => {
    await apiPost('/spawn_emergency_vehicle');
});

document.getElementById('convoy-btn').addEventListener('click', async () => {
    await apiPost('/spawn_vip_convoy');
});

document.getElementById('reset-btn').addEventListener('click', async () => {
    await apiPost('/reset');
    // Reset points
    clearPoints();
    await loadMap();
});

// Custom Planner Actions
function clearPoints() {
    selectedStartNode = null;
    selectedEndNode = null;
    selectStartEl.innerText = "None (Click map)";
    selectStartEl.style.color = "";
    selectStartEl.style.fontWeight = "";
    selectEndEl.innerText = "None (Click map)";
    selectEndEl.style.color = "";
    selectEndEl.style.fontWeight = "";
    customSpawnBtn.disabled = true;
    render();
}

clearSelectionBtn.addEventListener('click', clearPoints);

customSpawnBtn.addEventListener('click', async () => {
    if (!selectedStartNode || !selectedEndNode) return;

    const vId = "custom_" + Date.now() + "_" + Math.floor(Math.random() * 100);
    const vType = document.getElementById('custom-vehicle-type').value;
    const vAlgo = document.getElementById('custom-vehicle-algorithm').value;

    await apiPost('/add_vehicle', {
        id: vId,
        start_node: selectedStartNode.id,
        destination_node: selectedEndNode.id,
        vehicle_type: vType,
        algorithm: vAlgo
    });

    clearPoints();
});

init();
