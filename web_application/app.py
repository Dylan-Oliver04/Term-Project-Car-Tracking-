
import streamlit as st
import os

from auth import show_auth
from parking_areas import show_parking_areas
from road_segments import show_road_segments
from daily_pings import show_daily_pings
from latest_pings import show_latest_pings
from breadcrumbs import show_breadcrumb


# FastAPI connection
API_URL = os.getenv("API_URL", "http://127.0.0.1:8000").rstrip("/")

# Streamlit configuration
st.set_page_config(
    page_title="Car Tracking",
    page_icon="🚗",
    layout="wide"
)

# Login gate (Requirement 2)
# Nothing below st.stop() runs until a user has logged in, so the maps,
# tables and charts can't be reached without authentication.
if "user" not in st.session_state:
    st.session_state.user = None

if st.session_state.user is None:
    show_auth(API_URL)
    st.stop()

user = st.session_state.user

st.title("🚗 Syntax Error Squad Car Tracking System Project")
st.subheader("Web Application User Interface")

# Navigation
st.sidebar.title("Exploration Menu")

page = st.sidebar.radio(
    "Select a page",
    ["Parking Areas", "Road Segments","Daily Pings","Latest Pings", "Vehicle Breadcrumb"]
)

# Signed-in user and logout
st.sidebar.divider()
st.sidebar.caption(f"Signed in as **{user['first_name']} {user['last_name']}**  \n{user['email']}")

if st.sidebar.button("Log out", icon=":material/logout:", width="stretch"):
    # Clear everything, including cached map state from the other pages
    st.session_state.clear()
    st.rerun()

# Display selected page
if page == "Parking Areas":
    show_parking_areas(API_URL)

elif page == "Road Segments":
    show_road_segments(API_URL)

elif page == "Daily Ping Count":
    show_daily_pings(API_URL)
elif page == "Latest Pings":
    show_latest_pings(API_URL)

elif page == "Vehicle Breadcrumb":
    show_breadcrumb(API_URL)
