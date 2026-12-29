/* Copyright 2026 FetaCheese420. SPDX-License-Identifier: MIT */

const LEVEL = ["OK", "WARN", "ERROR", "STALE"];
const COUNTERS = [
  "crc_errors",
  "reconnect_count",
  "timeout_count",
  "watchdog_trips",
  "resync_bytes",
];

export function createDiagnostics(lampsEl, logEl) {
  const previous = new Map();
  const open = new Set();

  function log(text) {
    const item = document.createElement("li");
    item.textContent = `${new Date().toISOString().slice(11, 19)} ${text}`;
    logEl.prepend(item);
    while (logEl.children.length > 80) {
      logEl.removeChild(logEl.lastChild);
    }
  }

  function render(statuses) {
    lampsEl.replaceChildren();
    for (const status of statuses) {
      const prev = previous.get(status.name);
      if (!prev || prev.level !== status.level) {
        log(`${status.name} ${LEVEL[status.level] || status.level}: ${status.message}`);
      }
      if (prev) {
        for (const key of COUNTERS) {
          const before = Number(prev.values[key]);
          const after = Number(status.values[key]);
          if (Number.isFinite(before) && Number.isFinite(after) && after > before) {
            log(`${status.name} ${key} ${before} → ${after}`);
          }
        }
      }
      previous.set(status.name, status);

      const lamp = document.createElement("article");
      lamp.className = open.has(status.name) ? "lamp open" : "lamp";
      const header = document.createElement("header");
      const dot = document.createElement("span");
      const levelClass = status.level === 0 ? "ok" : status.level === 1 ? "warn" : "err";
      dot.className = `dot ${levelClass}`;
      const name = document.createElement("strong");
      name.textContent = status.name;
      const level = document.createElement("span");
      level.textContent = LEVEL[status.level] || String(status.level);
      header.append(dot, name, level);
      const kv = document.createElement("div");
      kv.className = "kv";
      kv.textContent = Object.entries(status.values)
        .map(([key, value]) => `${key}=${value}`)
        .join("\n");
      header.addEventListener("click", () => {
        lamp.classList.toggle("open");
        if (lamp.classList.contains("open")) {
          open.add(status.name);
        } else {
          open.delete(status.name);
        }
      });
      lamp.append(header, kv);
      lampsEl.append(lamp);
    }
  }

  return { render, log };
}

export function evaluateStage4(scan, scanHz, statuses) {
  const names = [
    "nomad_ld19_driver: lidar",
    "nomad_motor_driver: drive",
    "nomad_health: pi5_host",
    "nomad_health: tf",
  ];
  const byName = new Map(statuses.map((item) => [item.name, item]));
  const checks = [
    {
      label: "scan bins = 450",
      ok: Boolean(scan && scan.ranges.length === 450),
    },
    {
      label: "scan rate 8–12 Hz",
      ok: scanHz !== null && scanHz >= 8 && scanHz <= 12,
    },
    ...names.map((name) => ({
      label: `${name} OK`,
      ok: byName.get(name)?.level === 0,
    })),
  ];
  return { pass: checks.every((item) => item.ok), checks };
}
