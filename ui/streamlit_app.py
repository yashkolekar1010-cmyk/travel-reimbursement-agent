"""Optional Streamlit UI:  streamlit run ui/streamlit_app.py

A tiny reviewer console to paste/upload a claim and see the structured decision.
"""
import json
import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.agent import evaluate_claim
from app.config import CLAIMS_DIR, PROVIDER

st.set_page_config(page_title="Travel Reimbursement Agent", layout="wide")
st.title("Travel Reimbursement Approval Agent")
st.caption(f"LLM provider: {PROVIDER}")

samples = {p.name: p for p in sorted(CLAIMS_DIR.glob("*.json"))}
choice = st.selectbox("Load a sample claim", ["(paste your own)"] + list(samples))
default = "" if choice == "(paste your own)" else samples[choice].read_text()
raw = st.text_area("Claim JSON", value=default, height=320)

if st.button("Evaluate", type="primary"):
    try:
        decision = evaluate_claim(json.loads(raw))
        d = decision.model_dump()
        color = {"Approve": "green", "Partially Approve": "orange",
                 "Reject": "red", "Manual Review": "violet"}[d["decision"]]
        st.markdown(f"### Decision: :{color}[{d['decision']}]  ·  confidence {d['confidence']}")
        c1, c2, c3 = st.columns(3)
        c1.metric("Claimed", f"₹{d['claimed_amount']:.0f}")
        c2.metric("Approved", f"₹{d['approved_amount']:.0f}")
        c3.metric("Rejected", f"₹{d['rejected_amount']:.0f}")
        st.write("**Why:**", d["explanation"])
        if d["deductions"]:
            st.write("**Deductions**")
            st.table(d["deductions"])
        if d["missing_documents"]:
            st.warning("Missing documents: " + ", ".join(d["missing_documents"]))
        with st.expander("Audit trail + full JSON"):
            st.json(d)
    except Exception as e:
        st.error(f"Error: {e}")
