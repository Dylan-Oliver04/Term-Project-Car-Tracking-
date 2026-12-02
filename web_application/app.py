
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


# Browser Name Title
st.set_page_config(
    page_title="Car Tracking System Web",
    layout="wide",
    initial_sidebar_state="expanded"
)


# Login authentication
if "user" not in st.session_state:
    st.session_state.user = None

# If the user is not logged in, display the login page
if st.session_state.user is None:
    show_auth(API_URL)
    st.stop()

user = st.session_state.user


# Webpage interface styling
st.markdown("""
<style>

    /* Maximize Map Screen */
    .block-container {
        max-width: 100%;
        padding-top: 2rem;
        padding-bottom: 2rem;
        padding-left: 1.5rem;
        padding-right: 1.5rem;
    }

    /* Sidebar */
    section[data-testid="stSidebar"] {
        width: 235px !important;
        min-width: 235px !important;
    }

    /* Sidebar spacing */
    section[data-testid="stSidebar"] .block-container {
        padding-top: 1rem;
    }

    /* Compact page headings */
    h1 {
        font-size: 2rem;
    }

</style>
""", unsafe_allow_html=True)


# Sidebar navigation
with st.sidebar:

    st.markdown("### 🚖 CAR TRACKING 🚖")
    st.caption("👨🏻‍💻Use this Navigation menu to select between the different requirements of the project👨🏻‍💻")

    st.divider()

    st.markdown("### Navigation Menu:")

    # Menu options
    menu_options = [
        "Parking Areas",
        "Road Segments",
        "Daily Pings",
        "Latest Pings",
        "Vehicle Breadcrumb"
    ]

    # Icons and Titles for the Menu Labels
    menu_labels = {
        "Parking Areas": "🅿️  Parking Areas",
        "Road Segments": "🛣️  Road Segments",
        "Daily Pings": "📊  Daily Pings",
        "Latest Pings": "📍  Latest Pings",
        "Vehicle Breadcrumb": "🚗  Vehicle Breadcrumb"
    }

    page = st.radio(
        "Select a page",
        menu_options,
        format_func=lambda option: menu_labels[option],
        label_visibility="collapsed",
        key="main_navigation"
    )

    st.divider()

    # Signed-in user information
    st.caption("SIGNED-IN USER")

    st.write(
        f"**{user['first_name']} {user['last_name']}**"
    )
    st.caption(user["email"])

    # Logout button
    if st.button(
        "Log out",
        icon=":material/logout:",
        width="stretch"
    ):
        st.session_state.clear()
        st.rerun()

    st.divider()

    # Developers information
    st.markdown("Web Page Developers:")

    st.caption(
        "   👨🏻‍💻Yaniel Varela Soler\n\n"
        "   👨🏻‍💻Manuel Rodriguez\n\n"
        "   👨🏻‍💻Dylan M. Oliver"
    )


# Application header
st.markdown("### 🗺️ Syntax Error Squad Car Tracking System Project - Fall 2026 🗺️")
st.caption("Este Projecto Representa nuestro trabajo y esfuerzo alrededor de todo el semestre y la integracion de la Fase 1, 2 y 3. \n")

# Display the Page that was selected
if page == "Parking Areas":
    show_parking_areas(API_URL)

elif page == "Road Segments":
    show_road_segments(API_URL)

elif page == "Daily Pings":
    show_daily_pings(API_URL)

elif page == "Latest Pings":
    show_latest_pings(API_URL)

elif page == "Vehicle Breadcrumb":
    show_breadcrumb(API_URL)
