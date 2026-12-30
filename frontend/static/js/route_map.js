/**
 * BEACON Multi-Route Optimization Map & Interactive Comparison Controller
 * Uses Leaflet + OpenFreeMap (via MapLibre GL Leaflet) with no API key required.
 *
 * Displays all alternative routes simultaneously:
 * - Green (#16A34A) for recommended route
 * - Blue (#2563EB) for first non-recommended alternative
 * - Orange (#F97316) for other alternatives
 * Allows operator to click "Pilih Rute" to highlight a route and confirm assignment.
 */
(function () {
  const OPENFREEMAP_STYLE_URL = "https://tiles.openfreemap.org/styles/liberty";
  const OPENFREEMAP_ATTRIBUTION =
    'OpenFreeMap &copy; <a href="https://openmaptiles.org/" target="_blank" rel="noopener">OpenMapTiles</a> &copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a> contributors';
  const CARTO_FALLBACK_URL =
    "https://{s}.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png";
  const CARTO_ATTRIBUTION =
    '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a> contributors &copy; <a href="https://carto.com/attributions" target="_blank" rel="noopener">CARTO</a>';

  function attachRasterFallback(map) {
    return window.L.tileLayer(CARTO_FALLBACK_URL, {
      subdomains: "abcd",
      maxZoom: 19,
      attribution: CARTO_ATTRIBUTION,
    }).addTo(map);
  }

  function attachBaseLayer(map) {
    if (typeof window.L.maplibreGL === "function" && typeof window.maplibregl !== "undefined") {
      try {
        const glLayer = window.L.maplibreGL({
          style: OPENFREEMAP_STYLE_URL,
          attribution: OPENFREEMAP_ATTRIBUTION,
        }).addTo(map);

        const glMap = typeof glLayer.getMaplibreMap === "function" ? glLayer.getMaplibreMap() : null;
        if (glMap) {
          let switched = false;
          glMap.on("style.load", () => {
            switched = true;
          });
          // If style fails to load within 5s (or WebGL context lost), fallback cleanly to raster tiles
          window.setTimeout(() => {
            if (!switched && !glMap.isStyleLoaded()) {
              try {
                map.removeLayer(glLayer);
              } catch (_e) {}
              attachRasterFallback(map);
            }
          }, 5000);
        }
        return glLayer;
      } catch (_err) {
        return attachRasterFallback(map);
      }
    }
    return attachRasterFallback(map);
  }

  function initRouteMap() {
    const mapEl = document.getElementById("beaconRouteMap");
    if (!mapEl) return;

    if (typeof window.L === "undefined") {
      mapEl.innerHTML =
        '<div class="empty-state"><h4>Peta belum dapat dimuat</h4><p>Pastikan koneksi browser mengizinkan pemuatan pustaka Leaflet.</p></div>';
      return;
    }

    const opt = window.BEACON_OPTIMIZATION || null;
    const locations = window.BEACON_LOCATIONS || [];

    const map = window.L.map(mapEl, {
      scrollWheelZoom: true,
      minZoom: 4,
      maxZoom: 18,
      attributionControl: true,
    }).setView([-7.562, 110.824], 13);

    attachBaseLayer(map);

    // Reference markers for Surakarta network
    locations.forEach((loc) => {
      const color =
        loc.type === "hospital"
          ? "#0F766E"
          : loc.type === "base"
          ? "#162849"
          : loc.code === "ZONA-ISOLASI"
          ? "#94A3B8"
          : "#64748B";
      window.L.circleMarker([loc.lat, loc.lng], {
        radius: 5,
        color: "#FFFFFF",
        weight: 1.5,
        fillColor: color,
        fillOpacity: 0.88,
      })
        .bindPopup("<strong>" + loc.name + "</strong><br/><span>" + loc.code + "</span>")
        .addTo(map);
    });

    const alternatives = opt && opt.found && Array.isArray(opt.alternatives) ? opt.alternatives : [];
    const polylinesById = {};
    const altById = {};
    const allBounds = [];

    // Draw non-recommended first so recommended route sits cleanly on top
    const drawOrder = [...alternatives].reverse();
    drawOrder.forEach((alt) => {
      altById[alt.id] = alt;
      const coords = alt.coordinates || [];
      if (!coords.length) return;
      coords.forEach((pt) => allBounds.push(pt));

      const line = window.L.polyline(coords, {
        color: alt.color || "#2563EB",
        weight: alt.is_recommended ? 6 : 4,
        opacity: alt.is_recommended ? 0.95 : 0.72,
      })
        .bindPopup(
          "<strong>" +
            alt.name +
            "</strong><br/>" +
            alt.eta_minutes +
            " menit • " +
            alt.distance_km +
            " km (" +
            alt.traffic_condition +
            ")"
        )
        .addTo(map);

      polylinesById[alt.id] = line;
    });

    if (alternatives.length && alternatives[0].coordinates.length) {
      const firstCoords = alternatives[0].coordinates;
      const startPt = firstCoords[0];
      const endPt = firstCoords[firstCoords.length - 1];
      const startLabel = alternatives[0].path_labels[0] || "Lokasi Awal";
      const endLabel =
        alternatives[0].path_labels[alternatives[0].path_labels.length - 1] || "Lokasi Tujuan";

      window.L.circleMarker(startPt, {
        radius: 9,
        color: "#FFFFFF",
        weight: 2.5,
        fillColor: "#14B8A6",
        fillOpacity: 1,
      })
        .bindPopup("<strong>Lokasi Awal:</strong> " + startLabel)
        .addTo(map);

      window.L.circleMarker(endPt, {
        radius: 9,
        color: "#FFFFFF",
        weight: 2.5,
        fillColor: "#E0473E",
        fillOpacity: 1,
      })
        .bindPopup("<strong>Lokasi Tujuan:</strong> " + endLabel)
        .addTo(map);
    }

    if (allBounds.length) {
      map.fitBounds(window.L.latLngBounds(allBounds), { padding: [44, 44] });
    }

    function selectRoute(routeId) {
      const chosen = altById[routeId];
      if (!chosen) return;

      // Update polyline emphasis
      Object.keys(polylinesById).forEach((id) => {
        const line = polylinesById[id];
        const isTarget = id === routeId;
        line.setStyle({
          weight: isTarget ? 7 : 3.5,
          opacity: isTarget ? 1.0 : 0.45,
        });
        if (isTarget && typeof line.bringToFront === "function") {
          line.bringToFront();
        }
      });

      if (polylinesById[routeId]) {
        map.fitBounds(polylinesById[routeId].getBounds(), { padding: [44, 44] });
      }

      // Update cards & buttons
      document.querySelectorAll("[data-route-card]").forEach((card) => {
        const isTarget = card.getAttribute("data-route-card") === routeId;
        card.classList.toggle("selected", isTarget);
      });
      document.querySelectorAll("[data-select-route]").forEach((btn) => {
        const isTarget = btn.getAttribute("data-select-route") === routeId;
        btn.textContent = isTarget ? "Rute Terpilih" : "Pilih Rute";
        btn.classList.toggle("btn-teal", isTarget);
        btn.classList.toggle("btn-outline", !isTarget);
      });

      // Update summary & hidden JSON form inputs for confirmation
      const badgeEl = document.getElementById("activeRouteBadge");
      if (badgeEl) badgeEl.textContent = "Aktif: " + chosen.short_name;

      const summaryEl = document.getElementById("selectedRouteSummary");
      if (summaryEl) {
        summaryEl.textContent =
          chosen.name + " (" + chosen.eta_minutes + " menit, " + chosen.distance_km + " km)";
      }

      const routeInput = document.getElementById("selectedRouteJsonInput");
      if (routeInput) routeInput.value = JSON.stringify(chosen);
    }

    // Initialize hidden inputs with recommended route
    if (alternatives.length) {
      const routeInput = document.getElementById("selectedRouteJsonInput");
      if (routeInput) routeInput.value = JSON.stringify(alternatives[0]);
      const snapInput = document.getElementById("alternativesSnapshotInput");
      if (snapInput) {
        snapInput.value = JSON.stringify(
          alternatives.map((a) => ({
            name: a.name,
            eta_minutes: a.eta_minutes,
            distance_km: a.distance_km,
            traffic_condition: a.traffic_condition,
            obstacle_count: a.obstacle_count,
            optimization_score: a.optimization_score,
          }))
        );
      }
    }

    document.querySelectorAll("[data-select-route]").forEach((btn) => {
      btn.addEventListener("click", () => {
        selectRoute(btn.getAttribute("data-select-route"));
      });
    });

    window.setTimeout(() => map.invalidateSize(), 150);
    window.addEventListener("resize", () => map.invalidateSize());
  }

  window.beaconInitRouteMap = initRouteMap;
  document.addEventListener("DOMContentLoaded", initRouteMap);
})();
