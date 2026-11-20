
import streamlit as st
import requests
import folium
from folium.plugins import Draw, Fullscreen
from streamlit_folium import st_folium


# Get parking areas from FastAPI
# Cache results for 5 minutes
@st.cache_data(ttl=300, show_spinner=False)
def load_parking_areas(API_URL, bbox=None):
    all_parking = []
    offset = 0
    limit = 20

    # Get all matching parking areas
    while True:
        params = {
            "limit": limit,
            "offset": offset
        }

        if bbox is not None:
            params["bbox"] = ",".join(str(x) for x in bbox)

        response = requests.get(
            API_URL + "/api/v1/parking-areas",
            params=params,
            timeout=30
        )
        response.raise_for_status()

        data = response.json()
        items = data["items"]

        all_parking.extend(items)
        offset += len(items)

        if not items or offset >= data["count"]:
            break

    # Get the polygon geometry of each parking area
    parking_records = []

    for parking in all_parking:
        parking_id = parking["parking_area_id"]

        response = requests.get(
            API_URL + f"/api/v1/parking-areas/{parking_id}",
            timeout=30
        )
        response.raise_for_status()

        parking_records.append(response.json())

    return parking_records


def show_parking_areas(API_URL):

    st.header("Parking Areas")

    # Remember data between Streamlit reruns
    if "parking_records" not in st.session_state:
        st.session_state.parking_records = []

    if "parking_loaded" not in st.session_state:
        st.session_state.parking_loaded = False

    if "applied_bbox" not in st.session_state:
        st.session_state.applied_bbox = None

    if "parking_map_version" not in st.session_state:
        st.session_state.parking_map_version = 0

    # Automatically load all parking areas
    if not st.session_state.parking_loaded:
        try:
            with st.spinner("Loading parking areas..."):
                records = load_parking_areas(API_URL)

            st.session_state.parking_records = records
            st.session_state.parking_loaded = True

        except requests.exceptions.RequestException as e:
            st.error(f"Error loading parking areas: {e}")

    st.write("Draw a rectangle on the map to automatically filter the parking areas.")

    st.subheader("Parking Areas Map")

    # Create the map
    m = folium.Map(
        location=[18.2113, -67.1391],
        zoom_start=13
    )

    # Fullscreen button inside the map
    Fullscreen(
        position="topright",
        title="Expand Map",
        title_cancel="Exit Fullscreen",
        force_separate_button=True
    ).add_to(m)

    all_points = []

    # Display the parking polygons
    for parking in st.session_state.parking_records:

        if parking["geom"] is None:
            continue

        coordinates = parking["geom"]["coordinates"][0]

        points = []

        for coordinate in coordinates:
            lon = coordinate[0]
            lat = coordinate[1]

            points.append([lat, lon])
            all_points.append([lat, lon])

        folium.Polygon(
            locations=points,
            color="blue",
            fill=True,
            fill_color="blue",
            fill_opacity=0.4,
            popup=(
                f"Parking ID: {parking['parking_area_id']}<br>"
                f"Name: {parking['name']}<br>"
                f"Capacity: {parking['capacity']}"
            ),
            tooltip=parking["name"]
        ).add_to(m)

    # Display the selected bbox
    if st.session_state.applied_bbox is not None:

        min_lon, min_lat, max_lon, max_lat = (
            st.session_state.applied_bbox
        )

        folium.Rectangle(
            bounds=[
                [min_lat, min_lon],
                [max_lat, max_lon]
            ],
            color="red",
            weight=2,
            fill=False,
            tooltip="Applied Bounding Box"
        ).add_to(m)

        m.fit_bounds([
            [min_lat, min_lon],
            [max_lat, max_lon]
        ])

    elif all_points:
        m.fit_bounds(all_points)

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

    # Show interactive map
    map_data = st_folium(
        m,
        width=None,
        height=500,
        key=f"parking_map_{st.session_state.parking_map_version}",
        returned_objects=["last_active_drawing"]
    )

    # Detect rectangle drawn on map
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

            # Automatically filter when bbox changes
            if new_bbox != st.session_state.applied_bbox:

                try:
                    with st.spinner("Filtering parking areas..."):
                        records = load_parking_areas(
                            API_URL,
                            tuple(new_bbox)
                        )

                    st.session_state.parking_records = records
                    st.session_state.parking_loaded = True
                    st.session_state.applied_bbox = new_bbox

                    st.session_state.parking_map_version += 1
                    st.rerun()

                except requests.exceptions.RequestException as e:
                    st.error(f"API error: {e}")

    # Clear bbox and restore all records
    if st.button("Clear Filter", key="parking_clear"):
        try:
            with st.spinner("Loading all parking areas..."):
                records = load_parking_areas(API_URL)

            st.session_state.parking_records = records
            st.session_state.parking_loaded = True
            st.session_state.applied_bbox = None

            st.session_state.parking_map_version += 1
            st.rerun()

        except requests.exceptions.RequestException as e:
            st.error(f"API error: {e}")

    # Display matching records in table
    if st.session_state.parking_loaded:

        parking_records = st.session_state.parking_records

        st.write("Parking areas found:", len(parking_records))

        if parking_records:
            st.subheader("Parking Areas Table")

            table_data = []

            for parking in parking_records:
                table_data.append({
                    "Parking ID": parking["parking_area_id"],
                    "Name": parking["name"],
                    "Capacity": parking["capacity"]
                })

            st.dataframe(
                table_data,
                hide_index=True,
                width="stretch"
            )

            st.write(
                "Parking areas displayed:",
                len(table_data)
            )

        else:
            st.info("No parking areas found in this bounding box.")
