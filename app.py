import json
from pathlib import Path
import streamlit as st

# --- Page config ---
st.set_page_config(page_title="AI Symptom Checker", page_icon="🩺", layout="wide")

# --- Load custom CSS if present (non-fatal) ---
css_path = Path("style.css")
if css_path.exists():
    st.markdown(f"<style>{css_path.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)

# --- Load knowledge base JSON ---
kb_path = Path("knowledge_base.json")
if not kb_path.exists():
    st.error("knowledge_base.json not found in the app folder. Put the file next to app.py.")
    st.stop()

try:
    raw_kb = json.loads(kb_path.read_text(encoding="utf-8"))
except Exception as e:
    st.error(f"Failed to read knowledge_base.json: {e}")
    st.stop()

# --- Normalize knowledge base to symptom -> {possible_conditions, advice} ---
symptom_map = {}

def add_symptom(symptom: str, possible_conditions: str = "", advice: str = ""):
    key = symptom.strip().lower()
    if not key:
        return
    if key in symptom_map:
        # merge possible_conditions without duplicates
        existing_pc = symptom_map[key].get("possible_conditions", "")
        for part in (possible_conditions or "").split(","):
            p = part.strip()
            if p and p not in existing_pc:
                existing_pc = (existing_pc + ", " + p).strip(", ")
        symptom_map[key]["possible_conditions"] = existing_pc
        # keep existing advice unless empty
        if not symptom_map[key].get("advice") and advice:
            symptom_map[key]["advice"] = advice
    else:
        symptom_map[key] = {
            "possible_conditions": possible_conditions or "",
            "advice": advice or ""
        }

# Handle different kb shapes
if isinstance(raw_kb, dict) and "conditions" in raw_kb and isinstance(raw_kb["conditions"], list):
    # structure: {"conditions": [ {...}, ... ]}
    for entry in raw_kb["conditions"]:
        # case 1: entry like {"symptom": "headache", "possible_conditions": "...", "advice": "..."}
        if "symptom" in entry:
            add_symptom(entry["symptom"], entry.get("possible_conditions", ""), entry.get("advice", ""))
        # case 2: entry like {"name": "Migraine", "symptoms": ["headache","nausea"], "advice": "..."}
        elif "symptoms" in entry:
            syms = entry["symptoms"]
            if isinstance(syms, str):
                syms = [s.strip() for s in syms.split(",") if s.strip()]
            for s in syms:
                # prefer 'possible_conditions' if present, otherwise use entry['name'] as the condition name
                possible = entry.get("possible_conditions") or entry.get("name") or ""
                add_symptom(s, possible, entry.get("advice", ""))
        # fallback: if entry has keys we can interpret, try them
        else:
            # try to find any obvious keys
            for k in ("symptom", "name"):
                if k in entry:
                    add_symptom(entry[k], entry.get("possible_conditions", entry.get("advice", "")), entry.get("advice", ""))
                    break

elif isinstance(raw_kb, dict):
    # assume mapping: "fever": {"possible_conditions": "...", "advice": "..."}
    for k, v in raw_kb.items():
        if isinstance(v, dict):
            add_symptom(k, v.get("possible_conditions", ""), v.get("advice", ""))
        else:
            # value is plain string -> treat as possible_conditions
            add_symptom(k, str(v), "")

else:
    st.error("Unrecognized knowledge_base.json format. Expected a dict or a dict with 'conditions' list.")
    st.stop()

# --- Sidebar instructions ---
st.sidebar.title("📌 How to use")
st.sidebar.markdown(
    "1. Enter symptoms (comma-separated), e.g. `fever, cough`  \n"
    "2. Click **Check Now**  \n"
    "3. Results show possible conditions and advice.  \n\n"
    "⚠️ This tool is educational — not a substitute for a medical professional."
)

# --- App header & input ---
st.title("🩺 AI-Powered Symptom Checker")
st.write("Enter symptoms and get possible conditions and advice (for informational use only).")

user_symptoms = st.text_input("Enter your symptoms (comma separated):")

if st.button("Check Now"):
    if not user_symptoms.strip():
        st.error("Please enter at least one symptom.")
    else:
        tokens = [t.strip().lower() for t in user_symptoms.split(",") if t.strip()]
        matches = []  # list of (symptom_key, info)

        for token in tokens:
            # exact match
            if token in symptom_map:
                matches.append((token, symptom_map[token]))
                continue

            # partial/substring match
            found = False
            for key in symptom_map:
                if token in key or key in token:
                    matches.append((key, symptom_map[key]))
                    found = True
                    break
            if found:
                continue

            # word-level match (e.g., 'tummy pain' -> 'stomach pain')
            for key in symptom_map:
                for word in token.split():
                    if word and word in key:
                        matches.append((key, symptom_map[key]))
                        found = True
                        break
                if found:
                    break

        # Deduplicate matched symptom keys
        seen = set()
        unique_matches = []
        for k, info in matches:
            if k not in seen:
                unique_matches.append((k, info))
                seen.add(k)

        # --- Show results ---
        if unique_matches:
            st.subheader("🔍 Possible matches")
            for symptom_key, info in unique_matches:
                st.markdown(f"### ✅ Symptom: {symptom_key.capitalize()}")
                st.write(f"**Possible Conditions:** {info.get('possible_conditions', 'N/A')}")
                st.info(f"**Advice:** {info.get('advice', '')}")
        else:
            st.warning("No matches found. Try different wording (e.g., 'stomach pain' instead of 'tummy pain') or consult a doctor.")
