"""
Saves all entries to a local entries.json file.
Simple flat-file database — enough for a portfolio project.
"""

import json
import csv
import io
import os
import uuid
import threading
LOCK = threading.RLock()
from pathlib import Path
from datetime import datetime

STORAGE_FILE = Path(__file__).resolve().parent / "entries.json"

def _session():
    if os.getenv("VOICE_LOCAL_STORAGE") == "1": return None
    import streamlit as st
    return st.session_state

def _write(entries):
    session = _session()
    if session is not None:
        session["saved_records"] = entries
    else:
        tmp = STORAGE_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(entries, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(STORAGE_FILE)


def load_entries() -> list:
    session = _session()
    if session is not None: return list(session.get("saved_records", []))
    if Path(STORAGE_FILE).exists():
        with open(STORAGE_FILE, encoding="utf-8") as f:
            return json.load(f)
    return []


def save_entry(data_type: str, label: str, data: dict, transcription: str) -> dict:
    entries = load_entries()
    entry = {
        "id":            uuid.uuid4().hex[:12],
        "data_type":     data_type,
        "label":         label,
        "data":          data,
        "transcription": transcription,
        "saved_at":      datetime.now().isoformat(),
    }
    entries.append(entry)
    _write(entries)
    return entry


def delete_entry(entry_id: str):
    entries = [e for e in load_entries() if e["id"] != entry_id]
    _write(entries)


def clear_all():
    _write([])


def export_csv(entries: list) -> str:
    """Flatten nested data dict and return a CSV string for download."""
    if not entries:
        return ""
    output = io.StringIO()
    all_keys = set()
    flat_rows = []
    for e in entries:
        row = {
            "id":            e["id"],
            "type":          e["label"],
            "saved_at":      e["saved_at"],
            "transcription": e["transcription"],
        }
        for k, v in e["data"].items():
            row[k] = ", ".join(v) if isinstance(v, list) else str(v)
            all_keys.add(k)
        flat_rows.append(row)

    fieldnames = ["id", "type", "saved_at"] + sorted(all_keys) + ["transcription"]
    writer = csv.DictWriter(output, fieldnames=fieldnames, extrasaction="ignore")
    writer.writeheader()
    writer.writerows({k: ("'" + v if isinstance(v, str) and v.lstrip().startswith(("=", "+", "-", "@")) else v) for k,v in row.items()} for row in flat_rows)
    return output.getvalue()
