import requests
import streamlit as st

API_BASE = "https://api.corpus.swecha.org/api/v1/auth"

# -------------------- Utility --------------------
def _parse_error(resp):
    """Return a human-readable error message from varied backend shapes."""
    try:
        j = resp.json()
    except Exception:
        return f"{resp.status_code} - {resp.text}"
    if isinstance(j, dict):
        d = j.get("detail")
        if isinstance(d, str):  # detail as string
            return d
        if isinstance(d, list):
            msgs = []
            for item in d:
                msg = item.get("msg") or item.get("message") or str(item)
                loc = item.get("loc")
                if loc:
                    msg = f"{'.'.join(map(str, loc))}: {msg}"
                msgs.append(msg)
            return "; ".join(msgs)
        if "errors" in j and isinstance(j["errors"], list):
            return "; ".join([e.get("msg", "") for e in j["errors"] if isinstance(e, dict)])
    return str(j)

# -------------------- Auth (Password) --------------------
def login(phone: str, password: str):
    """
    Login user. Stores access_token + token_type in session_state if successful.
    """
    url = f"{API_BASE}/login"
    # FIX: Use the correct key expected by the backend ("phone", not "phone_number")
    payload = {"phone": str(phone).strip(), "password": str(password).strip()}
    headers = {"Content-Type": "application/json"}
    try:
        response = requests.post(url, json=payload, headers=headers, timeout=30)
    except Exception as e:
        return False, f"Network error: {e}"
    print("DEBUG LOGIN REQ:", payload)
    print("DEBUG LOGIN RESP:", response.status_code, response.text)
    if response.status_code == 200:
        data = response.json()
        st.session_state["access_token"] = data.get("access_token")
        st.session_state["token_type"] = data.get("token_type", "bearer")
        return True, "Login successful ✅"
    elif response.status_code == 422:
        return False, _parse_error(response) or "Validation error ❌ (Check phone/password format)"
    else:
        return False, _parse_error(response) or f"Login failed ❌ ({response.status_code})"

def get_current_user():
    """Fetch current user details using stored token."""
    token = st.session_state.get("access_token")
    if not token:
        return None
    url = f"{API_BASE}/me"
    headers = {"Authorization": f"Bearer {token}"}
    try:
        response = requests.get(url, headers=headers, timeout=30)
    except Exception:
        return None
    if response.status_code == 200:
        return response.json()
    return None

def logout():
    """Clear all session data related to auth."""
    st.session_state.pop("access_token", None)
    st.session_state.pop("token_type", None)
    st.session_state.pop("user", None)
    st.session_state.pop("name", None)

# -------------------- OTP Login --------------------
def send_login_otp(phone_number: str):
    """
    Initiate OTP login. Returns (success, message).
    """
    url = f"{API_BASE}/login/send-otp"
    payload = {"phone_number": str(phone_number).strip()}
    headers = {"Content-Type": "application/json"}
    try:
        response = requests.post(url, json=payload, headers=headers, timeout=30)
    except Exception as e:
        return False, f"Network error: {e}"
    if response.status_code == 200:
        return True, "OTP sent successfully ✅"
    else:
        return False, _parse_error(response) or f"Failed ({response.status_code})"

def verify_login_otp(phone_number: str, otp: str):
    """
    Verify OTP for login. Returns (success, message).
    """
    url = f"{API_BASE}/login/verify-otp"
    payload = {"phone_number": str(phone_number).strip(), "otp_code": str(otp).strip()}
    headers = {"Content-Type": "application/json"}
    try:
        response = requests.post(url, json=payload, headers=headers, timeout=30)
    except Exception as e:
        return False, f"Network error: {e}"
    print("DEBUG VERIFY LOGIN OTP REQ:", payload)
    print("DEBUG VERIFY LOGIN OTP RESP:", response.status_code, response.text)
    if response.status_code == 200:
        data = response.json()
        st.session_state["access_token"] = data.get("access_token")
        st.session_state["token_type"] = data.get("token_type", "bearer")
        return True, "OTP login successful ✅"
    else:
        return False, _parse_error(response) or f"OTP verification failed ({response.status_code})"

def resend_login_otp(phone_number: str):
    """
    Resend OTP for login. Returns (success, message).
    """
    url = f"{API_BASE}/login/resend-otp"
    payload = {"phone_number": str(phone_number).strip()}
    headers = {"Content-Type": "application/json"}
    try:
        response = requests.post(url, json=payload, headers=headers, timeout=30)
    except Exception as e:
        return False, f"Network error: {e}"
    if response.status_code == 200:
        return True, "OTP resent successfully ✅"
    else:
        return False, _parse_error(response) or f"Resend failed ({response.status_code})"

# -------------------- Forgot Password (OTP) --------------------
def forgot_password_init(phone_number: str):
    """
    Start the forgot-password flow.
    POST /auth/forgot-password/init
    """
    url = f"{API_BASE}/forgot-password/init"
    payload = {"phone_number": str(phone_number).strip()}
    headers = {"Content-Type": "application/json"}
    try:
        response = requests.post(url, json=payload, headers=headers, timeout=30)
    except Exception as e:
        return False, f"Network error: {e}"
    if response.status_code == 200:
        try:
            msg = response.json().get("message", "OTP sent successfully ✅")
        except Exception:
            msg = "OTP sent successfully ✅"
        return True, msg
    else:
        return False, _parse_error(response) or f"Failed ({response.status_code})"

def forgot_password_confirm(phone_number: str, otp_code: str, new_password: str, confirm_password: str):
    """
    Confirm OTP and reset password.
    POST /auth/forgot-password/confirm
    """
    url = f"{API_BASE}/forgot-password/confirm"
    payload = {
        "phone_number": str(phone_number).strip(),
        "otp_code": str(otp_code).strip(),
        "new_password": str(new_password),
        "confirm_password": str(confirm_password)
    }
    headers = {"Content-Type": "application/json"}
    try:
        response = requests.post(url, json=payload, headers=headers, timeout=30)
    except Exception as e:
        return False, f"Network error: {e}"
    print("DEBUG PASSWORD RESET REQ:", payload)
    print("DEBUG PASSWORD RESET RESP:", response.status_code, response.text)
    if response.status_code == 200:
        try:
            msg = response.json().get("message", "Password reset successful ✅")
        except Exception:
            msg = "Password reset successful ✅"
        return True, msg
    else:
        return False, _parse_error(response) or f"Failed ({response.status_code})"

# -------------------- Password Change (Logged-in) --------------------
def reset_password(old_password: str, new_password: str):
    """
    Logged-in user changes their password. Requires Bearer token.
    POST /auth/reset-password
    """
    token = st.session_state.get("access_token")
    if not token:
        return False, "Not logged in ❌"
    url = f"{API_BASE}/reset-password"
    payload = {"old_password": str(old_password), "new_password": str(new_password)}
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {token}"
    }
    try:
        response = requests.post(url, json=payload, headers=headers, timeout=30)
    except Exception as e:
        return False, f"Network error: {e}"
    if response.status_code == 200:
        try:
            msg = response.json().get("message", "Password changed successfully ✅")
        except Exception:
            msg = "Password changed successfully ✅"
        return True, msg
    else:
        return False, _parse_error(response) or f"Failed ({response.status_code})"
