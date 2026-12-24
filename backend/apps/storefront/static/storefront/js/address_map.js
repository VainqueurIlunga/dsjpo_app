// Carte de l'adresse : position actuelle (GPS du téléphone) ou repère placé à la main.
// Sans JavaScript, le formulaire reste utilisable (la position est simplement facultative).
(function () {
  const mapEl = document.getElementById("map");
  if (!mapEl || typeof L === "undefined") return;
  const lat = document.getElementById("latitude");
  const lng = document.getElementById("longitude");
  const help = document.getElementById("map-help");
  const tools = document.querySelector(".map-tools");
  mapEl.hidden = false;
  tools.hidden = false;

  const center = [Number(mapEl.dataset.lat), Number(mapEl.dataset.lng)];
  const map = L.map(mapEl).setView(lat.value ? [Number(lat.value), Number(lng.value)] : center, lat.value ? 17 : 13);
  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution: "&copy; contributeurs OpenStreetMap",
  }).addTo(map);

  let marker = null;
  function place(latlng, zoom) {
    const value = (n) => Number(n).toFixed(6);
    lat.value = value(latlng.lat);
    lng.value = value(latlng.lng);
    if (!marker) {
      marker = L.marker(latlng, { draggable: true }).addTo(map);
      marker.on("dragend", () => place(marker.getLatLng()));
    } else {
      marker.setLatLng(latlng);
    }
    if (zoom) map.setView(latlng, zoom);
    help.textContent = "Position enregistrée. Vous pouvez déplacer le repère si besoin.";
    help.className = "help map-status";
  }
  if (lat.value && lng.value) place({ lat: Number(lat.value), lng: Number(lng.value) });

  map.on("click", (event) => place(event.latlng));

  document.getElementById("locate").addEventListener("click", () => {
    if (!navigator.geolocation) {
      help.textContent = "Votre navigateur ne permet pas la géolocalisation : placez le repère à la main.";
      return;
    }
    help.textContent = "Recherche de votre position…";
    navigator.geolocation.getCurrentPosition(
      (pos) => place({ lat: pos.coords.latitude, lng: pos.coords.longitude }, 17),
      () => { help.textContent = "Position indisponible (autorisation refusée ?). Placez le repère sur la carte."; },
      { enableHighAccuracy: true, timeout: 15000 }
    );
  });

  document.getElementById("clear-position").addEventListener("click", () => {
    lat.value = ""; lng.value = "";
    if (marker) { map.removeLayer(marker); marker = null; }
    help.textContent = "Position retirée.";
    help.className = "help";
  });
})();
