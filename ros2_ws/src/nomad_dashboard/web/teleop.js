/* Copyright 2026 FetaCheese420. SPDX-License-Identifier: MIT */

export function createTeleop(pad, knob, { enabled, onHold, onStop }) {
  let holding = false;
  let pointerId = null;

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
    onHold(cmd.linear, cmd.angular);
  });
  pad.addEventListener("pointermove", (event) => {
    if (!holding || event.pointerId !== pointerId) {
      return;
    }
    const cmd = commandFromEvent(event);
    onHold(cmd.linear, cmd.angular);
  });
  pad.addEventListener("pointerup", stop);
  pad.addEventListener("pointercancel", stop);
  pad.addEventListener("lostpointercapture", stop);

  return {
    stop,
    isHolding: () => holding,
  };
}
