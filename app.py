import streamlit as st
from pathlib import Path
import datetime
import tempfile
import time
import re
import html
import os
import io
import json
from deep_translator import GoogleTranslator
from gtts import gTTS

try:
    import whisper
except:
    whisper = None
try:
    import speech_recognition as sr
except:
    sr = None
try:
    from audiorecorder import audiorecorder
except:
    audiorecorder = None

st.set_page_config(page_title="JanaKathalu", layout="wide")
ROOT = Path(".")
DATA_DIR = ROOT / "data"
AUDIO_DIR = DATA_DIR / "audio"
TMP_DIR = DATA_DIR / "tmp"
JSON_PATH = DATA_DIR / "summaries.json"

for d in (DATA_DIR, AUDIO_DIR, TMP_DIR):
    d.mkdir(parents=True, exist_ok=True)
for fp in TMP_DIR.glob("*"):
    try:
        fp.unlink()
    except:
        pass

MAX_AUDIO_BYTES = 2 * 1024 * 1024
DEBUG = st.sidebar.checkbox("DEBUG", False)

LANG_CODE_MAP = {
    "Telugu": "te","Hindi": "hi","English":"en","Kannada":"kn","Tamil":"ta",
    "Malayalam":"ml","Urdu":"ur","Gujarati":"gu","Bengali":"bn","Marathi":"mr"
}
lang_list = list(LANG_CODE_MAP.keys())
GSR_LANG_CODE_MAP = {
    "Telugu":"te-IN","Hindi":"hi-IN","English":"en-US","Kannada":"kn-IN","Tamil":"ta-IN",
    "Malayalam":"ml-IN","Urdu":"ur-IN","Gujarati":"gu-IN","Bengali":"bn-IN","Marathi":"mr-IN"
}

# ---- Ensure session state keys ----
if 'saved_stories' not in st.session_state:
    st.session_state['saved_stories'] = set()
if 'user_input' not in st.session_state:
    st.session_state['user_input'] = ""
if 'orig_audio_file' not in st.session_state:
    st.session_state['orig_audio_file'] = None
if 'transcript_message' not in st.session_state:
    st.session_state['transcript_message'] = ""

# ---- JSON storage ----
def load_data():
    if not JSON_PATH.exists():
        return []
    try:
        with open(JSON_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        if DEBUG: st.sidebar.write("load_data error:", e)
        return []

def save_data(data):
    with open(JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def auto_save_raw_input(raw_text, lang_label, original_audio_path=None):
    if not raw_text or len(raw_text.strip()) <= 5:
        return
    story_key = f"{raw_text.strip()}|{lang_label}"
    if story_key in st.session_state['saved_stories']:
        return
    data = load_data()
    for row in data:
        if row.get("user_input_raw") == raw_text.strip() and row.get("summary_lang") == lang_label:
            st.session_state['saved_stories'].add(story_key)
            return
    new_entry = {
        "id": (max([r.get("id", 0) for r in data]) + 1) if data else 1,
        "user_input_raw": raw_text.strip(),
        "summary_lang": lang_label,
        "original_audio_path": original_audio_path,
        "published": 0,
        "created_at": datetime.datetime.utcnow().isoformat()
    }
    data.append(new_entry)
    save_data(data)
    st.session_state['saved_stories'].add(story_key)
    if DEBUG: st.sidebar.write("auto_save_raw_input: saved", new_entry)

def process_and_store(raw_text, target_lang_label, original_audio_path=None):
    data = load_data()
    for row in data:
        if row.get("user_input_raw") == raw_text.strip() and row.get("summary_lang") == target_lang_label:
            if row.get("published") == 0:
                row["published"] = 1
                if original_audio_path:
                    row["original_audio_path"] = original_audio_path
                save_data(data)
                if DEBUG: st.sidebar.write("process_and_store: updated to published", row)
            return
    new_entry = {
        "id": (max([r.get("id", 0) for r in data]) + 1) if data else 1,
        "user_input_raw": raw_text.strip(),
        "summary_lang": target_lang_label,
        "original_audio_path": original_audio_path,
        "published": 1,
        "created_at": datetime.datetime.utcnow().isoformat()
    }
    data.append(new_entry)
    save_data(data)
    if DEBUG: st.sidebar.write("process_and_store: inserted published", new_entry)

def safe_clean_en(text):
    t = html.unescape(str(text))
    t = re.sub(r'[\U00010000-\U0010ffff]', ' ', t)
    t = re.sub(r'[\r\n\t]+', ' ', t)
    t = re.sub(r'[^0-9A-Za-z.,;:\'\"()?!\s]+', ' ', t)
    return re.sub(r'\s{2,}', ' ', t).strip()

HF_MODEL_SUMMARIZE = "facebook/bart-large-cnn"
HF_TIMEOUT = 30
def hf_infer(model, payload, timeout=HF_TIMEOUT):
    import requests
    api_key = st.secrets.get("API_KEY", "")
    if not api_key:
        raise RuntimeError("HF API key missing")
    headers = {"Authorization": f"Bearer {api_key}"}
    url = f"https://api-inference.huggingface.co/models/{model}"
    r = requests.post(url, headers=headers, json=payload, timeout=timeout)
    if r.status_code != 200:
        raise RuntimeError(f"HF error: {r.text}")
    return r.json()
def hf_summarize_english(english_text, min_len=8, max_len=80):
    payload = {
        "inputs": english_text,
        "parameters": {"min_length": min_len, "max_length": max_len, "no_repeat_ngram_size": 3},
        "options": {"wait_for_model": True}
    }
    res = hf_infer(HF_MODEL_SUMMARIZE, payload)
    if isinstance(res, list) and res and "summary_text" in res[0]:
        return res[0]["summary_text"].strip()
    if isinstance(res, dict) and "generated_text" in res:
        return res["generated_text"].strip()
    if isinstance(res, list) and res and isinstance(res[0], str):
        return res[0].strip()
    if isinstance(res, str):
        return res.strip()
    return english_text
def generate_ai_summary(raw_text, target_code):
    try:
        english_in = GoogleTranslator(source="auto", target="en").translate(raw_text) if target_code != "en" else raw_text
    except Exception as e:
        if DEBUG: st.sidebar.write("Translator error (to en):", e)
        english_in = raw_text
    cleaned = safe_clean_en(english_in)
    if len(cleaned.split()) < 10:
        return "Too short for summary", "Too short", None
    try:
        min_len = max(10, min(30, len(cleaned.split())//5))
        max_len = max(30, min(100, len(cleaned.split())*2//3))
        summary_en = hf_summarize_english(cleaned, min_len, max_len)
    except Exception as e:
        if DEBUG: st.sidebar.write("HF summarize error:", e)
        summary_en = ""
    try:
        summary_local = GoogleTranslator(source="en", target=target_code).translate(summary_en) if target_code != "en" else summary_en
    except Exception as e:
        if DEBUG: st.sidebar.write("Translator error (to local):", e)
        summary_local = summary_en
    return summary_local, summary_en, None

def transcribe_audio_file(audio_bytes, lang_hint, gsr_hint):
    from pydub import AudioSegment
    tmp_fp = None
    transcript = ""
    if sr is not None:
        try:
            tmp_wav = tempfile.NamedTemporaryFile(delete=False, suffix=".wav", dir=str(TMP_DIR))
            tmp_fp = tmp_wav.name
            AudioSegment.from_file(io.BytesIO(audio_bytes)).export(tmp_fp, format="wav")
            r = sr.Recognizer()
            with sr.AudioFile(tmp_fp) as src:
                audio = r.record(src)
            transcript = r.recognize_google(audio, language=gsr_hint)
        except Exception as e:
            st.session_state['transcript_message'] = f"Google transcription error: {e}"
            if DEBUG: st.sidebar.write("Google SR error", e)
        finally:
            if tmp_fp and os.path.exists(tmp_fp):
                for _ in range(5):
                    try:
                        os.unlink(tmp_fp); break
                    except PermissionError:
                        time.sleep(0.1)
        if transcript:
            st.session_state['transcript_message'] = ""
            return transcript
    if whisper is not None:
        try:
            tmp_mp3 = tempfile.NamedTemporaryFile(delete=False, suffix=".mp3", dir=str(TMP_DIR))
            tmp_fp = tmp_mp3.name
            tmp_mp3.write(audio_bytes)
            tmp_mp3.close()
            transcript = whisper.load_model("tiny").transcribe(tmp_fp, language=lang_hint).get("text", "").strip()
        except Exception as e:
            st.session_state['transcript_message'] = f"Whisper error: {e}"
            if DEBUG: st.sidebar.write("Whisper error", e)
        finally:
            if tmp_fp and os.path.exists(tmp_fp):
                for _ in range(5):
                    try:
                        os.unlink(tmp_fp); break
                    except PermissionError:
                        time.sleep(0.1)
        if transcript:
            st.session_state['transcript_message'] = ""
            return transcript
    st.session_state['transcript_message'] = "Couldn't transcribe the audio (empty transcript). Please speak clearly and try again."
    return ""

st.markdown("<h1>📚 JanaKathalu — Share & Summarize</h1>", unsafe_allow_html=True)
target_lang_label = st.selectbox("Language", lang_list, index=0)
lang_code = LANG_CODE_MAP[target_lang_label]
gsr_code = GSR_LANG_CODE_MAP[target_lang_label]

# --- Recording ---
if audiorecorder:
    rec_audio = audiorecorder("🎤 Record", "Stop")
    if rec_audio:
        try:
            buf = io.BytesIO()
            rec_audio.export(buf, format="wav")
            audio_bytes = buf.getvalue()
        except Exception as e:
            if isinstance(rec_audio, (bytes, bytearray)):
                audio_bytes = bytes(rec_audio)
            else:
                audio_bytes = None
                if DEBUG: st.sidebar.write("audiorecorder export error:", e)
        if audio_bytes:
            if len(audio_bytes) <= MAX_AUDIO_BYTES:
                orig_audio_file = AUDIO_DIR / f"orig_{int(time.time()*1000)}.wav"
                with open(orig_audio_file, "wb") as f:
                    f.write(audio_bytes)
                st.session_state['orig_audio_file'] = str(orig_audio_file)
                st.audio(audio_bytes, format="audio/wav")
                transcript = transcribe_audio_file(audio_bytes, lang_code, gsr_code)
                if transcript:
                    st.session_state['user_input'] = transcript
                    st.session_state['transcript_message'] = f"Recognized: {transcript}"
                    auto_save_raw_input(transcript, target_lang_label, str(orig_audio_file))
            else:
                st.error("Audio too large")
# --- Upload handling ---
uploaded = st.file_uploader("Or upload audio", type=["wav","mp3","m4a"])
if uploaded:
    audio_bytes = uploaded.read()
    if audio_bytes and len(audio_bytes) <= MAX_AUDIO_BYTES:
        orig_audio_file = AUDIO_DIR / f"orig_{int(time.time()*1000)}.wav"
        with open(orig_audio_file, "wb") as f:
            f.write(audio_bytes)
        st.session_state['orig_audio_file'] = str(orig_audio_file)
        st.audio(audio_bytes, format="audio/wav")
        transcript = transcribe_audio_file(audio_bytes, lang_code, gsr_code)
        if transcript:
            st.session_state['user_input'] = transcript
            st.session_state['transcript_message'] = f"Recognized: {transcript}"
            auto_save_raw_input(transcript, target_lang_label, str(orig_audio_file))
    else:
        st.error("Audio too large or empty")

# --- Text area: always gets from session; never set after widget creation! ---
user_input = st.text_area("Type your story:", value=st.session_state['user_input'], key="user_input", height=200)

# Save (typed text) if sufficiently long on any rerun
if user_input and len(user_input.strip()) > 5:
    auto_save_raw_input(user_input, target_lang_label, st.session_state.get('orig_audio_file'))

# --- Show transcript message (success or error) ---
if st.session_state.get('transcript_message', ""):
    st.info(st.session_state['transcript_message'])

if st.button("✨ Summarize & Publish"):
    user_text = st.session_state.get('user_input', "").strip()
    if not user_text:
        st.warning("No story to publish")
    else:
        summary_local, summary_en, _ = generate_ai_summary(user_text, lang_code)
        orig_path = st.session_state.get('orig_audio_file', None)
        process_and_store(user_text, target_lang_label, orig_path)
        st.success("Published!")
        st.subheader(f"Summary ({target_lang_label})")
        st.write(summary_local)

st.markdown("## 📢 Recent Published Stories")
rows = [row for row in load_data() if row.get("published") == 1]
rows = sorted(rows, key=lambda x: x.get("id", 0), reverse=True)[:10]
for row in rows:
    text = row.get("user_input_raw", "")
    lang = row.get("summary_lang", "")
    created = row.get("created_at", "")
    audio_path = row.get("original_audio_path", None)
    st.markdown(f"**{lang}** ({created.split('T')[0] if created else 'unknown'}): {text}")
    if audio_path and os.path.exists(audio_path):
        try:
            with open(audio_path, "rb") as f:
                st.audio(f.read(), format="audio/wav")
        except Exception as e:
            if DEBUG: st.sidebar.write("error playing audio", e)
