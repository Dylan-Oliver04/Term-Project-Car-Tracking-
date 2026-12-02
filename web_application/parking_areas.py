# Requirement #3 from the Required Functionality (Page 3)
# Instructions:
#   - Display the parking areas retrieved from the REST API on an interactive map using your chosen mapping provider.
#   - When a parking area is selected, display its ID and capacity.
#   - Provide a bbox filter using either a coordinate-entry form OR a drawable selection on the map. 
#     The displayed parking areas MUST satisfy the selected bbox.
#   - Display a table containing the SAME parking area records currently shown on the map after filtering

import streamlit as st
import requests
import folium
from folium.plugins import Draw, Fullscreen
from streamlit_folium import st_folium


# Retrieve parking areas from FastAPI
# Cache results will be saved & can be reused for 300 seconds (5 Minutes)
# We used Cache to reduce HTTP Request resulting in faster loads
@st.cache_data(ttl=300, show_spinner=False)
def load_parking_areas(API_URL, bbox=None):
    all_parking = []
    offset = 0
    limit = 20

    # Retrieve all matching parking areas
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
            API_URL + "/api/v1/parking-areas",
            params=params,
            timeout=30
        )
        # If the server returns an error, raise an exception
        response.raise_for_status()

        data = response.json()
        items = data["items"]

        all_parking.extend(items)
        offset += len(items)

        # Stop when we have retrieved all records
        if not items or offset >= data["count"]:
            break

    # After retrieving all the records, we get the polygon geometry of each parking area
    parking_records = []

    for parking in all_parking:
        parking_id = parking["parking_area_id"]

        # Send a HTTP GET request to the FastAPI
        response = requests.get(
            API_URL + f"/api/v1/parking-areas/{parking_id}",
            timeout=30
        )
        # If the server returns an error, raise an exception
        response.raise_for_status()

        parking_records.append(response.json())

    return parking_records

# Once we have retrieved the data, we can visually present it
def show_parking_areas(API_URL):

    st.header("Parking Areas")

    # Keep/Save information between automatic streamlit reruns
    if "parking_records" not in st.session_state:
        st.session_state.parking_records = []

    if "parking_loaded" not in st.session_state:
        st.session_state.parking_loaded = False

    if "applied_bbox" not in st.session_state:
        st.session_state.applied_bbox = None

    if "parking_map_version" not in st.session_state:
        st.session_state.parking_map_version = 0

    # Load all parking areas when entering the Parking_Area page
    if not st.session_state.parking_loaded:
        try:
            with st.spinner("Loading parking areas..."):
                records = load_parking_areas(API_URL)

            st.session_state.parking_records = records
            st.session_state.parking_loaded = True

        except requests.exceptions.RequestException as e:
            st.error(f"Error loading parking areas: {e}")

    st.write("For bbox filtering, draw a rectangle on the map")

    st.subheader("Parking Areas Map")

    # Create the initial map with mayaguez coordinates
    m = folium.Map(
        location=[18.2113, -67.1391],
        zoom_start=13
    )

    # Integrated a Fullscreen option for better visualization of the map
    Fullscreen(
        position="topright",
        title="Expand Map",
        title_cancel="Exit Fullscreen",
        force_separate_button=True
    ).add_to(m)

    all_points = []

    # Display the parking polygons on the map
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

        # Drawing the parking polygons
        # Popup displays the information of the polygon
        folium.Polygon(
            locations=points,
            color="blue",
            fill=True,
            fill_color="blue",
            fill_opacity=0.4,
            popup=folium.Popup(
                f"<b>Parking ID:</b> {parking['parking_area_id']}<br>"
                f"<b>Capacity:</b> {parking['capacity']}",
                min_width=170,
                max_width=300
            ),
            tooltip=parking["name"]
        ).add_to(m)

    # Displaying the current bbox
    if st.session_state.applied_bbox is not None:

        min_lon, min_lat, max_lon, max_lat = (st.session_state.applied_bbox)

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

    # Show interactive map/make the map interactive within streamlit
    map_data = st_folium(
        m,
        width=None,
        height=500,
        key=f"parking_map_{st.session_state.parking_map_version}",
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

    # Display matching records in the table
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
            st.info("No records related to parking areas was found in the bbox filter")
