import streamlit as st
import requests
import folium
from folium.plugins import Draw, Fullscreen, MarkerCluster
from streamlit_folium import st_folium


# Get the latest ping of every vehicle from FastAPI.
def fetch_latest_pings(API_URL, bbox=None):
    params = {}
    if bbox is not None:
        params["bbox"] = ",".join(str(x) for x in bbox)
    response = requests.get(API_URL + "/api/v1/location-pings/latest", params=params, timeout=30)    
    response.raise_for_status()
    return response.json()["items"]


def show_latest_pings(API_URL):
    st.header("Latest Vehicle Pings")

    if "latest_records" not in st.session_state:
        st.session_state.latest_records = []
    if "latest_loaded" not in st.session_state:
        st.session_state.latest_loaded = False
    if "latest_bbox" not in st.session_state:
        st.session_state.latest_bbox = None
    if "latest_map_version" not in st.session_state:
        st.session_state.latest_map_version = 0

    # Load latest pings
    if not st.session_state.latest_loaded:
        try:
            with st.spinner("Loading pings..."):
                st.session_state.latest_records = fetch_latest_pings(API_URL)
            st.session_state.latest_loaded = True
        except requests.exceptions.RequestException as e:
             st.error(f"Error loading pings: {e}")

    st.write("Draw a rectangle on the map to filter by latest location.")
    col_refresh, col_clear = st.columns(2)

    #Reload with API filter
    if col_refresh.button("Refresh", key="latest_refresh"):
        try:
            with st.spinner("Refreshing..."):
                st.session_state.latest_records = fetch_latest_pings(
                    API_URL,
                    st.session_state.latest_bbox
                )
        except requests.exceptions.RequestException as e:
            st.error(f"API error: {e}")


    # Clear bbox and restore all vehicles
    if col_clear.button("Clear Filter", key="latest_clear"):
        try:
            with st.spinner("Loading all vehicles..."):
                st.session_state.latest_records = fetch_latest_pings(API_URL)


            st.session_state.latest_bbox = None
            st.session_state.latest_map_version += 1

        except requests.exceptions.RequestException as e:
            st.error(f"API error: {e}")


    # The map and the table
    records = st.session_state.latest_records
    st.subheader("Latest Pings Map")

    m = folium.Map(location=[18.2113, -67.1391], zoom_start=13)

    Fullscreen(position="topright", title="Expand Map", title_cancel="Exit Fullscreen", force_separate_button=True).add_to(m)
    all_points = []


    #Clutering icon (algunos vehicles estaban en el mismo sitio)
    cluster_icon = """
    function(cluster) {
    var count = cluster.getChildCount();
    return L.divIcon({
        html: '<i class="fa fa-car icon-white"></i>'
            + '<span style="position:absolute; top:-8px; right:-8px;'
            + 'background:#d33; color:white; border-radius:50%;'
            + 'min-width:20px; height:20px; line-height:16px;'
            + 'text-align:center; font-size:12px; font-weight:bold;'
            + 'border:2px solid white; box-sizing:border-box;">'
            + count + '</span>',
        className: 'awesome-marker awesome-marker-icon-blue',
        iconSize: [35, 45],
        iconAnchor: [17, 42]
    });
    }
    """
    cluster = MarkerCluster(icon_create_function=cluster_icon, options={"maxClusterRadius": 15}).add_to(m)
    for ping in records:
        geom = ping.get("geom")
        if not geom:
            continue


        lon, lat = geom["coordinates"][0], geom["coordinates"][1]
        all_points.append([lat, lon])


        plate = ping.get("plate_number") or f"Vehicle {ping['vehicle_id']}"


        popup_html = (
            f"Vehicle ID: {ping['vehicle_id']}<br>"
            f"Plate Number: {ping.get('plate_number')}<br>"
            f"Ping ID: {ping['ping_id']}<br>"
            f"Timestamp: {ping['ts']}<br>"
            f"Speed: {ping.get('speed_kph')} km/h"
        )
       
        folium.Marker(
            location=[lat, lon],
            popup=folium.Popup(popup_html, max_width=260),
            tooltip=plate,
            icon=folium.Icon(color="blue", icon="car", prefix="fa")
        ).add_to(cluster)




 # Display the selected bbox
    if st.session_state.latest_bbox is not None:
        min_lon, min_lat, max_lon, max_lat = st.session_state.latest_bbox
        folium.Rectangle(bounds=[[min_lat, min_lon], [max_lat, max_lon]], color="green", weight=2,fill=True, fill_color = "green", fill_opacity = 0.2, tooltip="Applied Bounding Box").add_to(m)
        m.fit_bounds([[min_lat, min_lon], [max_lat, max_lon]])


    elif all_points:
        m.fit_bounds(all_points, max_zoom=16)

    Draw(
        export=False,
        draw_options={
            "polyline": False,
            "polygon": False,
            "rectangle": True,
            "circle": False,
            "marker": False,
            "circlemarker": False
        },
        edit_options={
            "edit": False,
            "remove": True
        }
    ).add_to(m)


    map_data = st_folium(m, width=None, height=500, key=f"latest_map_{st.session_state.latest_map_version}", returned_objects=["last_active_drawing"])


    # Detect drawing on the map
    drawing = map_data.get("last_active_drawing") if map_data else None


    if drawing is not None:
        geometry = drawing.get("geometry", {})
        if geometry.get("type") == "Polygon":
            coordinates = geometry["coordinates"][0]
            longitudes = [point[0] for point in coordinates]
            latitudes = [point[1] for point in coordinates]
            new_bbox = [
                round(min(longitudes), 6),
                round(min(latitudes), 6),
                round(max(longitudes), 6),
                round(max(latitudes), 6)
            ]
            if new_bbox != st.session_state.latest_bbox:
                try:
                    with st.spinner("Filtering latest pings..."):
                        st.session_state.latest_records = fetch_latest_pings(API_URL, new_bbox)
                    st.session_state.latest_bbox = new_bbox
                    st.session_state.latest_map_version += 1
                    st.rerun()
                except requests.exceptions.RequestException as e:
                    st.error(f"API error: {e}")
    st.write("Vehicles shown:", len(records))


    if records:
        st.subheader("Latest Pings Table")
        table_data = []
        for ping in records:
            table_data.append({
                "Vehicle ID": ping["vehicle_id"],
                "Plate Number": ping.get("plate_number"),
                "Ping ID": ping["ping_id"],
                "Timestamp": ping["ts"],
                "Speed (km/h)": ping.get("speed_kph")
            })
        st.dataframe(table_data, hide_index=True, width="stretch")
    else:
        st.info("No vehicles found.")


