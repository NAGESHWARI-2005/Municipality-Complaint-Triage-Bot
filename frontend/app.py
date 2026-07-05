"""
Streamlit front-end for the Municipality Complaint Triage Bot.

Two tabs:
  1. Citizen View   — submit a complaint, see triage result + ticket, chat/Q&A.
  2. Admin Dashboard — view all tickets, correct predictions (feedback loop),
                        update status, refresh the knowledge base.

Run with: streamlit run frontend/app.py
Requires the FastAPI backend running at API_BASE (default http://localhost:8000).
"""
import os
import uuid
import requests
import streamlit as st

API_BASE = os.getenv("API_BASE", "http://localhost:8000")

st.set_page_config(page_title="Municipality Complaint Triage Bot", page_icon="🏛️", layout="wide")

if "session_id" not in st.session_state:
    st.session_state.session_id = str(uuid.uuid4())
if "chat_history" not in st.session_state:
    st.session_state.chat_history = []

st.title("🏛️ Municipality Complaint Triage Bot")
st.caption("PRJ-043 — Routes complaints like garbage, streetlight, or road damage to the right department.")

tab_citizen, tab_chat, tab_admin = st.tabs(["📝 Submit a Complaint", "💬 Ask a Question", "🔐 Admin Dashboard"])

# ---------------------------------------------------------------------------
# Tab 1: Citizen — submit complaint
# ---------------------------------------------------------------------------
with tab_citizen:
    st.subheader("Submit a Complaint")
    with st.form("complaint_form"):
        name = st.text_input("Your name (optional)")
        text = st.text_area("Describe your complaint", height=140,
                             placeholder="e.g. There is a large pothole on Main Street near the school...")
        submitted = st.form_submit_button("Submit Complaint", type="primary")

    if submitted:
        if not text.strip():
            st.warning("Please describe your complaint before submitting.")
        else:
            with st.spinner("Analyzing your complaint..."):
                try:
                    resp = requests.post(
                        f"{API_BASE}/complaints/submit",
                        json={"citizen_name": name or None, "complaint_text": text},
                        timeout=30,
                    )
                    resp.raise_for_status()
                    ticket = resp.json()
                    st.success(f"Ticket #{ticket['id']} created successfully.")

                    col1, col2, col3 = st.columns(3)
                    col1.metric("Category", ticket["final_category"])
                    col2.metric("Priority", ticket["final_priority"])
                    col3.metric("Status", ticket["status"])
                    st.info(f"Routed to: **{ticket['final_department']}**")

                except requests.exceptions.RequestException as e:
                    st.error(f"Could not reach the backend API at {API_BASE}. Is it running? ({e})")

# ---------------------------------------------------------------------------
# Tab 2: Chat / RAG Q&A
# ---------------------------------------------------------------------------
with tab_chat:
    st.subheader("Ask about complaint policy, SLAs, or departments")

    for turn in st.session_state.chat_history:
        with st.chat_message(turn["role"]):
            st.write(turn["message"])
            if turn.get("sources"):
                st.caption("Sources: " + ", ".join(turn["sources"]))

    question = st.chat_input("Ask a question, e.g. 'What is the SLA for a water supply complaint?'")
    if question:
        st.session_state.chat_history.append({"role": "user", "message": question})
        with st.chat_message("user"):
            st.write(question)

        with st.chat_message("assistant"):
            with st.spinner("Thinking..."):
                try:
                    resp = requests.post(
                        f"{API_BASE}/chat",
                        json={"session_id": st.session_state.session_id, "message": question},
                        timeout=30,
                    )
                    resp.raise_for_status()
                    data = resp.json()
                    st.write(data["answer"])
                    if data.get("sources"):
                        st.caption("Sources: " + ", ".join(data["sources"]))
                    st.session_state.chat_history.append(
                        {"role": "assistant", "message": data["answer"], "sources": data.get("sources", [])}
                    )
                except requests.exceptions.RequestException as e:
                    st.error(f"Could not reach the backend API at {API_BASE}. Is it running? ({e})")

# ---------------------------------------------------------------------------
# Tab 3: Admin dashboard
# ---------------------------------------------------------------------------
with tab_admin:
    st.subheader("Admin Dashboard")
    admin_token = st.text_input("Admin token", type="password", help="Set in .env as ADMIN_TOKEN")
    headers = {"x-admin-token": admin_token} if admin_token else {}

    colA, colB = st.columns([1, 1])
    with colA:
        if st.button("🔄 Refresh Knowledge Base"):
            try:
                resp = requests.post(f"{API_BASE}/kb/refresh", headers=headers, timeout=60)
                if resp.status_code == 401:
                    st.error("Invalid admin token.")
                else:
                    st.json(resp.json())
            except requests.exceptions.RequestException as e:
                st.error(f"Request failed: {e}")

    with colB:
        if st.button("👁️ Preview KB Chunking (no token needed)"):
            try:
                resp = requests.get(f"{API_BASE}/kb/preview", timeout=30)
                st.json(resp.json())
            except requests.exceptions.RequestException as e:
                st.error(f"Request failed: {e}")

    st.divider()
    st.markdown("### Tickets")

    status_filter = st.selectbox("Filter by status", ["All", "Open", "In Progress", "Escalated", "Closed"])
    try:
        params = {} if status_filter == "All" else {"status": status_filter}
        resp = requests.get(f"{API_BASE}/tickets", params=params, timeout=15)
        resp.raise_for_status()
        tickets = resp.json()
    except requests.exceptions.RequestException as e:
        tickets = []
        st.error(f"Could not load tickets: {e}")

    if not tickets:
        st.info("No tickets yet. Submit a complaint from the first tab to see it here.")

    for t in tickets:
        with st.expander(f"Ticket #{t['id']} — {t['final_category']} — {t['final_priority']} — {t['status']}"):
            st.write(f"**Citizen:** {t.get('citizen_name') or 'Anonymous'}")
            st.write(f"**Complaint:** {t['complaint_text']}")
            st.write(f"**Predicted:** {t['predicted_category']} / {t['predicted_priority']} / {t['predicted_department']} "
                     f"(confidence {t['confidence']:.2f})")
            st.write(f"**Current (final):** {t['final_category']} / {t['final_priority']} / {t['final_department']}")

            c1, c2, c3, c4 = st.columns(4)
            with c1:
                new_cat = st.text_input("Correct category", value=t["final_category"], key=f"cat_{t['id']}")
            with c2:
                new_pri = st.selectbox("Correct priority", ["Low", "Medium", "High", "Critical"],
                                        index=["Low", "Medium", "High", "Critical"].index(t["final_priority"])
                                        if t["final_priority"] in ["Low", "Medium", "High", "Critical"] else 0,
                                        key=f"pri_{t['id']}")
            with c3:
                new_dept = st.text_input("Correct department", value=t["final_department"], key=f"dept_{t['id']}")
            with c4:
                new_status = st.selectbox("Status", ["Open", "In Progress", "Escalated", "Closed"],
                                           index=["Open", "In Progress", "Escalated", "Closed"].index(t["status"]),
                                           key=f"status_{t['id']}")

            justification = st.text_input("Correction note (optional)", key=f"just_{t['id']}")

            b1, b2, b3, b4 = st.columns(4)
            if b1.button("Save category fix", key=f"savecat_{t['id']}"):
                r = requests.post(f"{API_BASE}/tickets/{t['id']}/correct", headers=headers,
                                   json={"ticket_id": t["id"], "field_corrected": "category",
                                         "corrected_value": new_cat, "justification": justification})
                st.success("Saved") if r.ok else st.error(r.text)

            if b2.button("Save priority fix", key=f"savepri_{t['id']}"):
                r = requests.post(f"{API_BASE}/tickets/{t['id']}/correct", headers=headers,
                                   json={"ticket_id": t["id"], "field_corrected": "priority",
                                         "corrected_value": new_pri, "justification": justification})
                st.success("Saved") if r.ok else st.error(r.text)

            if b3.button("Save department fix", key=f"savedept_{t['id']}"):
                r = requests.post(f"{API_BASE}/tickets/{t['id']}/correct", headers=headers,
                                   json={"ticket_id": t["id"], "field_corrected": "department",
                                         "corrected_value": new_dept, "justification": justification})
                st.success("Saved") if r.ok else st.error(r.text)

            if b4.button("Update status", key=f"savestatus_{t['id']}"):
                r = requests.patch(f"{API_BASE}/tickets/{t['id']}/status", headers=headers,
                                    params={"status": new_status})
                st.success("Saved") if r.ok else st.error(r.text)
