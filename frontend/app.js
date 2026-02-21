// app.js - Optimized Satellite Traffic Dashboard
// Performance optimizations: throttling, caching, efficient updates

Cesium.Ion.defaultAccessToken = 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJqdGkiOiIwZmEzMDJiYy05Zjk5LTRhOTgtYWQzNy0wZmMyMDFhNGM3MTciLCJpZCI6MzM1OTQyLCJpYXQiOjE3NTYzMTgxNDV9.mtRXYB2I8MYJjAiRrwE2IA6YAE_hQPITspKSXgADEpM';

// Performance-optimized Cesium viewer configuration
const viewer = new Cesium.Viewer('cesiumContainer', {
  shouldAnimate: true,
  timeline: false, // Disable timeline for better performance
  animation: false, // Disable animation widget
  infoBox: false,
  selectionIndicator: false,
  baseLayerPicker: false,
  geocoder: false,
  homeButton: false,
  navigationHelpButton: false,
  sceneModePicker: false,
  vrButton: false,
  fullscreenButton: false,
  terrainProvider: Cesium.createWorldTerrain()
});

// Performance optimizations
viewer.scene.globe.enableLighting = true;
viewer.scene.globe.depthTestAgainstTerrain = false;
viewer.scene.globe.maximumScreenSpaceError = 2; // Reduce terrain detail for better FPS
viewer.scene.requestRenderMode = true; // Only render when needed
viewer.scene.maximumRenderTimeChange = Infinity; // Prevent automatic quality reduction
viewer.scene.fog.enabled = false; // Disable fog for better performance
viewer.scene.skyBox.show = false; // Disable skybox for better performance

// Optimize rendering
viewer.scene.globe.tileCacheSize = 1000;
viewer.scene.requestRenderMode = false; // Keep rendering for smooth updates
viewer.clock.shouldAnimate = true;

// Hide loading overlay once Cesium is ready
viewer.scene.globe.tileLoadProgressEvent.addEventListener(() => {
  const loadingOverlay = document.getElementById('loading-overlay');
  if (loadingOverlay && viewer.scene.globe.tilesLoaded) {
    setTimeout(() => {
      loadingOverlay.classList.add('hidden');
    }, 500);
  }
});

// Constants
const LEO_COLOR = Cesium.Color.fromCssColorString("#ffcc00");
const GEO_COLOR = Cesium.Color.fromCssColorString("#ff4d4f");

// State
const satEntities = {};
const collisionAlerts = new Map();
const dotImageCache = new Map(); // Cache dot images
let selectedEntity = null;
let mute = false;
let lastUpdateTime = 0;
let pendingUpdate = false;

// UI Elements
const elTotal = document.getElementById('count-total');
const elLEO = document.getElementById('count-leo');
const elGEO = document.getElementById('count-geo');
const elAlerts = document.getElementById('count-alerts');
const alertCountBadge = document.getElementById('alert-count-badge');
const alertsFeed = document.getElementById('alerts-feed');
const satInfo = document.getElementById('sat-info');
const btnMute = document.getElementById('btn-mute');
const muteIcon = document.getElementById('mute-icon');

// Button handlers
btnMute.onclick = () => {
  mute = !mute;
  muteIcon.textContent = mute ? '🔇' : '🔊';
};

document.getElementById('btn-center').onclick = () => {
  viewer.camera.flyHome(1.2);
};

// Audio context (lazy initialization)
let audioCtx = null;
function getAudioContext() {
  if (!audioCtx) {
    audioCtx = new (window.AudioContext || window.webkitAudioContext)();
  }
  return audioCtx;
}

function buzz() {
  if (mute) return;
  try {
    const ctx = getAudioContext();
    const o = ctx.createOscillator();
    const g = ctx.createGain();
    o.type = 'sine';
    o.frequency.setValueAtTime(880, ctx.currentTime);
    g.gain.setValueAtTime(0.0001, ctx.currentTime);
    g.gain.exponentialRampToValueAtTime(0.2, ctx.currentTime + 0.01);
    g.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + 0.6);
    o.connect(g);
    g.connect(ctx.destination);
    o.start();
    o.stop(ctx.currentTime + 0.7);
  } catch (e) {
    console.warn('Audio context error:', e);
  }
}

// Cached helpers
function createDotImage(color, size) {
  const cacheKey = `${color.toCssColorString()}-${size}`;
  if (dotImageCache.has(cacheKey)) {
    return dotImageCache.get(cacheKey);
  }
  const canvas = document.createElement('canvas');
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext('2d');
  ctx.beginPath();
  ctx.arc(size / 2, size / 2, size / 2, 0, 2 * Math.PI);
  ctx.fillStyle = color.toCssColorString();
  ctx.fill();
  const dataUrl = canvas.toDataURL();
  dotImageCache.set(cacheKey, dataUrl);
  return dataUrl;
}

function colorFor(sat) {
  return sat.category === 'LEO' ? LEO_COLOR : GEO_COLOR;
}

function n(v, d = 0) {
  const x = Number(v);
  return Number.isFinite(x) ? x : d;
}

// Throttle function for performance
function throttle(func, limit) {
  let inThrottle;
  return function(...args) {
    if (!inThrottle) {
      func.apply(this, args);
      inThrottle = true;
      setTimeout(() => inThrottle = false, limit);
    }
  };
}

// Optimized entity pruning
function pruneStaleEntities(nowSec, ttlSec = 600) {
  const toRemove = [];
  for (const [id, ent] of Object.entries(satEntities)) {
    const sat = ent?.properties?.getValue 
      ? ent.properties.getValue(Cesium.JulianDate.now()) 
      : ent?.properties;
    const last = sat?.last_update ?? 0;
    if (nowSec - last > ttlSec) {
      if (selectedEntity && selectedEntity.id === ent.id) {
        selectedEntity = null;
        renderSelectedInfo(null);
      }
      viewer.entities.remove(ent);
      toRemove.push(id);
    }
  }
  toRemove.forEach(id => delete satEntities[id]);
}

// WebSocket with auto-reconnect
let ws = null;
let reconnectDelay = 1000;

function connectWS() {
  const proto = location.protocol === 'https:' ? 'wss' : 'ws';
  ws = new WebSocket(`${proto}://${location.host}/ws/stream`);

  ws.onopen = () => {
    console.log("WebSocket connected");
    reconnectDelay = 1000;
  };

  ws.onmessage = (ev) => {
    try {
      const msg = JSON.parse(ev.data);
      if (msg.type === 'snapshot') {
        // Use requestAnimationFrame for smooth updates
        if (!pendingUpdate) {
          pendingUpdate = true;
          requestAnimationFrame(() => {
            handleSnapshot(msg.data);
            pendingUpdate = false;
          });
        }
      }
    } catch (e) {
      console.error("WebSocket parse error", e);
    }
  };

  ws.onerror = (e) => {
    console.warn("WebSocket error", e);
  };

  ws.onclose = () => {
    console.log("WebSocket closed; reconnecting…");
    setTimeout(connectWS, reconnectDelay);
    reconnectDelay = Math.min(reconnectDelay * 2, 10000);
  };
}

connectWS();

// Optimized entity management with caching
const collisionCache = new Map();

function updateOrCreateSat(sat) {
  const id = "sat-" + sat.satid;
  const lat = n(sat.satlat, null);
  const lon = n(sat.satlng, null);
  const altKm = n(sat.satalt, 0);

  if (lat == null || lon == null) return;

  const pos = Cesium.Cartesian3.fromDegrees(lon, lat, altKm * 1000);
  let ent = satEntities[id];
  const baseColor = colorFor(sat);

  // Check collision status (cached lookup)
  let alertForSat = collisionCache.get(sat.satid);
  if (!alertForSat) {
    alertForSat = Array.from(collisionAlerts.values()).find(alert =>
      alert.a_id === sat.satid || alert.b_id === sat.satid
    );
    if (alertForSat) {
      collisionCache.set(sat.satid, alertForSat);
    }
  }

  const isInCollision = !!alertForSat;
  let displayColor = baseColor;
  let dotSize = 8;

  if (alertForSat) {
    const severity = alertForSat.severity;
    if (severity === 'imminent') {
      displayColor = Cesium.Color.fromCssColorString("#ff0000");
      dotSize = 12;
    } else if (severity === 'critical') {
      displayColor = Cesium.Color.fromCssColorString("#ff8c00");
      dotSize = 10;
    } else if (severity === 'warning') {
      displayColor = Cesium.Color.fromCssColorString("#ffcc00");
      dotSize = 9;
    }
  }

  if (!ent) {
    ent = viewer.entities.add({
      id,
      name: sat.satname || String(sat.satid),
      position: pos,
      billboard: {
        image: createDotImage(displayColor, dotSize),
        verticalOrigin: Cesium.VerticalOrigin.CENTER,
        scale: isInCollision ? 1.5 : 1.0
      },
      label: {
        text: sat.satname || String(sat.satid),
        font: '12px sans-serif',
        style: Cesium.LabelStyle.FILL_AND_OUTLINE,
        outlineWidth: 2,
        pixelOffset: new Cesium.Cartesian2(10, 0),
        show: false
      },
      properties: sat
    });
    satEntities[id] = ent;
  } else {
    // Only update if position changed significantly (performance optimization)
    const currentPos = ent.position.getValue(Cesium.JulianDate.now());
    if (!currentPos || Cesium.Cartesian3.distance(currentPos, pos) > 1000) {
      ent.position = pos;
    }
    ent.properties = sat;
    
    // Only update image if color/size changed
    const currentImage = ent.billboard.image.getValue();
    const newImage = createDotImage(displayColor, dotSize);
    if (currentImage !== newImage) {
      ent.billboard.image = newImage;
    }
    
    ent.billboard.scale = isInCollision ? 1.5 : 1.0;
    ent.name = sat.satname || String(sat.satid);
    ent.label.text = ent.name;
  }

  // Warning circles for collisions (optimized)
  if (isInCollision && alertForSat) {
    const warningId = `warning-${id}`;
    let warningEnt = viewer.entities.getById(warningId);
    
    if (!warningEnt) {
      warningEnt = viewer.entities.add({
        id: warningId,
        position: pos,
        ellipse: {
          semiMajorAxis: alertForSat.dist_km * 1000 / 2,
          semiMinorAxis: alertForSat.dist_km * 1000 / 2,
          material: Cesium.Color.fromCssColorString(
            alertForSat.severity === 'imminent' ? '#ff0000' :
            alertForSat.severity === 'critical' ? '#ff8c00' :
            '#ffcc00'
          ).withAlpha(0.3),
          outline: true,
          outlineColor: Cesium.Color.fromCssColorString(
            alertForSat.severity === 'imminent' ? '#ff0000' :
            alertForSat.severity === 'critical' ? '#ff8c00' :
            '#ffcc00'
          ),
          height: 0
        }
      });
    } else {
      warningEnt.position = pos;
      const radius = alertForSat.dist_km * 1000 / 2;
      warningEnt.ellipse.semiMajorAxis = radius;
      warningEnt.ellipse.semiMinorAxis = radius;
    }
  }
}

// Snapshot handling with optimizations
function handleSnapshot(data) {
  const sats = data.sats || [];
  const now = Date.now();

  // Throttle UI updates (max 10 FPS for UI)
  if (now - lastUpdateTime < 100) {
    return;
  }
  lastUpdateTime = now;

  // Update stats
  elTotal.textContent = data.counts?.total ?? 0;
  elLEO.textContent = data.counts?.leo ?? 0;
  elGEO.textContent = data.counts?.geo ?? 0;

  const totalAlerts = data.counts?.alerts ?? 0;
  const severity = data.counts?.severity || {};
  
  elAlerts.textContent = totalAlerts;
  if (alertCountBadge) {
    alertCountBadge.textContent = totalAlerts;
  }

  if (severity.imminent > 0 || severity.critical > 0) {
    elAlerts.style.color = 'var(--danger)';
    elAlerts.style.animation = 'pulse 1s infinite';
  } else {
    elAlerts.style.color = '';
    elAlerts.style.animation = '';
  }

  // Update collision alerts map
  collisionAlerts.clear();
  collisionCache.clear();
  (data.alerts || []).forEach(alert => {
    const key = `${Math.min(alert.a_id, alert.b_id)}-${Math.max(alert.a_id, alert.b_id)}`;
    collisionAlerts.set(key, alert);
    collisionCache.set(alert.a_id, alert);
    collisionCache.set(alert.b_id, alert);
  });

  // Remove old warning circles efficiently
  const activeSatIds = new Set();
  collisionAlerts.forEach(alert => {
    activeSatIds.add(alert.a_id);
    activeSatIds.add(alert.b_id);
  });

  viewer.entities.values.forEach(ent => {
    if (ent.id && ent.id.startsWith('warning-')) {
      const satId = parseInt(ent.id.replace('warning-sat-', ''));
      if (!activeSatIds.has(satId)) {
        viewer.entities.remove(ent);
      }
    }
  });

  // Update alerts feed (use DocumentFragment for better performance)
  const fragment = document.createDocumentFragment();
  const severityOrder = { imminent: 0, critical: 1, warning: 2, caution: 3 };
  const sortedAlerts = (data.alerts || []).sort((a, b) => {
    return (severityOrder[a.severity] || 99) - (severityOrder[b.severity] || 99);
  });

  if (sortedAlerts.length > 0) {
    if (sortedAlerts.some(a => a.severity === 'imminent' || a.severity === 'critical')) {
      buzz();
    }

    sortedAlerts.forEach(a => {
      const div = document.createElement('div');
      div.className = `feed-item severity-${a.severity}`;

      let ttcText = '';
      if (a.time_to_collision_seconds) {
        const ttc = a.time_to_collision_seconds;
        if (ttc < 60) {
          ttcText = `${ttc.toFixed(0)}s`;
        } else if (ttc < 3600) {
          ttcText = `${(ttc / 60).toFixed(1)}min`;
        } else {
          ttcText = `${(ttc / 3600).toFixed(1)}hr`;
        }
      }

      const velText = a.relative_velocity_km_s
        ? `${a.relative_velocity_km_s.toFixed(2)} km/s`
        : 'N/A';
      const probText = `${(a.collision_probability * 100).toFixed(0)}%`;

      let avoidanceText = '';
      if (a.avoidance && a.avoidance.recommended_action) {
        const rec = a.avoidance.recommended_action;
        avoidanceText = `<div class="avoidance-recommendation">
          <div>⚠ Avoidance: ${rec.type}</div>
          <div>${rec.recommendation}</div>
          <div>ΔV: ${rec.delta_v_estimate || 'N/A'}</div>
        </div>`;
      }

      div.innerHTML = `
        <div style="flex:1;">
          <div class="sat-name">
            ${a.a} ↔ ${a.b}
            <span class="severity-badge severity-${a.severity}">${a.severity.toUpperCase()}</span>
          </div>
          <div class="sat-meta">
            Distance: ${Number(a.dist_km).toFixed(2)} km
            ${ttcText ? ` • TTC: ${ttcText}` : ''}
            ${a.relative_velocity_km_s ? ` • Vel: ${velText}` : ''}
            • Risk: ${probText}
          </div>
          ${avoidanceText}
        </div>
        <div><button class="btn" onclick="zoomToPair('${a.a.replace(/'/g, "\\'")}','${a.b.replace(/'/g, "\\'")}')">Zoom</button></div>
      `;
      fragment.appendChild(div);
    });
  } else {
    const emptyDiv = document.createElement('div');
    emptyDiv.className = 'feed-empty';
    emptyDiv.textContent = 'No active collision alerts';
    fragment.appendChild(emptyDiv);
  }

  alertsFeed.innerHTML = '';
  alertsFeed.appendChild(fragment);

  // Update satellites (batch update)
  sats.forEach(updateOrCreateSat);
  pruneStaleEntities(Math.floor(Date.now() / 1000));
}

// Zoom helpers
window.zoomToPair = function(nameA, nameB) {
  let entA = null, entB = null;
  for (const k in satEntities) {
    const e = satEntities[k];
    if (e.name === nameA) entA = e;
    if (e.name === nameB) entB = e;
  }
  if (entA && entB) {
    const t = Cesium.JulianDate.now();
    const pA = entA.position.getValue(t);
    const pB = entB.position.getValue(t);
    if (pA && pB) {
      const mid = Cesium.Cartesian3.midpoint(pA, pB, new Cesium.Cartesian3());
      viewer.camera.flyTo({ destination: mid, duration: 1.2 });
    }
  }
};

function zoomToEntity(ent) {
  const t = Cesium.JulianDate.now();
  const p = ent.position.getValue(t);
  if (p) viewer.camera.flyTo({ destination: p, duration: 1.0 });
}

// Selection handling
function renderSelectedInfo(sat) {
  if (!sat) {
    satInfo.innerHTML = `
      <div class="info-placeholder">
        <span class="info-icon">👆</span>
        <p>Click a satellite on the globe to view details</p>
      </div>
    `;
    return;
  }

  const lat = n(sat.satlat, null);
  const lon = n(sat.satlng, null);
  const alt = n(sat.satalt, null);
  const last = sat.last_update ? new Date(sat.last_update * 1000).toLocaleString() : "–";

  satInfo.innerHTML = `
    <div style="font-weight:700; font-size:16px; margin-bottom:12px;">${sat.satname || sat.satid}</div>
    <div class="sat-meta" style="margin-bottom:6px;"><strong>Category:</strong> ${sat.category || "–"}</div>
    <div class="sat-meta" style="margin-bottom:6px;"><strong>Position:</strong> ${lat == null || lon == null ? "–" : `${Math.abs(lat).toFixed(2)}° ${lat >= 0 ? "N" : "S"}, ${Math.abs(lon).toFixed(2)}° ${lon >= 0 ? "E" : "W"}`}</div>
    <div class="sat-meta" style="margin-bottom:6px;"><strong>Altitude:</strong> ${alt != null ? alt.toFixed(1) : "–"} km</div>
    <div class="sat-meta" style="margin-bottom:12px;"><strong>Last update:</strong> ${last}</div>
    <div style="display:flex; gap:8px;">
      <button class="btn" id="btn-zoom-sel">Zoom</button>
      <button class="btn" id="btn-copy-id">Copy ID</button>
    </div>
  `;

  document.getElementById('btn-zoom-sel').onclick = () => {
    if (selectedEntity) zoomToEntity(selectedEntity);
  };

  document.getElementById('btn-copy-id').onclick = async () => {
    try {
      await navigator.clipboard.writeText(String(sat.satid));
      const b = document.getElementById('btn-copy-id');
      b.textContent = "Copied!";
      setTimeout(() => b.textContent = "Copy ID", 800);
    } catch (e) {
      console.warn('Clipboard error:', e);
    }
  };
}

// Optimized event handlers
const handler = new Cesium.ScreenSpaceEventHandler(viewer.scene.canvas);

handler.setInputAction(function(click) {
  const picked = viewer.scene.pick(click.position);
  if (Cesium.defined(picked) && picked.id) {
    if (selectedEntity && selectedEntity !== picked.id) {
      selectedEntity.label.show = false;
    }
    selectedEntity = picked.id;
    if (selectedEntity.label) selectedEntity.label.show = true;

    const bag = selectedEntity.properties;
    const sat = bag && typeof bag.getValue === 'function'
      ? bag.getValue(Cesium.JulianDate.now())
      : bag;
    renderSelectedInfo(sat || null);
  }
}, Cesium.ScreenSpaceEventType.LEFT_CLICK);

// Throttled mouse move handler for better performance
const throttledMouseMove = throttle(function(movement) {
  const picked = viewer.scene.pick(movement.endPosition);
  for (const k in satEntities) {
    const e = satEntities[k];
    if (!e) continue;
    if (selectedEntity && e.id === selectedEntity.id) {
      e.label.show = true;
    } else {
      e.label.show = (picked && picked.id && picked.id.id === e.id);
    }
  }
}, 50); // Update labels at max 20 FPS

handler.setInputAction(throttledMouseMove, Cesium.ScreenSpaceEventType.MOUSE_MOVE);

// Initial camera position
viewer.camera.flyHome(0);
