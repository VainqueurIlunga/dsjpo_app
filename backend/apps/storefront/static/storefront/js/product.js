// Fiche produit : disponibilité et prix de la combinaison choisie, photos par couleur.
// Amélioration progressive : sans JavaScript, le serveur valide le choix à l'envoi.
(function () {
  const dataEl = document.getElementById("variants-data");
  if (!dataEl) return;
  const variants = JSON.parse(dataEl.textContent);
  const form = document.querySelector(".buybox");
  const note = document.getElementById("stock-note");
  const price = document.getElementById("price");
  const buttons = form.querySelectorAll("button[name='add'], button[name='buy_now']");
  const hasSizes = !!form.querySelector("input[name='size']");
  const hasColors = !!form.querySelector("input[name='color']");
  const fmt = (m) => {
    const n = Number(m.amount);
    const text = m.currency === "CDF" ? Math.round(n).toLocaleString("fr-FR") : n.toLocaleString("fr-FR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    return text + " " + m.currency;
  };
  const selected = (name) => { const el = form.querySelector(`input[name='${name}']:checked`); return el ? Number(el.value) : null; };

  function refresh() {
    const size = selected("size"), color = selected("color");
    form.querySelectorAll("input[name='size']").forEach((input) => {
      const ok = variants.some((v) => v.size === Number(input.value) && (color === null || v.color === color) && v.in_stock);
      input.nextElementSibling.classList.toggle("is-unavailable", !ok);
    });
    form.querySelectorAll("input[name='color']").forEach((input) => {
      const ok = variants.some((v) => v.color === Number(input.value) && (size === null || v.size === size) && v.in_stock);
      input.nextElementSibling.classList.toggle("is-unavailable", !ok);
    });
    const sizeName = form.querySelector("input[name='size']:checked"), colorName = form.querySelector("input[name='color']:checked");
    if (sizeName) document.getElementById("size-name").textContent = sizeName.dataset.name;
    if (colorName) document.getElementById("color-name").textContent = colorName.dataset.name;

    const complete = (!hasSizes || size !== null) && (!hasColors || color !== null);
    const variant = complete ? variants.find((v) => v.size === size && v.color === color) : null;
    let message = "", enabled = false;
    if (!complete) message = hasColors && color === null ? "Choisissez une couleur." : "Choisissez une taille.";
    else if (!variant || !variant.in_stock) message = "Cette combinaison est épuisée.";
    else enabled = true;
    note.textContent = message;
    note.style.color = enabled ? "" : (complete ? "" : "var(--muted)");
    buttons.forEach((b) => { b.disabled = !enabled; });
    if (variant) {
      price.classList.toggle("is-promo", !!variant.original_price);
      price.innerHTML = `<span class="now">${fmt(variant.price)}</span>` + (variant.original_price ? `<span class="was">${fmt(variant.original_price)}</span>` : "");
    }
    // Photo de la couleur choisie.
    if (color !== null) {
      const thumb = document.querySelector(`.thumbs button[data-color='${color}']`);
      if (thumb) thumb.click();
    }
  }

  // Vue 3D : la pièce prend la couleur choisie (demi-tour), ou bascule vers les photos.
  const viewsEl = document.getElementById("views-data");
  const gallery = document.querySelector(".gallery");
  let table = null, views = [];
  if (viewsEl && window.DsjpoTurntable) {
    views = JSON.parse(viewsEl.textContent);
    table = window.DsjpoTurntable(document.getElementById("turntable"));
    table.show(window.DsjpoTurntable.viewFor(views, selected("color")));
    document.querySelectorAll(".view-switch button").forEach((b) => b.addEventListener("click", () => {
      const is3d = b.dataset.mode === "3d";
      gallery.classList.toggle("is-3d", is3d);
      document.querySelectorAll(".view-switch button").forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
    }));
  }
  form.addEventListener("change", (e) => {
    if (table && e.target.name === "color") table.show(window.DsjpoTurntable.viewFor(views, Number(e.target.value)));
  });

  document.querySelectorAll(".thumbs button").forEach((button) => {
    button.addEventListener("click", () => {
      document.getElementById("main-image").src = button.dataset.src;
      document.querySelectorAll(".thumbs button").forEach((b) => b.setAttribute("aria-current", b === button ? "true" : "false"));
    });
  });
  form.addEventListener("change", refresh);
  refresh();
})();
