# Requirement #4 from the Required Functionality (Page 4)
# Instructions:
#   - Display road segments retrieved from the REST API on an interactive map
#   - When a road segment is selected, display its street name and speed limit
#   - Provide a bbox filter using either a coordinate-entry form OR a drawable selection on the map. 
#     The displayed road segments MUST satisfy the selected bbox.
#   - Display a table containing the SAME road segment records currently shown on the map after filtering

import streamlit as st
import requests
import folium
from folium.plugins import Draw, Fullscreen
from streamlit_folium import st_folium


# Retrieve road segments from FastAPI
# Cache results will be saved & can be reused for 300 seconds (5 Minutes)
# We used Cache to reduce HTTP Request resulting in faster loads
@st.cache_data(ttl=300, show_spinner=False)
def load_road_segments(API_URL, bbox=None):
    all_roads = []
    offset = 0
    limit = 5000

    # Retrieve all matching road geometries
    while True:
        params = {
            "limit": limit,
            "offset": offset
        }

        # Converts bbox coordinates into a single string separated by comma
        if bbox is not None:
            params["bbox"] = ",".join(str(x) for x in bbox)

        # Send a HTTP GET request to the FastAPI
        response = requests.get(
            API_URL + "/api/v1/road-segments/geojson",
            params=params,
            timeout=60
        )
        response.raise_for_status()

        data = response.json()
        features = data["features"]

        all_roads.extend(features)
        offset += len(features)

        if not features or offset >= data["count"]:
            break

    return all_roads

# Once we have retrieved the data, we can visually present it
def show_road_segments(API_URL):

    st.header("Road Segments")

    # Keep/Save information between automatic streamlit reruns
    if "road_features" not in st.session_state:
        st.session_state.road_features = []

    if "road_loaded" not in st.session_state:
        st.session_state.road_loaded = False

    if "road_applied_bbox" not in st.session_state:
        st.session_state.road_applied_bbox = None

    if "road_map_version" not in st.session_state:
        st.session_state.road_map_version = 0

    # Load all road segments when entering the Road_Segment page
    if not st.session_state.road_loaded:
        try:
            with st.spinner("Loading road segments..."):
                features = load_road_segments(API_URL)

            st.session_state.road_features = features
            st.session_state.road_loaded = True

        except requests.exceptions.RequestException as e:
            st.error(f"Error loading road segments: {e}")

    st.write("For bbox filtering, draw a rectangle on the map")

    st.subheader("Road Segments Map")

    # Create the initial map with mayaguez coordinates
    m = folium.Map(
        location=[18.2113, -67.1391],
        zoom_start=13,
        prefer_canvas=True
    )

    # Integrated a Fullscreen option for better visualization of the map
    Fullscreen(
        position="topright",
        title="Expand Map",
        title_cancel="Exit Fullscreen",
        force_separate_button=True
    ).add_to(m)

    # Display the parking polygons on the map
    
    valid_features = []
    for feature in st.session_state.road_features:

        if feature["geometry"] is None:
            continue

        valid_features.append(feature)

    # Drawing all the road segments using GeoJSON
    # Popup displays the name and speed limit
    if valid_features:

        folium.GeoJson(
            data={
                "type": "FeatureCollection",
                "features": valid_features
            },
            style_function=lambda feature: {
                "color": "blue",
                "weight": 5,
                "opacity": 0.8
            },
            tooltip=folium.GeoJsonTooltip(
                fields=["name"],
                aliases=["Name:"]
            ),
            popup=folium.GeoJsonPopup(
                fields=["name", "speed_limit_kph"],
                aliases=["Name:", "Speed Limit (km/h):"]
            )
        ).add_to(m)

    # Display the selected bbox
    if st.session_state.road_applied_bbox is not None:

        min_lon, min_lat, max_lon, max_lat = (
            st.session_state.road_applied_bbox
        )

        # Drawing the bbox Rectangle
        folium.Rectangle(
            bounds=[
                [min_lat, min_lon],
                [max_lat, max_lon]
            ],
            color="green",
            weight=2,
            fill=True,
            fill_color="green",
            fill_opacity=0.2,
            interactive=False
        ).add_to(m)

        m.fit_bounds([
            [min_lat, min_lon],
            [max_lat, max_lon]
        ])

    # Enable rectangle drawing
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

    # Show interactive map/make the map interactive within streamlit
    map_data = st_folium(
        m,
        width=None,
        height=500,
        key=f"road_map_{st.session_state.road_map_version}",
        returned_objects=["last_active_drawing"]
    )

    # Detecting the bbox rectangle drawn on map
    drawing = map_data.get("last_active_drawing") if map_data else None

    if drawing is not None:
        geometry = drawing.get("geometry", {})

        if geometry.get("type") == "Polygon":

            coordinates = geometry["coordinates"][0]

            # Get longitudes and latitudes coordinates for the bbox drawn
            longitudes = [point[0] for point in coordinates]
            latitudes = [point[1] for point in coordinates]

            new_bbox = [
                round(min(longitudes), 6),
                round(min(latitudes), 6),
                round(max(longitudes), 6),
                round(max(latitudes), 6)
            ]

            # Only filter if bbox changed
            if new_bbox != st.session_state.road_applied_bbox:

                try:
                    with st.spinner("Filtering road segments..."):
                        features = load_road_segments(
                            API_URL,
                            tuple(new_bbox)
                        )

                    st.session_state.road_features = features
                    st.session_state.road_loaded = True
                    st.session_state.road_applied_bbox = new_bbox

                    st.session_state.road_map_version += 1
                    st.rerun()

                except requests.exceptions.RequestException as e:
                    st.error(f"API error: {e}")

    # Clear bbox and restore all records
    if st.button("Clear Filter", key="road_clear"):
        try:
            with st.spinner("Loading all road segments..."):
                features = load_road_segments(API_URL)

            st.session_state.road_features = features
            st.session_state.road_loaded = True
            st.session_state.road_applied_bbox = None

            st.session_state.road_map_version += 1
            st.rerun()

        except requests.exceptions.RequestException as e:
            st.error(f"API error: {e}")

    # Display matching records in table
    if st.session_state.road_loaded:

        road_features = st.session_state.road_features

        st.write("Road segments found:", len(road_features))

        if road_features:
            st.subheader("Road Segments Table")

            table_data = []

            for feature in road_features:
                road = feature["properties"]

                table_data.append({
                    "Road ID": road["road_id"],
                    "Name": road["name"],
                    "Speed Limit (km/h)": road["speed_limit_kph"]
                })

            st.dataframe(
                table_data,
                hide_index=True,
                width="stretch"
            )

            st.write(
                "Road segments displayed:",
                len(table_data)
            )

        else:
            st.info("No road segments found in this bounding box.")
