import requests
import streamlit as st
import uuid
import json
import os
import re
import io

API_BASE = "https://api.corpus.swecha.org/api/v1"
LOCAL_DIR = "local_stories"
os.makedirs(LOCAL_DIR, exist_ok=True)
MAX_CHUNK_SIZE = 5000  # max characters per chunk

def is_logged_in():
    return "access_token" in st.session_state and st.session_state["access_token"]

def split_text_into_chunks(text, max_size=MAX_CHUNK_SIZE):
    """Split a large text into chunks of max_size characters."""
    return [text[i:i+max_size] for i in range(0, len(text), max_size)]

def story_submission():
    st.title("📖 Write & Submit Your Story")
    if not is_logged_in():
        st.warning("🚨 Please log in first.")
        return

    title = st.text_input("Story Title")
    genres = [
        "Fairy Tales", "Folklore & Fables", "Adventure", "Animal Stories",
        "Fantasy", "Educational", "Humor", "Bedtime Stories",
        "Young Adult (YA)", "Coming-of-Age", "Dystopian", "Urban Fantasy",
        "Science Fiction", "Mystery/Thriller", "Social Issues", "Paranormal",
        "Horror", "Romance", "Thriller", "Historical Fiction", "Contemporary Drama",
        "Satire", "Crime", "Psychological Fiction", "Family Sagas", "Cozy Mystery",
        "Inspirational", "Heartwarming", "Memoir/Biography", "Reflective/Literary Fiction",
        "Spiritual/Philosophical", "Gentle Romance", "Nostalgic Fiction"
    ]
    genre = st.selectbox("Select Genre", genres)

    st.subheader("Chapters")
    if "chapters" not in st.session_state:
        st.session_state["chapters"] = []

    chapter_name = st.text_input("Chapter Name")
    chapter_content = st.text_area("Chapter Content")

    if st.button("➕ Add Chapter"):
        if chapter_name.strip() and chapter_content.strip():
            st.session_state["chapters"].append({
                "chapter": chapter_name.strip(),
                "content": chapter_content.strip()
            })
            st.success(f"Chapter '{chapter_name}' added!")
        else:
            st.error("Please provide both chapter name and content.")

    if st.session_state["chapters"]:
        st.markdown("### Current Chapters")
        for idx, ch in enumerate(st.session_state["chapters"], start=1):
            st.markdown(f"**{idx}. {ch['chapter']}**")
            st.write(ch["content"])

    if st.button("🚀 Submit Story"):
        if not title.strip():
            st.error("Story title is required!")
            return
        if not st.session_state["chapters"]:
            st.error("Please add at least one chapter!")
            return

        story_data = {
            "author": st.session_state.get("user"),
            "name": st.session_state.get("name", ""),
            "title": title.strip(),
            "genre": genre,
            "chapters": st.session_state["chapters"]
        }

        # Save locally
        safe_title = re.sub(r'[^a-zA-Z0-9_-]', '', title.strip().replace(' ', '_'))
        local_file = os.path.join(LOCAL_DIR, f"{safe_title}.json")
        try:
            with open(local_file, "w", encoding="utf-8") as f:
                json.dump(story_data, f, ensure_ascii=False, indent=4)
            st.success(f"✅ Story saved locally at: {local_file}")
        except Exception as e:
            st.error(f"Error saving locally: {e}")
            return

        # Upload chapters
        try:
            api_url = f"{API_BASE}/records/upload/chunk"
            upload_uuid = str(uuid.uuid4())
            headers = {"Authorization": f"Bearer {st.session_state['access_token']}"}
            chunk_index = 0

            for chapter in story_data["chapters"]:
                chunks = split_text_into_chunks(chapter["content"], MAX_CHUNK_SIZE)
                for sub_chunk in chunks:
                    chunk_filename = f"{safe_title}_chunk_{chunk_index}.txt"
                    files = {
                        'chunk': (chunk_filename, io.BytesIO(sub_chunk.encode('utf-8')), 'text/plain')
                    }
                    data = {
                        'filename': chunk_filename,
                        'chunk_index': str(chunk_index),
                        'total_chunks': str(sum(len(split_text_into_chunks(c["content"], MAX_CHUNK_SIZE)) 
                                                for c in story_data["chapters"])),
                        'upload_uuid': upload_uuid
                    }

                    st.write(f"Uploading chunk {chunk_index + 1}...")
                    response = requests.post(api_url, files=files, data=data, headers=headers)
                    if response.status_code == 200:
                        st.success(f"Chunk {chunk_index + 1} uploaded successfully!")
                    else:
                        st.error(f"Failed to upload chunk {chunk_index + 1}: {response.status_code} {response.text}")
                        st.stop()
                    chunk_index += 1

            # Finalize upload
            finalize_upload(
                upload_uuid=upload_uuid,
                title=title.strip(),
                total_chunks=chunk_index,
                filename=chunk_filename,
                user_id=st.session_state.get("user"),
                category_id=genre,
                language="english"
            )
            st.session_state["chapters"] = []
            st.experimental_rerun()

        except Exception as e:
            st.error(f"Network error during upload: {e}")

def finalize_upload(upload_uuid, title, total_chunks, filename, user_id, category_id, language):
    api_url = f"{API_BASE}/records/upload"
    data = {
        "title": title,
        "description": "Story submission",
        "category_id": category_id,
        "user_id": user_id,
        "media_type": "text",
        "upload_uuid": upload_uuid,
        "filename": filename,
        "total_chunks": str(total_chunks),
        "release_rights": "creator",
        "language": language,
        "latitude": None,
        "longitude": None,
        "use_uid_filename": True
    }
    headers = {"Authorization": f"Bearer {st.session_state['access_token']}"}
    try:
        response = requests.post(api_url, data=data, headers=headers)
        if response.status_code in [200, 201]:
            st.success("Story uploaded and finalized successfully!")
            resp_json = response.json()
            st.write(f"Record created with ID: {resp_json.get('uid', 'N/A')}")
        else:
            st.error(f"Finalize upload failed: {response.status_code} {response.text}")
    except Exception as e:
        st.error(f"Error finalizing upload: {e}")

if __name__ == "__main__":
    story_submission()
