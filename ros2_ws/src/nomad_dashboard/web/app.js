/* Copyright 2026 FetaCheese420. SPDX-License-Identifier: MIT */

import { createDiagnostics, evaluateStage4 } from "./diagnostics.js";
import { drawLidar, laserYawFromTf } from "./lidar.js";
import { decodeScan, wsUrl } from "./protocol.js";
import { createTeleop } from "./teleop.js";

const gate = document.getElementById("token-gate");
const app = document.getElementById("app");
const tokenForm = document.getElementById("token-form");
const tokenInput = document.getElementById("token-input");
const tokenError = document.getElementById("token-error");

const connChip = document.getElementById("conn-chip");
const modeChip = document.getElementById("mode-chip");
const roleChip = document.getElementById("role-chip");
const tempVal = document.getElementById("temp-val");
const rssiVal = document.getElementById("rssi-val");
const obstacleVal = document.getElementById("obstacle-val");
const estopBtn = document.getElementById("estop-btn");
const releaseBtn = document.getElementById("release-btn");
const releaseHint = document.getElementById("release-hint");
const claimBtn = document.getElementById("claim-btn");
const speedCap = document.getElementById("speed-cap");
const speedCapVal = document.getElementById("speed-cap-val");
const canvas = document.getElementById("lidar-canvas");
const gateVal = document.getElementById("gate-val");
const gateList = document.getElementById("gate-list");

const diagnostics = createDiagnostics(
  document.getElementById("diag-lamps"),
  document.getElementById("event-log"),
);

let socket = null;
let role = "observer";
let scan = null;
let tf = { static: [], dynamic: [] };
let statuses = [];
let scanHz = null;
let estopLatched = false;
let heartbeatTimer = null;
let holdLinear = 0;
let holdAngular = 0;
const footprint = { length: 0.225, width: 0.22 };

function send(payload) {
  if (socket && socket.readyState === WebSocket.OPEN) {
    socket.send(JSON.stringify(payload));
  }
}

function updateEstopControls() {
  if (!estopLatched) {
    releaseBtn.hidden = true;
    releaseBtn.disabled = false;
    releaseHint.hidden = true;
    estopBtn.disabled = false;
    return;
  }
  estopBtn.disabled = true;
  const canRelease = role === "driver";
  releaseBtn.hidden = false;
  releaseBtn.disabled = !canRelease;
  releaseHint.hidden = canRelease;
}

function setRole(next) {
  role = next;
  roleChip.textContent = next;
  claimBtn.textContent = next === "driver" ? "Release drive" : "Take drive";
  document.getElementById("drive-pad").classList.toggle("disabled", next !== "driver");
  updateEstopControls();
}

function stopDrive(reason) {
  teleop.stop(false);
  holdLinear = 0;
  holdAngular = 0;
  if (heartbeatTimer) {
    clearInterval(heartbeatTimer);
    heartbeatTimer = null;
  }
  send({ type: "stop" });
  if (reason) {
    diagnostics.log(reason);
  }
}

function startHeartbeat() {
  if (heartbeatTimer) {
    return;
  }
  heartbeatTimer = setInterval(() => {
    send({ type: "heartbeat" });
    send({
      type: "hold",
      linear_x: holdLinear,
      angular_z: holdAngular,
      speed_cap: Number(speedCap.value),
    });
  }, 100);
}

const teleop = createTeleop(
  document.getElementById("drive-pad"),
  document.getElementById("drive-knob"),
  {
    enabled() {
      return role === "driver";
    },
    onHold(linear, angular) {
      if (role !== "driver") {
        return;
      }
      holdLinear = linear;
      holdAngular = angular;
      send({
        type: "hold",
        linear_x: linear,
        angular_z: angular,
        speed_cap: Number(speedCap.value),
      });
      startHeartbeat();
    },
    onStop() {
      stopDrive("hold ended");
    },
  },
);

function renderGate() {
  const result = evaluateStage4(scan, scanHz, statuses);
  gateVal.textContent = result.pass ? "PASS" : "not yet";
  gateList.replaceChildren();
  for (const check of result.checks) {
    const item = document.createElement("li");
    item.textContent = `${check.ok ? "PASS" : "WAIT"} ${check.label}`;
    gateList.append(item);
  }
}

function renderLidar() {
  const closest = drawLidar(canvas, scan, footprint, laserYawFromTf(tf));
  if (!closest) {
    obstacleVal.textContent = "closest —";
    return;
  }
  const deg = ((closest.angle * 180) / Math.PI).toFixed(0);
  obstacleVal.textContent = `closest ${closest.range.toFixed(2)} m @ ${deg}°`;
}

function applyStatus(msg) {
  if (msg.driver_present === false && role === "driver") {
    setRole("observer");
  } else {
    updateEstopControls();
  }
  if (msg.dry_run === "true" || msg.dry_run === true) {
    modeChip.textContent = "DRY RUN";
  } else if (msg.dry_run === "false" || msg.dry_run === false) {
    modeChip.textContent = "LIVE";
  }
  if (msg.soc_temp_c && msg.soc_temp_c !== "unavailable") {
    tempVal.textContent = `${msg.soc_temp_c} °C`;
  }
  if (msg.wifi_rssi_dbm && msg.wifi_rssi_dbm !== "unavailable") {
    rssiVal.textContent = `${msg.wifi_rssi_dbm} dBm`;
  }
  if (msg.estop_latched === "true" || msg.estop_latched === true || msg.estop_latched === "false" || msg.estop_latched === false) {
    estopLatched = msg.estop_latched === "true" || msg.estop_latched === true;
    updateEstopControls();
  }
  if (typeof msg.scan_hz === "number") {
    scanHz = msg.scan_hz;
  }
  renderGate();
}

function showGate(message) {
  gate.hidden = false;
  app.hidden = true;
  if (message) {
    tokenError.hidden = false;
    tokenError.textContent = message;
  } else {
    tokenError.hidden = true;
    tokenError.textContent = "";
  }
}

function showApp() {
  tokenError.hidden = true;
  tokenError.textContent = "";
  gate.hidden = true;
  app.hidden = false;
}

function connect(token) {
  let opened = false;
  socket = new WebSocket(wsUrl(token));
  socket.binaryType = "arraybuffer";
  socket.addEventListener("open", () => {
    connChip.textContent = "connected";
    diagnostics.log("websocket open");
  });
  socket.addEventListener("close", () => {
    connChip.textContent = "offline";
    setRole("observer");
    stopDrive("websocket closed");
    if (!opened) {
      sessionStorage.removeItem("nomad-dashboard-token");
      showGate("Token rejected or dashboard unreachable.");
    }
  });
  socket.addEventListener("message", (event) => {
    if (event.data instanceof ArrayBuffer) {
      scan = decodeScan(event.data);
      renderLidar();
      renderGate();
      return;
    }
    const msg = JSON.parse(event.data);
    if (msg.type === "hello") {
      opened = true;
      sessionStorage.setItem("nomad-dashboard-token", token);
      showApp();
      setRole(msg.role);
      footprint.length = msg.footprint_length_m;
      footprint.width = msg.footprint_width_m;
      speedCap.max = String(msg.max_speed_cap);
      speedCap.value = String(msg.default_speed_cap);
      speedCapVal.textContent = speedCap.value;
    } else if (msg.type === "diagnostics") {
      statuses = msg.statuses;
      diagnostics.render(statuses);
      renderGate();
    } else if (msg.type === "duty") {
      const ids = ["duty-la", "duty-lb", "duty-ra", "duty-rb"];
      ids.forEach((id, index) => {
        document.getElementById(id).value = msg.values[index] || 0;
      });
    } else if (msg.type === "tf") {
      tf = msg;
      renderLidar();
    } else if (msg.type === "status") {
      applyStatus(msg);
    } else if (msg.type === "claim_result") {
      setRole(msg.ok ? "driver" : "observer");
      diagnostics.log(msg.ok ? "drive claimed" : msg.reason);
    } else if (msg.type === "estop_result") {
      diagnostics.log(msg.ok ? msg.reason : `estop failed: ${msg.reason}`);
      if (msg.ok) {
        applyStatus({ estop_latched: msg.engage ? "true" : "false" });
      }
    }
  });
}

tokenForm.addEventListener("submit", (event) => {
  event.preventDefault();
  const token = tokenInput.value.trim();
  if (!token) {
    return;
  }
  showGate("");
  connect(token);
});

const params = new URLSearchParams(location.search);
const preset = params.get("token") || sessionStorage.getItem("nomad-dashboard-token");
if (preset) {
  tokenInput.value = preset;
}

claimBtn.addEventListener("click", () => {
  if (role === "driver") {
    stopDrive("drive released");
    send({ type: "release_drive" });
    setRole("observer");
    return;
  }
  send({ type: "claim" });
});

estopBtn.addEventListener("click", () => {
  stopDrive("E-STOP");
  send({ type: "estop", engage: true });
});

releaseBtn.addEventListener("click", () => {
  if (role !== "driver") {
    diagnostics.log("only the active driver may release E-STOP");
    return;
  }
  send({ type: "estop", engage: false });
});

speedCap.addEventListener("input", () => {
  speedCapVal.textContent = Number(speedCap.value).toFixed(2);
});

document.addEventListener("visibilitychange", () => {
  if (document.visibilityState !== "visible") {
    stopDrive("tab hidden");
  }
});

window.addEventListener("pagehide", () => {
  stopDrive("page hide");
});

setRole("observer");
renderLidar();
