
import streamlit as st
import os

from parking_areas import show_parking_areas
from road_segments import show_road_segments

# FastAPI connection
API_URL = os.getenv("API_URL", "http://127.0.0.1:8000")

# Streamlit configuration
st.set_page_config(
    page_title="Car Tracking",
    page_icon="🚗",
    layout="wide"
)

st.title("🚗 Syntax Error Squad Car Tracking System Project")
st.subheader("Web Application User Interface")

# Navigation
st.sidebar.title("Exploration Menu")

page = st.sidebar.radio(
    "Select a page",
    ["Parking Areas", "Road Segments"]
)

# Display selected page
if page == "Parking Areas":
    show_parking_areas(API_URL)

elif page == "Road Segments":
    show_road_segments(API_URL)