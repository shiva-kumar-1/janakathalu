import streamlit as st
from auth import (
    login,
    send_login_otp,
    verify_login_otp,
    resend_login_otp,
    get_current_user,
    logout
)

def main():
    st.title("🔑 Login")
    if "access_token" in st.session_state and st.session_state["access_token"]:
        user = get_current_user()
        if user:
            st.success(f"Welcome, {user.get('name', user.get('phone', 'User'))}!")
        else:
            st.warning("Session expired. Please log in again.")
            logout()
        if st.button("Logout"):
            logout()
            st.rerun()
        return

    login_method = st.radio("Select Login Method:", ["Password", "OTP"], horizontal=True)
    phone = st.text_input("Phone Number: (must include +91 or your country code)", placeholder="Enter your phone number")

    if login_method == "Password":
        password = st.text_input("Password:", type="password")
        if st.button("Login"):
            if not phone or not password:
                st.error("Please enter both phone number and password.")
            else:
                with st.spinner("Logging in..."):
                    # Use the robust, debugged version from auth.py
                    success, msg = login(phone, password)
                if success:
                    st.success(msg)
                    user = get_current_user()
                    if user:
                        st.session_state["user"] = user.get("phone")
                        st.session_state["name"] = user.get("name")
                    else:
                        st.session_state["user"] = phone
                        st.session_state["name"] = ""
                    st.session_state["tab"] = "Home"
                    st.rerun()
                else:
                    st.error(msg)

    else:
        if "otp_sent" not in st.session_state:
            st.session_state["otp_sent"] = False
        if "otp_phone" not in st.session_state:
            st.session_state["otp_phone"] = ""
        if not st.session_state["otp_sent"]:
            if st.button("Send OTP"):
                if not phone:
                    st.error("Please enter your phone number.")
                else:
                    with st.spinner("Sending OTP..."):
                        success, msg = send_login_otp(phone)
                    if success:
                        st.success(msg)
                        st.session_state["otp_sent"] = True
                        st.session_state["otp_phone"] = phone
                        st.rerun()
                    else:
                        st.error(msg)
        else:
            st.info(f"OTP sent to {st.session_state['otp_phone']}")
            otp = st.text_input("Enter OTP:", max_chars=6)
            col1, col2, col3 = st.columns(3)
            with col1:
                if st.button("Verify OTP"):
                    if not otp:
                        st.error("Please enter the OTP.")
                    else:
                        with st.spinner("Verifying OTP..."):
                            success, msg = verify_login_otp(st.session_state["otp_phone"], otp)
                        if success:
                            st.success(msg)
                            user = get_current_user()
                            if user:
                                st.session_state["user"] = user.get("phone")
                                st.session_state["name"] = user.get("name")
                            else:
                                st.session_state["user"] = st.session_state["otp_phone"]
                                st.session_state["name"] = ""
                            st.session_state["tab"] = "Home"
                            st.session_state["otp_sent"] = False
                            st.session_state["otp_phone"] = ""
                            st.rerun()
                        else:
                            st.error(msg)
            with col2:
                if st.button("Resend OTP"):
                    with st.spinner("Resending OTP..."):
                        success, msg = resend_login_otp(st.session_state["otp_phone"])
                    if success:
                        st.success(msg)
                    else:
                        st.error(msg)
            with col3:
                if st.button("Change Number"):
                    st.session_state["otp_sent"] = False
                    st.session_state["otp_phone"] = ""
                    st.rerun()

    st.markdown("---")
    if st.button("Create a new account"):
        st.experimental_set_query_params(tab="signup")
        st.rerun()

if __name__ == "__main__":
    main()
