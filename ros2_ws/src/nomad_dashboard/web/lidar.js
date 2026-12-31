/* Copyright 2026 FetaCheese420. SPDX-License-Identifier: MIT */

const VIEW_RANGE_M = 4.0;

function yawFromQuat(qz, qw) {
  return Math.atan2(2.0 * qw * qz, 1.0 - 2.0 * qz * qz);
}

export function laserYawFromTf(tf) {
  const frames = [...(tf?.static || []), ...(tf?.dynamic || [])];
  const hit = frames.find(
    (item) => item.parent === "base_link" && item.child === "laser_frame",
  );
  if (!hit) {
    return 0;
  }
  return yawFromQuat(hit.qz, hit.qw);
}

function wrapAngle(angle) {
  if (!Number.isFinite(angle)) {
    return 0;
  }
  const twoPi = Math.PI * 2;
  let wrapped = angle;
  while (wrapped <= -Math.PI) {
    wrapped += twoPi;
  }
  while (wrapped > Math.PI) {
    wrapped -= twoPi;
  }
  return wrapped;
}

export function closestObstacle(scan, laserYaw = 0) {
  let best = null;
  for (let i = 0; i < scan.ranges.length; i += 1) {
    const range = scan.ranges[i];
    if (!Number.isFinite(range) || range < scan.rangeMin || range > scan.rangeMax) {
      continue;
    }
    if (best === null || range < best.range) {
      const angle = wrapAngle(scan.angleMin + i * scan.angleIncrement + laserYaw);
      best = { range, angle, index: i };
    }
  }
  return best;
}

export function drawLidar(canvas, scan, footprint, laserYaw) {
  const ctx = canvas.getContext("2d");
  const w = canvas.width;
  const h = canvas.height;
  const cx = w / 2;
  const cy = h / 2;
  const scale = (Math.min(w, h) * 0.46) / VIEW_RANGE_M;
  ctx.fillStyle = "#0a1016";
  ctx.fillRect(0, 0, w, h);

  ctx.strokeStyle = "#243140";
  ctx.fillStyle = "#8ea0b5";
  ctx.lineWidth = 1;
  ctx.font = "12px ui-monospace, monospace";
  for (const ring of [0.5, 1, 2, 4]) {
    ctx.beginPath();
    ctx.arc(cx, cy, ring * scale, 0, Math.PI * 2);
    ctx.stroke();
    ctx.fillText(`${ring.toFixed(1)} m`, cx + 4, cy - ring * scale - 4);
  }

  ctx.strokeStyle = "#3a4b5e";
  ctx.beginPath();
  ctx.moveTo(cx, 8);
  ctx.lineTo(cx, h - 8);
  ctx.moveTo(8, cy);
  ctx.lineTo(w - 8, cy);
  ctx.stroke();

  const length = footprint.length;
  const width = footprint.width;
  ctx.save();
  ctx.translate(cx, cy);
  ctx.strokeStyle = "#6cb6ff";
  ctx.strokeRect((-width / 2) * scale, (-length / 2) * scale, width * scale, length * scale);
  ctx.beginPath();
  ctx.moveTo(0, (-length / 2) * scale);
  ctx.lineTo(0, (-length / 2) * scale - 10);
  ctx.stroke();
  ctx.restore();

  if (!scan) {
    return null;
  }

  const closest = closestObstacle(scan, laserYaw);
  for (let i = 0; i < scan.ranges.length; i += 1) {
    const range = scan.ranges[i];
    if (!Number.isFinite(range) || range < scan.rangeMin || range > scan.rangeMax) {
      continue;
    }
    const angle = scan.angleMin + i * scan.angleIncrement + laserYaw;
    const x = range * Math.cos(angle);
    const y = range * Math.sin(angle);
    const px = cx - y * scale;
    const py = cy - x * scale;
    const isClosest = closest && i === closest.index;
    ctx.fillStyle = isClosest ? "#e24b4b" : "#d7e7c8";
    ctx.fillRect(px, py, isClosest ? 4 : 2, isClosest ? 4 : 2);
  }
  return closest;
}
