# Voice → Structured Data
Updated from the original Streamlit project. Five function-call schemas, audio/text input, editable JSON, save/search/filter/delete/export.

## Deploy without local installation
1. Create a GitHub repository and upload the contents of this folder (including .streamlit/config.toml). Never upload API keys or personal entries.
2. Open https://share.streamlit.io/ and create an app from that repository, branch main, entrypoint app.py. Choose Python 3.11 if offered.
3. Open the deployed app and enter your own Gemini API key in the sidebar. No key is bundled. Model defaults to the previously working gemini-3.6-flash; set GEMINI_MODEL and optionally GEMINI_AUDIO_MODEL in the hosting environment if unavailable. Model availability and quotas vary. Audio uses Gemini inline audio, not Whisper, and may require a different supported model.

## Storage
Public demo defaults to per-session storage to avoid exposing one visitor's data to another. Download CSV before closing/reloading the session. For a private single-user local run, set `$env:VOICE_LOCAL_STORAGE='1'` in PowerShell before launching; this writes entries.json beside storage.py. Do not enable this on a public shared deployment. Durable multi-user cloud storage requires authentication and a database; not included.

## Local run (optional)
Use Python 3.10 or 3.11, install `pip install -r requirements.txt`, then `python -m streamlit run app.py`. Keep virtual environments outside OneDrive.

## Evaluation
`python evaluate.py --limit 1` for smoke test; `python evaluate.py` for 20 new balanced prompts (4 per schema). Saves raw outputs and exact normalized checks to results.json. Notes have no automated field checks; manually assess content fidelity, omitted/invented fields and surprising cases. This is a new benchmark, not a reconstruction of the previous 17 tests. Do not combine old and new scores: priority is now optional, shopping and payment_method added. No live results are bundled. API errors count separately from completed classifications.

## Verification
Python compilation and offline storage/schema tests only; live API calls, browser interactions and hosting have not been verified. Audio format support depends on provider. One record per input. No guaranteed semantic accuracy. API inputs are sent to Google; use synthetic data for public demos.
