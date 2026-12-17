/* LFI étape 1 — textarea autosize + compteurs + loader du QCM */
(function () {
  "use strict";

  function autosize(el) {
    if (!el) return;
    el.style.height = "auto";
    el.style.height = Math.min(600, 24 + el.scrollHeight) + "px";
  }

  function counter(id, el) {
    if (!el) return;
    var out = document.getElementById(id);
    var update = function () { if (out) out.textContent = String(el.value.length); autosize(el); };
    el.addEventListener("input", update);
    update();
  }

  counter("qcount", document.getElementById("question"));
  counter("ccount", document.getElementById("context"));

  var state = document.getElementById("state");
  if (state) {
    var runId = state.dataset.run;
    var status = state.dataset.status;
    if (status !== "done") {
      var tick = function () {
        fetch("/api/run/" + runId + "/state")
          .then(function (r) { return r.json(); })
          .then(function (d) {
            if (d.qcm_ready || ["ready", "article_ready", "images_ready", "error"].includes(d.status)) {
              location.reload();
              return;
            }
            if (d.phase) {
              var pill = state.querySelector(".pill");
              if (pill) pill.textContent = d.phase;
            }
            setTimeout(tick, 3000);
          })
          .catch(function () { setTimeout(tick, 6000); });
      };
      setTimeout(tick, 3000);
    }
  }
})();
