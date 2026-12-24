// Plateau tournant 3D partagé (vitrine et fiche produit).
//
// - la pièce pivote seule ; on la fait tourner au doigt ou à la souris ;
// - avec une photo de dos : tour complet ; sans : balancement de trois quarts (jamais de face inversée) ;
// - changement de coloris : demi-tour rapide, la pièce revient dans la nouvelle couleur ;
// - un reflet lumineux balaie la pièce et un reflet au sol suit la rotation ;
// - coloris sans photo : photo d'un coloris clair teintée (`view.tint`), signalée « Aperçu du coloris ».
(function () {
  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const LIMIT = 70, SWING = 32, SPEED = 32, FLIP_MS = 460;

  function face(cls) {
    const el = document.createElement("div");
    el.className = `face ${cls}`;
    el.innerHTML = '<img alt="" draggable="false"><span class="tint"></span><span class="sheen"></span>';
    return el;
  }

  function paint(el, url, tint) {
    const img = el.querySelector("img");
    if (img.getAttribute("src") !== url) img.src = url;
    const mask = `url("${url}")`;
    el.querySelectorAll(".tint, .sheen").forEach((s) => { s.style.webkitMaskImage = mask; s.style.maskImage = mask; });
    el.classList.toggle("is-tinted", !!tint);
    el.querySelector(".tint").style.backgroundColor = tint || "transparent";
  }

  window.DsjpoTurntable = function (container) {
    container.classList.add("turntable");
    const spin = document.createElement("div");
    spin.className = "spin";
    const front = face("face-front"), back = face("face-back");
    spin.append(front, back);
    const reflection = document.createElement("div");
    reflection.className = "reflection";
    reflection.append(face("face-reflect"));
    const shadow = document.createElement("span");
    shadow.className = "floor-shadow";
    const note = document.createElement("span");
    note.className = "tint-note";
    note.textContent = "Aperçu du coloris";
    container.replaceChildren(spin, reflection, shadow, note);

    let view = null, angle = 0, osc = 0, last = 0, raf = 0, dragging = false, startX = 0, startAngle = 0;
    let flip = null; // { start, next }

    const hasBack = () => !!(view && view.back);
    function apply(v) {
      view = v;
      paint(front, v.front, v.tint);
      if (v.back) paint(back, v.back, v.tint);
      back.hidden = !v.back;
      paint(reflection.firstChild, v.front, v.tint);
      note.hidden = !v.tint;
      if (!v.back) angle = Math.max(-LIMIT, Math.min(LIMIT, ((angle % 360) + 540) % 360 - 180));
    }

    function frame(now) {
      const dt = Math.min(0.05, (now - (last || now)) / 1000);
      last = now;
      if (!dragging && !reduceMotion) {
        if (hasBack()) angle += SPEED * dt;
        else { osc += dt; angle += (SWING * Math.sin(osc * 0.9) - angle) * Math.min(1, dt * 2.5); }
      }
      // Changement de coloris : 0 → 90° avec l'ancienne pièce, puis −90° → 0 avec la nouvelle.
      let offset = 0;
      if (flip) {
        const t = Math.min(1, (now - flip.start) / FLIP_MS);
        const eased = t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2;
        if (t >= 0.5 && flip.next) { apply(flip.next); flip.next = null; }
        offset = t < 0.5 ? eased * 180 : (eased - 1) * 180;
        if (t >= 1) flip = null;
      }
      const shown = angle + offset;
      spin.style.transform = `rotateY(${shown}deg)`;
      reflection.style.transform = `scaleY(-1) rotateY(${shown}deg)`;
      const rad = (shown * Math.PI) / 180;
      container.style.setProperty("--sheen", `${50 + Math.sin(rad) * 70}%`);
      container.style.setProperty("--facing", Math.abs(Math.cos(rad)).toFixed(3));
      raf = requestAnimationFrame(frame);
    }

    container.addEventListener("pointerdown", (e) => {
      dragging = true; startX = e.clientX; startAngle = angle;
      container.setPointerCapture(e.pointerId);
    });
    container.addEventListener("pointermove", (e) => {
      if (!dragging) return;
      angle = startAngle + (e.clientX - startX) * 0.6;
      if (!hasBack()) angle = Math.max(-LIMIT, Math.min(LIMIT, angle));
    });
    const release = () => { dragging = false; osc = Math.asin(Math.max(-1, Math.min(1, angle / SWING))) / 0.9 || 0; };
    container.addEventListener("pointerup", release);
    container.addEventListener("pointercancel", release);

    return {
      show(v) {
        const same = view && view.front === v.front && view.tint === v.tint && view.back === v.back;
        if (same) return;
        if (!view || reduceMotion) apply(v);
        else flip = { start: performance.now(), next: v };
        if (!raf) { last = 0; raf = requestAnimationFrame(frame); }
      },
      stop() { cancelAnimationFrame(raf); raf = 0; angle = 0; osc = 0; flip = null; view = null; },
    };
  };

  /** Pièce détourée (vignette, cintre, objet flottant), teintée si c'est un aperçu de coloris. */
  window.DsjpoTurntable.cutout = (view, alt = "") => {
    const esc = (t) => String(t).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
    const tint = view.tint ? `<span class="tint" style="background-color:${esc(view.tint)};-webkit-mask-image:url('${esc(view.front)}');mask-image:url('${esc(view.front)}')"></span>` : "";
    return `<span class="cutout${view.tint ? " is-tinted" : ""}"><img src="${esc(view.front)}" alt="${esc(alt)}" loading="lazy" draggable="false">${tint}</span>`;
  };

  /** Vue d'un coloris parmi les vues renvoyées par l'API (null = première vue). */
  window.DsjpoTurntable.viewFor = (views, colorId) =>
    views.find((v) => (v.color ? v.color.id : null) === colorId) || views[0];
})();
