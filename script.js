const API_BASE = "http://127.0.0.1:5000";

let alertContainer;

// ==========================
// GAUGE
// ==========================
function drawGauge(canvasId, value, max = 200) {
  const canvas = document.getElementById(canvasId);
  if (!canvas) return;

  const ctx = canvas.getContext("2d");

  const width = canvas.width;
  const height = canvas.height;

  ctx.clearRect(0, 0, width, height);

  const centerX = width / 2;
  const centerY = height;
  const radius = width / 2 - 10;

  ctx.beginPath();
  ctx.arc(centerX, centerY, radius, Math.PI, 2 * Math.PI);
  ctx.strokeStyle = "#ddd";
  ctx.lineWidth = 15;
  ctx.stroke();

  const angle = Math.PI + (value / max) * Math.PI;

  ctx.beginPath();
  ctx.arc(centerX, centerY, radius, Math.PI, angle);
  ctx.strokeStyle = "#64ced6";
  ctx.lineWidth = 15;
  ctx.stroke();

  ctx.font = "20px Arial";
  ctx.fillStyle = "#333";
  ctx.textAlign = "center";
  ctx.fillText(value + " Mbps", centerX, centerY - 20);
}

// ==========================
// STATUS
// ==========================
async function loadStatus() {
  const res = await fetch(`${API_BASE}/status`);
  const data = await res.json();

  document.getElementById("net-status").textContent =
    data.online ? "Online" : "Offline";

  document.getElementById("net-latency").textContent =
    data.latency + " ms";

  document.getElementById("net-loss").textContent =
    data.packet_loss + "%";
}

// ==========================
// SPEED
// ==========================
async function loadSpeed() {
  const res = await fetch(`${API_BASE}/speed`);
  const data = await res.json();

  document.getElementById("speed-down").textContent =
    data.download + " Mbps";

  document.getElementById("speed-up").textContent =
    data.upload + " Mbps";

  document.getElementById("speed-ping").textContent =
    data.ping + " ms";

  document.getElementById("isp").textContent = data.isp;
  document.getElementById("server").textContent = data.server;

  drawGauge("gauge-down", data.download);
  drawGauge("gauge-up", data.upload);
}

// ==========================
// DEVICES
// ==========================
async function loadDevices() {
  const res = await fetch(`${API_BASE}/devices`);
  const devices = await res.json();

  const container = document.getElementById("devices-list");
  container.innerHTML = "";

  devices.forEach(d => {
    const div = document.createElement("div");
    div.innerHTML = `
      <strong>${d.name}</strong><br>
      ${d.ip} - ${d.mac}
    `;
    container.appendChild(div);
  });
}

// ==========================
// ALERTA VISUAL
// ==========================
function showAlert(alert) {
  if (!alertContainer) return;

  const div = document.createElement("div");
  div.className = `alert alert-${alert.type}`;
  div.innerText = alert.message;

  alertContainer.appendChild(div);

  setTimeout(() => {
    div.remove();
  }, 5000);
}

// ==========================
// WEBSOCKET
// ==========================
function initSocket() {
  const socket = io(API_BASE);

  socket.on("connect", () => {
    console.log("🟢 WebSocket conectado");
  });

  socket.on("alert", (data) => {
    showAlert(data);

    // opcional: atualizar dispositivos em tempo real
    loadDevices();
  });

  socket.on("disconnect", () => {
    console.log("🔴 WebSocket desconectado");
  });
}

// ==========================
// UPDATE
// ==========================
function updateAll() {
  loadStatus();
  loadSpeed();
  loadDevices();
}

// ==========================
// INIT
// ==========================
document.addEventListener("DOMContentLoaded", () => {
  alertContainer = document.getElementById("alert-container");

  updateAll();
  initSocket();

  // atualizações periódicas (menos frequentes agora)
  setInterval(updateAll, 20000);
});
