/* ==========================================================================
   Atlas Forestier — Parcelle OY N° 175 · Méolans-Revel
   Interactive WebGIS Application (4 Thematic Cartographic Layers)
   ========================================================================== */

(() => {
  'use strict';

  /* ------------------------------------------------------------------------
     1. Configuration, Basemaps & Palettes
     ------------------------------------------------------------------------ */
  const BASEMAPS = {
    topo: {
      name: 'OpenTopoMap (Open-Source)',
      thumb: 'linear-gradient(135deg, #d9e8c5 0%, #c8b89a 50%, #9ab8d3 100%)',
      layer: L.tileLayer('https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png', {
        maxZoom: 17,
        maxNativeZoom: 15,
        attribution: '&copy; OpenStreetMap, SRTM | &copy; OpenTopoMap (CC-BY-SA)'
      })
    },
    osm_fr: {
      name: 'OpenStreetMap FR (Gratuit)',
      thumb: 'linear-gradient(135deg, #eef0ec 0%, #cde4b8 50%, #a5c9e8 100%)',
      layer: L.tileLayer('https://{s}.tile.openstreetmap.fr/osmfr/{z}/{x}/{y}.png', {
        maxZoom: 19,
        attribution: '&copy; OpenStreetMap France (ODbL)'
      })
    },
    osm: {
      name: 'OpenStreetMap Standard',
      thumb: 'linear-gradient(135deg, #f2efe9 0%, #d4e8c4 50%, #aad3df 100%)',
      layer: L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
        maxZoom: 19,
        attribution: '&copy; OpenStreetMap contributors (ODbL)'
      })
    },
    ign_plan: {
      name: 'Plan IGN v2 (Open Data)',
      thumb: 'linear-gradient(135deg, #e8f0d8 0%, #f5ebd6 50%, #b7d7eb 100%)',
      layer: L.tileLayer('https://data.geopf.fr/wmts?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0&LAYER=GEOGRAPHICALGRIDSYSTEMS.PLANIGNV2&STYLE=normal&FORMAT=image/png&TILEMATRIXSET=PM&TILEMATRIX={z}&TILEROW={y}&TILECOL={x}', {
        maxZoom: 18,
        attribution: '&copy; IGN Géoplateforme — Plan IGN v2 (Licence Ouverte)'
      })
    },
    ign_ortho: {
      name: 'Satellite IGN Ortho',
      thumb: 'linear-gradient(135deg, #273c2c 0%, #3d5245 50%, #1d2d3a 100%)',
      layer: L.tileLayer('https://data.geopf.fr/wmts?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0&LAYER=ORTHOIMAGERY.ORTHOPHOTOS&STYLE=normal&FORMAT=image/jpeg&TILEMATRIXSET=PM&TILEMATRIX={z}&TILEROW={y}&TILECOL={x}', {
        maxZoom: 19,
        attribution: '&copy; IGN Géoplateforme — BD ORTHO (Licence Ouverte)'
      })
    },
    dark: {
      name: 'Carto Dark',
      thumb: 'linear-gradient(135deg, #1e293b 0%, #0f172a 100%)',
      layer: L.tileLayer('https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}.png', {
        maxZoom: 19,
        attribution: '&copy; OpenStreetMap &copy; CARTO'
      })
    }
  };

  const PRESET_META = {
    localisation: {
      label: 'Carte 1 — Localisation (Méolans-Revel)',
      dot: '#f59e0b'
    },
    morphologie: {
      label: 'Carte 2 — Morphologie du terrain',
      dot: '#15803d'
    },
    sols: {
      label: 'Carte 3 — Répartition du sol',
      dot: '#8b7355'
    },
    recouvrement: {
      label: 'Carte 4 — Recouvrement du sol',
      dot: '#1c8241'
    },
    pente: {
      label: 'Carte 5 — Pourcentage de pente',
      dot: '#e31a1c'
    }
  };

  const SLOPE_PALETTES = {
    qgis: {
      css: 'linear-gradient(90deg, #fff5a5 0%, #fed976 20%, #fe9e42 40%, #fc5c2a 60%, #da1e1a 80%, #9e0020 100%)',
      stops: [
        [0.00, [255, 245, 165]],
        [0.20, [254, 217, 118]],
        [0.40, [254, 158, 66]],
        [0.60, [252, 92, 42]],
        [0.80, [218, 30, 26]],
        [1.00, [158, 0, 32]]
      ]
    },
    risque: {
      css: 'linear-gradient(90deg, #bbf7d0 0%, #4ade80 25%, #facc15 50%, #f97316 75%, #dc2626 100%)',
      stops: [
        [0.00, [187, 247, 208]],
        [0.25, [74, 222, 128]],
        [0.50, [250, 204, 21]],
        [0.75, [249, 115, 22]],
        [1.00, [220, 38, 38]]
      ]
    },
    relief: {
      css: 'linear-gradient(90deg, #e0f2fe 0%, #7dd3fc 25%, #6366f1 55%, #9333ea 80%, #4c1d95 100%)',
      stops: [
        [0.00, [224, 242, 254]],
        [0.25, [125, 211, 252]],
        [0.55, [99, 102, 241]],
        [0.80, [147, 51, 234]],
        [1.00, [76, 29, 149]]
      ]
    }
  };

  function getSlopeColor(pct, paletteKey = 'qgis') {
    const pal = SLOPE_PALETTES[paletteKey] || SLOPE_PALETTES.qgis;
    const t = Math.max(0, Math.min(1, pct / 100));
    const stops = pal.stops;
    for (let i = 0; i < stops.length - 1; i++) {
      const [t0, c0] = stops[i];
      const [t1, c1] = stops[i + 1];
      if (t <= t1) {
        const u = (t - t0) / Math.max(1e-6, t1 - t0);
        const r = Math.round(c0[0] + (c1[0] - c0[0]) * u);
        const g = Math.round(c0[1] + (c1[1] - c0[1]) * u);
        const b = Math.round(c0[2] + (c1[2] - c0[2]) * u);
        return `rgb(${r},${g},${b})`;
      }
    }
    const last = stops[stops.length - 1][1];
    return `rgb(${last[0]},${last[1]},${last[2]})`;
  }

  const SOL_COLORS = {
    'Rendisol': '#e5cf8e',
    'Lithosol': '#8b7355',
    'Rankosol': '#c98a82'
  };

  const REC_COLORS = {
    'Conifère':    '#1c8241',
    'Pelouse':     '#9fd39c',
    'Broussaille': '#0b4619',
    'Feuillu':     '#4aa96c',
    'Sol nu':      '#d8eed6'
  };

  /* ------------------------------------------------------------------------
     2. Application State
     ------------------------------------------------------------------------ */
  const state = {
    activeBasemap: 'topo',
    activePreset: 'pente',
    opacity: 0.85,
    minContourAlt: 1650,
    slopeMin: 0,
    slopeMax: 100,
    slopePalette: 'qgis',
    filterSol: 'all',
    filterRec: 'all',
    layers: {
      dep04: false,
      commune: true,
      parcelle: true,
      pin: false,
      foret: false,
      contours: true,
      hydro: false,
      flow: false,
      routes: false,
      sols: false,
      recouvrement: false,
      pente: true
    },
    measureMode: false,
    measurePoints: [],
    darkMode: false
  };

  /* ------------------------------------------------------------------------
     3. Initialize Leaflet Map (SVG Renderer for Crisp Patterns & Polygons)
     ------------------------------------------------------------------------ */
  const centroid = parcelleData.properties.centroid || [44.36715, 6.48772];

  const map = L.map('map', {
    center: centroid,
    zoom: 15,
    zoomControl: false,
    preferCanvas: false
  });

  BASEMAPS.topo.layer.addTo(map);
  L.control.scale({ imperial: false, metric: true, position: 'bottomleft' }).addTo(map);

  // Automatic fallback to OpenStreetMap FR if OpenTopoMap tiles ever fail
  let topoErrorCount = 0;
  BASEMAPS.topo.layer.on('tileerror', () => {
    topoErrorCount++;
    if (topoErrorCount === 4 && state.activeBasemap === 'topo') {
      map.removeLayer(BASEMAPS.topo.layer);
      BASEMAPS.osm_fr.layer.addTo(map);
      state.activeBasemap = 'osm_fr';
      document.querySelectorAll('.basemap-option').forEach(o => o.classList.toggle('active', o.dataset.bm === 'osm_fr'));
      showToast('Bascule automatique sur OpenStreetMap FR');
    }
  });

  // Create custom panes for exact cartographic z-ordering
  map.createPane('pane-context');   map.getPane('pane-context').style.zIndex = 310;
  map.createPane('pane-thematic');  map.getPane('pane-thematic').style.zIndex = 340;
  map.createPane('pane-contours');  map.getPane('pane-contours').style.zIndex = 370;
  map.createPane('pane-hydro');     map.getPane('pane-hydro').style.zIndex = 380;
  map.createPane('pane-routes');    map.getPane('pane-routes').style.zIndex = 390;
  map.createPane('pane-parcelle');  map.getPane('pane-parcelle').style.zIndex = 410;
  map.createPane('pane-labels');    map.getPane('pane-labels').style.zIndex = 430;

  // Inject SVG Conifer Triangle Pattern into the thematic SVG pane
  function ensureConiferSvgPattern() {
    const pane = map.getPane('pane-thematic');
    if (!pane) return;
    const svg = pane.querySelector('svg');
    if (!svg || svg.querySelector('#conifer-pattern')) return;
    const ns = 'http://www.w3.org/2000/svg';
    let defs = svg.querySelector('defs');
    if (!defs) {
      defs = document.createElementNS(ns, 'defs');
      svg.insertBefore(defs, svg.firstChild);
    }
    const pattern = document.createElementNS(ns, 'pattern');
    pattern.setAttribute('id', 'conifer-pattern');
    pattern.setAttribute('width', '22');
    pattern.setAttribute('height', '22');
    pattern.setAttribute('patternUnits', 'userSpaceOnUse');

    const bg = document.createElementNS(ns, 'rect');
    bg.setAttribute('width', '22');
    bg.setAttribute('height', '22');
    bg.setAttribute('fill', '#83cc7e');
    pattern.appendChild(bg);

    const tri1 = document.createElementNS(ns, 'polygon');
    tri1.setAttribute('points', '6,3 2.5,10 9.5,10');
    tri1.setAttribute('fill', '#146c2e');
    pattern.appendChild(tri1);

    const tri2 = document.createElementNS(ns, 'polygon');
    tri2.setAttribute('points', '17,13 13.5,20 20.5,20');
    tri2.setAttribute('fill', '#146c2e');
    pattern.appendChild(tri2);

    defs.appendChild(pattern);
  }

  /* ------------------------------------------------------------------------
     4. Helpers
     ------------------------------------------------------------------------ */
  function showToast(msg) {
    const toast = document.getElementById('toast');
    toast.textContent = msg;
    toast.classList.add('visible');
    clearTimeout(showToast._timer);
    showToast._timer = setTimeout(() => toast.classList.remove('visible'), 2500);
  }

  function formatHa(v) {
    return `${Number(v || 0).toFixed(2).replace('.', ',')} ha`;
  }

  /* ------------------------------------------------------------------------
     5. Build All 4 Thematic Map Layers
     ------------------------------------------------------------------------ */

  // --- CARTE 1: LOCALISATION ---
  const dep04Layer = L.geoJSON(departement04Data, {
    pane: 'pane-context',
    style: {
      color: '#475569',
      weight: 2,
      fillColor: '#94a3b8',
      fillOpacity: 0.14
    },
    onEachFeature: (f, l) => {
      l.bindPopup(`
        <div class="poi-popup">
          <div class="poi-popup-head"><span class="poi-popup-cat" style="background:#475569">Département 04</span></div>
          <div class="poi-popup-title">Alpes-de-Haute-Provence</div>
          <div class="poi-popup-desc">Source : IGN BD TOPO / Admin Express.</div>
        </div>`);
    }
  });

  const communeLayer = L.geoJSON(communeData, {
    pane: 'pane-context',
    style: {
      color: '#334155',
      weight: 2.2,
      dashArray: '6 5',
      fillColor: '#cbd5e1',
      fillOpacity: 0.14
    },
    onEachFeature: (f, l) => {
      const p = f.properties || {};
      l.bindPopup(`
        <div class="poi-popup">
          <div class="poi-popup-head"><span class="poi-popup-cat" style="background:#334155">Commune · INSEE ${p.code}</span></div>
          <div class="poi-popup-title">${p.nom}</div>
          <div class="poi-popup-desc">
            <strong>Superficie communale :</strong> ${Number(p.surface_ha).toLocaleString('fr-FR')} ha<br/>
            <strong>Population :</strong> ~${p.population} habitants
          </div>
        </div>`);
    }
  });

  const parcelleOutlineLayer = L.geoJSON(parcelleData, {
    pane: 'pane-parcelle',
    style: {
      color: '#0f172a',
      weight: 2.6,
      fillColor: '#0f766e',
      fillOpacity: 0.03
    },
    onEachFeature: (f, l) => {
      const p = f.properties;
      l.bindPopup(`
        <div class="poi-popup">
          <div class="poi-popup-head">
            <span class="poi-popup-cat" style="background:#15803d">Parcelle d'étude</span>
            <span class="poi-popup-elev">${p.alt_min}–${p.alt_max} m</span>
          </div>
          <div class="poi-popup-title">Parcelle ${p.section} N° ${p.numero}</div>
          <div class="poi-popup-desc">
            <strong>IDU Cadastre :</strong> ${p.idu}<br/>
            <strong>Commune :</strong> ${p.commune} (${p.code_insee})<br/>
            <strong>Superficie :</strong> ${formatHa(p.surface_ha)} (${p.surface_m2.toLocaleString('fr-FR')} m²)<br/>
            <strong>Altitude moyenne :</strong> ${p.alt_moy} m
          </div>
        </div>`);
    }
  });

  const locationPinLayer = L.layerGroup([
    L.marker(centroid, {
      pane: 'pane-labels',
      icon: L.divIcon({
        className: '',
        html: `<div class="loc-pin-wrap"><div class="loc-pin-dot"></div><div class="loc-pin-label">Parcelle OY N° 175</div></div>`,
        iconSize: [140, 46],
        iconAnchor: [70, 9]
      })
    })
  ]);

  // --- CARTE 2: MORPHOLOGIE DU TERRAIN ---
  const foretConiferesLayer = L.geoJSON(parcelleData, {
    pane: 'pane-thematic',
    style: () => ({
      color: '#166534',
      weight: 1.5,
      fillColor: 'url(#conifer-pattern)',
      fillOpacity: state.opacity
    }),
    onEachFeature: (f, l) => {
      l.bindTooltip('<strong>Forêt Conifères</strong> · Parcelle OY 175 (48,69 ha)', { sticky: true });
    }
  });

  const contoursGroup = L.layerGroup();
  function renderContours() {
    contoursGroup.clearLayers();
    const filtered = {
      type: 'FeatureCollection',
      features: (contoursData.features || []).filter(f => f.properties.altitude >= state.minContourAlt)
    };

    L.geoJSON(filtered, {
      pane: 'pane-contours',
      style: (f) => ({
        color: f.properties.majeure ? '#6b4c35' : '#967259',
        weight: f.properties.majeure ? 1.8 : 0.95,
        opacity: f.properties.majeure ? 0.92 : 0.7
      }),
      onEachFeature: (f, l) => {
        const alt = f.properties.altitude;
        l.bindTooltip(`Courbe de niveau : <strong>${alt} m</strong>`, { sticky: true });
        if (f.properties.majeure) {
          const coords = f.geometry.coordinates;
          if (coords && coords.length >= 4) {
            const mid = coords[Math.floor(coords.length / 2)];
            L.marker([mid[1], mid[0]], {
              pane: 'pane-labels',
              interactive: false,
              icon: L.divIcon({
                className: '',
                html: `<div class="contour-label">${alt} m</div>`,
                iconSize: [42, 16],
                iconAnchor: [21, 8]
              })
            }).addTo(contoursGroup);
          }
        }
      }
    }).addTo(contoursGroup);
  }

  // Routes (double stroke casing black + inner white like QGIS map)
  const routesGroup = L.layerGroup();
  L.geoJSON(routesData, {
    pane: 'pane-routes',
    style: { color: '#0f172a', weight: 6.5, lineCap: 'round', lineJoin: 'round', opacity: 0.95 }
  }).addTo(routesGroup);
  L.geoJSON(routesData, {
    pane: 'pane-routes',
    style: { color: '#ffffff', weight: 3.4, lineCap: 'round', lineJoin: 'round', opacity: 1 },
    onEachFeature: (f, l) => {
      const p = f.properties;
      l.bindPopup(`
        <div class="poi-popup">
          <div class="poi-popup-head"><span class="poi-popup-cat" style="background:#0f172a">Route · BD TOPO</span></div>
          <div class="poi-popup-title">${p.nom}</div>
          <div class="poi-popup-desc"><strong>Nature :</strong> ${p.nature}<br/><strong>Largeur estimée :</strong> ${p.largeur} m</div>
        </div>`);
    }
  }).addTo(routesGroup);

  // Hydrography
  const hydroLayer = L.geoJSON(hydroData, {
    pane: 'pane-hydro',
    style: {
      color: '#2563eb',
      weight: 2.2,
      opacity: 0.9,
      dashArray: '5 3'
    },
    onEachFeature: (f, l) => {
      const p = f.properties;
      l.bindPopup(`
        <div class="poi-popup">
          <div class="poi-popup-head"><span class="poi-popup-cat" style="background:#2563eb">Réseau hydrographique</span></div>
          <div class="poi-popup-title">${p.nom}</div>
          <div class="poi-popup-desc">
            <strong>Nature :</strong> ${p.nature}<br/>
            <strong>Régime :</strong> ${p.regime}<br/>
            <strong>Écoulement :</strong> ${p.alt_amont} m &rarr; ${p.alt_aval} m
          </div>
        </div>`);
    }
  });

  // Flow direction arrows (sens_écoulement)
  const flowArrowsGroup = L.layerGroup();
  (flowArrowsData || []).forEach(pt => {
    L.marker([pt.lat, pt.lon], {
      pane: 'pane-labels',
      interactive: false,
      icon: L.divIcon({
        className: '',
        html: `<div class="flow-arrow-icon" style="transform: rotate(${pt.angle - 90}deg);">&raquo;</div>`,
        iconSize: [14, 14],
        iconAnchor: [7, 7]
      })
    }).addTo(flowArrowsGroup);
  });

  // --- CARTE 3: RÉPARTITION DU SOL ---
  const solsGroup = L.layerGroup();
  function renderSols() {
    solsGroup.clearLayers();
    const feats = (solsData.features || []).filter(f =>
      state.filterSol === 'all' || f.properties.type_sol === state.filterSol
    );
    L.geoJSON({ type: 'FeatureCollection', features: feats }, {
      pane: 'pane-thematic',
      style: (f) => ({
        color: '#3f3426',
        weight: 1.1,
        opacity: 0.7,
        fillColor: f.properties.color || SOL_COLORS[f.properties.type_sol] || '#ccc',
        fillOpacity: state.opacity
      }),
      onEachFeature: (f, l) => {
        const p = f.properties;
        l.on('mouseover', () => l.setStyle({ weight: 2.5, color: '#0f172a', fillOpacity: Math.min(1, state.opacity + 0.12) }));
        l.on('mouseout', () => l.setStyle({ weight: 1.1, color: '#3f3426', fillOpacity: state.opacity }));
        l.bindTooltip(`<strong>${p.type_sol}</strong> · ${p.pct_parcelle}% (${formatHa(solsStats[p.type_sol])})`, { sticky: true });
        l.bindPopup(`
          <div class="poi-popup">
            <div class="poi-popup-head">
              <span class="poi-popup-cat" style="background:${p.color}; color:${p.type_sol === 'Rendisol' ? '#1e293b' : '#fff'}">Type de sol</span>
              <span class="poi-popup-elev">${p.pct_parcelle} %</span>
            </div>
            <div class="poi-popup-title">${p.type_sol}</div>
            <div class="poi-popup-desc">
              ${p.desc}<br/><br/>
              <strong>Surface totale :</strong> ${formatHa(solsStats[p.type_sol])}<br/>
              <strong>Profondeur :</strong> ${p.profondeur}<br/>
              <strong>Perméabilité :</strong> ${p.permeabilite}
            </div>
          </div>`);
      }
    }).addTo(solsGroup);
  }

  // --- CARTE 4: RECOUVREMENT DU SOL ---
  const recouvrementGroup = L.layerGroup();
  function renderRecouvrement() {
    recouvrementGroup.clearLayers();
    const feats = (recouvrementData.features || []).filter(f =>
      state.filterRec === 'all' || f.properties.habillage === state.filterRec
    );
    L.geoJSON({ type: 'FeatureCollection', features: feats }, {
      pane: 'pane-thematic',
      style: (f) => ({
        color: '#0f2918',
        weight: f.properties.habillage === 'Conifère' ? 0.8 : 1.1,
        opacity: 0.65,
        fillColor: f.properties.color || REC_COLORS[f.properties.habillage] || '#1c8241',
        fillOpacity: state.opacity
      }),
      onEachFeature: (f, l) => {
        const p = f.properties;
        l.on('mouseover', () => l.setStyle({ weight: 2.4, color: '#0f172a', fillOpacity: Math.min(1, state.opacity + 0.12) }));
        l.on('mouseout', () => l.setStyle({ weight: p.habillage === 'Conifère' ? 0.8 : 1.1, color: '#0f2918', fillOpacity: state.opacity }));
        l.bindTooltip(`<strong>${p.habillage}</strong> · ${p.pct_parcelle}% (${formatHa(recouvrementStats[p.habillage])})`, { sticky: true });
        l.bindPopup(`
          <div class="poi-popup">
            <div class="poi-popup-head">
              <span class="poi-popup-cat" style="background:${p.color}; color:${['Pelouse','Sol nu'].includes(p.habillage) ? '#0f172a' : '#fff'}">Recouvrement du sol</span>
              <span class="poi-popup-elev">${p.pct_parcelle} %</span>
            </div>
            <div class="poi-popup-title">${p.habillage}</div>
            <div class="poi-popup-desc">
              ${p.desc}<br/><br/>
              <strong>Surface totale :</strong> ${formatHa(recouvrementStats[p.habillage])}<br/>
              <strong>Zone perméable :</strong> Oui (couvert naturel)
            </div>
          </div>`);
      }
    }).addTo(recouvrementGroup);
  }

  // --- CARTE 5: POURCENTAGE DE PENTE ---
  const penteGroup = L.layerGroup();
  function renderPente() {
    penteGroup.clearLayers();
    const allFeats = (typeof penteData !== 'undefined' && penteData.features) ? penteData.features : [];
    const totalHa = allFeats.reduce((acc, f) => acc + (f.properties.surface_ha || 0), 0) || 1;
    const feats = allFeats.filter(f => {
      const pMin = f.properties.pente_min;
      const pMax = f.properties.pente_max;
      return pMax > state.slopeMin && pMin < state.slopeMax;
    });

    const filteredHa = feats.reduce((acc, f) => acc + (f.properties.surface_ha || 0), 0);
    const pctSurf = Math.min(100, Math.round((filteredHa / totalHa) * 100));
    const summaryEl = document.getElementById('slope-live-summary');
    if (summaryEl) {
      summaryEl.textContent = `Zones ${state.slopeMin}% – ${state.slopeMax}% : ${formatHa(filteredHa)} (${pctSurf} %) · Moy. ${penteStats.moy}%`;
    }

    L.geoJSON({ type: 'FeatureCollection', features: feats }, {
      pane: 'pane-thematic',
      style: (f) => {
        const col = getSlopeColor(f.properties.pente_moy, state.slopePalette);
        return {
          color: col,
          weight: 0.6,
          opacity: state.opacity,
          fillColor: col,
          fillOpacity: state.opacity
        };
      },
      onEachFeature: (f, l) => {
        const p = f.properties;
        const col = getSlopeColor(p.pente_moy, state.slopePalette);
        l.on('mouseover', () => l.setStyle({ weight: 2, color: '#0f172a', fillOpacity: Math.min(1, state.opacity + 0.12) }));
        l.on('mouseout', () => l.setStyle({ weight: 0.6, color: col, fillOpacity: state.opacity }));
        l.bindTooltip(`<strong>Pente : ${p.classe}</strong> (moy. ~${p.pente_moy} %)`, { sticky: true });
        l.bindPopup(`
          <div class="poi-popup">
            <div class="poi-popup-head">
              <span class="poi-popup-cat" style="background:${col}; color:${p.pente_moy < 35 ? '#0f172a' : '#fff'}">Pourcentage de pente</span>
              <span class="poi-popup-elev">~${p.pente_moy} %</span>
            </div>
            <div class="poi-popup-title">Classe ${p.classe}</div>
            <div class="poi-popup-desc">
              <strong>Surface de cette zone :</strong> ${formatHa(p.surface_ha)}<br/>
              <strong>Exploitabilité :</strong> ${p.exploitabilite}<br/>
              <strong>Pente moyenne parcelle :</strong> ${penteStats.moy} %
            </div>
          </div>`);
      }
    }).addTo(penteGroup);
  }

  /* ------------------------------------------------------------------------
     6. Sync Layers, Presets & Dynamic Legend
     ------------------------------------------------------------------------ */
  const LAYER_MAP = {
    dep04: dep04Layer,
    commune: communeLayer,
    parcelle: parcelleOutlineLayer,
    pin: locationPinLayer,
    foret: foretConiferesLayer,
    contours: contoursGroup,
    hydro: hydroLayer,
    flow: flowArrowsGroup,
    routes: routesGroup,
    sols: solsGroup,
    recouvrement: recouvrementGroup,
    pente: penteGroup
  };

  function syncLayersToMap() {
    Object.entries(LAYER_MAP).forEach(([key, layer]) => {
      const want = !!state.layers[key];
      const has = map.hasLayer(layer);
      if (want && !has) layer.addTo(map);
      if (!want && has) map.removeLayer(layer);

      const cb = document.getElementById(`toggle-${key}`);
      if (cb) cb.checked = want;
    });

    if (state.layers.foret) {
      foretConiferesLayer.setStyle({ fillOpacity: state.opacity });
      setTimeout(ensureConiferSvgPattern, 0);
    }
    updateLegend();
  }

  function applyPreset(presetName, doZoom = true) {
    state.activePreset = presetName;

    // Reset thematic layers cleanly
    const base = {
      dep04: false, commune: true, parcelle: true, pin: false,
      foret: false, contours: false, hydro: false, flow: false, routes: false,
      sols: false, recouvrement: false, pente: false
    };

    if (presetName === 'localisation') {
      Object.assign(base, { dep04: true, commune: true, parcelle: true, pin: true });
    } else if (presetName === 'morphologie') {
      Object.assign(base, { foret: true, contours: true, hydro: true, flow: true, routes: true });
    } else if (presetName === 'sols') {
      Object.assign(base, { sols: true, contours: true, hydro: true, flow: true, routes: true });
    } else if (presetName === 'recouvrement') {
      Object.assign(base, { recouvrement: true, parcelle: true });
    } else if (presetName === 'pente') {
      Object.assign(base, { pente: true, contours: true, parcelle: true });
    }

    state.layers = base;
    renderContours();
    renderSols();
    renderRecouvrement();
    renderPente();
    syncLayersToMap();

    // Update UI preset cards & top pill
    document.querySelectorAll('.map-card').forEach(btn => {
      btn.classList.toggle('active', btn.dataset.preset === presetName);
    });
    const meta = PRESET_META[presetName];
    if (meta) {
      document.getElementById('active-map-label').textContent = meta.label;
      document.getElementById('active-map-dot').style.background = meta.dot;
    }

    if (doZoom) {
      if (presetName === 'localisation') zoomToCommune();
      else zoomToParcelle();
    }
  }

  function updateLegend() {
    const body = document.getElementById('legend-body');
    const sections = [];

    if (state.layers.dep04 || state.layers.commune || state.layers.pin) {
      sections.push(`
        <div>
          <div class="legend-section-label">Localisation</div>
          ${state.layers.pin ? `<div class="legend-item"><span class="legend-item-left"><span class="legend-swatch" style="background:#f59e0b; border-radius:50%; width:12px; height:12px;"></span>Parcelle OY 175</span></div>` : ''}
          ${state.layers.commune ? `<div class="legend-item"><span class="legend-item-left"><span class="legend-swatch" style="background:rgba(148,163,184,0.2); border:1.5px dashed #334155;"></span>Méolans-Revel</span></div>` : ''}
          ${state.layers.dep04 ? `<div class="legend-item"><span class="legend-item-left"><span class="legend-swatch" style="background:rgba(100,116,139,0.15); border:1.5px solid #475569;"></span>Département 04</span></div>` : ''}
        </div>`);
    }

    if (state.layers.foret || state.layers.contours || state.layers.hydro || state.layers.routes) {
      sections.push(`
        <div>
          <div class="legend-section-label">Morphologie du terrain</div>
          ${state.layers.foret ? `<div class="legend-item"><span class="legend-item-left"><span class="legend-swatch" style="background:#83cc7e; border:1px solid #166534;"></span>Forêt Conifères</span></div>` : ''}
          ${state.layers.routes ? `<div class="legend-item"><span class="legend-item-left"><span class="legend-line" style="background:#fff; border:1.5px solid #0f172a; height:6px;"></span>Route forestière</span></div>` : ''}
          ${state.layers.hydro ? `<div class="legend-item"><span class="legend-item-left"><span class="legend-line" style="background:#2563eb;"></span>Réseau hydrographique</span></div>` : ''}
          ${state.layers.flow ? `<div class="legend-item"><span class="legend-item-left"><span style="color:#2563eb; font-weight:900; width:20px; text-align:center;">&raquo;</span>Sens d'écoulement</span></div>` : ''}
          ${state.layers.contours ? `<div class="legend-item"><span class="legend-item-left"><span class="legend-line" style="background:#7c5a43; height:2px;"></span>Courbe de niveau (25 m)</span></div>` : ''}
        </div>`);
    }

    if (state.layers.sols) {
      const totSol = Object.values(solsStats).reduce((a, b) => a + b, 0) || 1;
      sections.push(`
        <div>
          <div class="legend-section-label">Type de sol</div>
          ${['Rendisol', 'Lithosol', 'Rankosol'].map(n => `
            <div class="legend-item" style="opacity:${state.filterSol === 'all' || state.filterSol === n ? 1 : 0.35}">
              <span class="legend-item-left"><span class="legend-swatch" style="background:${SOL_COLORS[n]};"></span>${n}</span>
              <span class="legend-count">${Math.round((solsStats[n] || 0) / totSol * 100)} %</span>
            </div>`).join('')}
        </div>`);
    }

    if (state.layers.recouvrement) {
      const totRec = Object.values(recouvrementStats).reduce((a, b) => a + b, 0) || 1;
      sections.push(`
        <div>
          <div class="legend-section-label">Habillage du sol</div>
          ${['Conifère', 'Pelouse', 'Broussaille', 'Feuillu', 'Sol nu'].map(n => {
            const pct = ((recouvrementStats[n] || 0) / totRec * 100);
            return `
            <div class="legend-item" style="opacity:${state.filterRec === 'all' || state.filterRec === n ? 1 : 0.35}">
              <span class="legend-item-left"><span class="legend-swatch" style="background:${REC_COLORS[n]}; border:1px solid rgba(0,0,0,0.15);"></span>${n}</span>
              <span class="legend-count">${pct < 0.5 && pct > 0 ? '<1' : Math.round(pct)} %</span>
            </div>`;
          }).join('')}
          <div class="legend-item">
            <span class="legend-item-left"><span class="legend-swatch" style="background:#ffffff; border:1.5px solid #0f172a;"></span>Zone perméable</span>
            <span class="legend-count">100 %</span>
          </div>
        </div>`);
    }

    if (state.layers.pente) {
      const pal = SLOPE_PALETTES[state.slopePalette] || SLOPE_PALETTES.qgis;
      sections.push(`
        <div>
          <div class="legend-section-label">Pourcentage de pente (${state.slopeMin}% – ${state.slopeMax}%)</div>
          <div class="legend-gradient-bar" style="background:${pal.css};"></div>
          <div class="legend-gradient-labels">
            <span>0 %</span>
            <span>50 %</span>
            <span>100 %</span>
          </div>
          <div class="legend-item" style="margin-top:3px;">
            <span class="legend-item-left">Pente moyenne parcelle</span>
            <span class="legend-count">${penteStats.moy} %</span>
          </div>
        </div>`);
    }

    sections.push(`
      <div>
        <div class="legend-section-label">Périmètre</div>
        <div class="legend-item">
          <span class="legend-item-left"><span class="legend-swatch" style="background:transparent; border:2px solid #0f172a;"></span>Parcelle d'étude (OY 175)</span>
          <span class="legend-count">48,69 ha</span>
        </div>
      </div>`);

    body.innerHTML = sections.join('');
  }

  /* ------------------------------------------------------------------------
     7. Stat Bars & Detail Drawer
     ------------------------------------------------------------------------ */
  function buildStatBars() {
    const totSol = Object.values(solsStats).reduce((a, b) => a + b, 0) || 1;
    document.getElementById('sol-bars').innerHTML = ['Rendisol', 'Lithosol', 'Rankosol'].map(n => {
      const ha = solsStats[n] || 0;
      const pct = (ha / totSol * 100).toFixed(1);
      return `
        <div class="stat-bar-row">
          <span class="stat-bar-name">${n}</span>
          <div class="stat-bar-track"><div class="stat-bar-fill" style="width:${pct}%; background:${SOL_COLORS[n]};"></div></div>
          <span class="stat-bar-val">${pct}%</span>
        </div>`;
    }).join('');

    const totRec = Object.values(recouvrementStats).reduce((a, b) => a + b, 0) || 1;
    document.getElementById('rec-bars').innerHTML = ['Conifère', 'Pelouse', 'Sol nu'].map(n => {
      const ha = recouvrementStats[n] || 0;
      const pct = (ha / totRec * 100).toFixed(1);
      return `
        <div class="stat-bar-row">
          <span class="stat-bar-name">${n}</span>
          <div class="stat-bar-track"><div class="stat-bar-fill" style="width:${pct}%; background:${REC_COLORS[n]};"></div></div>
          <span class="stat-bar-val">${pct}%</span>
        </div>`;
    }).join('');
  }

  function populateDetailDrawer() {
    const p = parcelleData.properties;
    const totSol = Object.values(solsStats).reduce((a, b) => a + b, 0) || 1;
    document.getElementById('detail-body').innerHTML = `
      <div class="detail-metrics-grid">
        <div class="detail-metric">
          <div class="detail-metric-label">Superficie cadastrale</div>
          <div class="detail-metric-val">${formatHa(p.surface_ha)}</div>
        </div>
        <div class="detail-metric">
          <div class="detail-metric-label">Dénivelé interne</div>
          <div class="detail-metric-val">${p.alt_max - p.alt_min} m</div>
        </div>
        <div class="detail-metric">
          <div class="detail-metric-label">Altitude min / max</div>
          <div class="detail-metric-val">${p.alt_min} – ${p.alt_max} m</div>
        </div>
        <div class="detail-metric">
          <div class="detail-metric-label">Altitude moyenne</div>
          <div class="detail-metric-val">${p.alt_moy} m</div>
        </div>
      </div>

      <div class="detail-section">
        <h4>Identification Cadastrale</h4>
        <div class="detail-prose">
          <strong>Identifiant unique (IDU) :</strong> ${p.idu}<br/>
          <strong>Section / Numéro :</strong> ${p.section} — N° ${p.numero}<br/>
          <strong>Commune :</strong> ${p.commune} (${p.code_insee})<br/>
          <strong>Département :</strong> ${p.departement}<br/>
          <strong>Centroïde WGS 84 :</strong> ${p.centroid[0].toFixed(5)}° N, ${p.centroid[1].toFixed(5)}° E
        </div>
      </div>

      <div class="detail-section">
        <h4>Synthèse Pédologique (Carte 3)</h4>
        <div class="detail-prose">
          • <strong>Rendisol :</strong> ${formatHa(solsStats.Rendisol)} (${(solsStats.Rendisol / totSol * 100).toFixed(1)} %)<br/>
          • <strong>Lithosol :</strong> ${formatHa(solsStats.Lithosol)} (${(solsStats.Lithosol / totSol * 100).toFixed(1)} %)<br/>
          • <strong>Rankosol :</strong> ${formatHa(solsStats.Rankosol)} (${(solsStats.Rankosol / totSol * 100).toFixed(1)} %)
        </div>
      </div>

      <div class="detail-section">
        <h4>Sources &amp; Projet</h4>
        <div class="detail-prose">${p.source}</div>
      </div>
    `;
  }

  /* ------------------------------------------------------------------------
     8. Navigation / Zoom Helpers
     ------------------------------------------------------------------------ */
  function setScaleActive(id) {
    document.querySelectorAll('.scale-btn').forEach(b => b.classList.toggle('active', b.id === id));
  }

  function zoomToParcelle() {
    setScaleActive('zoom-parcelle');
    map.fitBounds(parcelleOutlineLayer.getBounds(), {
      paddingTopLeft: [420, 70],
      paddingBottomRight: [280, 70],
      maxZoom: 16
    });
  }

  function zoomToCommune() {
    setScaleActive('zoom-commune');
    map.fitBounds(communeLayer.getBounds(), {
      paddingTopLeft: [410, 45],
      paddingBottomRight: [260, 50]
    });
  }

  function zoomToDep() {
    setScaleActive('zoom-dep');
    if (!state.layers.dep04) {
      state.layers.dep04 = true;
      syncLayersToMap();
    }
    map.fitBounds(dep04Layer.getBounds(), {
      paddingTopLeft: [410, 40],
      paddingBottomRight: [260, 40]
    });
  }

  /* ------------------------------------------------------------------------
     9. Distance Measurement Tool
     ------------------------------------------------------------------------ */
  const measureGroup = L.layerGroup().addTo(map);
  let measureLine = null;

  function toggleMeasureMode(forceOff = false) {
    state.measureMode = forceOff ? false : !state.measureMode;
    document.getElementById('tool-measure').classList.toggle('active', state.measureMode);
    document.getElementById('measure-banner').classList.toggle('visible', state.measureMode);
    map.getContainer().style.cursor = state.measureMode ? 'crosshair' : '';
    if (!state.measureMode) clearMeasure();
  }

  function clearMeasure() {
    state.measurePoints = [];
    measureGroup.clearLayers();
    measureLine = null;
    document.getElementById('measure-dist').textContent = '0.00 km';
  }

  map.on('click', (e) => {
    if (!state.measureMode) return;
    state.measurePoints.push(e.latlng);
    L.circleMarker(e.latlng, {
      radius: 5, color: '#ffffff', weight: 2, fillColor: '#0f766e', fillOpacity: 1
    }).addTo(measureGroup);

    if (measureLine) measureLine.setLatLngs(state.measurePoints);
    else {
      measureLine = L.polyline(state.measurePoints, {
        color: '#0f766e', weight: 3, dashArray: '6 4'
      }).addTo(measureGroup);
    }

    let dist = 0;
    for (let i = 1; i < state.measurePoints.length; i++) {
      dist += state.measurePoints[i - 1].distanceTo(state.measurePoints[i]);
    }
    document.getElementById('measure-dist').textContent = dist >= 1000
      ? `${(dist / 1000).toFixed(2)} km`
      : `${Math.round(dist)} m`;
  });

  /* ------------------------------------------------------------------------
     10. Event Bindings & Initialization
     ------------------------------------------------------------------------ */
  // Sidebar Tabs
  document.querySelectorAll('.tab-btn').forEach(btn => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
      document.querySelectorAll('.tab-panel').forEach(p => p.classList.remove('active'));
      btn.classList.add('active');
      document.getElementById(`tab-${btn.dataset.tab}`).classList.add('active');
    });
  });

  // 4 Map Preset Cards
  document.querySelectorAll('.map-card').forEach(btn => {
    btn.addEventListener('click', () => {
      applyPreset(btn.dataset.preset, true);
      showToast(PRESET_META[btn.dataset.preset].label);
    });
  });

  // Scale Jump Buttons
  document.getElementById('zoom-parcelle').addEventListener('click', zoomToParcelle);
  document.getElementById('zoom-commune').addEventListener('click', () => {
    state.layers.commune = true;
    state.layers.pin = true;
    syncLayersToMap();
    zoomToCommune();
  });
  document.getElementById('zoom-dep').addEventListener('click', () => {
    state.layers.dep04 = true;
    state.layers.commune = true;
    state.layers.pin = true;
    syncLayersToMap();
    zoomToDep();
  });

  // Filter Chips: Type de sol
  document.getElementById('sol-chips').addEventListener('click', (e) => {
    const chip = e.target.closest('.chip');
    if (!chip) return;
    state.filterSol = chip.dataset.sol;
    document.querySelectorAll('#sol-chips .chip').forEach(c => c.classList.toggle('active', c === chip));
    document.getElementById('sol-active-hint').textContent = state.filterSol === 'all' ? 'Tous' : state.filterSol;

    // Automatically display Soils layer when filtering soils
    if (!state.layers.sols) {
      state.layers.sols = true;
      state.layers.foret = false;
      state.layers.recouvrement = false;
    }
    renderSols();
    syncLayersToMap();
  });

  // Filter Chips: Recouvrement / Habillage du sol
  document.getElementById('rec-chips').addEventListener('click', (e) => {
    const chip = e.target.closest('.chip');
    if (!chip) return;
    state.filterRec = chip.dataset.rec;
    document.querySelectorAll('#rec-chips .chip').forEach(c => c.classList.toggle('active', c === chip));
    document.getElementById('rec-active-hint').textContent = state.filterRec === 'all' ? 'Tous' : state.filterRec;

    if (!state.layers.recouvrement) {
      state.layers.recouvrement = true;
      state.layers.foret = false;
      state.layers.sols = false;
    }
    renderRecouvrement();
    syncLayersToMap();
  });

  // Sliders: Slope % min / max & Color Palette
  function updateSlopeControls() {
    document.getElementById('val-slope-min').textContent = `${state.slopeMin} %`;
    document.getElementById('val-slope-max').textContent = `${state.slopeMax} %`;
    document.getElementById('slope-active-hint').textContent = `${state.slopeMin} % – ${state.slopeMax} %`;
    const pal = SLOPE_PALETTES[state.slopePalette] || SLOPE_PALETTES.qgis;
    document.getElementById('slope-ramp-preview').style.background = pal.css;

    if (!state.layers.pente) {
      state.layers.pente = true;
      state.layers.foret = false;
      state.layers.sols = false;
      state.layers.recouvrement = false;
      state.layers.contours = true;
    }
    renderPente();
    syncLayersToMap();
  }

  document.getElementById('range-slope-min').addEventListener('input', (e) => {
    let v = Number(e.target.value);
    if (v >= state.slopeMax) {
      v = Math.max(0, state.slopeMax - 5);
      e.target.value = v;
    }
    state.slopeMin = v;
    updateSlopeControls();
  });

  document.getElementById('range-slope-max').addEventListener('input', (e) => {
    let v = Number(e.target.value);
    if (v <= state.slopeMin) {
      v = Math.min(100, state.slopeMin + 5);
      e.target.value = v;
    }
    state.slopeMax = v;
    updateSlopeControls();
  });

  document.getElementById('slope-palette-chips').addEventListener('click', (e) => {
    const chip = e.target.closest('.chip');
    if (!chip) return;
    state.slopePalette = chip.dataset.palette;
    document.querySelectorAll('#slope-palette-chips .chip').forEach(c => c.classList.toggle('active', c === chip));
    updateSlopeControls();
  });

  // Sliders: Opacity & Min Contour Altitude
  document.getElementById('range-opacity').addEventListener('input', (e) => {
    const val = Number(e.target.value);
    state.opacity = val / 100;
    document.getElementById('val-opacity').textContent = `${val} %`;
    foretConiferesLayer.setStyle({ fillOpacity: state.opacity });
    renderSols();
    renderRecouvrement();
    renderPente();
  });

  document.getElementById('range-alt-min').addEventListener('input', (e) => {
    state.minContourAlt = Number(e.target.value);
    document.getElementById('val-alt-min').textContent = `${state.minContourAlt} m`;
    if (!state.layers.contours) {
      state.layers.contours = true;
      syncLayersToMap();
    }
    renderContours();
  });

  // Reset all filters
  document.getElementById('btn-reset-all').addEventListener('click', () => {
    state.filterSol = 'all';
    state.filterRec = 'all';
    state.opacity = 0.85;
    state.minContourAlt = 1650;
    state.slopeMin = 0;
    state.slopeMax = 100;
    state.slopePalette = 'qgis';
    document.getElementById('range-opacity').value = 85;
    document.getElementById('val-opacity').textContent = '85 %';
    document.getElementById('range-alt-min').value = 1650;
    document.getElementById('val-alt-min').textContent = '1650 m';
    document.getElementById('range-slope-min').value = 0;
    document.getElementById('range-slope-max').value = 100;
    document.getElementById('val-slope-min').textContent = '0 %';
    document.getElementById('val-slope-max').textContent = '100 %';
    document.getElementById('slope-active-hint').textContent = '0 % – 100 %';
    document.getElementById('slope-ramp-preview').style.background = SLOPE_PALETTES.qgis.css;
    document.querySelectorAll('#slope-palette-chips .chip').forEach(c => c.classList.toggle('active', c.dataset.palette === 'qgis'));
    document.querySelectorAll('#sol-chips .chip').forEach(c => c.classList.toggle('active', c.dataset.sol === 'all'));
    document.querySelectorAll('#rec-chips .chip').forEach(c => c.classList.toggle('active', c.dataset.rec === 'all'));
    document.getElementById('sol-active-hint').textContent = 'Tous';
    document.getElementById('rec-active-hint').textContent = 'Tous';
    applyPreset('pente', true);
    showToast('Filtres et couches réinitialisés');
  });

  // Individual GIS Layer Toggles
  Object.keys(LAYER_MAP).forEach(key => {
    const cb = document.getElementById(`toggle-${key}`);
    if (!cb) return;
    cb.addEventListener('change', () => {
      state.layers[key] = cb.checked;
      syncLayersToMap();
    });
  });

  // Basemap Switcher
  const basemapGrid = document.getElementById('basemap-grid');
  Object.entries(BASEMAPS).forEach(([key, bm]) => {
    const btn = document.createElement('button');
    btn.className = `basemap-option ${key === state.activeBasemap ? 'active' : ''}`;
    btn.dataset.bm = key;
    btn.innerHTML = `<span class="basemap-thumb" style="background:${bm.thumb}"></span><span>${bm.name}</span>`;
    btn.addEventListener('click', () => {
      if (state.activeBasemap === key) return;
      map.removeLayer(BASEMAPS[state.activeBasemap].layer);
      BASEMAPS[key].layer.addTo(map);
      state.activeBasemap = key;
      basemapGrid.querySelectorAll('.basemap-option').forEach(o => o.classList.toggle('active', o.dataset.bm === key));
      document.getElementById('basemap-popover').classList.remove('open');
      showToast(`Fond de carte : ${bm.name}`);
    });
    basemapGrid.appendChild(btn);
  });

  // Toolbar Actions
  document.getElementById('tool-zoom-in').addEventListener('click', () => map.zoomIn());
  document.getElementById('tool-zoom-out').addEventListener('click', () => map.zoomOut());
  document.getElementById('tool-reset').addEventListener('click', zoomToParcelle);
  document.getElementById('tool-basemap').addEventListener('click', (e) => {
    e.stopPropagation();
    document.getElementById('basemap-popover').classList.toggle('open');
  });
  document.addEventListener('click', (e) => {
    if (!e.target.closest('#basemap-popover') && !e.target.closest('#tool-basemap')) {
      document.getElementById('basemap-popover').classList.remove('open');
    }
  });
  document.getElementById('tool-measure').addEventListener('click', () => toggleMeasureMode());
  document.getElementById('btn-measure-clear').addEventListener('click', clearMeasure);
  document.getElementById('btn-measure-close').addEventListener('click', () => toggleMeasureMode(true));

  document.getElementById('tool-locate').addEventListener('click', () => {
    map.locate({ setView: true, maxZoom: 15 });
  });
  map.on('locationerror', () => showToast('Géolocalisation indisponible'));

  document.getElementById('tool-fullscreen').addEventListener('click', () => {
    if (!document.fullscreenElement) document.documentElement.requestFullscreen().catch(() => {});
    else document.exitFullscreen().catch(() => {});
  });
  document.getElementById('tool-print').addEventListener('click', () => window.print());

  // Sidebar Collapse / Reopen & Theme Toggle
  const sidebar = document.getElementById('sidebar');
  const reopenBtn = document.getElementById('sidebar-reopen');
  document.getElementById('btn-collapse-sidebar').addEventListener('click', () => {
    sidebar.classList.add('collapsed');
    reopenBtn.classList.add('visible');
    document.body.classList.add('sidebar-is-collapsed');
  });
  reopenBtn.addEventListener('click', () => {
    sidebar.classList.remove('collapsed');
    reopenBtn.classList.remove('visible');
    document.body.classList.remove('sidebar-is-collapsed');
  });

  document.getElementById('btn-theme').addEventListener('click', () => {
    state.darkMode = !state.darkMode;
    document.documentElement.setAttribute('data-theme', state.darkMode ? 'dark' : 'light');
    document.getElementById('btn-theme').classList.toggle('active', state.darkMode);
  });

  // Detail Drawer & GeoJSON Export
  const detailDrawer = document.getElementById('detail-drawer');
  document.getElementById('btn-info-parcelle').addEventListener('click', () => {
    detailDrawer.classList.toggle('open');
  });
  document.getElementById('btn-close-detail').addEventListener('click', () => {
    detailDrawer.classList.remove('open');
  });
  document.getElementById('btn-zoom-parcelle-drawer').addEventListener('click', zoomToParcelle);
  document.getElementById('btn-export-geojson').addEventListener('click', () => {
    const blob = new Blob([JSON.stringify(parcelleData, null, 2)], { type: 'application/geo+json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'parcelle_041611190Y0175_meolans_revel.geojson';
    a.click();
    URL.revokeObjectURL(url);
    showToast('GeoJSON de la parcelle OY 175 téléchargé');
  });

  // Legend Collapse
  document.getElementById('legend-header').addEventListener('click', () => {
    document.getElementById('map-legend').classList.toggle('collapsed');
  });

  // Live Status Bar (Coords + Zoom)
  map.on('mousemove', (e) => {
    document.getElementById('status-coords').textContent =
      `${e.latlng.lat.toFixed(5)}° N, ${e.latlng.lng.toFixed(5)}° E`;
  });
  map.on('zoomend', () => {
    document.getElementById('status-zoom').textContent = `Zoom ${map.getZoom()}`;
  });

  // Update KPI values from real data
  const p = parcelleData.properties;
  document.getElementById('kpi-surface').textContent = formatHa(p.surface_ha);
  document.getElementById('kpi-alti').textContent = `${p.alt_min}–${p.alt_max}m`;

  // Boot!
  buildStatBars();
  populateDetailDrawer();
  applyPreset('pente', true);
})();
