import math

EARTH_RADIUS_M = 6371008.8
ESRI_TILES = "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"
ESRI_CREDIT = "Tiles &copy; Esri &mdash; Source: Esri, Maxar, Earthstar Geographics, and the GIS User Community"
PUNE = (18.5204, 73.8567)


def haversine_m(lat1, lon1, lat2, lon2):
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)
    a = math.sin(d_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    return 2 * EARTH_RADIUS_M * math.asin(math.sqrt(a))


def parse_coordinates(text):
    parts = [p.strip() for p in text.replace(";", ",").split(",")]
    if len(parts) != 2:
        raise ValueError("Type the coordinates as: latitude, longitude")
    lat, lon = float(parts[0]), float(parts[1])
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError("Those coordinates are out of range.")
    return lat, lon


def distance_picker(key):
    import folium
    import streamlit as st
    from streamlit_folium import st_folium

    points_key, last_key, centre_key = f"{key}_points", f"{key}_last", f"{key}_centre"
    points = st.session_state.setdefault(points_key, [])
    text = st.text_input("Centre the map on (latitude, longitude). In Google Maps, right-click the spot "
                         "and click the numbers to copy them.", value=f"{PUNE[0]}, {PUNE[1]}", key=centre_key)
    try:
        centre = parse_coordinates(text)
    except ValueError as error:
        st.warning(str(error))
        centre = PUNE
    if points:
        centre = points[-1]
    world = folium.Map(location=centre, zoom_start=19, max_zoom=21, tiles=None, control_scale=True)
    folium.TileLayer(tiles=ESRI_TILES, attr=ESRI_CREDIT, name="Satellite", max_zoom=21, max_native_zoom=19).add_to(world)
    for number, point in enumerate(points, start=1):
        folium.Marker(point, tooltip=f"Landmark {number}").add_to(world)
    if len(points) == 2:
        folium.PolyLine(points, color="#ffd400", weight=3).add_to(world)
    st.caption("Click the two landmarks that line A and line B pass through. A third click starts again.")
    state = st_folium(world, key=f"{key}_map", height=430, use_container_width=True, returned_objects=["last_clicked"])
    click = (state or {}).get("last_clicked")
    if click:
        point = (round(click["lat"], 7), round(click["lng"], 7))
        if point != st.session_state.get(last_key):
            st.session_state[last_key] = point
            st.session_state[points_key] = [point] if len(points) >= 2 else points + [point]
            st.rerun()
    if st.button("Clear the landmarks", key=f"{key}_clear"):
        st.session_state[points_key] = []
        st.rerun()
    if len(points) == 2:
        return round(haversine_m(*points[0], *points[1]), 1)
    return None
