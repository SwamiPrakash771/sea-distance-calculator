import math
import pandas as pd
import streamlit as st
import folium
from streamlit_folium import st_folium
import searoute

st.set_page_config(
    page_title="Sea Distance Calculator",
    page_icon="🚢",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ── CSS ───────────────────────────────────────────────────────────────────────
st.markdown("""
<style>
[data-testid="stAppViewContainer"] > .main { background: #f0f4f8; }
.block-container { padding-top: 0.5rem; padding-bottom: 2rem; max-width: 1400px; }
#MainMenu, footer, header { visibility: hidden; }
[data-testid="collapsedControl"] { display: none; }

.app-header {
    background: linear-gradient(135deg, #1565c0 0%, #0288d1 100%);
    color: white; padding: 20px 28px; border-radius: 14px; margin-bottom: 18px;
}
.app-header h1 { margin: 0; font-size: 26px; font-weight: 700; letter-spacing: -0.5px; }
.app-header p  { margin: 5px 0 0; font-size: 13px; opacity: 0.85; }

.panel {
    background: white; border-radius: 14px; padding: 20px;
    box-shadow: 0 2px 10px rgba(0,0,0,0.07); height: 100%;
}
.section-label {
    font-size: 11px; font-weight: 700; color: #0288d1;
    text-transform: uppercase; letter-spacing: 1px; margin-bottom: 6px;
}
.coord-pill {
    display: inline-block; background: #e8f4fd; color: #0277bd;
    border-radius: 20px; padding: 4px 12px; font-size: 12px;
    font-weight: 600; margin: 2px 0;
}
.step-row {
    display: flex; align-items: center; gap: 10px;
    padding: 10px 14px; border-radius: 10px; margin: 6px 0;
}
.step-active   { background: #e3f2fd; border: 1.5px solid #0288d1; }
.step-done     { background: #e8f5e9; border: 1.5px solid #43a047; }
.step-inactive { background: #f5f5f5; border: 1.5px dashed #bdbdbd; }
.step-num {
    width: 24px; height: 24px; border-radius: 50%; display: flex;
    align-items: center; justify-content: center;
    font-size: 12px; font-weight: 700; flex-shrink: 0;
}
.step-num-active   { background: #0288d1; color: white; }
.step-num-done     { background: #43a047; color: white; }
.step-num-inactive { background: #bdbdbd; color: white; }

.route-card {
    border-radius: 12px; padding: 16px 18px; text-align: center;
    border-top: 5px solid {color}; background: {bg};
    box-shadow: {shadow}; transition: 0.2s;
}
.route-card-name  { font-weight: 700; font-size: 13px; color: #333; margin-bottom: 8px; }
.route-card-dist  { font-size: 26px; font-weight: 800; color: {color}; line-height: 1; }
.route-card-unit  { font-size: 12px; color: #666; margin-bottom: 6px; }
.route-card-sub   { font-size: 12px; color: #888; }

.result-banner {
    border-left: 5px solid {color}; background: {bg};
    border-radius: 0 12px 12px 0; padding: 10px 18px; margin-bottom: 16px;
}
</style>
""", unsafe_allow_html=True)

# ── Constants ─────────────────────────────────────────────────────────────────
KM_TO_NM = 0.539957
KM_TO_MI = 0.621371
EARTH_R   = 6371.0

STRATEGIES = [
    {"name": "Shortest route",       "restrictions": ["northwest"],                              "color": "#1565c0", "emoji": "🔵"},
    {"name": "Via Suez Canal",        "restrictions": ["northwest", "panama"],                   "color": "#e65100", "emoji": "🟠"},
    {"name": "Via Panama Canal",      "restrictions": ["northwest", "suez", "babalmandab"],      "color": "#2e7d32", "emoji": "🟢"},
    {"name": "Cape of Good Hope",     "restrictions": ["northwest", "suez", "babalmandab", "panama"], "color": "#6a1b9a", "emoji": "🟣"},
]

PRESETS = [
    ("🇺🇸 Houston → 🇨🇳 Shanghai",    [-95.3698, 29.7604], [121.4737, 31.2304]),
    ("🇳🇱 Rotterdam → 🇸🇬 Singapore", [4.4792,  51.9225],  [103.8198, 1.3521 ]),
    ("🇺🇸 New York → 🇬🇧 London",     [-74.006, 40.7128],  [-0.1276,  51.5074]),
    ("🇮🇳 Mumbai → 🇦🇪 Dubai",        [72.8777, 18.9389],  [55.1713,  25.0657]),
]


# ── Helpers ───────────────────────────────────────────────────────────────────

def haversine_km(lon1, lat1, lon2, lat2):
    φ1, φ2 = math.radians(lat1), math.radians(lat2)
    dφ, dλ = math.radians(lat2 - lat1), math.radians(lon2 - lon1)
    a = math.sin(dφ/2)**2 + math.cos(φ1)*math.cos(φ2)*math.sin(dλ/2)**2
    return EARTH_R * 2 * math.asin(math.sqrt(a))


def norm_lon(lon):
    return ((lon + 180) % 360) - 180


def antimeridian_segments(geom_coords):
    segments, seg, prev = [], [], None
    for lon, lat in geom_coords:
        nlon = norm_lon(lon)
        if prev is not None and abs(nlon - prev) > 180:
            segments.append(seg); seg = []
        seg.append([lat, nlon]); prev = nlon
    if seg: segments.append(seg)
    return segments


def compute_route(origin, dest, speed_knot, waypoints, restrictions):
    all_pts = [origin] + (waypoints or []) + [dest]
    total_km = total_nm = total_hrs = 0.0
    coords_all = []
    for i in range(len(all_pts) - 1):
        r    = searoute.searoute(all_pts[i], all_pts[i+1], units="km",   speed_knot=speed_knot, append_orig_dest=True, restrictions=restrictions)
        r_nm = searoute.searoute(all_pts[i], all_pts[i+1], units="naut", speed_knot=speed_knot, append_orig_dest=True, restrictions=restrictions)
        total_km  += r["properties"]["length"]
        total_nm  += r_nm["properties"]["length"]
        total_hrs += r["properties"]["duration_hours"]
        c = r["geometry"]["coordinates"]
        coords_all.extend(c if i == 0 else c[1:])
    hv = haversine_km(*origin, *dest)
    return {
        "km": round(total_km, 2), "nm": round(total_nm, 2), "mi": round(total_km * KM_TO_MI, 2),
        "hours": round(total_hrs, 2), "days": round(total_hrs / 24, 2),
        "hv_km": round(hv, 2), "hv_nm": round(hv * KM_TO_NM, 2), "hv_mi": round(hv * KM_TO_MI, 2),
        "detour": round(((total_km - hv) / hv) * 100, 1),
        "geometry": {"type": "LineString", "coordinates": coords_all},
    }


def detect_passage(coords):
    """
    Inspect normalised route coordinates to determine which passage was actually
    used.  Returns one of: 'Suez Canal', 'Panama Canal', 'Cape of Good Hope',
    'Strait of Hormuz', or None (open-ocean / no named passage).
    """
    pts = [(norm_lon(lon), lat) for lon, lat in coords]
    lats = [lat for _, lat in pts]

    # Cape of Good Hope: route dips below 30°S (tip is ~34°S)
    if min(lats) < -30:
        return "Cape of Good Hope"

    for nlon, lat in pts:
        # Panama Canal corridor: ~7–11°N, 77–82°W
        if 7 < lat < 11 and -82 < nlon < -77:
            return "Panama Canal"
        # Suez Canal / Red Sea corridor: ~12–32°N, 32–44°E
        if 12 < lat < 32 and 32 < nlon < 44:
            return "Suez Canal"

    return None


# Colour + emoji assigned per detected passage (consistent across all routes)
PASSAGE_STYLE = {
    "Suez Canal":        {"color": "#e65100", "emoji": "🟠"},
    "Panama Canal":      {"color": "#2e7d32", "emoji": "🟢"},
    "Cape of Good Hope": {"color": "#6a1b9a", "emoji": "🟣"},
    None:                {"color": "#1565c0", "emoji": "🔵"},   # open ocean / shortest
}


def compute_all_routes(origin, dest, speed, waypoints, progress_cb=None):
    routes       = []
    seen_passage = set()
    seen_km      = []

    for i, s in enumerate(STRATEGIES):
        try:
            r       = compute_route(origin, dest, speed, waypoints, s["restrictions"])
            km      = r["km"]
            passage = detect_passage(r["geometry"]["coordinates"])

            # Skip if we already have a route via this same passage
            if passage in seen_passage:
                if progress_cb: progress_cb((i + 1) / len(STRATEGIES))
                continue

            # Skip if distance is within 2% of an existing route (duplicate path)
            if any(abs(km - p) / p < 0.02 for p in seen_km):
                if progress_cb: progress_cb((i + 1) / len(STRATEGIES))
                continue

            seen_passage.add(passage)
            seen_km.append(km)

            name  = f"Via {passage}" if passage else "Shortest route"
            style = PASSAGE_STYLE.get(passage, PASSAGE_STYLE[None])
            routes.append({
                "name":  name,
                "color": style["color"],
                "emoji": style["emoji"],
                "result": r,
            })
        except Exception:
            pass
        if progress_cb: progress_cb((i + 1) / len(STRATEGIES))

    routes.sort(key=lambda r: r["result"]["km"])
    return routes


def build_map(origin, dest, waypoints, routes, sel_idx):
    wps = waypoints or []
    pts = [p for p in ([origin] + wps + [dest]) if p]
    if len(pts) >= 2:
        lats = [p[1] for p in pts]; lons = [norm_lon(p[0]) for p in pts]
        center, zoom = [(min(lats)+max(lats))/2, (min(lons)+max(lons))/2], 3
    elif pts:
        center, zoom = [pts[0][1], norm_lon(pts[0][0])], 5
    else:
        center, zoom = [20, 20], 2

    m = folium.Map(location=center, zoom_start=zoom, tiles="CartoDB positron")

    # Draw unselected routes first (behind)
    for i, rt in enumerate(routes or []):
        if i == sel_idx: continue
        for seg in antimeridian_segments(rt["result"]["geometry"]["coordinates"]):
            folium.PolyLine(seg, color=rt["color"], weight=2, opacity=0.3,
                            tooltip=f"{rt['name']}  {rt['result']['nm']:,.0f} nm").add_to(m)

    # Draw selected route on top
    if routes and 0 <= sel_idx < len(routes):
        rt = routes[sel_idx]
        for seg in antimeridian_segments(rt["result"]["geometry"]["coordinates"]):
            folium.PolyLine(seg, color=rt["color"], weight=5, opacity=0.95,
                            tooltip=f"★ {rt['name']}  {rt['result']['nm']:,.0f} nm").add_to(m)

    # Markers
    if origin:
        folium.Marker([origin[1], norm_lon(origin[0])], tooltip="Origin",
                      icon=folium.Icon(color="green", icon="anchor", prefix="fa")).add_to(m)
    for i, wp in enumerate(wps):
        folium.Marker([wp[1], norm_lon(wp[0])], tooltip=f"Waypoint {i+1}",
                      icon=folium.Icon(color="orange", icon="circle", prefix="fa")).add_to(m)
    if dest:
        folium.Marker([dest[1], norm_lon(dest[0])], tooltip="Destination",
                      icon=folium.Icon(color="red", icon="flag", prefix="fa")).add_to(m)

    # Legend
    if routes:
        rows = "".join(
            f'<div style="display:flex;align-items:center;gap:6px;margin:3px 0;'
            f'font-weight:{"700" if i==sel_idx else "400"};opacity:{"1" if i==sel_idx else "0.55"}">'
            f'<span style="width:18px;height:4px;background:{rt["color"]};'
            f'border-radius:2px;display:inline-block;flex-shrink:0"></span>'
            f'<span style="font-size:12px">{rt["name"]}</span>'
            f'<span style="color:#555;font-size:11px;margin-left:auto">{rt["result"]["nm"]:,.0f} nm</span></div>'
            for i, rt in enumerate(routes)
        )
        legend = (
            f'<div style="position:fixed;bottom:28px;left:28px;z-index:1000;background:white;'
            f'padding:10px 14px;border-radius:10px;box-shadow:0 2px 10px rgba(0,0,0,0.2);'
            f'font-family:sans-serif;min-width:210px">'
            f'<div style="font-weight:700;font-size:12px;margin-bottom:6px;color:#333">Route options</div>'
            f'{rows}</div>'
        )
        m.get_root().html.add_child(folium.Element(legend))
    return m


# ── Session state ─────────────────────────────────────────────────────────────
DEFAULTS = {
    "origin": None, "dest": None, "waypoints": [],
    "routes": [], "sel_idx": 0,
    "last_click": None, "map_step": "origin",
    "speed": 24, "trigger_calc": False,
}
for k, v in DEFAULTS.items():
    if k not in st.session_state: st.session_state[k] = v


# ── Header ────────────────────────────────────────────────────────────────────
st.markdown("""
<div class="app-header">
  <h1>🚢 Sea Distance Calculator</h1>
  <p>Calculate real navigable sea routes between any two points · Multiple route alternatives · Accurate maritime distances</p>
</div>
""", unsafe_allow_html=True)


# ── Compute trigger ───────────────────────────────────────────────────────────
if st.session_state.trigger_calc and st.session_state.origin and st.session_state.dest:
    st.session_state.trigger_calc = False
    pb = st.progress(0, text="Finding the best routes…")
    st.session_state.routes  = compute_all_routes(
        st.session_state.origin, st.session_state.dest,
        st.session_state.speed, st.session_state.waypoints,
        progress_cb=lambda v: pb.progress(v, text=f"Computing route {int(v*len(STRATEGIES))}/{len(STRATEGIES)}…")
    )
    st.session_state.sel_idx = 0
    pb.empty()
    st.rerun()


# ── Main layout: input col | map col ─────────────────────────────────────────
left, right = st.columns([4, 6], gap="medium")

# ═══════════════════════════════════════════════════════════
# LEFT: Input panel
# ═══════════════════════════════════════════════════════════
with left:
    st.markdown('<div class="panel">', unsafe_allow_html=True)

    # ── Quick presets ─────────────────────────────────────
    st.markdown('<div class="section-label">Quick examples</div>', unsafe_allow_html=True)
    pr1, pr2 = st.columns(2)
    for idx, (label, o, d) in enumerate(PRESETS):
        col = pr1 if idx % 2 == 0 else pr2
        if col.button(label, use_container_width=True, key=f"preset_{idx}"):
            st.session_state.origin       = o
            st.session_state.dest         = d
            st.session_state.waypoints    = []
            st.session_state.routes       = []
            st.session_state.map_step     = "done"
            st.session_state.trigger_calc = True
            st.rerun()

    st.divider()

    # ── Input method tabs ─────────────────────────────────
    tab_manual, tab_map = st.tabs(["✏️  Manual entry", "🗺️  Click on map"])

    # ── Manual entry tab ──────────────────────────────────
    with tab_manual:
        st.markdown('<div class="section-label">Origin</div>', unsafe_allow_html=True)
        mc1, mc2 = st.columns(2)
        o_lat = mc1.number_input("Latitude",   -90.0,  90.0,
                                  float(st.session_state.origin[1]) if st.session_state.origin else 29.7604,
                                  format="%.4f", key="m_o_lat", label_visibility="visible")
        o_lon = mc2.number_input("Longitude", -180.0, 180.0,
                                  float(st.session_state.origin[0]) if st.session_state.origin else -95.3698,
                                  format="%.4f", key="m_o_lon")

        # Swap button
        sc = st.columns([1, 3, 1])
        if sc[1].button("⇅  Swap origin & destination", use_container_width=True):
            st.session_state.origin, st.session_state.dest = st.session_state.dest, st.session_state.origin
            st.session_state.routes = []
            st.rerun()

        st.markdown('<div class="section-label">Destination</div>', unsafe_allow_html=True)
        dc1, dc2 = st.columns(2)
        d_lat = dc1.number_input("Latitude",   -90.0,  90.0,
                                  float(st.session_state.dest[1]) if st.session_state.dest else 31.2304,
                                  format="%.4f", key="m_d_lat")
        d_lon = dc2.number_input("Longitude", -180.0, 180.0,
                                  float(st.session_state.dest[0]) if st.session_state.dest else 121.4737,
                                  format="%.4f", key="m_d_lon")

        with st.expander("➕ Add waypoints (optional)"):
            st.caption("Force the route through a specific point — useful in narrow straits.")
            n_wp = st.number_input("Number of waypoints", 0, 5, 0, step=1)
            manual_wps = []
            for i in range(int(n_wp)):
                wc1, wc2 = st.columns(2)
                wp_lat = wc1.number_input("Latitude",  -90.0,  90.0, 0.0, format="%.4f", key=f"wp_lat_{i}")
                wp_lon = wc2.number_input("Longitude",-180.0, 180.0, 0.0, format="%.4f", key=f"wp_lon_{i}")
                manual_wps.append([wp_lon, wp_lat])

        st.markdown("")
        if st.button("🔍  Calculate routes", type="primary", use_container_width=True, key="calc_manual"):
            st.session_state.origin       = [o_lon, o_lat]
            st.session_state.dest         = [d_lon, d_lat]
            st.session_state.waypoints    = manual_wps
            st.session_state.routes       = []
            st.session_state.trigger_calc = True
            st.rerun()

    # ── Click on map tab ──────────────────────────────────
    with tab_map:
        origin_done = st.session_state.origin is not None
        dest_done   = st.session_state.dest   is not None

        # Step 1 – Origin
        s1_class = "step-done" if origin_done else ("step-active" if st.session_state.map_step == "origin" else "step-inactive")
        n1_class = "step-num-done" if origin_done else ("step-num-active" if st.session_state.map_step == "origin" else "step-num-inactive")
        s1_text  = (
            f'<span class="coord-pill">{st.session_state.origin[1]:.4f}N, {st.session_state.origin[0]:.4f}E</span>'
            if origin_done else "Click the map to place the <b>origin</b>"
        )
        st.markdown(f"""
        <div class="step-row {s1_class}">
          <div class="step-num {n1_class}">{"✓" if origin_done else "1"}</div>
          <div style="font-size:13px">
            <div style="font-weight:600;margin-bottom:2px">Origin</div>
            {s1_text}
          </div>
        </div>""", unsafe_allow_html=True)

        # Step 2 – Destination
        s2_class = "step-done" if dest_done else ("step-active" if st.session_state.map_step == "dest" else "step-inactive")
        n2_class = "step-num-done" if dest_done else ("step-num-active" if st.session_state.map_step == "dest" else "step-num-inactive")
        s2_text  = (
            f'<span class="coord-pill">{st.session_state.dest[1]:.4f}N, {st.session_state.dest[0]:.4f}E</span>'
            if dest_done else ("Click the map to place the <b>destination</b>" if origin_done else "Set origin first")
        )
        st.markdown(f"""
        <div class="step-row {s2_class}">
          <div class="step-num {n2_class}">{"✓" if dest_done else "2"}</div>
          <div style="font-size:13px">
            <div style="font-weight:600;margin-bottom:2px">Destination</div>
            {s2_text}
          </div>
        </div>""", unsafe_allow_html=True)

        # Waypoints (optional)
        if origin_done and dest_done:
            with st.expander("➕ Add waypoints (optional)"):
                st.caption("Click the toggle below then click the map.")
                if st.toggle("Next map click adds a waypoint", key="wp_toggle"):
                    st.session_state.map_step = "waypoint"
                else:
                    if st.session_state.map_step == "waypoint":
                        st.session_state.map_step = "done"
            if st.session_state.waypoints:
                for i, wp in enumerate(st.session_state.waypoints):
                    wc_info, wc_del = st.columns([5, 1])
                    wc_info.markdown(f'<span class="coord-pill">WP{i+1}: {wp[1]:.4f}N, {wp[0]:.4f}E</span>', unsafe_allow_html=True)
                    if wc_del.button("✕", key=f"del_wp_{i}"):
                        st.session_state.waypoints.pop(i)
                        st.session_state.routes = []
                        st.rerun()

        # Action buttons
        st.markdown("")
        btn_c1, btn_c2 = st.columns(2)
        with btn_c1:
            if st.button("✕  Clear all", use_container_width=True, key="clear_map"):
                for k in ("origin", "dest", "last_click"):
                    st.session_state[k] = None
                st.session_state.waypoints = []
                st.session_state.routes    = []
                st.session_state.map_step  = "origin"
                st.rerun()
        with btn_c2:
            if st.button("🔍  Calculate routes", type="primary",
                         use_container_width=True, key="calc_map",
                         disabled=not (origin_done and dest_done)):
                st.session_state.routes       = []
                st.session_state.trigger_calc = True
                st.rerun()

    st.divider()

    # ── Speed slider ──────────────────────────────────────
    st.markdown('<div class="section-label">Ship speed</div>', unsafe_allow_html=True)
    speed = st.slider("Ship speed (knots)", 5, 40, st.session_state.speed,
                      format="%d knots", label_visibility="collapsed")
    if speed != st.session_state.speed:
        st.session_state.speed  = speed
        st.session_state.routes = []   # invalidate so user recalculates

    st.markdown('</div>', unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════
# RIGHT: Map
# ═══════════════════════════════════════════════════════════
with right:
    # Determine what the next click should do
    if st.session_state.map_step == "origin":
        map_hint = "Click anywhere on the map to set the **Origin** 🟢"
    elif st.session_state.map_step == "dest":
        map_hint = "Now click to set the **Destination** 🔴"
    elif st.session_state.map_step == "waypoint":
        map_hint = "Click to add a **Waypoint** 🟡 — toggle off when done"
    else:
        map_hint = "Route map · Hover lines to see distances · Select a route below"

    st.caption(map_hint)

    fmap = build_map(
        origin=st.session_state.origin,
        dest=st.session_state.dest,
        waypoints=st.session_state.waypoints,
        routes=st.session_state.routes,
        sel_idx=st.session_state.sel_idx,
    )
    map_out = st_folium(fmap, height=520, use_container_width=True,
                        returned_objects=["last_clicked"])

    # Handle map clicks
    clicked = map_out.get("last_clicked")
    if clicked and clicked != st.session_state.last_click:
        st.session_state.last_click = clicked
        pt = [clicked["lng"], clicked["lat"]]
        step = st.session_state.map_step

        if step == "origin":
            st.session_state.origin   = pt
            st.session_state.map_step = "dest"
            st.session_state.routes   = []
        elif step == "dest":
            st.session_state.dest     = pt
            st.session_state.map_step = "done"
            st.session_state.routes   = []
        elif step == "waypoint":
            st.session_state.waypoints.append(pt)
            st.session_state.routes   = []

        st.rerun()


# ═══════════════════════════════════════════════════════════
# ROUTE CARDS (full width, below both columns)
# ═══════════════════════════════════════════════════════════
if st.session_state.routes:
    st.markdown("---")
    st.markdown("### Select a Route")
    st.caption("All routes are drawn on the map. Click a card to highlight it and view full details.")

    card_cols = st.columns(len(st.session_state.routes))
    for i, (col, rt) in enumerate(zip(card_cols, st.session_state.routes)):
        is_sel = (i == st.session_state.sel_idx)
        bg     = "#f0f6ff" if is_sel else "#fafafa"
        shadow = "0 4px 14px rgba(0,0,0,0.15)" if is_sel else "0 2px 6px rgba(0,0,0,0.06)"

        with col:
            st.markdown(f"""
            <div style="border-radius:12px; padding:16px 14px; text-align:center;
                        border-top:5px solid {rt['color']}; background:{bg};
                        box-shadow:{shadow}; margin-bottom:8px">
              <div style="font-weight:700; font-size:13px; color:#333; margin-bottom:10px">
                {rt['emoji']} {rt['name']}
              </div>
              <div style="font-size:28px; font-weight:800; color:{rt['color']}; line-height:1">
                {rt['result']['nm']:,.0f}
              </div>
              <div style="font-size:12px; color:#777; margin-bottom:8px">nautical miles</div>
              <div style="font-size:12px; color:#555">
                {rt['result']['km']:,.0f} km &nbsp;·&nbsp; {rt['result']['mi']:,.0f} mi
              </div>
              <div style="font-size:12px; color:#888; margin-top:4px">
                {rt['result']['hours']:,.0f} h &nbsp;·&nbsp; {rt['result']['days']:.1f} days
              </div>
            </div>
            """, unsafe_allow_html=True)

            btn_label = "✅ Selected" if is_sel else "Select"
            if st.button(btn_label, key=f"sel_route_{i}",
                         type="primary" if is_sel else "secondary",
                         use_container_width=True):
                st.session_state.sel_idx = i
                st.rerun()


# ═══════════════════════════════════════════════════════════
# DETAILED RESULTS (selected route)
# ═══════════════════════════════════════════════════════════
if st.session_state.routes:
    rt  = st.session_state.routes[st.session_state.sel_idx]
    res = rt["result"]

    st.markdown("---")

    # Banner
    st.markdown(f"""
    <div style="border-left:5px solid {rt['color']}; background:#f8f9fa;
                border-radius:0 12px 12px 0; padding:10px 18px; margin-bottom:4px">
      <span style="font-weight:700; font-size:16px; color:{rt['color']}">
        {rt['emoji']} {rt['name']}
      </span>
      <span style="color:#666; font-size:13px; margin-left:12px">
        Full details at {st.session_state.speed} knots
      </span>
    </div>
    """, unsafe_allow_html=True)

    # Distance metrics
    st.markdown("#### Distance")
    d1, d2, d3 = st.columns(3)
    d1.metric("Nautical Miles", f"{res['nm']:,.1f} nm")
    d2.metric("Kilometers",     f"{res['km']:,.1f} km")
    d3.metric("Miles",          f"{res['mi']:,.1f} mi")

    # Duration + Haversine
    h1, h2, h3, h4, h5 = st.columns(5)
    h1.metric("Duration (hours)", f"{res['hours']:,.1f} h")
    h2.metric("Duration (days)",  f"{res['days']:.1f} d")
    h3.metric("Straight-line", f"{res['hv_nm']:,.1f} nm",
              help="Haversine great-circle distance — ignores land")
    h4.metric("Straight-line km", f"{res['hv_km']:,.1f} km")
    h5.metric("Route detour",     f"+{res['detour']}%",
              help="How much longer the sea route is vs a straight line")

    # Comparison table
    st.markdown("#### All routes comparison")
    rows = []
    for i, r in enumerate(st.session_state.routes):
        rows.append({
            "":               ("★ " if i == st.session_state.sel_idx else ""),
            "Route":          r["name"],
            "Nautical Miles": f"{r['result']['nm']:,.1f}",
            "Kilometers":     f"{r['result']['km']:,.1f}",
            "Miles":          f"{r['result']['mi']:,.1f}",
            "Duration (h)":   f"{r['result']['hours']:,.1f}",
            "Duration (d)":   f"{r['result']['days']:.1f}",
        })
    st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
