
from datetime import timedelta

import altair as alt
import pandas as pd
import requests
import streamlit as st


@st.cache_data(ttl=60, show_spinner=False)
def load_daily_pings(API_URL):
    response = requests.get(
        API_URL + "/api/v1/analytics/daily-ping-counts",
        timeout=60
    )
    response.raise_for_status()

    df = pd.DataFrame(response.json(), columns=["day", "ping_count"])
    df["day"] = pd.to_datetime(df["day"])
    return df


def show_daily_pings(API_URL):

    header, refresh = st.columns([5, 1], vertical_alignment="bottom")
    header.header("Daily Ping Count")
    header.caption("Number of location pings registered per day, computed by the REST API.")

    if refresh.button("Refresh", icon=":material/refresh:", width="stretch"):
        load_daily_pings.clear()

    try:
        with st.spinner("Loading ping counts..."):
            df = load_daily_pings(API_URL)
    except requests.exceptions.RequestException as e:
        st.error(f"Error loading daily ping counts: {e}")
        return

    if df.empty:
        st.info("No pings found in the database.")
        return

    # Range filter, measured back from the newest day in the data
    ranges = {"All": None, "3m": 90, "1m": 30, "2w": 14, "1w": 7}
    choice = st.segmented_control(
        "Range",
        list(ranges) + ["Custom"],
        default="All",
        label_visibility="collapsed",
        key="daily_pings_range"
    )

    first_day = df["day"].min().date()
    last_day = df["day"].max().date()

    if choice == "Custom":
        picked = st.date_input(
            "Date range",
            (first_day, last_day),
            min_value=first_day,
            max_value=last_day
        )
        if len(picked) == 2:
            start, end = picked
        else:
            start = end = picked[0]
    elif choice is not None and ranges[choice] is not None:
        start = last_day - timedelta(days=ranges[choice] - 1)
        end = last_day
    else:
        start, end = first_day, last_day

    view = df[(df["day"].dt.date >= start) & (df["day"].dt.date <= end)]

    if view.empty:
        st.info("No pings in the selected range.")
        return

    # Summary numbers
    busiest = view.loc[view["ping_count"].idxmax()]

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total pings", f"{int(view['ping_count'].sum()):,}")
    m2.metric("Days", f"{len(view):,}")
    m3.metric("Daily average", f"{view['ping_count'].mean():,.0f}")
    m4.metric(
        "Busiest day",
        busiest["day"].strftime("%b %d, %Y"),
        f"{int(busiest['ping_count']):,} pings",
        delta_color="off"
    )

    # Bar chart
    with st.container(border=True):
        chart = (
            alt.Chart(view)
            .mark_bar(color="#2563EB", cornerRadiusTopLeft=3, cornerRadiusTopRight=3)
            .encode(
                x=alt.X("day:T", title=None,
                        axis=alt.Axis(format="%b %d", labelAngle=0, grid=False)),
                y=alt.Y("ping_count:Q", title="Pings",
                        axis=alt.Axis(gridDash=[3, 3], format=",")),
                tooltip=[
                    alt.Tooltip("day:T", title="Day", format="%a %b %d, %Y"),
                    alt.Tooltip("ping_count:Q", title="Pings", format=","),
                ],
            )
            .properties(height=380)
        )
        st.altair_chart(chart, width="stretch")

    # Same numbers as a table
    with st.expander("Show data"):
        table = view.copy()
        table["day"] = table["day"].dt.date
        st.dataframe(
            table.rename(columns={"day": "Day", "ping_count": "Pings"}),
            hide_index=True,
            width="stretch"
        )
