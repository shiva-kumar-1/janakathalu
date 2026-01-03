import streamlit as st
import requests
import time
import datetime
API_BASE_URL = "https://api.corpus.swecha.org/api/v1/auth"

if "signup_step" not in st.session_state:
    st.session_state["signup_step"] = "phone_input"
if "signup_phone" not in st.session_state:
    st.session_state["signup_phone"] = ""
if "signup_otp_sent_time" not in st.session_state:
    st.session_state["signup_otp_sent_time"] = 0

def parse_api_error(response, default_msg):
    try:
        err_json = response.json()
        if isinstance(err_json, dict):
            detail = err_json.get("detail")
            if isinstance(detail, str):
                return detail
            elif isinstance(detail, list) and detail and isinstance(detail[0], dict):
                return detail[0].get("msg", default_msg)
            else:
                return str(err_json)
        return str(err_json)
    except Exception:
        return response.text or default_msg

def send_signup_otp(phone):
    url = f"{API_BASE_URL}/signup/send-otp"
    payload = {"phone_number": phone}
    try:
        response = requests.post(url, json=payload)
        if response.status_code == 200:
            st.session_state["signup_otp_sent_time"] = time.time()
            return True, "OTP sent successfully!"
        else:
            error_msg = parse_api_error(response, "Failed to send OTP")
            return False, error_msg
    except Exception as e:
        return False, f"Connection error: {str(e)}"

def verify_signup_otp(phone, otp, name, email, password, agree_terms, gender=None, date_of_birth=None, place=None):
    url = f"{API_BASE_URL}/signup/verify-otp"
    payload = {
        "phone_number": phone,
        "otp_code": otp,                # changed from "otp" to "otp_code"
        "name": name,
        "email": email,
        "password": password,
        "has_given_consent": agree_terms  # added as required boolean
    }
    if gender:
        payload["gender"] = gender
    if date_of_birth:
        payload["date_of_birth"] = date_of_birth
    if place:
        payload["place"] = place

    print("SIGNUP PAYLOAD:", payload)
    try:
        response = requests.post(url, json=payload)
        print("SIGNUP RESP:", response.status_code, response.text)
        if response.status_code == 200:
            return True, "Account created successfully!"
        else:
            error_msg = parse_api_error(response, "Verification failed")
            return False, error_msg
    except Exception as e:
        return False, f"Connection error: {str(e)}"

def resend_signup_otp(phone):
    url = f"{API_BASE_URL}/signup/resend-otp"
    payload = {"phone_number": phone}
    try:
        response = requests.post(url, json=payload)
        if response.status_code == 200:
            st.session_state["signup_otp_sent_time"] = time.time()
            return True, "OTP resent successfully!"
        else:
            error_msg = parse_api_error(response, "Resend failed")
            return False, error_msg
    except Exception as e:
        return False, f"Connection error: {str(e)}"

def can_resend_otp():
    return time.time() - st.session_state["signup_otp_sent_time"] > 60
def get_resend_countdown():
    elapsed = time.time() - st.session_state["signup_otp_sent_time"]
    return max(0, 60 - int(elapsed))

def main():
    st.title("📝 Create New Account")
    if st.session_state.get("access_token"):
        st.success("✅ You are already logged in!")
        if st.button("Go to Home"):
            st.session_state["tab"] = "Home"
            st.rerun()
        return

    if st.session_state["signup_step"] == "phone_input":
        st.subheader("📱 Enter Your Phone Number")
        phone = st.text_input("Phone Number", placeholder="Enter your phone number", value=st.session_state.get("signup_phone", ""))
        col1, col2 = st.columns([1, 1])
        with col1:
            if st.button("Send OTP", type="primary"):
                if not phone:
                    st.error("Please enter your phone number")
                elif len(phone) < 10:
                    st.error("Please enter a valid phone number")
                else:
                    success, message = send_signup_otp(phone)
                    if success:
                        st.session_state["signup_phone"] = phone
                        st.session_state["signup_step"] = "otp_verification"
                        st.success(message)
                        time.sleep(1)
                        st.rerun()
                    else:
                        st.error(message)
        with col2:
            if st.button("Back to Login"):
                st.session_state["tab"] = "Login"
                st.rerun()

    elif st.session_state["signup_step"] == "otp_verification":
        st.subheader(f"🔐 Verify OTP sent to {st.session_state['signup_phone']}")
        otp = st.text_input("Enter OTP", placeholder="Enter the 6-digit OTP", max_chars=6)
        col1, col2 = st.columns([2, 1])
        with col1:
            if can_resend_otp():
                if st.button("Resend OTP"):
                    success, message = resend_signup_otp(st.session_state["signup_phone"])
                    if success:
                        st.success(message)
                    else:
                        st.error(message)
            else:
                countdown = get_resend_countdown()
                st.info(f"Resend OTP available in {countdown} seconds")
        with col2:
            if st.button("Change Number"):
                st.session_state["signup_step"] = "phone_input"
                st.session_state["signup_phone"] = ""
                st.rerun()
        st.markdown("---")
        st.subheader("👤 Complete Your Profile")
        col1, col2 = st.columns(2)
        with col1:
            name = st.text_input("Full Name*", placeholder="Enter your full name")
            email = st.text_input("Email*", placeholder="Enter your email address")
            password = st.text_input("Password*", type="password", placeholder="Choose a password")
        with col2:
            gender = st.selectbox("Gender (Optional)", options=["", "Male", "Female", "Other"], index=0)
            date_of_birth = st.date_input(
                "Date of Birth (Optional)",
                value=None,
                min_value=datetime.date(1900, 1, 1),
                max_value=datetime.date.today()
            )
            place = st.text_input("Place (Optional)", placeholder="Your city/location")
        confirm_password = st.text_input("Confirm Password*", type="password", placeholder="Confirm your password")
        agree_terms = st.checkbox("I agree to the Terms and Conditions and Privacy Policy")
        if st.button("Create Account", type="primary"):
            if not all([otp, name, email, password, confirm_password]):
                st.error("Please fill in all required fields (marked with *)")
            elif len(otp) != 6:
                st.error("Please enter a valid 6-digit OTP")
            elif password != confirm_password:
                st.error("Passwords do not match")
            elif len(password) < 6:
                st.error("Password must be at least 6 characters long")
            elif "@" not in email:
                st.error("Please enter a valid email address")
            elif not agree_terms:
                st.error("Please agree to the Terms and Conditions")
            else:
                gender_val = gender if gender else None
                dob_val = str(date_of_birth) if date_of_birth else None
                place_val = place if place else None
                success, message = verify_signup_otp(
                    st.session_state["signup_phone"],
                    otp, name, email, password,
                    agree_terms,                  # Pass checkbox value here
                    gender_val, dob_val, place_val
                )
                if success:
                    st.success(message)
                    st.balloons()
                    st.info("🎉 Account created successfully! You can now login with your credentials.")
                    time.sleep(2)
                    st.session_state["signup_step"] = "phone_input"
                    st.session_state["signup_phone"] = ""
                    st.session_state["tab"] = "Login"
                    st.rerun()
                else:
                    st.error(message)
        st.markdown("---")
        st.info("💡 **Note:** Fields marked with * are required")

if __name__ == "__main__":
    main()
