import streamlit as st
import json
import os
from html import escape
from openai import APIStatusError, APIConnectionError
from jsonschema import ValidationError
from datetime import datetime

from transcriber import transcribe_audio
import extractor
from extractor import extract_structured_data, validate_data
from storage import load_entries, save_entry, delete_entry, clear_all, export_csv

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Voice → Structured Data",
    page_icon="🎙️",
    layout="wide",
)

st.markdown("""
<style>
.transcription-box {
    background: #F5F3FF;
    border-left: 3px solid #5B4EE8;
    padding: 10px 14px;
    border-radius: 0 8px 8px 0;
    font-size: 13px;
    font-style: italic;
    color: #444;
    margin: 8px 0;
}
.result-card {
    background: #F0FDF4;
    border: 1px solid #86EFAC;
    border-radius: 12px;
    padding: 1.25rem;
    margin-bottom: 1rem;
}
.entry-type {
    font-size: 13px;
    font-weight: 600;
    color: #5B4EE8;
    margin-bottom: 6px;
}
.entry-field {
    font-size: 13px;
    margin: 3px 0;
}
.entry-field strong {
    color: inherit;
    min-width: 120px;
    display: inline-block;
}
</style>
""", unsafe_allow_html=True)

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.header("🔑 API Key")
    openai_key = st.text_input("Gemini API Key", type="password").strip()
    st.caption("Requests use your Gemini quota. Audio and text are sent to Google.")
    st.markdown("---")
    st.markdown("**Supported formats:**")
    st.markdown("mp3, mp4, wav, m4a, ogg, webm — max 10 MB")
    st.markdown("---")
    st.markdown("**Try saying:**")
    st.markdown("""
- *"Remind me to call Priya on Friday, high priority"*
- *"Meeting with design team tomorrow at 3pm in Zoom"*
- *"Spent 850 rupees on lunch, needs reimbursement"*
- *"Ravi's email is ravi@example.com, he works at Infosys"*
- *"Idea: build a tool that converts voice to Notion entries"*
    """)

# ── Header ────────────────────────────────────────────────────────────────────
st.title("🎙️ Voice → Structured Data")
st.caption(
    "Speak a sentence → Gemini transcribes it → "
    "Gemini extracts structured data using function calling → saved to database."
)
st.divider()

# ── Tabs ──────────────────────────────────────────────────────────────────────
tab_audio, tab_text, tab_entries = st.tabs([
    "🎙️ Upload Audio",
    "⌨️ Type Text",
    "🗂️ Saved Entries",
])

def safe_error(exc):
    if isinstance(exc, APIStatusError):
        code = exc.status_code
        hints = {400: "Request rejected; check model and function-calling compatibility.", 401: "Authentication failed; check the API key.", 403: "Access denied; check key restrictions and model permissions.", 404: "Model or endpoint unavailable.", 429: "Quota or rate limit reached; check Gemini project usage."}
        return f"API HTTP {code}: {hints.get(code, 'Provider request failed.')}"
    if isinstance(exc, APIConnectionError):
        return "Could not connect to Gemini or request timed out."
    if isinstance(exc, ValidationError):
        return "Model returned fields that failed schema validation."
    if isinstance(exc, getattr(extractor, 'ExtractionResponseError', ())):
        return str(exc)
    if isinstance(exc, (ValueError, IndexError, AttributeError)):
        return "Model response could not be parsed into one valid record."
    return "Unexpected processing error: " + type(exc).__name__


# ── Helper: display + save result ─────────────────────────────────────────────
def show_result_and_save(result, tab_key: str):
    st.markdown("#### ✅ Extracted data")
    st.markdown(f"**{result.label}**")
    for k, v in result.data.items():
        if v is not None and v != "" and v != []:
            display_v = ", ".join(v) if isinstance(v, list) else str(v)
            st.markdown(
                f"<div class='entry-field'>"
                f"<strong>{k.replace('_', ' ').title()}:</strong> {escape(display_v)}"
                f"</div>",
                unsafe_allow_html=True,
            )

    st.markdown("#### ✏️ Edit before saving (optional)")
    edited = st.text_area(
        "JSON — edit any field then save",
        value=json.dumps(result.data, indent=2),
        height=180,
        key=f"edit_{tab_key}",
    )

    if st.button("💾 Save entry", key=f"save_{tab_key}"):
        try:
            final_data = json.loads(edited)
            validate_data(result.data_type, final_data)
            save_entry(result.data_type, result.label, final_data, result.raw_transcription)
            st.success("Saved! Check the 🗂️ Saved Entries tab.")
            st.balloons()
        except Exception:
            st.error("Unable to save. Check JSON fields and storage permissions.")


# ══════════════════════════════════════════════════════════════════════════════
# TAB 1 — Upload audio
# ══════════════════════════════════════════════════════════════════════════════
with tab_audio:
    st.markdown("#### Upload a voice recording")
    st.caption("Record on your phone, transfer to your computer, upload here.")

    audio_file = st.file_uploader(
        "Choose audio file",
        type=["mp3", "mp4", "wav", "m4a", "ogg", "webm"],
        label_visibility="collapsed",
    )

    if audio_file:
        st.audio(audio_file)
        if not openai_key:
            st.warning("Add your Gemini API key in the sidebar.")
        elif st.button("🚀 Transcribe & Extract", type="primary", key="audio_run"):
            st.session_state.pop("audio_result", None)
            try:
                with st.spinner("Transcribing and extracting..."):
                    transcription = transcribe_audio(audio_file, openai_key)
                    st.session_state.audio_result = extract_structured_data(transcription, openai_key)
                    st.session_state.pop("edit_audio", None)
            except Exception:
                st.error("Audio processing failed. Check key, model, format and quota.")
    if "audio_result" in st.session_state:
        result = st.session_state.audio_result
        st.markdown(f"<div class='transcription-box'>{escape(result.raw_transcription)}</div>", unsafe_allow_html=True)
        show_result_and_save(result, "audio")


# ══════════════════════════════════════════════════════════════════════════════
# TAB 2 — Type text
# ══════════════════════════════════════════════════════════════════════════════
with tab_text:
    st.markdown("#### Type or paste a voice note")
    st.caption("Skips the transcription step — useful for testing quickly without recording.")

    text_input = st.text_area(
        "Your text",
        placeholder=(
            'e.g. "Schedule a review meeting with Arjun and Meera on Monday at 11am, '
            'agenda is the new onboarding flow"'
        ),
        height=100,
        key="text_input",
    )

    if not openai_key:
        st.warning("Add your Gemini API key in the sidebar.")
    elif text_input and st.button("🧠 Extract Structured Data", type="primary", key="text_run"):
        st.session_state.pop("text_result", None)
        try:
            with st.spinner("Extracting..."):
                st.session_state.text_result = extract_structured_data(text_input, openai_key)
                st.session_state.pop("edit_text", None)
        except Exception as exc:
            st.error(safe_error(exc))
    if "text_result" in st.session_state:
        result = st.session_state.text_result
        st.markdown(f"<div class='transcription-box'>{escape(result.raw_transcription)}</div>", unsafe_allow_html=True)
        show_result_and_save(result, "text")


# ══════════════════════════════════════════════════════════════════════════════
# TAB 3 — Saved entries
# ══════════════════════════════════════════════════════════════════════════════
with tab_entries:
    entries = load_entries()

    if not entries:
        st.info("No entries yet. Go to 🎙️ or ⌨️ tabs to add some.")
    else:
        # Summary counts
        type_counts = {}
        for e in entries:
            type_counts[e["label"]] = type_counts.get(e["label"], 0) + 1

        metric_cols = st.columns(min(len(type_counts) + 1, 6))
        metric_cols[0].metric("Total", len(entries))
        for i, (lbl, cnt) in enumerate(type_counts.items(), 1):
            if i < len(metric_cols):
                metric_cols[i].metric(lbl, cnt)

        st.divider()

        # Filters
        fc, fs = st.columns(2)
        all_types    = ["All"] + sorted(type_counts.keys())
        filter_type  = fc.selectbox("Filter by type", all_types)
        search_term  = fs.text_input("Search", placeholder="keyword...")

        filtered = entries
        if filter_type != "All":
            filtered = [e for e in filtered if e["label"] == filter_type]
        if search_term:
            filtered = [
                e for e in filtered
                if search_term.lower() in e["transcription"].lower()
                or search_term.lower() in json.dumps(e["data"]).lower()
            ]

        st.caption(f"Showing {len(filtered)} of {len(entries)} entries")
        st.divider()

        # Entry cards (newest first)
        for entry in reversed(filtered):
            head_col, del_col = st.columns([6, 1])
            head_col.markdown(
                f"<div class='entry-type'>"
                f"#{entry['id']} · {entry['label']} · "
                f"<span style='font-weight:400;color:#888'>"
                f"{entry['saved_at'][:16].replace('T', ' ')}</span>"
                f"</div>",
                unsafe_allow_html=True,
            )
            if del_col.button("🗑", key=f"del_{entry['id']}", help="Delete"):
                delete_entry(entry["id"])
                st.rerun()

            for k, v in entry["data"].items():
                if v is not None and v != "" and v != []:
                    display_v = ", ".join(v) if isinstance(v, list) else str(v)
                    st.markdown(
                        f"<div class='entry-field'>"
                        f"<strong>{k.replace('_', ' ').title()}:</strong> {escape(display_v)}"
                        f"</div>",
                        unsafe_allow_html=True,
                    )

            st.markdown(
                f"<div class='transcription-box'>{escape(entry['transcription'])}</div>",
                unsafe_allow_html=True,
            )
            st.divider()

        # Export + clear
        exp_col, clr_col = st.columns([4, 1])
        csv_data = export_csv(entries)
        if csv_data:
            exp_col.download_button(
                "📥 Export all as CSV",
                data=csv_data,
                file_name=f"voice_entries_{datetime.now().strftime('%Y%m%d')}.csv",
                mime="text/csv",
            )
        if clr_col.checkbox("Confirm clear all") and clr_col.button("🗑 Clear all", type="secondary"):
            clear_all()
            st.rerun()
