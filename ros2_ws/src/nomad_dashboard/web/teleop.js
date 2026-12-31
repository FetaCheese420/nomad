/* Copyright 2026 FetaCheese420. SPDX-License-Identifier: MIT */

const HOLD_SEND_MS = 50;

export function createTeleop(pad, knob, { enabled, onHold, onStop }) {
  let holding = false;
  let pointerId = null;
  let lastHoldSent = 0;
  let pendingHold = null;
  let holdTimer = null;

  function emitHold(cmd) {
    lastHoldSent = performance.now();
    pendingHold = null;
    onHold(cmd.linear, cmd.angular);
  }

  function scheduleHold(cmd) {
    const now = performance.now();
    const wait = HOLD_SEND_MS - (now - lastHoldSent);
    if (wait <= 0) {
      emitHold(cmd);
      return;
    }
    pendingHold = cmd;
    if (holdTimer === null) {
      holdTimer = setTimeout(() => {
        holdTimer = null;
        if (pendingHold && holding) {
          emitHold(pendingHold);
        }
      }, wait);
    }
  }

  function clearHoldSend() {
    pendingHold = null;
    if (holdTimer !== null) {
      clearTimeout(holdTimer);
      holdTimer = null;
    }
  }

  function commandFromEvent(event) {
    const rect = pad.getBoundingClientRect();
    const x = ((event.clientX - rect.left) / rect.width) * 2 - 1;
    const y = ((event.clientY - rect.top) / rect.height) * 2 - 1;
    const linear = Math.max(-1, Math.min(1, -y));
    const angular = Math.max(-1, Math.min(1, -x));
    knob.style.left = `${((x + 1) / 2) * 100}%`;
    knob.style.top = `${((y + 1) / 2) * 100}%`;
    knob.style.transform = "translate(-50%, -50%)";
    return { linear, angular };
  }

  function stop(notify = true) {
    if (!holding) {
      return;
    }
    holding = false;
    pointerId = null;
    clearHoldSend();
    knob.style.left = "50%";
    knob.style.top = "50%";
    knob.style.transform = "translate(-50%, -50%)";
    if (notify) {
      onStop();
    }
  }

  pad.addEventListener("pointerdown", (event) => {
    if (!enabled()) {
      return;
    }
    pad.setPointerCapture(event.pointerId);
    holding = true;
    pointerId = event.pointerId;
    const cmd = commandFromEvent(event);
    emitHold(cmd);
  });
  pad.addEventListener("pointermove", (event) => {
    if (!holding || event.pointerId !== pointerId) {
      return;
    }
    const cmd = commandFromEvent(event);
    scheduleHold(cmd);
  });
  pad.addEventListener("pointerup", stop);
  pad.addEventListener("pointercancel", stop);
  pad.addEventListener("lostpointercapture", stop);

  return {
    stop,
    isHolding: () => holding,
  };
}
