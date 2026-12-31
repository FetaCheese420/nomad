/* Persist task-list ticks in localStorage and restore the authored state on reset. */
(function () {
  "use strict";

  var PREFIX = "nomad.task.v1";

  function storagePrefix() {
    return PREFIX + "\u001f" + location.pathname + "\u001f";
  }

  function canStore() {
    try {
      var probe = PREFIX + ".probe";
      localStorage.setItem(probe, "1");
      localStorage.removeItem(probe);
      return true;
    } catch (err) {
      return false;
    }
  }

  function headingOf(li) {
    var node = li;
    while (node && node !== document.body) {
      var prev = node.previousElementSibling;
      while (prev) {
        if (/^H[1-3]$/.test(prev.tagName)) {
          var clone = prev.cloneNode(true);
          clone.querySelectorAll(".headerlink").forEach(function (link) {
            link.remove();
          });
          return clone.textContent.replace(/\s+/g, " ").trim();
        }
        prev = prev.previousElementSibling;
      }
      node = node.parentElement;
    }
    return "";
  }

  function itemText(li) {
    var clone = li.cloneNode(true);
    clone
      .querySelectorAll("label.task-list-control, input, .task-list-indicator")
      .forEach(function (node) {
        node.remove();
      });
    return clone.textContent.replace(/\s+/g, " ").trim();
  }

  function clearPageKeys() {
    var prefix = storagePrefix();
    var drop = [];
    var i;
    var key;
    for (i = 0; i < localStorage.length; i += 1) {
      key = localStorage.key(i);
      if (key && key.indexOf(prefix) === 0) {
        drop.push(key);
      }
    }
    drop.forEach(function (storedKey) {
      localStorage.removeItem(storedKey);
    });
  }

  function init() {
    var root = document.querySelector(".md-content__inner");
    var inputs;
    var persist;
    var bar;
    var note;
    var button;
    var h1;

    if (!root || root.dataset.nomadTasklist === "1") {
      return;
    }
    inputs = Array.from(
      root.querySelectorAll(".task-list-item input[type='checkbox']"),
    ).filter(function (input) {
      return !input.closest(".nomad-pass");
    });
    if (!inputs.length) {
      return;
    }
    root.dataset.nomadTasklist = "1";
    persist = canStore();

    inputs.forEach(function (input) {
      var li = input.closest("li");
      var key = storagePrefix() + headingOf(li) + "\u001f" + itemText(li);
      var stored;

      input.disabled = false;
      input.removeAttribute("disabled");
      input.dataset.nomadDefault = input.checked ? "1" : "0";
      input.dataset.nomadKey = key;
      if (persist) {
        stored = localStorage.getItem(key);
        if (stored === "1" || stored === "0") {
          input.checked = stored === "1";
        }
      }
      input.addEventListener("change", function () {
        var now;
        if (!persist) {
          return;
        }
        now = input.checked ? "1" : "0";
        if (now === input.dataset.nomadDefault) {
          localStorage.removeItem(key);
        } else {
          localStorage.setItem(key, now);
        }
      });
    });

    bar = document.createElement("div");
    bar.className = "nomad-task-reset";
    note = document.createElement("p");
    note.className = "nomad-task-reset__note";
    note.textContent = persist
      ? "Checklist ticks are stored in this browser only. They are not a build record."
      : "This browser is not storing checklist ticks.";
    button = document.createElement("button");
    button.type = "button";
    button.className = "nomad-task-reset__button";
    button.textContent = "Reset checklists on this page";
    button.addEventListener("click", function () {
      if (persist) {
        clearPageKeys();
      }
      inputs.forEach(function (input) {
        input.checked = input.dataset.nomadDefault === "1";
      });
    });
    bar.appendChild(note);
    bar.appendChild(button);

    h1 = root.querySelector("h1");
    if (h1) {
      h1.insertAdjacentElement("afterend", bar);
    } else {
      root.insertBefore(bar, root.firstChild);
    }
  }

  function boot() {
    if (typeof document$ !== "undefined" && document$.subscribe) {
      document$.subscribe(function () {
        init();
      });
    }
    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", init);
    } else {
      init();
    }
  }

  boot();
})();
