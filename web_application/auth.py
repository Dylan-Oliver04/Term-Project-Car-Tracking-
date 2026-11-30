
import re
import streamlit as st
import requests



EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MIN_PASSWORD_LENGTH = 8


TIMEOUT = 60



def get_error_message(response, fallback):
    # FastAPI sends errors as {"detail": "..."}
    try:
        detail = response.json().get("detail")
    except ValueError:
        detail = None
    return detail if isinstance(detail, str) else fallback


def api_login(API_URL, email, password):
    # Returns (user, None) on success or (None, error message) on failure
    try:
        response = requests.post(
            API_URL + "/api/v1/auth/login",
            json={"email": email, "password": password},
            timeout=TIMEOUT
        )
    except requests.exceptions.RequestException:
        return None, "Can't reach the server right now. Please try again in a moment."

    if response.status_code == 200:
        return response.json(), None
    if response.status_code == 401:
        return None, "Incorrect email or password."
    return None, f"Login failed (server error {response.status_code})."


def api_signup(API_URL, first_name, last_name, email, password):
    # Returns (user, None) on success or (None, error message) on failure
    try:
        response = requests.post(
            API_URL + "/api/v1/auth/signup",
            json={
                "first_name": first_name,
                "last_name": last_name,
                "email": email,
                "password": password
            },
            timeout=TIMEOUT
        )
    except requests.exceptions.RequestException:
        return None, "Can't reach the server right now. Please try again in a moment."

    if response.status_code == 201:
        return response.json(), None
    if response.status_code in (400, 409):
        return None, get_error_message(response, "Please check the form and try again.")
    return None, f"Sign-up failed (server error {response.status_code})."




AUTH_CSS = """
<style>
.auth-logo {
    width: 44px; height: 44px; border-radius: 50%;
    background: #2563EB; color: white; font-size: 22px;
    display: flex; align-items: center; justify-content: center;
    margin-bottom: 1rem;
}
.auth-title { font-size: 2rem; font-weight: 700; margin: 0 0 .25rem 0; }
.auth-sub { color: #6B7280; margin-bottom: 1.25rem; }
.auth-panel {
    background: linear-gradient(160deg, #EFF6FF 0%, #DBEAFE 100%);
    border-radius: 16px; padding: 2.5rem 2rem; min-height: 540px;
    display: flex; flex-direction: column; justify-content: center;
}
.auth-panel h3 { color: #1E3A8A; margin-top: 0; }
.auth-panel p { color: #1E40AF; }
.auth-feature {
    background: white; border-radius: 12px; padding: .8rem 1rem; margin-top: .75rem;
    color: #111827; box-shadow: 0 1px 2px rgba(0,0,0,.06);
}
.auth-bars { display: flex; align-items: flex-end; gap: 6px; height: 90px; margin-top: 1.5rem; }
.auth-bars div { flex: 1; background: #2563EB; border-radius: 3px 3px 0 0; opacity: .85; }
</style>
"""

DECORATIVE_BARS = [35, 60, 45, 80, 55, 90, 40, 70, 50, 85, 65, 75, 30, 60]


def show_header(title, subtitle):
    st.markdown(
        f'<div class="auth-logo">🚗</div>'
        f'<p class="auth-title">{title}</p>'
        f'<p class="auth-sub">{subtitle}</p>',
        unsafe_allow_html=True
    )


def show_brand_panel():
    bars = "".join(f'<div style="height:{h}%"></div>' for h in DECORATIVE_BARS)
    st.markdown(
        f"""
        <div class="auth-panel">
          <h3>Syntax Error Squad Car Tracking</h3>
          <p>Fleet locations, road and parking maps, and ping analytics in one place.</p>
          <div class="auth-feature"> Latest location of every vehicle</div>
          <div class="auth-feature"> Parking areas and road segments with bbox filters</div>
          <div class="auth-feature"> Breadcrumb trails by vehicle and time window</div>
          <div class="auth-feature"> Daily ping counts</div>
          <div class="auth-bars">{bars}</div>
        </div>
        """,
        unsafe_allow_html=True
    )


# ---------------------------------------------------------------------------
# Forms
# ---------------------------------------------------------------------------

def show_login_form(API_URL):
    show_header("Welcome back", "Log in to view maps, tables and charts.")

    with st.form("login_form"):
        email = st.text_input("Email", placeholder="you@example.com", max_chars=254)
        password = st.text_input("Password", type="password", max_chars=128)
        submitted = st.form_submit_button("Log in", type="primary", width="stretch")

    if submitted:
        email = email.strip().lower()

        if not email or not password:
            st.error("Please enter both your email and password.")
        else:
            with st.spinner("Signing in..."):
                user, error = api_login(API_URL, email, password)

            if error:
                st.error(error)
            else:
                st.session_state.user = user
                st.rerun()

    if st.button("Don't have an account? Sign up", type="tertiary"):
        st.session_state.auth_view = "signup"
        st.rerun()


def validate_signup(first_name, last_name, email, password, confirm):
    errors = []
    if not first_name or not last_name:
        errors.append("First and last name are required.")
    if not EMAIL_PATTERN.match(email):
        errors.append("Enter a valid email address.")
    if len(password) < MIN_PASSWORD_LENGTH:
        errors.append(f"Password must be at least {MIN_PASSWORD_LENGTH} characters.")
    if password != confirm:
        errors.append("Passwords don't match.")
    return errors


def show_signup_form(API_URL):
    show_header("Create your account", "Sign up to start exploring the fleet data.")

    with st.form("signup_form"):
        col1, col2 = st.columns(2)
        first_name = col1.text_input("First name", max_chars=50)
        last_name = col2.text_input("Last name", max_chars=50)
        email = st.text_input("Email", placeholder="you@example.com", max_chars=254)
        password = st.text_input(
            "Password", type="password", max_chars=128,
            help=f"At least {MIN_PASSWORD_LENGTH} characters."
        )
        confirm = st.text_input("Confirm password", type="password", max_chars=128)
        submitted = st.form_submit_button("Create account", type="primary", width="stretch")

    if submitted:
        first_name = first_name.strip()
        last_name = last_name.strip()
        email = email.strip().lower()

        errors = validate_signup(first_name, last_name, email, password, confirm)

        if errors:
            for message in errors:
                st.error(message)
        else:
            with st.spinner("Creating your account..."):
                user, error = api_signup(API_URL, first_name, last_name, email, password)

            if error:
                st.error(error)
            else:
                # The API saved the user in the cloud database; sign them straight in
                st.session_state.user = user
                st.toast(f"Welcome, {user['first_name']}! Your account was created.", icon="🎉")
                st.rerun()

    if st.button("Already have an account? Log in", type="tertiary"):
        st.session_state.auth_view = "login"
        st.rerun()



def show_auth(API_URL):
    if "auth_view" not in st.session_state:
        st.session_state.auth_view = "login"

    st.markdown(AUTH_CSS, unsafe_allow_html=True)

    left, space, right = st.columns([1, 0.15, 1.1])

    with left:
        if st.session_state.auth_view == "signup":
            show_signup_form(API_URL)
        else:
            show_login_form(API_URL)

    with right:
        show_brand_panel()
