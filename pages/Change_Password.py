import streamlit as st
import requests

API_URL = "https://api.corpus.swecha.org/api/v1/auth/change-password"

def change_password_page():
    st.title("🔐 Change Password")

    if "access_token" not in st.session_state or not st.session_state["access_token"]:
        st.warning("You must be logged in to change your password.")
        st.info("Go to Login page first.")
        return

    old_pw = st.text_input("Current Password", type="password")
    new_pw = st.text_input("New Password", type="password")
    confirm_pw = st.text_input("Confirm New Password", type="password")

    if st.button("Change Password"):
        if not old_pw or not new_pw or not confirm_pw:
            st.error("Please fill out all fields.")
            return
        if new_pw != confirm_pw:
            st.error("New passwords do not match.")
            return

        headers = {"Authorization": f"Bearer {st.session_state['access_token']}"}
        payload = {
            "current_password": old_pw,
            "new_password": new_pw
        }
        try:
            resp = requests.post(API_URL, headers=headers, json=payload)
            if resp.status_code == 200:
                st.success("Password changed successfully!")
            else:
                # Try to get the error message from API
                try:
                    details = resp.json().get("detail")
                    if isinstance(details, list) and "msg" in details[0]:
                        st.error(f"Failed: {details[0]['msg']}")
                    else:
                        st.error(f"Failed: {resp.text}")
                except Exception:
                    st.error("Failed to change password. Please try again.")
        except Exception as e:
            st.error(f"Error: {e}")

if __name__ == "__main__":
    change_password_page()
