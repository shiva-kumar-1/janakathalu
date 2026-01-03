import streamlit as st
import re
from auth import forgot_password_init, forgot_password_confirm

st.set_page_config(page_title="Forgot Password", layout="centered")
st.title("🔁 Forgot Password")

# --- State ---
if "fp_step" not in st.session_state:
    st.session_state["fp_step"] = "init"
if "fp_phone" not in st.session_state:
    st.session_state["fp_phone"] = None
if "fp_done" not in st.session_state:
    st.session_state["fp_done"] = False

# -------------------------
# Step 1: Send OTP
# -------------------------
if st.session_state["fp_step"] == "init" and not st.session_state["fp_done"]:
    st.write("Enter your phone number to receive an OTP.")
    phone = st.text_input(
        "📱 Phone number (with country code preferred)",
        placeholder="+91XXXXXXXXXX"
    )
    if st.button("Send OTP"):
        if not phone.strip():
            st.error("Please enter your phone number.")
        else:
            ok, msg = forgot_password_init(phone.strip())
            if ok:
                st.success(msg)
                st.session_state["fp_phone"] = phone.strip()
                st.session_state["fp_step"] = "confirm"
                st.rerun()
            else:
                st.error(msg)

# -------------------------
# Step 2: Confirm OTP & Reset Password
# -------------------------
elif st.session_state["fp_step"] == "confirm" and not st.session_state["fp_done"]:
    st.subheader("🔑 Confirm OTP & Set New Password")
    st.write(f"📱 Phone: **{st.session_state['fp_phone']}**")
    otp = st.text_input("Enter OTP", placeholder="123456")
    new_password = st.text_input("New Password", type="password")
    confirm_password = st.text_input("Confirm Password", type="password")
    pw_re = r'^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)(?=.*[^\w\s]).{8,}$'
    reset_btn = st.button("Reset Password")
    if reset_btn:
        if not otp or not new_password or not confirm_password:
            st.error("Please fill in all fields.")
        elif new_password != confirm_password:
            st.error("Passwords do not match ❌")
        elif not re.match(pw_re, new_password):
            st.error(
                "Password must be at least 8 characters long and include at least "
                "one uppercase letter, one lowercase letter, one number, and one special character."
            )
        else:
            ok, msg = forgot_password_confirm(
                st.session_state["fp_phone"], otp.strip(), new_password, confirm_password
            )
            if ok:
                st.success(msg)
                st.session_state["fp_done"] = True
            else:
                st.error(msg)
    if st.button("↩️ Start Over"):
        st.session_state["fp_step"] = "init"
        st.session_state["fp_phone"] = None
        st.session_state["fp_done"] = False
        st.rerun()

# -------------------------
# Success Screen
# -------------------------
if st.session_state["fp_done"]:
    st.success("✅ Password reset successful!")
    st.info("You can now log in using your new password.")
    if st.button("Go to Login"):
        st.session_state["fp_step"] = "init"
        st.session_state["fp_phone"] = None
        st.session_state["fp_done"] = False
        if "tab" in st.session_state:
            st.session_state["tab"] = "Login"
        st.rerun()
