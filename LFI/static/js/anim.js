/* LFI étape 6 — player d'animation SVG : chaque scène est la réponse de l'IA.
   Diaporama auto-minuté (durée par scène), navigation manuelle, barre de
   progression, grain. Rendu SVG flat design LFI 1600x900. */
(function () {
  "use strict";
  var stage = document.getElementById("stage");
  if (!stage) return;
  var scenario = JSON.parse(stage.dataset.scenarios || "{}");
  var imgs = JSON.parse(stage.dataset.imgs || "{}");
  var audioData = {};
  try { audioData = JSON.parse(stage.dataset.audio || "{}"); } catch (e) { audioData = {}; }
  var audioByIndex = {};
  (audioData.scenes || []).forEach(function (a) { audioByIndex[a.i] = a; });
  var scenes = scenario.scenes || [];
  var svg = document.getElementById("animSvg");
  var NS = "http://www.w3.org/2000/svg";
  var idx = 0, playing = true, t0 = 0, raf = null, elapsedBefore = 0;
  var currentAudio = null, audioEnded = false, audioPausedAt = 0;

  var C = { rouge: "#E4032E", nuit: "#12233D", jaune: "#FFCC00",
            creme: "#FAF6EF", blanc: "#FFFDF7", texte2: "#5B5648" };

  function el(name, attrs, text) {
    var n = document.createElementNS(NS, name);
    for (var k in attrs) n.setAttribute(k, attrs[k]);
    if (text) n.textContent = text;
    return n;
  }
  function wrap(textNode, x, y, max, lh, maxLines) {
    var words = (textNode.textContent || "").split(/\s+/);
    textNode.textContent = "";
    var line = "", lines = [], dy = 0;
    words.forEach(function (w) {
      var test = line ? line + " " + w : w;
      if (test.length > max) { lines.push(line); line = w; } else { line = test; }
    });
    if (line) lines.push(line);
    lines.slice(0, maxLines).forEach(function (l) {
      var t = el("tspan", { x: x, y: y + dy }, l);
      textNode.appendChild(t);
      dy += lh;
    });
  }

  function sun(x, y, r) {
    var g = el("g", {});
    g.appendChild(el("circle", { cx: x, cy: y, r: r, fill: C.jaune }));
    for (var a = 0; a < 12; a++) {
      var ang = a * Math.PI / 6;
      g.appendChild(el("line", {
        x1: x + Math.cos(ang) * (r + 22), y1: y + Math.sin(ang) * (r + 22),
        x2: x + Math.cos(ang) * (r + 60), y2: y + Math.sin(ang) * (r + 60),
        stroke: C.nuit, "stroke-width": 10, "stroke-linecap": "round" }));
    }
    return g;
  }
  function waves(y) {
    var g = el("g", {});
    g.appendChild(el("path", { d: "M0 " + y + "c260-120 520-120 800 0s540 120 800 0v" + (900 - y) + "H0z", fill: C.rouge }));
    g.appendChild(el("path", { d: "M0 " + (y + 110) + "c260-90 520-90 800 0s540 90 800 0v" + (900 - y - 110) + "H0z", fill: C.nuit }));
    return g;
  }
  function bg() {
    svg.innerHTML = "";
    svg.appendChild(el("rect", { width: 1600, height: 900, fill: C.creme }));
  }
  function kicker(x, y, txt) {
    if (!txt) return;
    var w = Math.max(180, txt.length * 22 + 60);
    svg.appendChild(el("rect", { x: x, y: y - 44, width: w, height: 58, rx: 10, fill: C.rouge }));
    svg.appendChild(el("text", { x: x + w / 2, y: y - 4, "text-anchor": "middle",
      "font-family": "Arial Black,Arial", "font-size": 30, "font-weight": 900,
      fill: C.blanc, "letter-spacing": 4 }, txt.toUpperCase()));
  }
  function bigText(x, y, txt, size, fill, maxL, maxChars) {
    var t = el("text", { x: x, y: y, "font-family": "Georgia,serif",
      "font-size": size, "font-weight": 700, fill: fill });
    t.textContent = txt || "";
    wrap(t, x, y, maxChars || Math.round(1500 / (size * 0.62)), size * 1.18, maxL || 4);
    svg.appendChild(t);
  }
  function bar(i) {
    var p = (i + 1) / scenes.length * 100;
    document.getElementById("bar").style.width = p + "%";
    document.getElementById("counter").textContent = (i + 1) + " / " + scenes.length;
  }

  var renderers = {
    hero: function (s) {
      bg(); svg.appendChild(sun(1280, 200, 90)); svg.appendChild(waves(700));
      kicker(100, 160, s.kicker || "LFI 2027");
      bigText(100, 320, s.titre, 76, C.nuit, 4, 26);
      if (s.sous_titre) bigText(100, 560, s.sous_titre, 34, C.texte2, 3, 60);
    },
    chiffre: function (s) {
      bg();
      svg.firstChild.setAttribute("fill", C.nuit);
      svg.appendChild(el("text", { x: 800, y: 430, "text-anchor": "middle",
        "font-family": "Arial Black,Arial", "font-size": 300, "font-weight": 900,
        fill: C.jaune }, s.chiffre || "?"));
      bigText(800, 560, s.legende, 40, C.blanc, 3, 46);
      svg.appendChild(el("rect", { x: 700, y: 620, width: 200, height: 10, rx: 5, fill: C.rouge }));
    },
    dialogue: function (s) {
      bg(); svg.appendChild(waves(760));
      var isLeo = s.orateur !== "MANON";
      var bx = isLeo ? 140 : 900;
      svg.appendChild(el("circle", { cx: bx + 90, cy: 250, r: 90,
        fill: isLeo ? C.rouge : C.nuit }));
      svg.appendChild(el("text", { x: bx + 90, y: 275, "text-anchor": "middle",
        "font-family": "Arial Black,Arial", "font-size": 60, "font-weight": 900,
        fill: C.blanc }, (s.orateur || "?").charAt(0)));
      svg.appendChild(el("text", { x: bx + 90, y: 390, "text-anchor": "middle",
        "font-family": "Arial", "font-size": 30, "font-weight": 700,
        fill: isLeo ? C.rouge : C.nuit }, s.orateur || ""));
      svg.appendChild(el("rect", { x: 340, y: 160, width: isLeo ? 1120 : 560, height: 420,
        rx: 30, fill: C.blanc, stroke: isLeo ? C.rouge : C.nuit, "stroke-width": 6 }));
      var t = el("text", { x: 400, y: 250, "font-family": "Georgia,serif",
        "font-size": 44, fill: C.texte2 });
      t.textContent = s.texte || "";
      wrap(t, 400, 250, (isLeo ? 44 : 22), 62, 5);
      svg.appendChild(t);
    },
    citation: function (s) {
      bg();
      svg.appendChild(el("text", { x: 140, y: 300, "font-family": "Georgia,serif",
        "font-size": 260, fill: C.jaune }, "«"));
      bigText(240, 420, s.citation, 58, C.nuit, 5, 34);
      if (s.auteur) {
        svg.appendChild(el("rect", { x: 240, y: 660, width: 120, height: 8, rx: 4, fill: C.rouge }));
        bigText(240, 720, s.auteur, 32, C.texte2, 2, 50);
      }
    },
    image: function (s) {
      bg();
      var path = imgs[s.image || "couverture"] || imgs["couverture"];
      if (path) {
        var im = el("image", { x: 200, y: 80, width: 1200, height: 740,
          preserveAspectRatio: "xMidYMid meet", href: "/media/" + path });
        svg.appendChild(im);
      }
      kicker(100, 130, s.titre || "");
    },
    fin: function (s) {
      bg(); svg.appendChild(waves(600));
      svg.appendChild(sun(800, 300, 100));
      bigText(800, 520, s.texte || "LFI 2027", 52, C.nuit, 3, 40);
      svg.appendChild(el("text", { x: 800, y: 830, "text-anchor": "middle",
        "font-family": "Arial", "font-size": 26, fill: C.blanc,
        "letter-spacing": 4 }, "ARTICLE · IMAGES · ANIMATION · ÉMISSION"));
    }
  };

  function stopAudio() {
    if (currentAudio) {
      currentAudio.pause();
      currentAudio = null;
    }
    audioEnded = false;
    var sp = document.getElementById("speaking");
    if (sp) sp.textContent = "";
  }

  function playAudio(i) {
    stopAudio();
    var a = audioByIndex[i];
    if (!a || !a.path) return;
    currentAudio = new Audio("/media/" + a.path);
    audioEnded = false;
    currentAudio.addEventListener("ended", function () {
      audioEnded = true;
      var sp = document.getElementById("speaking");
      if (sp) sp.textContent = "";
    });
    currentAudio.play().catch(function () { audioEnded = true; });
    var sp = document.getElementById("speaking");
    if (sp) sp.textContent = "🎙 " + (a.speaker || "");
  }

  function show(i) {
    idx = (i + scenes.length) % scenes.length;
    (renderers[scenes[idx].type] || renderers.hero)(scenes[idx]);
    bar(idx);
    elapsedBefore = 0;
    t0 = performance.now();
    playAudio(idx);
  }

  function tick(now) {
    if (playing) {
      var scene = scenes[idx] || {};
      var minMs = (scene.duree || 20) * 1000;
      var hasVoice = !!(audioByIndex[idx] && audioByIndex[idx].path);
      var spoken = hasVoice
        ? Math.max(minMs, (audioByIndex[idx].dur + 0.8) * 1000)
        : minMs;
      var elapsed = now - t0 + elapsedBefore;
      if (hasVoice) {
        if (elapsed >= spoken && audioEnded) { show(idx + 1); }
        else if (elapsed >= spoken + 30000) { show(idx + 1); }
      } else if (elapsed >= spoken) {
        show(idx + 1);
      }
    }
    raf = requestAnimationFrame(tick);
  }

  document.getElementById("next").addEventListener("click", function () { show(idx + 1); });
  document.getElementById("prev").addEventListener("click", function () { show(idx - 1); });
  var playBtn = document.getElementById("play");
  playBtn.addEventListener("click", function () {
    playing = !playing;
    playBtn.textContent = playing ? "⏸" : "▶";
    if (playing) {
      t0 = performance.now();
      if (currentAudio) currentAudio.play().catch(function () {});
    } else {
      elapsedBefore += performance.now() - t0;
      if (currentAudio) { currentAudio.pause(); }
    }
  });
  document.addEventListener("keydown", function (e) {
    if (e.key === "ArrowRight") show(idx + 1);
    if (e.key === "ArrowLeft") show(idx - 1);
    if (e.key === " ") { e.preventDefault(); playBtn.click(); }
  });

  if (scenes.length) show(0);
  raf = requestAnimationFrame(tick);
})();
