/**
 * BEACON Live Tracking (GPS Simulation)
 * Connects to Django Channels WebSocket (/ws/tracking/) and renders
 * moving ambulance markers strictly separated by provider.
 */
(function () {
  function getCsrfToken() {
    const input = document.querySelector("[name=csrfmiddlewaretoken]");
    if (input) return input.value;
    const match = document.cookie.match(/csrftoken=([^;]+)/);
    return match ? match[1] : "";
  }

  function initLiveTracking() {
    const mapEl = document.getElementById("beaconTrackingMap");
    if (!mapEl) return;

    const missions = Array.isArray(window.BEACON_MISSIONS) ? window.BEACON_MISSIONS : [];
    const missionsById = {};
    missions.forEach((m) => {
      missionsById[m.mission_id] = m;
    });

    let leafletMap = null;
    const markers = {};
    const polylines = {};
    let autoPlayTimer = null;
    let selectedId = missions.length ? missions[0].mission_id : null;

    if (typeof window.L !== "undefined") {
      leafletMap = window.L.map(mapEl, {
        scrollWheelZoom: true,
        minZoom: 4,
        maxZoom: 18,
      }).setView([-7.5620, 110.8240], 13);

      let baseAttached = false;
      if (typeof window.L.maplibreGL === "function" && typeof window.maplibregl !== "undefined") {
        try {
          const glLayer = window.L.maplibreGL({
            style: "https://tiles.openfreemap.org/styles/liberty",
            attribution:
              'OpenFreeMap &copy; <a href="https://openmaptiles.org/" target="_blank" rel="noopener">OpenMapTiles</a> &copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a> contributors',
          }).addTo(leafletMap);
          baseAttached = true;
          const glMap = typeof glLayer.getMaplibreMap === "function" ? glLayer.getMaplibreMap() : null;
          if (glMap) {
            window.setTimeout(() => {
              if (!glMap.isStyleLoaded()) {
                try { leafletMap.removeLayer(glLayer); } catch (_e) {}
                window.L.tileLayer("https://{s}.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png", {
                  subdomains: "abcd",
                  maxZoom: 19,
                  attribution: '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a> contributors &copy; <a href="https://carto.com/attributions" target="_blank" rel="noopener">CARTO</a>',
                }).addTo(leafletMap);
              }
            }, 5000);
          }
        } catch (_err) {
          baseAttached = false;
        }
      }
      if (!baseAttached) {
        window.L.tileLayer("https://{s}.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png", {
          subdomains: "abcd",
          maxZoom: 19,
          attribution: '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a> contributors &copy; <a href="https://carto.com/attributions" target="_blank" rel="noopener">CARTO</a>',
        }).addTo(leafletMap);
      }
      window.setTimeout(() => leafletMap.invalidateSize(), 150);
      window.addEventListener("resize", () => leafletMap.invalidateSize());
    } else {
      mapEl.innerHTML =
        '<div class="empty-state"><h4>Peta pelacakan belum tersedia</h4><p>Periksa ketersediaan layanan peta untuk menampilkan posisi GPS Simulation.</p></div>';
      return;
    }

    function upsertMissionOverlay(mission) {
      const coords = mission.coordinates || [];
      if (!coords.length) return;

      if (leafletMap) {
        if (!polylines[mission.mission_id]) {
          polylines[mission.mission_id] = window.L.polyline(coords, {
            color: mission.priority === "Critical" ? "#E0473E" : "#F97316",
            weight: 4,
            opacity: 0.85,
            dashArray: "7 5",
          }).addTo(leafletMap);

          const start = coords[0];
          const end = coords[coords.length - 1];
          window.L.circleMarker(start, {
            radius: 6,
            color: "#FFFFFF",
            weight: 2,
            fillColor: "#14B8A6",
            fillOpacity: 1,
          }).addTo(leafletMap);
          window.L.circleMarker(end, {
            radius: 7,
            color: "#FFFFFF",
            weight: 2,
            fillColor: "#E0473E",
            fillOpacity: 1,
          })
            .bindPopup("<strong>Lokasi Kejadian:</strong> " + mission.incident_name)
            .addTo(leafletMap);
        }

        const icon = window.L.divIcon({
          className: "beacon-amb-marker",
          html:
            '<div style="background:#0E1B33;color:#FFFFFF;border:2px solid #F97316;border-radius:999px;padding:3px 8px;font-size:11px;font-weight:700;white-space:nowrap;box-shadow:0 4px 10px rgba(0,0,0,0.28);">' +
            mission.unit_code +
            "</div>",
          iconSize: [64, 24],
          iconAnchor: [32, 12],
        });

        if (!markers[mission.mission_id]) {
          markers[mission.mission_id] = window.L.marker([mission.lat, mission.lng], { icon })
            .bindPopup(
              "<strong>" +
                mission.unit_code +
                "</strong> (" +
                mission.status +
                ")<br/>GPS Simulation"
            )
            .addTo(leafletMap);
        } else {
          markers[mission.mission_id].setLatLng([mission.lat, mission.lng]);
          markers[mission.mission_id].setPopupContent(
            "<strong>" +
              mission.unit_code +
              "</strong> (" +
              mission.status +
              ")<br/>Progress: " +
              mission.progress_pct +
              "% • GPS Simulation"
          );
        }
      }
    }

    function updateCardUI(mission) {
      const card = document.querySelector('[data-mission-card="' + mission.mission_id + '"]');
      if (!card) return;
      const statusEl = card.querySelector("[data-role=status]");
      const pctEl = card.querySelector("[data-role=pct]");
      const barEl = card.querySelector("[data-role=bar]");
      const coordsEl = card.querySelector("[data-role=coords]");
      const stepEl = card.querySelector("[data-role=step]");

      if (statusEl) {
        statusEl.textContent = mission.status;
        statusEl.className = "badge badge-" + mission.status.toLowerCase().replace(" ", "-");
      }
      if (pctEl) pctEl.textContent = mission.progress_pct + "%";
      if (barEl) barEl.style.width = mission.progress_pct + "%";
      if (coordsEl) coordsEl.textContent = mission.lat.toFixed(4) + ", " + mission.lng.toFixed(4);
      if (stepEl) stepEl.textContent = mission.step + " / " + mission.total_steps;
    }

    missions.forEach((m) => upsertMissionOverlay(m));

    if (leafletMap && missions.length) {
      const allPts = [];
      missions.forEach((m) => (m.coordinates || []).forEach((pt) => allPts.push(pt)));
      if (allPts.length) {
        leafletMap.fitBounds(window.L.latLngBounds(allPts), { padding: [46, 46] });
      }
    }

    // Select mission cards
    document.querySelectorAll("[data-mission-card]").forEach((card) => {
      card.addEventListener("click", (evt) => {
        if (evt.target.closest("button") || evt.target.closest("form") || evt.target.closest("a")) {
          return;
        }
        selectedId = Number(card.getAttribute("data-mission-card"));
        document
          .querySelectorAll("[data-mission-card]")
          .forEach((el) => el.classList.remove("active"));
        card.classList.add("active");
        const m = missionsById[selectedId];
        if (m && leafletMap) {
          leafletMap.panTo([m.lat, m.lng]);
        }
      });
    });

    async function stepMission(missionId) {
      const res = await fetch("/api/tracking/" + missionId + "/step/", {
        method: "POST",
        headers: {
          "X-CSRFToken": getCsrfToken(),
          Accept: "application/json",
        },
      });
      if (!res.ok) return null;
      const data = await res.json();
      if (data.ok && data.mission) {
        missionsById[data.mission.mission_id] = data.mission;
        upsertMissionOverlay(data.mission);
        updateCardUI(data.mission);
        return data.mission;
      }
      return null;
    }

    // Manual step buttons
    document.querySelectorAll("[data-step-btn]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const id = Number(btn.getAttribute("data-step-btn"));
        btn.disabled = true;
        await stepMission(id);
        btn.disabled = false;
      });
    });

    // Auto-play simulation toggle
    const autoBtn = document.getElementById("btnAutoSimulate");
    if (autoBtn) {
      autoBtn.addEventListener("click", () => {
        if (autoPlayTimer) {
          window.clearInterval(autoPlayTimer);
          autoPlayTimer = null;
          autoBtn.textContent = "Jalankan Simulasi";
          autoBtn.classList.remove("btn-emergency");
          autoBtn.classList.add("btn-amber");
          return;
        }
        autoBtn.textContent = "Hentikan Simulasi";
        autoBtn.classList.remove("btn-amber");
        autoBtn.classList.add("btn-emergency");
        autoPlayTimer = window.setInterval(async () => {
          const activeList = Object.values(missionsById).filter(
            (m) => m.status === "Assigned" || m.status === "En Route"
          );
          if (!activeList.length) {
            window.clearInterval(autoPlayTimer);
            autoPlayTimer = null;
            autoBtn.textContent = "Jalankan Simulasi";
            autoBtn.classList.remove("btn-emergency");
            autoBtn.classList.add("btn-amber");
            return;
          }
          for (const m of activeList) {
            await stepMission(m.mission_id);
          }
        }, 1200);
      });
    }

    // WebSocket connection (Django Channels)
    const wsDot = document.getElementById("wsStatusDot");
    const wsText = document.getElementById("wsStatusText");
    const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
    try {
      const socket = new WebSocket(protocol + "//" + window.location.host + "/ws/tracking/");
      socket.addEventListener("open", () => {
        if (wsDot) wsDot.classList.add("online");
        if (wsText) wsText.textContent = "Saluran langsung aktif (GPS Simulation)";
      });
      socket.addEventListener("message", (event) => {
        try {
          const data = JSON.parse(event.data);
          if (data.type === "position_update" && data.mission_id) {
            missionsById[data.mission_id] = data;
            upsertMissionOverlay(data);
            updateCardUI(data);
          }
        } catch (_err) {
          // ignore malformed messages
        }
      });
      socket.addEventListener("close", () => {
        if (wsDot) wsDot.classList.remove("online");
        if (wsText) wsText.textContent = "Mode pembaruan tombol aktif";
      });
      socket.addEventListener("error", () => {
        if (wsDot) wsDot.classList.remove("online");
        if (wsText) wsText.textContent = "Mode pembaruan tombol aktif";
      });
    } catch (_err) {
      if (wsText) wsText.textContent = "Mode pembaruan tombol aktif";
    }
  }

  window.beaconInitLiveTracking = initLiveTracking;
  document.addEventListener("DOMContentLoaded", initLiveTracking);
})();
