/* Commissioning runbook progress. One localStorage record for every stage. */
(function () {
  "use strict";

  var KEY = "nomad.runbook.v1";
  var SCHEMA = "nomad-runbook-v1";
  var STEP_ID = /^[0-6]\/[a-z0-9-]+$/;
  var memory = { schema: SCHEMA, steps: {} };
  var persist = false;
  var booted = false;

  function canStore() {
    try {
      var probe = KEY + ".probe";
      localStorage.setItem(probe, "1");
      localStorage.removeItem(probe);
      return true;
    } catch (err) {
      return false;
    }
  }

  function emptyRecord() {
    return { schema: SCHEMA, steps: {} };
  }

  function load() {
    if (!persist) {
      return memory;
    }
    try {
      var raw = localStorage.getItem(KEY);
      if (!raw) {
        return emptyRecord();
      }
      var data = JSON.parse(raw);
      if (!data || data.schema !== SCHEMA || !data.steps || typeof data.steps !== "object") {
        return emptyRecord();
      }
      return { schema: SCHEMA, steps: data.steps };
    } catch (err) {
      return emptyRecord();
    }
  }

  function save(data) {
    memory = data;
    if (!persist) {
      return;
    }
    try {
      localStorage.setItem(KEY, JSON.stringify(data));
    } catch {
      persist = false;
    }
  }

  function stepId(heading) {
    var stage = heading.getAttribute("data-stage");
    var step = heading.getAttribute("data-step");
    if (!stage || !step) {
      return "";
    }
    var id = stage + "/" + step;
    return STEP_ID.test(id) ? id : "";
  }

  function passInputAfter(heading) {
    var node = heading.nextElementSibling;
    var found;
    while (node) {
      if (/^H[1-3]$/.test(node.tagName)) {
        return null;
      }
      if (node.classList && node.classList.contains("nomad-pass")) {
        return node.querySelector("input[type='checkbox']");
      }
      if (node.querySelector) {
        found = node.querySelector(".nomad-pass input[type='checkbox']");
        if (found) {
          return found;
        }
      }
      node = node.nextElementSibling;
    }
    return null;
  }

  function eachPass(fn) {
    document.querySelectorAll("h3.nomad-step").forEach(function (heading) {
      var input = passInputAfter(heading);
      if (input) {
        fn(heading, input);
      }
    });
  }

  function percent(done, total) {
    if (!total) {
      return 0;
    }
    return Math.round((100 * done) / total);
  }

  function formatCount(done, total) {
    return done + " / " + total + " steps complete — " + percent(done, total) + "%";
  }

  function setFill(el, pct) {
    if (el) {
      el.style.width = pct + "%";
    }
  }

  function stageDone(steps, stage, total) {
    var done = 0;
    var prefix = stage + "/";
    Object.keys(steps).forEach(function (id) {
      if (id.indexOf(prefix) === 0 && steps[id] === true) {
        done += 1;
      }
    });
    if (done > total) {
      done = total;
    }
    return done;
  }

  function renderStage() {
    var bar = document.querySelector("[data-runbook-stage-bar]");
    if (!bar) {
      return;
    }
    var done = 0;
    var total = 0;
    eachPass(function (heading, input) {
      total += 1;
      if (input.checked) {
        done += 1;
      }
    });
    var label = bar.querySelector("[data-runbook-stage-label]");
    if (label) {
      label.textContent = formatCount(done, total);
    }
    setFill(bar.querySelector("[data-runbook-stage-fill]"), percent(done, total));
  }

  function renderDashboard() {
    var dash = document.getElementById("nomad-runbook");
    if (!dash) {
      return;
    }
    var data = load();
    var done = 0;
    var total = 0;
    dash.querySelectorAll("[data-stage][data-total]").forEach(function (row) {
      var stageTotal = Number(row.getAttribute("data-total")) || 0;
      var stageCount = stageDone(data.steps, row.getAttribute("data-stage"), stageTotal);
      done += stageCount;
      total += stageTotal;
      var count = row.querySelector("[data-runbook-count]");
      if (count) {
        count.textContent = formatCount(stageCount, stageTotal);
      }
      setFill(row.querySelector("[data-runbook-fill]"), percent(stageCount, stageTotal));
    });
    var overall = dash.querySelector("[data-runbook-overall-label]");
    if (overall) {
      overall.textContent = formatCount(done, total);
    }
    setFill(dash.querySelector("[data-runbook-overall-fill]"), percent(done, total));
  }

  function applyChecks() {
    var data = load();
    eachPass(function (heading, input) {
      var id = stepId(heading);
      if (!id) {
        return;
      }
      input.checked = data.steps[id] === true;
    });
  }

  function writePageSteps() {
    var data = load();
    eachPass(function (heading, input) {
      var id = stepId(heading);
      if (id) {
        data.steps[id] = input.checked === true;
      }
    });
    save(data);
  }

  function setStatus(text) {
    var status = document.querySelector("[data-runbook-status]");
    if (status) {
      status.textContent = text;
    }
  }

  function insertStageBar(root) {
    if (root.querySelector("[data-runbook-stage-bar]")) {
      return;
    }
    var bar = document.createElement("div");
    bar.className = "nomad-progress";
    bar.setAttribute("data-runbook-stage-bar", "1");
    bar.innerHTML =
      '<p class="nomad-progress__label" data-runbook-stage-label aria-live="polite">0 / 0 steps complete — 0%</p>' +
      '<div class="nomad-progress__track" aria-hidden="true"><div class="nomad-progress__fill" data-runbook-stage-fill></div></div>';
    var actions = document.createElement("div");
    actions.className = "nomad-runbook-controls";
    var button = document.createElement("button");
    button.type = "button";
    button.className = "nomad-button";
    button.textContent = "Reset this stage";
    button.addEventListener("click", function () {
      if (!window.confirm("Clear the ticks for this stage in this browser?")) {
        return;
      }
      var data = load();
      eachPass(function (heading, input) {
        var id = stepId(heading);
        input.checked = false;
        if (id) {
          data.steps[id] = false;
        }
      });
      save(data);
      renderStage();
      renderDashboard();
    });
    actions.appendChild(button);
    var h1 = root.querySelector("h1");
    if (h1) {
      h1.insertAdjacentElement("afterend", actions);
      h1.insertAdjacentElement("afterend", bar);
    } else {
      root.insertBefore(actions, root.firstChild);
      root.insertBefore(bar, root.firstChild);
    }
  }

  function bindStage() {
    var root = document.querySelector(".md-content__inner");
    if (!root || root.dataset.nomadRunbookBound === "1") {
      return;
    }
    if (!root.querySelector("h3.nomad-step")) {
      return;
    }
    root.dataset.nomadRunbookBound = "1";
    insertStageBar(root);
    eachPass(function (heading, input) {
      input.addEventListener("change", function () {
        writePageSteps();
        renderStage();
        renderDashboard();
      });
    });
  }

  function acceptedSteps(raw) {
    var steps = {};
    var dropped = 0;
    Object.keys(raw).forEach(function (id) {
      if (STEP_ID.test(id) && typeof raw[id] === "boolean") {
        steps[id] = raw[id];
      } else {
        dropped += 1;
      }
    });
    return { steps: steps, dropped: dropped };
  }

  function exportProgress() {
    var data = load();
    var payload = {
      schema: SCHEMA,
      exportedAt: new Date().toISOString(),
      steps: data.steps
    };
    var blob = new Blob([JSON.stringify(payload, null, 2) + "\n"], {
      type: "application/json"
    });
    var url = URL.createObjectURL(blob);
    var link = document.createElement("a");
    link.href = url;
    link.download = "nomad-runbook-progress.json";
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
    setStatus("Exported nomad-runbook-progress.json.");
  }

  function importProgress(file) {
    var reader = new FileReader();
    reader.onload = function () {
      var parsed;
      try {
        parsed = JSON.parse(String(reader.result));
      } catch (err) {
        setStatus("Import failed. The file is not JSON.");
        return;
      }
      if (!parsed || parsed.schema !== SCHEMA || !parsed.steps || typeof parsed.steps !== "object") {
        setStatus("Import failed. Expected schema " + SCHEMA + ".");
        return;
      }
      if (!window.confirm("Replace runbook progress in this browser with this file?")) {
        setStatus("Import cancelled.");
        return;
      }
      var cleaned = acceptedSteps(parsed.steps);
      save({ schema: SCHEMA, steps: cleaned.steps });
      applyChecks();
      renderStage();
      renderDashboard();
      var note = "Imported " + Object.keys(cleaned.steps).length + " step records.";
      if (cleaned.dropped) {
        note += " Ignored " + cleaned.dropped + " unrecognized entries.";
      }
      setStatus(note);
    };
    reader.readAsText(file);
  }

  function bindDashboard() {
    var dash = document.getElementById("nomad-runbook");
    if (!dash || dash.dataset.nomadRunbookBound === "1") {
      return;
    }
    dash.dataset.nomadRunbookBound = "1";
    var exportButton = document.getElementById("nomad-runbook-export");
    var importInput = document.getElementById("nomad-runbook-import");
    var resetButton = document.getElementById("nomad-runbook-reset");
    if (exportButton) {
      exportButton.addEventListener("click", exportProgress);
    }
    if (importInput) {
      importInput.addEventListener("change", function () {
        var file = importInput.files && importInput.files[0];
        importInput.value = "";
        if (file) {
          importProgress(file);
        }
      });
    }
    if (resetButton) {
      resetButton.addEventListener("click", function () {
        if (!window.confirm("Clear every runbook tick stored in this browser?")) {
          return;
        }
        save(emptyRecord());
        applyChecks();
        renderStage();
        renderDashboard();
        setStatus("All runbook ticks cleared.");
      });
    }
  }

  function refresh() {
    bindDashboard();
    bindStage();
    applyChecks();
    renderStage();
    renderDashboard();
  }

  function boot() {
    if (booted) {
      return;
    }
    booted = true;
    persist = canStore();
    window.addEventListener("pageshow", refresh);
    if (typeof document$ !== "undefined" && document$.subscribe) {
      document$.subscribe(function () {
        refresh();
      });
    }
    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", refresh);
    } else {
      refresh();
    }
  }

  boot();
})();
