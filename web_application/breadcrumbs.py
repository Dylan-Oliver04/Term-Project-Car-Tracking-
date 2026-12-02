from datetime import datetime, timedelta, timezone
import streamlit as st
import requests
import folium
from folium.plugins import Fullscreen
from streamlit_folium import st_folium


# Get every vehicle from  REST API
@st.cache_data(ttl=300, show_spinner=False)
def load_vehicles(API_URL):
    vehicles = []
    offset = 0
    limit = 20

    while True:
        response = requests.get(API_URL + "/api/v1/vehicles", params={"limit": limit, "offset": offset}, timeout=30 )
        response.raise_for_status()
        data = response.json()
        items = data["items"]
        vehicles.extend(items)
        offset += len(items)

        if not items or offset >= data["count"]:
            break
    return vehicles


def vehicle_label(vehicle):
    return f"{vehicle.get('plate_number', 'N/A')} (ID {vehicle['vehicle_id']})"


#Format datetime for UI
def to_api_ts(dt):
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# Error message for UI
def api_error_text(error):
    try:
        return error.response.json().get("detail", str(error))
    except Exception:
        return str(error)


# Get the trips of one vehicle
@st.cache_data(ttl=60, show_spinner=False)
def load_vehicle_trips(API_URL, vehicle_id):
    trips = []
    offset = 0
    limit = 50

    while True:
        response = requests.get(API_URL + f"/api/v1/vehicles/{vehicle_id}/trips", params={"limit": limit, "offset": offset}, timeout=30)
        response.raise_for_status()
        data = response.json()
        items = data["items"]
        trips.extend(items)
        offset += len(items)
        if not items or offset >= data["count"]:
            break
    return trips


# Get breadcrumb from FastAPI
def fetch_breadcrumb(API_URL, vehicle_id, start_ts, end_ts):
    response = requests.get( API_URL + f"/api/v1/vehicles/{vehicle_id}/breadcrumb", params={"start_ts": to_api_ts(start_ts), "end_ts": to_api_ts(end_ts)}, timeout=60)
    response.raise_for_status()
    return response.json()


def parse_ts(text):
    return datetime.fromisoformat(text.strip().replace("Z", "+00:00"))


def show_breadcrumb(API_URL):
    st.header("Vehicle Breadcrumb Trail")
    if "bc_result" not in st.session_state:
        st.session_state.bc_result = None

    if "bc_version" not in st.session_state:
        st.session_state.bc_version = 0


    mode = st.radio(
        "Time range",
        ["Custom range", "Select trip"],
        horizontal=True,
        key="bc_mode"
    )

    vehicle_id = None
    choice = None
    start_ts = None
    end_ts = None

    if mode == "Select trip":

        try:
            vehicles = load_vehicles(API_URL)
        except requests.exceptions.RequestException as e:
            st.error(f"Error loading vehicles: {e}")
            vehicles = []

        if not vehicles:
            st.info("No vehicles found.")

        else:
            vehicle_ids = sorted(v["vehicle_id"] for v in vehicles)
            vehicle_id = st.selectbox("Vehicle ID", vehicle_ids, key="bc_vehicle")
            choice = f"Vehicle ID {vehicle_id}"

            try:
                trips = load_vehicle_trips(API_URL, vehicle_id)
            except requests.exceptions.RequestException as e:
                st.error(f"Error loading trips: {e}")
                trips = []

            if not trips:
                st.info("This vehicle has no trips.")

            else:
                trip_labels = {
                    f"Trip {t['trip_id']}: {t['start_ts']} to {t['end_ts']}": t
                    for t in trips
                }

                selected = st.selectbox("Trip", list(trip_labels.keys()), key="bc_trip")
                trip = trip_labels[selected]

                start_ts = parse_ts(trip["start_ts"])
                end_ts = parse_ts(trip["end_ts"])

    else:
        vehicle_text = st.text_input("Vehicle ID", value="1", key="bc_vehicle_id")
        try:
            vehicle_id = int(vehicle_text.strip())
            if vehicle_id <= 0:
                raise ValueError
        except ValueError:
            vehicle_id = None
            st.error("Vehicle ID must be a positive integer.")

        choice = f"Vehicle ID {vehicle_id}"

        now = datetime.now(timezone.utc).replace(microsecond=0)
        col1, col2 = st.columns(2)

        start_text = col1.text_input(
            "Start timestamp (Year-Month-Day Hour:Minute:Second)",
            value=(now - timedelta(days=1)).strftime("%Y-%m-%d %H:%M:%S"),
            key="bc_start"
        )
        end_text = col2.text_input(
            "End timestamp  (Year-Month-Day Hour:Minute:Second)",
            value=now.strftime("%Y-%m-%d %H:%M:%S"),
            key="bc_end"
        )

        try:
            start_ts = parse_ts(start_text)
            end_ts = parse_ts(end_text)
        except ValueError:
            st.error("Use the format YYYY-MM-DD HH:MM:SS for both timestamps.")

    if st.button("Show breadcrumb", key="bc_show"):
        if vehicle_id is None or start_ts is None or end_ts is None:
            st.warning("Select a vehicle and a valid time range first.")
        else:
            try:
                with st.spinner("Loading breadcrumb..."):
                    st.session_state.bc_result = fetch_breadcrumb(
                        API_URL, vehicle_id, start_ts, end_ts
                    )
                    st.session_state.bc_label = choice
                    st.session_state.bc_version += 1


            except requests.exceptions.RequestException as e:
                st.session_state.bc_result = None
                st.error(f"API error: {api_error_text(e)}")


    # Show the last result
    result = st.session_state.bc_result
    if result is None:
        return
    st.subheader("Breadcrumb Result")
    if result["trip_id"] is not None:
        st.success(f"Associated trip_id: {result['trip_id']}")
    else:
        st.warning("No trip found for this vehicle in the selected time range.")
    st.write(
        f"Vehicle: {st.session_state.get('bc_label', result['vehicle_id'])} | "
        f"From: {result['start_ts']} | To: {result['end_ts']} | "
        f"Points: {result['count']}"
    )
    points = result["points"]
    if not points:
        st.info("No pings found for this vehicle in the selected time range.")
        return
    coords = [
        [p["geom"]["coordinates"][1], p["geom"]["coordinates"][0]]
        for p in points
    ]
    m = folium.Map(location=coords[0], zoom_start=15)


    Fullscreen(
        position="topright",
        title="Expand Map",
        title_cancel="Exit Fullscreen",
        force_separate_button=True
    ).add_to(m)


    # trail
    folium.PolyLine(
        locations=coords,
        color="blue",
        weight=4,
        opacity=0.8,
        tooltip=f"trip_id: {result['trip_id']}"
    ).add_to(m)


    # Every ping in trail
    for p, c in zip(points, coords):
        folium.CircleMarker(
            location=c,
            radius=3,
            color="blue",
            fill=True,
            fill_opacity=0.9,
            popup=(
                f"Ping ID: {p['ping_id']}<br>"
                f"Timestamp: {p['ts']}<br>"
                f"Speed: {p.get('speed_kph')} km/h"
            ),
            tooltip=str(p["ts"])
        ).add_to(m)


    folium.Marker(
        coords[0],
        tooltip=("Start"),
        popup=(
            f"Start<br>"
            f"Ping ID: {points[0]['ping_id']}<br>"
            f"Timestamp: {points[0]['ts']}"
        ),
        icon=folium.Icon(color="green")
    ).add_to(m)


    folium.Marker(
        coords[-1],
        tooltip=("End"),
        popup=(
            f"End<br>"
            f"Ping ID: {points[-1]['ping_id']}<br>"
            f"Timestamp: {points[-1]['ts']}"
        ),
        icon=folium.Icon(color="red")
    ).add_to(m)


    m.fit_bounds(coords, max_zoom=17)

    st_folium(
        m,
        width=None,
        height=500,
        key=f"bc_map_{st.session_state.bc_version}",
        returned_objects=[]
    )

    st.subheader("Breadcrumb Points")

    st.dataframe(
        [
            {
                "Ping ID": p["ping_id"],
                "Timestamp": p["ts"],
                "Speed (km/h)": p.get("speed_kph"),
                "Heading (deg)": p.get("heading_deg")
            }
            for p in points
        ],
        hide_index=True,
        width="stretch"
    )
