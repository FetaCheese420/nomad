/* Copyright 2026 FetaCheese420. SPDX-License-Identifier: MIT */

export function decodeScan(buffer) {
  const view = new DataView(buffer);
  const magic = String.fromCharCode(
    view.getUint8(0),
    view.getUint8(1),
    view.getUint8(2),
    view.getUint8(3),
  );
  if (magic !== "NSCN") {
    throw new Error("bad scan magic");
  }
  const count = view.getUint16(6, true);
  const angleMin = view.getFloat32(8, true);
  const angleIncrement = view.getFloat32(12, true);
  const rangeMin = view.getFloat32(16, true);
  const rangeMax = view.getFloat32(20, true);
  const ranges = new Float32Array(buffer, 24, count);
  return { angleMin, angleIncrement, rangeMin, rangeMax, ranges };
}

export function wsUrl(token) {
  const proto = location.protocol === "https:" ? "wss:" : "ws:";
  return `${proto}//${location.host}/ws?token=${encodeURIComponent(token)}`;
}
