// La vitrine 3D : looks, portant (demi-tour), apesanteur, et fiche rapide d'achat.
// Les prix et les stocks viennent du serveur (API catalogue) ; rien n'est recalculé ici.
(function () {
  const root = document.querySelector(".vitrine");
  const dataEl = document.getElementById("showcase-data");
  if (!root || !dataEl) return;
  const data = JSON.parse(dataEl.textContent);
  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const currency = root.dataset.currency || "CDF";

  const fmt = (m) => {
    if (!m) return "";
    const n = Number(m.amount);
    const text = m.currency === "CDF" ? Math.round(n).toLocaleString("fr-FR") : n.toLocaleString("fr-FR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    return text + " " + m.currency;
  };
  const priceHtml = (p) => `<span class="now">${fmt(p.price)}</span>` + (p.original_price ? `<span class="was">${fmt(p.original_price)}</span>` : "");
  const el = (tag, attrs = {}, html = "") => { const e = document.createElement(tag); Object.assign(e, attrs); if (html) e.innerHTML = html; return e; };
  const escapeHtml = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const productUrl = (slug) => `/produit/${encodeURIComponent(slug)}/`;
  const viewFor = (product, colorId) => window.DsjpoTurntable.viewFor(product.views, colorId);
  const cutout = window.DsjpoTurntable.cutout;

  // Une seule pièce au premier plan à la fois : `closeCurrent` referme la scène ouverte.
  let closeCurrent = null;
  const closeAll = () => { if (closeCurrent) { const c = closeCurrent; closeCurrent = null; c(); } };
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeAll(); });

  // --- Fiche rapide ------------------------------------------------------------------
  const QuickBuy = (function () {
    const box = root.querySelector(".quickbuy");
    const cache = new Map();
    let product = null, detail = null, color = null, size = null, onColor = null, onClose = null, standalone = false;
    const $ = (s) => box.querySelector(s);
    const csrf = () => (document.querySelector("input[name=csrfmiddlewaretoken]") || {}).value || "";

    async function load(slug) {
      if (!cache.has(slug)) {
        cache.set(slug, fetch(`${root.dataset.api}${encodeURIComponent(slug)}/?currency=${currency}`, { headers: { Accept: "application/json" } })
          .then((r) => { if (!r.ok) throw new Error(); return r.json(); })
          .catch((err) => { cache.delete(slug); throw err; }));
      }
      return cache.get(slug);
    }

    function variant() {
      if (!detail) return null;
      return detail.variants.find((v) => (v.size ? v.size.id : null) === size && (v.color ? v.color.id : null) === color) || null;
    }

    function refresh() {
      const needSize = detail.sizes.length > 0, needColor = detail.colors.length > 0;
      box.querySelectorAll(".qb-sizes input").forEach((i) => {
        const ok = detail.variants.some((v) => v.size && v.size.id === Number(i.value) && (color === null || (v.color && v.color.id === color)) && v.in_stock);
        i.nextElementSibling.classList.toggle("is-unavailable", !ok);
      });
      box.querySelectorAll(".qb-colors input").forEach((i) => {
        const ok = detail.variants.some((v) => v.color && v.color.id === Number(i.value) && (size === null || (v.size && v.size.id === size)) && v.in_stock);
        i.nextElementSibling.classList.toggle("is-unavailable", !ok);
      });
      const c = detail.colors.find((x) => x.id === color), s = detail.sizes.find((x) => x.id === size);
      $(".qb-color-name").textContent = c ? c.name : "";
      $(".qb-size-name").textContent = s ? s.name : "";
      const complete = (!needSize || size !== null) && (!needColor || color !== null);
      const v = complete ? variant() : null;
      const add = $(".qb-add");
      add.classList.remove("is-added");
      add.textContent = "Ajouter au panier";
      let note = "";
      if (!complete) note = needColor && color === null ? "Choisissez une couleur." : "Choisissez une taille.";
      else if (!v || !v.in_stock) note = "Cette combinaison est épuisée.";
      $(".qb-note").textContent = note;
      $(".qb-note").style.color = complete ? "" : "var(--muted)";
      add.disabled = !(v && v.in_stock);
      const shown = v || detail;
      $(".qb-price").className = "price qb-price" + (shown.original_price ? " is-promo" : "");
      $(".qb-price").innerHTML = priceHtml(shown);
    }

    function choices(wrap, list, name, current, render) {
      const container = wrap.querySelector(name === "color" ? ".qb-colors" : ".qb-sizes");
      container.innerHTML = "";
      wrap.hidden = list.length === 0;
      list.forEach((item) => {
        const id = `qb-${name}-${item.id}`;
        const input = el("input", { type: "radio", name: `qb-${name}`, id, value: item.id, checked: item.id === current });
        const label = el("label", { htmlFor: id, title: item.name }, render(item));
        container.append(input, label);
      });
    }

    async function add() {
      const v = variant();
      if (!v) return;
      const button = $(".qb-add");
      button.disabled = true;
      const body = new URLSearchParams({ variant: v.id, quantity: 1, next: location.pathname + location.hash });
      try {
        const r = await fetch(root.dataset.add, { method: "POST", body, headers: { "X-CSRFToken": csrf(), Accept: "application/json" }, credentials: "same-origin" });
        const json = await r.json().catch(() => ({}));
        if (r.status === 401 && json.login) {
          $(".qb-note").innerHTML = `${escapeHtml(json.error)} <a href="${escapeHtml(json.login)}" style="color:var(--blue)">Se connecter</a>`;
          button.disabled = false;
          return;
        }
        if (!r.ok) throw new Error(json.error || "L’ajout a échoué. Réessayez.");
        button.textContent = "Ajouté au panier ✓";
        button.classList.add("is-added");
        $(".qb-note").innerHTML = `<a href="${escapeHtml(root.dataset.cart)}" style="color:var(--blue)">Voir mon panier →</a>`;
        updateBadge(json.count);
        setTimeout(() => { button.disabled = false; }, 600);
      } catch (err) {
        $(".qb-note").textContent = err.message || "L’ajout a échoué. Réessayez.";
        $(".qb-note").style.color = "";
        button.disabled = false;
      }
    }

    function updateBadge(count) {
      const link = document.querySelector(`.header-actions a[href="${root.dataset.cart}"]`);
      if (!link) return;
      let badge = link.querySelector(".badge");
      if (!badge) { badge = el("span", { className: "badge" }); link.append(badge); }
      badge.textContent = count;
    }

    box.addEventListener("change", (e) => {
      if (e.target.name === "qb-color") { color = Number(e.target.value); if (onColor) onColor(color); }
      if (e.target.name === "qb-size") size = Number(e.target.value);
      refresh();
    });
    $(".qb-add").addEventListener("click", add);
    // Dans un look, la croix ne ferme que la fiche ; ailleurs, elle referme aussi la pièce en gros plan.
    $(".qb-close").addEventListener("click", () => (standalone ? QuickBuy.close() : closeAll()));

    return {
      async open(p, options = {}) {
        product = p; detail = null; onColor = options.onColor || null; onClose = options.onClose || null; standalone = !!options.standalone;
        color = options.color ?? null; size = null;
        box.hidden = false;
        $(".qb-cat").textContent = p.category ? p.category.name : "";
        $(".qb-name").textContent = p.name;
        $(".qb-price").className = "price qb-price" + (p.original_price ? " is-promo" : "");
        $(".qb-price").innerHTML = priceHtml(p);
        $(".qb-link").href = productUrl(p.slug);
        $(".qb-colors-wrap").hidden = true; $(".qb-sizes-wrap").hidden = true;
        $(".qb-note").textContent = "Chargement…"; $(".qb-note").style.color = "var(--muted)";
        $(".qb-add").disabled = true;
        try {
          const d = await load(p.slug);
          if (product !== p) return; // une autre pièce a été choisie entre-temps
          detail = d;
          if (detail.colors.length === 1) color = detail.colors[0].id;
          if (detail.sizes.length === 1) size = detail.sizes[0].id;
          if (color !== null && !detail.colors.some((c) => c.id === color)) color = null;
          choices($(".qb-colors-wrap"), detail.colors, "color", color, (c) => `<span style="background:${escapeHtml(c.hex_code)}"></span><span class="sr-only">${escapeHtml(c.name)}</span>`);
          choices($(".qb-sizes-wrap"), detail.sizes, "size", size, (s) => escapeHtml(s.name));
          refresh();
        } catch {
          $(".qb-note").textContent = "Impossible de charger la pièce. Vérifiez votre connexion.";
        }
      },
      selectColor(id) {
        const input = box.querySelector(`.qb-colors input[value="${id}"]`);
        if (input) { input.checked = true; color = id; refresh(); }
        else color = id;
      },
      close() { box.hidden = true; product = null; const c = onClose; onClose = null; if (c) c(); },
    };
  })();

  // --- Scène 1 : les looks --------------------------------------------------------------
  const looksStage = root.querySelector(".looks-stage");
  if (looksStage) {
    const track = looksStage.querySelector(".looks-track");
    const panel = looksStage.querySelector(".look-panel");
    let moved = false;
    // Glisser à la souris pour faire défiler les silhouettes.
    track.addEventListener("pointerdown", (e) => {
      if (e.pointerType !== "mouse") return;
      const x0 = e.clientX, s0 = track.scrollLeft; moved = false;
      const move = (ev) => { if (Math.abs(ev.clientX - x0) > 5) moved = true; track.scrollLeft = s0 - (ev.clientX - x0); };
      const up = () => { window.removeEventListener("pointermove", move); window.removeEventListener("pointerup", up); };
      window.addEventListener("pointermove", move); window.addEventListener("pointerup", up);
    });
    const close = () => {
      looksStage.classList.remove("is-focused");
      looksStage.querySelectorAll(".look").forEach((l) => l.classList.remove("is-active"));
      panel.hidden = true;
      QuickBuy.close();
    };
    looksStage.querySelectorAll(".look").forEach((button) => {
      button.addEventListener("click", () => {
        if (moved) { moved = false; return; }
        const look = data.looks[Number(button.dataset.index)];
        closeAll();
        looksStage.classList.add("is-focused");
        button.classList.add("is-active");
        button.scrollIntoView({ behavior: reduceMotion ? "auto" : "smooth", inline: "center", block: "nearest" });
        panel.hidden = false;
        panel.querySelector(".look-panel-title").textContent = look.name;
        const list = panel.querySelector(".look-pieces");
        list.innerHTML = "";
        if (!look.products.length) list.append(el("li", { className: "muted" }, "Les pièces de ce look arrivent bientôt."));
        look.products.forEach((p) => {
          const b = el("button", { type: "button" },
            `${p.views.length ? cutout(p.views[0]) : p.image ? `<img src="${escapeHtml(p.image)}" alt="">` : "<span></span>"}<span><strong>${escapeHtml(p.name)}</strong><span class="price${p.original_price ? " is-promo" : ""}">${priceHtml(p)}</span></span>`);
          b.addEventListener("click", () => QuickBuy.open(p, { standalone: true }));
          const li = el("li"); li.append(b); list.append(li);
        });
        closeCurrent = close;
      });
    });
    panel.querySelector("[data-close]").addEventListener("click", closeAll);
  }

  // --- Gros plan partagé par le portant et l'apesanteur -------------------------------
  function setupFocus(stage, onOpen) {
    const focus = stage.querySelector(".focus-stage");
    const table = window.DsjpoTurntable(focus.querySelector(".turntable"));
    const close = () => {
      stage.classList.remove("is-focused");
      focus.hidden = true;
      table.stop();
      QuickBuy.close();
    };
    focus.querySelector("[data-close]").addEventListener("click", closeAll);
    return function open(product, view) {
      closeAll();
      stage.classList.add("is-focused");
      focus.hidden = false;
      table.show(view);
      const showColor = (colorId) => table.show(viewFor(product, colorId));
      if (onOpen) onOpen(product, view, showColor);
      QuickBuy.open(product, { color: view.color ? view.color.id : null, onColor: (id) => { showColor(id); if (onOpen && onOpen.select) onOpen.select(id); } });
      closeCurrent = close;
      stage.scrollIntoView({ behavior: reduceMotion ? "auto" : "smooth", block: "center" });
    };
  }

  // --- Scène 2 : le portant ------------------------------------------------------------
  const rackStage = root.querySelector(".rack-stage");
  if (rackStage) {
    const items = rackStage.querySelector(".rack-items");
    const open = setupFocus(rackStage);
    const hook = '<svg viewBox="0 0 80 40" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" aria-hidden="true"><path d="M40 14c0-5 3-8 7-8s7 3 7 7-3 6-7 7l-7 3"/><path d="M40 23 6 36h68L40 23Z"/></svg>';
    // Un cintre par coloris, comme un vrai portant.
    data.rack.flatMap((p) => p.views.map((view) => ({ p, view }))).forEach(({ p, view }, i) => {
      const b = el("button", { type: "button", className: "hanger", ariaLabel: `${p.name}${view.color ? ", " + view.color.name : ""}, voir en 3D` },
        `${hook}${cutout(view, p.name)}<span class="hanger-label">${escapeHtml(p.name)}<br>${fmt(p.price)}</span>`);
      b.style.setProperty("--i", i);
      b.addEventListener("click", () => open(p, view));
      items.append(b);
    });
  }

  // --- Scène 3 : en apesanteur ---------------------------------------------------------
  const floatStage = root.querySelector(".float-stage");
  if (floatStage) {
    const space = floatStage.querySelector(".float-space");
    const thumbs = floatStage.querySelector(".variant-thumbs");
    const selectThumb = (id) => thumbs.querySelectorAll("button").forEach((b) => b.setAttribute("aria-current", String(Number(b.dataset.color) === id)));
    const onOpen = (product, view, showColor) => {
      thumbs.innerHTML = "";
      if (product.views.length < 2) return;
      product.views.forEach((v) => {
        const id = v.color ? v.color.id : null;
        const b = el("button", { type: "button", ariaLabel: v.color ? v.color.name : product.name }, cutout(v));
        b.dataset.color = id;
        b.setAttribute("aria-current", String(v === view));
        b.addEventListener("click", () => { showColor(id); QuickBuy.selectColor(id); selectThumb(id); });
        thumbs.append(b);
      });
    };
    onOpen.select = selectThumb;
    const open = setupFocus(floatStage, onOpen);

    // Une pièce flottante par coloris : la scène se remplit comme une vitrine suspendue.
    const pieces = data.floating.flatMap((p) => p.views.map((v) => ({ p, v })));
    // Une case par pièce, avec un léger décalage : réparties sans se chevaucher.
    const cols = Math.max(1, Math.ceil(Math.sqrt(pieces.length * 1.8))), rows = Math.ceil(pieces.length / cols);
    pieces.forEach(({ p, v }, i) => {
      const jx = ((i * 0.6180339887) % 1) - 0.5, jy = ((i * 0.4142 + 0.3) % 1) - 0.5;
      const fx = ((i % cols) + 0.5 + jx * 0.35 + (Math.floor(i / cols) % 2 ? 0.25 : -0.25)) / cols;
      const fy = (Math.floor(i / cols) + 0.5 + jy * 0.3) / rows;
      const fz = (i * 0.7548 + 0.5) % 1;
      const z = Math.round(-420 + fz * 520);
      const b = el("button", { type: "button", className: "floater", ariaLabel: `${p.name}${v.color ? ", " + v.color.name : ""}, voir en 3D` },
        `<span class="bob">${cutout(v)}</span>`);
      Object.entries({
        "--x": `${6 + fx * 88}%`, "--y": `${14 + fy * 72}%`, "--z": `${z}px`, "--blur": z < -260 ? "1.2px" : "0px",
        "--dur": `${5 + (i % 4) * 1.3}s`, "--delay": `${-i * 0.9}s`, "--r0": `${-6 + (i % 3) * 3}deg`, "--r1": `${4 - (i % 3) * 3}deg`,
      }).forEach(([k, val]) => b.style.setProperty(k, val));
      b.style.zIndex = String(600 + z);
      b.addEventListener("click", () => open(p, v));
      space.append(b);
    });

    // Légère parallaxe : l'espace pivote avec la souris.
    if (!reduceMotion) {
      floatStage.addEventListener("pointermove", (e) => {
        if (floatStage.classList.contains("is-focused") || e.pointerType !== "mouse") return;
        const r = floatStage.getBoundingClientRect();
        const x = (e.clientX - r.left) / r.width - 0.5, y = (e.clientY - r.top) / r.height - 0.5;
        space.style.transform = `rotateY(${x * 10}deg) rotateX(${-y * 8}deg)`;
      });
      floatStage.addEventListener("pointerleave", () => { space.style.transform = ""; });
    }
  }
})();
