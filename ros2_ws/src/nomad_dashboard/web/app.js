/* Copyright 2026 FetaCheese420. SPDX-License-Identifier: MIT */

import { createDiagnostics, evaluateStage4 } from "./diagnostics.js";
import { drawLidar, laserYawFromTf } from "./lidar.js";
import { decodeScan, wsUrl } from "./protocol.js";
import { createTeleop } from "./teleop.js";

const CREDENTIAL_KEY = "nomad-dashboard-credential";

const gate = document.getElementById("pair-gate");
const app = document.getElementById("app");
const pairForm = document.getElementById("pair-form");
const pairInput = document.getElementById("pair-input");
const deviceName = document.getElementById("device-name");
const pairError = document.getElementById("pair-error");
const pairNote = document.getElementById("pair-note");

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
const forgetBtn = document.getElementById("forget-btn");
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
let socketGen = 0;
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
  document.getElementById("drive-pad").classList.toggle(
    "disabled",
    next !== "driver" || estopLatched,
  );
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
    // set_hold already refreshes the deadman, so a separate heartbeat is redundant.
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
      return role === "driver" && !estopLatched;
    },
    onHold(linear, angular) {
      if (role !== "driver" || estopLatched) {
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
    const nextLatched = msg.estop_latched === "true" || msg.estop_latched === true;
    if (nextLatched && !estopLatched) {
      stopDrive("estop latched");
    }
    estopLatched = nextLatched;
    document.getElementById("drive-pad").classList.toggle(
      "disabled",
      role !== "driver" || estopLatched,
    );
    updateEstopControls();
  }
  if (typeof msg.scan_hz === "number") {
    scanHz = msg.scan_hz;
  }
  renderGate();
}

function showGate(message, note) {
  gate.hidden = false;
  app.hidden = true;
  pairError.hidden = true;
  pairError.textContent = "";
  pairNote.hidden = true;
  pairNote.textContent = "";
  if (note) {
    pairNote.hidden = false;
    pairNote.textContent = note;
  } else if (message) {
    pairError.hidden = false;
    pairError.textContent = message;
  }
}

function showApp() {
  pairError.hidden = true;
  pairError.textContent = "";
  pairNote.hidden = true;
  pairNote.textContent = "";
  gate.hidden = true;
  app.hidden = false;
}

function storedCredential() {
  try {
    return localStorage.getItem(CREDENTIAL_KEY) || "";
  } catch (err) {
    return "";
  }
}

function saveCredential(value) {
  try {
    localStorage.setItem(CREDENTIAL_KEY, value);
  } catch (err) {
    diagnostics.log("could not store device credential");
  }
}

function clearCredential() {
  try {
    localStorage.removeItem(CREDENTIAL_KEY);
  } catch (err) {
    return;
  }
}

function connect(firstMessage) {
  const gen = ++socketGen;
  let opened = false;
  if (socket) {
    socket.close();
  }
  socket = new WebSocket(wsUrl());
  socket.binaryType = "arraybuffer";
  socket.addEventListener("open", () => {
    if (gen !== socketGen) {
      return;
    }
    connChip.textContent = "connected";
    diagnostics.log("websocket open");
    send(firstMessage);
  });
  socket.addEventListener("close", () => {
    if (gen !== socketGen) {
      return;
    }
    connChip.textContent = "offline";
    setRole("observer");
    stopDrive("websocket closed");
    if (!opened) {
      showGate(pairError.textContent || "Pairing or authentication failed.");
    }
  });
  socket.addEventListener("message", (event) => {
    if (gen !== socketGen) {
      return;
    }
    if (event.data instanceof ArrayBuffer) {
      scan = decodeScan(event.data);
      if (!scan) {
        diagnostics.log("ignored a malformed scan frame");
        return;
      }
      renderLidar();
      renderGate();
      return;
    }
    let msg;
    try {
      msg = JSON.parse(event.data);
    } catch (err) {
      diagnostics.log("ignored a malformed server frame");
      return;
    }
    if (msg.type === "pair_result" && msg.ok && msg.credential) {
      saveCredential(msg.credential);
    } else if (msg.type === "hello") {
      opened = true;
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
    } else if (msg.type === "error") {
      pairError.textContent = msg.reason;
      diagnostics.log(msg.reason);
      if (msg.reason === "authentication failed" || msg.reason === "device revoked") {
        clearCredential();
        showGate(msg.reason);
      } else if (!opened) {
        showGate(msg.reason);
      }
    }
  });
}

pairForm.addEventListener("submit", (event) => {
  event.preventDefault();
  const code = pairInput.value.trim();
  if (!code) {
    return;
  }
  showGate("");
  connect({
    type: "pair",
    code,
    device_name: deviceName.value.trim() || "unnamed",
  });
});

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

forgetBtn.addEventListener("click", () => {
  clearCredential();
  pairInput.value = "";
  if (socket) {
    socket.close();
  }
  showGate("", "This browser forgot its credential. Pair again to reconnect.");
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

const preset = storedCredential();
if (preset) {
  connect({ type: "auth", credential: preset });
}
