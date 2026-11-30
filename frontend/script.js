const API = "";

let requestChart;
let responseChart;

// Backend addresses
const BACKENDS = [
    "http://10.10.2.11:8080",
    "http://10.10.2.12:8080",
    "http://10.10.2.13:8080"
];


// Initialize charts
function initializeCharts() {

    requestChart = new Chart(
        document.getElementById("requestChart"),
        {
            type: "doughnut",
            data: {
                labels: ["Backend 1", "Backend 2", "Backend 3"],
                datasets: [{
                    data: [0, 0, 0],
                    backgroundColor: [
                        "#38bdf8",
                        "#818cf8",
                        "#22c55e"
                    ],
                    borderWidth: 0
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: true
            }
        }
    );


    responseChart = new Chart(
        document.getElementById("responseChart"),
        {
            type: "bar",
            data: {
                labels: ["Backend 1", "Backend 2", "Backend 3"],
                datasets: [{
                    label: "Response Time (ms)",
                    data: [0, 0, 0],
                    backgroundColor: "#38bdf8",
                    borderRadius: 6
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: true,
                scales: {
                    y: {
                        beginAtZero: true
                    }
                }
            }
        }
    );
}


// Fetch data from API
async function fetchDashboardData() {

    try {

        const [adminResponse, metricsResponse] =
            await Promise.all([
                fetch(`${API}/admin`),
                fetch(`${API}/metrics`)
            ]);

        if (!adminResponse.ok || !metricsResponse.ok) {
            throw new Error("API request failed");
        }

        const admin = await adminResponse.json();
        const metrics = await metricsResponse.json();

        updateDashboard(admin, metrics);

        document.querySelector(
            ".connection-status"
        ).innerHTML =
            '<span class="status-dot"></span> Connected';

    } catch (error) {

        console.error("Dashboard error:", error);

        document.querySelector(
            ".connection-status"
        ).textContent = "Connection Error";
    }
}


// Update dashboard values
function updateDashboard(admin, metrics) {

    document.getElementById("totalRequests").textContent =
        metrics.total_requests.toLocaleString();

    document.getElementById("healthyBackends").textContent =
        `${admin.healthy_backends.length} / 3`;

    const algorithms = {
        round_robin: "Round Robin",
        weighted_round_robin: "Weighted RR",
        least_connections: "Least Connections"
    };

    document.getElementById("currentAlgorithm").textContent =
        algorithms[admin.algorithm] || admin.algorithm;

    document.getElementById("adaptiveStatus").textContent =
        admin.adaptive_enabled ? "Enabled" : "Disabled";

    document.getElementById("algorithm").value =
        admin.algorithm;

    document.getElementById("adaptiveToggle").checked =
        admin.adaptive_enabled;

    updateBackendCards(admin, metrics);
    updateBackendAlert(admin);

    updateCharts(metrics);
}

// Display warnings for unhealthy backends
function updateBackendAlert(admin) {
    const alert = document.getElementById("backendAlert");
    const unhealthy = admin.unhealthy_backends || [];

    if (unhealthy.length > 0) {
        alert.style.display = "block";
        alert.textContent =
            `WARNING: ${unhealthy.length} backend(s) unhealthy: ${unhealthy.join(", ")}`;
    } else {
        alert.style.display = "none";
        alert.textContent = "";
    }
}


// Backend health cards
function updateBackendCards(admin, metrics) {

    const container = document.getElementById("backendList");

    container.innerHTML = "";

    BACKENDS.forEach((backend, index) => {

        const healthy =
            admin.healthy_backends.includes(backend);

        const requests =
            metrics.backend_request_counts[backend] || 0;

        const connections =
            metrics.active_connections[backend] || 0;

        const responseTime =
            (metrics.backend_response_times[backend] || 0) * 1000;
        
        const uptime =
            metrics.backend_uptime[backend]?.uptime_percentage || 0;

        const uptimeSeconds =
            metrics.backend_uptime[backend]?.uptime_seconds || 0;

        const card = document.createElement("div");

        card.className = "backend-card";

        const title = document.createElement("h3");
        title.textContent = `Backend ${index + 1}`;

        const address = document.createElement("p");
        address.textContent = backend;

        const status = document.createElement("p");
        status.className = healthy
            ? "backend-healthy"
            : "backend-unhealthy";

        status.textContent = healthy ? "● Healthy" : "● Unhealthy";

        const requestInfo = document.createElement("p");
        requestInfo.textContent = `Requests: ${requests}`;

        const connectionInfo = document.createElement("p");
        connectionInfo.textContent = `Active Connections: ${connections}`;

        const timeInfo = document.createElement("p");
        timeInfo.textContent =
            `Average Response: ${responseTime.toFixed(2)} ms`;
        
        const uptimeInfo = document.createElement("p");
        uptimeInfo.textContent =
            `Uptime: ${uptime.toFixed(2)}%`;

        const uptimeDurationInfo = document.createElement("p");
        uptimeDurationInfo.textContent =
            `Healthy Time: ${uptimeSeconds.toFixed(2)} seconds`;

        card.append(
            title,
            address,
            status,
            requestInfo,
            connectionInfo,
            timeInfo,
            uptimeInfo,
            uptimeDurationInfo
        );

        container.appendChild(card);
    });
}


// Update charts
function updateCharts(metrics) {

    const counts = BACKENDS.map(
        backend => metrics.backend_request_counts[backend] || 0
    );

    const times = BACKENDS.map(
        backend =>
            (metrics.backend_response_times[backend] || 0) * 1000
    );

    requestChart.data.datasets[0].data = counts;
    responseChart.data.datasets[0].data = times;

    requestChart.update();
    responseChart.update();
}


// Change algorithm
document.getElementById("applyAlgorithm")
    .addEventListener("click", async () => {

        const algorithm =
            document.getElementById("algorithm").value;

        try {

            const response = await fetch(
                `${API}/admin/algorithm`,
                {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json"
                    },
                    body: JSON.stringify({ algorithm })
                }
            );

            const result = await response.json();

            if (!response.ok) {
                throw new Error(result.error || "Update failed");
            }

            alert(result.message);

            fetchDashboardData();

        } catch (error) {
            alert(error.message);
        }
    });


// Enable or disable adaptive balancing
document.getElementById("applyAdaptive")
    .addEventListener("click", async () => {

        const enabled =
            document.getElementById("adaptiveToggle").checked;

        try {

            const response = await fetch(
                `${API}/admin/adaptive`,
                {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json"
                    },
                    body: JSON.stringify({ enabled })
                }
            );

            const result = await response.json();

            if (!response.ok) {
                throw new Error(result.error || "Update failed");
            }

            alert(result.message);

            fetchDashboardData();

        } catch (error) {
            alert(error.message);
        }
    });

    // Apply manual backend weights
document.getElementById("applyWeights")
    .addEventListener("click", async () => {

        const weights = {
            "http://10.10.2.11:8080":
                Number(document.getElementById("backend1Weight").value),

            "http://10.10.2.12:8080":
                Number(document.getElementById("backend2Weight").value),

            "http://10.10.2.13:8080":
                Number(document.getElementById("backend3Weight").value)
        };

        const message = document.getElementById("weightMessage");

        if (Object.values(weights).some(
            weight => !Number.isInteger(weight) || weight < 1 || weight > 100
        )) {
            message.textContent = "Enter whole numbers between 1 and 100.";
            return;
        }

        try {
            const response = await fetch(`${API}/admin/weights`, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({ weights })
            });

            const result = await response.json();

            if (!response.ok) {
                throw new Error(result.error || "Weight update failed");
            }

            message.textContent = result.message;
            message.style.color = "#22c55e";

        } catch (error) {
            message.textContent = error.message;
            message.style.color = "#ef4444";
        }
    });


// Load saved backend weights when dashboard opens
async function loadSavedWeights() {
    try {
        const response = await fetch(`${API}/admin/weights`);

        if (!response.ok) {
            throw new Error("Could not load saved weights");
        }

        const result = await response.json();
        const weights = result.weights;

        document.getElementById("backend1Weight").value =
            weights["http://10.10.2.11:8080"];

        document.getElementById("backend2Weight").value =
            weights["http://10.10.2.12:8080"];

        document.getElementById("backend3Weight").value =
            weights["http://10.10.2.13:8080"];

    } catch (error) {
        console.error("Weight loading error:", error);
    }
}



// Traffic Generator controls
async function refreshTrafficStatus() {
    const status = document.getElementById("trafficStatus");
    const results = document.getElementById("trafficResults");
    const startButton = document.getElementById("startTraffic");
    const stopButton = document.getElementById("stopTraffic");

    try {
        const response = await fetch(`${API}/admin/traffic/status`);
        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || "Could not retrieve traffic status");
        }

        if (data.running) {
            status.textContent = "● Traffic test running";
            status.style.color = "#22c55e";
            startButton.disabled = true;
            stopButton.disabled = false;
        } else {
            status.textContent = "● Traffic generator idle";
            status.style.color = "#94a3b8";
            startButton.disabled = false;
            stopButton.disabled = true;

            if (data.result) {
                results.textContent = data.result;
            }
        }
    } catch (error) {
        status.textContent = error.message;
        status.style.color = "#ef4444";
    }
}


document.getElementById("startTraffic")
    .addEventListener("click", async () => {

        const threads = Number(
            document.getElementById("trafficThreads").value
        );
        const connections = Number(
            document.getElementById("trafficConnections").value
        );
        const duration = Number(
            document.getElementById("trafficDuration").value
        );

        const status = document.getElementById("trafficStatus");
        const results = document.getElementById("trafficResults");

        if (
            !Number.isInteger(threads) || threads < 1 || threads > 8 ||
            !Number.isInteger(connections) || connections < 1 || connections > 50 ||
            !Number.isInteger(duration) || duration < 1 || duration > 120
        ) {
            status.textContent = "Check the allowed settings and try again.";
            status.style.color = "#ef4444";
            return;
        }

        try {
            const response = await fetch(`${API}/admin/traffic/start`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ threads, connections, duration })
            });

            const data = await response.json();

            if (!response.ok) {
                throw new Error(data.error || "Could not start traffic test");
            }

            results.textContent = "Traffic test started. Waiting for results...";
            await refreshTrafficStatus();

        } catch (error) {
            status.textContent = error.message;
            status.style.color = "#ef4444";
        }
    });


document.getElementById("stopTraffic")
    .addEventListener("click", async () => {
        const status = document.getElementById("trafficStatus");

        try {
            const response = await fetch(`${API}/admin/traffic/stop`, {
                method: "POST"
            });

            const data = await response.json();

            if (!response.ok) {
                throw new Error(data.error || "Could not stop traffic test");
            }

            status.textContent = data.message;
            await refreshTrafficStatus();

        } catch (error) {
            status.textContent = error.message;
            status.style.color = "#ef4444";
        }
    });

// Network Simulator controls
const NETWORK_PROFILES = {
    normal: { delay: 0, loss: 0, bandwidth: 1000 },
    good: { delay: 20, loss: 0, bandwidth: 50 },
    moderate: { delay: 100, loss: 2, bandwidth: 10 },
    poor: { delay: 200, loss: 5, bandwidth: 2 }
};

function updateNetworkInputs() {
    const profile = document.getElementById("networkProfile").value;
    const custom = profile === "custom";

    ["networkDelay", "networkLoss", "networkBandwidth"].forEach(id => {
        document.getElementById(id).disabled = !custom;
    });

    if (NETWORK_PROFILES[profile]) {
        const settings = NETWORK_PROFILES[profile];

        document.getElementById("networkDelay").value = settings.delay;
        document.getElementById("networkLoss").value = settings.loss;
        document.getElementById("networkBandwidth").value = settings.bandwidth;
    }
}

async function refreshNetworkStatus(syncControls = false) {
    const status = document.getElementById("networkStatus");

    try {
        const response = await fetch(`${API}/admin/network/status`);
        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || "Could not retrieve network status");
        }

        if (syncControls) {
            document.getElementById("networkProfile").value = data.profile;
            updateNetworkInputs();

            if (data.profile === "custom") {
                document.getElementById("networkDelay").value = data.delay;
                document.getElementById("networkLoss").value = data.loss;
                document.getElementById("networkBandwidth").value = data.bandwidth;
            }
        }

        status.textContent = data.active
            ? `● ${data.profile.toUpperCase()} | Delay: ${data.delay} ms | Loss: ${data.loss}% | Bandwidth: ${data.bandwidth} Mbps`
            : "● Normal network — No delay, packet loss, or bandwidth limit";

        status.style.color = data.active ? "#f59e0b" : "#22c55e";

    } catch (error) {
        status.textContent = error.message;
        status.style.color = "#ef4444";
    }
}

document.getElementById("networkProfile")
    .addEventListener("change", updateNetworkInputs);

document.getElementById("applyNetwork")
    .addEventListener("click", async () => {
        const profile = document.getElementById("networkProfile").value;
        const status = document.getElementById("networkStatus");

        const delay = Number(document.getElementById("networkDelay").value);
        const loss = Number(document.getElementById("networkLoss").value);
        const bandwidth = Number(document.getElementById("networkBandwidth").value);

        if (
            profile === "custom" &&
            (
                !Number.isInteger(delay) || delay < 0 || delay > 300 ||
                !Number.isFinite(loss) || loss < 0 || loss > 10 ||
                !Number.isInteger(bandwidth) || bandwidth < 1 || bandwidth > 1000
            )
        ) {
            status.textContent = "Invalid settings. Check the allowed ranges.";
            status.style.color = "#ef4444";
            return;
        }

        const payload = profile === "custom"
            ? { profile, delay, loss, bandwidth }
            : { profile };

        try {
            const response = await fetch(`${API}/admin/network/apply`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(payload)
            });

            const data = await response.json();

            if (!response.ok) {
                throw new Error(data.error || "Could not apply network conditions");
            }

            await refreshNetworkStatus(true);

        } catch (error) {
            status.textContent = error.message;
            status.style.color = "#ef4444";
        }
    });

document.getElementById("resetNetwork")
    .addEventListener("click", async () => {
        const status = document.getElementById("networkStatus");

        try {
            const response = await fetch(`${API}/admin/network/reset`, {
                method: "POST"
            });

            const data = await response.json();

            if (!response.ok) {
                throw new Error(data.error || "Could not reset network");
            }

            document.getElementById("networkProfile").value = "normal";
            updateNetworkInputs();
            await refreshNetworkStatus(true);

        } catch (error) {
            status.textContent = error.message;
            status.style.color = "#ef4444";
        }
    });


// Start dashboard
initializeCharts();

loadSavedWeights();

refreshTrafficStatus();
refreshNetworkStatus(true);

fetchDashboardData();

// Refresh metrics every 2 seconds
setInterval(fetchDashboardData, 2000);
// Refresh traffic generator status every second
setInterval(refreshTrafficStatus, 1000);
setInterval(refreshNetworkStatus, 2000);
