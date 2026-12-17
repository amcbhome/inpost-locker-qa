import streamlit as st
from api import load_machines, machines_to_frame
from ai_parser import parse_question
from search_engine import answer_with_instructions

st.set_page_config(
    page_title="InPost Assistant",
    page_icon="📦",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown("""
<style>
    .block-container {max-width: 1050px; padding-top: 2rem; padding-bottom: 3rem;}
    [data-testid="stChatMessage"] {border: 1px solid rgba(128,128,128,.16); border-radius: 16px; padding: 1rem;}
    [data-testid="stChatInput"] {padding-bottom: 1rem;}
    .hero {padding: 1.25rem 1.4rem; border-radius: 18px;
           background: linear-gradient(120deg, rgba(31,126,76,.15), rgba(31,126,76,.04));
           border: 1px solid rgba(31,126,76,.2); margin-bottom: 1.2rem;}
    .muted {color: var(--text-color); opacity: .68; font-size: .9rem;}
    div[data-testid="stMetric"] {background: rgba(128,128,128,.07); padding: .8rem; border-radius: 12px;}
</style>
""", unsafe_allow_html=True)

st.markdown("""
<div class="hero">
  <div style="display:flex;align-items:center;gap:12px;">
    <div style="font-size:2rem;">📦</div>
    <div>
      <div style="font-size:1.65rem;font-weight:700;line-height:1.2;">InPost Assistant</div>
      <div class="muted">A conversational guide to InPost UK parcel lockers</div>
    </div>
  </div>
</div>
""", unsafe_allow_html=True)

with st.sidebar:
    st.subheader("Conversation")
    if st.button("＋ New chat", use_container_width=True):
        st.session_state.chat_messages = []
        st.session_state.pending_follow_up = None
        st.rerun()
    if st.button("↻ Refresh InPost data", use_container_width=True):
        load_machines.clear()
        st.success("The next question will retrieve fresh API data.")
    st.divider()
    st.caption("Data source")
    st.write("InPost UK public machines API")
    st.caption("Answers are calculated from API records. Locker status is never inferred from opening hours.")
    st.divider()
    st.caption("Road-distance calculations are not yet available.")

if "chat_messages" not in st.session_state:
    st.session_state.chat_messages = []
if "pending_follow_up" not in st.session_state:
    st.session_state.pending_follow_up = None

if not st.session_state.chat_messages:
    st.markdown("### What would you like to know?")
    st.caption("Ask naturally. You can ask follow-up questions without repeating the town or retailer.")
    prompts = [
        "How many lockers are in Kirkcaldy?",
        "List the lockers at an Aldi location in Galashiels.",
        "Compare the number of lockers in Galashiels and Hawick.",
    ]
    cols = st.columns(3)
    for col, prompt in zip(cols, prompts):
        with col:
            if st.button(prompt, use_container_width=True, key=f"starter_{prompt}"):
                st.session_state.pending_prompt = prompt
                st.rerun()

for message in st.session_state.chat_messages:
    with st.chat_message(message["role"], avatar="📦" if message["role"] == "assistant" else None):
        st.markdown(message["content"])
        if message.get("metric") is not None:
            st.metric(message.get("metric_label", "Result"), message["metric"])
        if message.get("data") is not None:
            csv_data = message["data"].to_csv(index=False).encode("utf-8-sig")
            st.download_button(
                "Download location report (CSV)",
                data=csv_data,
                file_name=message.get("report_name", "inpost_locker_report.csv"),
                mime="text/csv",
                key=f"download_history_{len(st.session_state.chat_messages)}_{message.get('content', '')[:20]}",
            )
        if message.get("note"):
            st.caption(message["note"])

pending = st.session_state.pop("pending_prompt", None)
user_prompt = st.chat_input("Ask about lockers, locations, counts or status…")
query = pending or user_prompt

if query:
    st.session_state.chat_messages.append({"role": "user", "content": query})
    with st.chat_message("user"):
        st.markdown(query)

    recent = st.session_state.chat_messages[-9:-1]
    context = "\n".join(f'{item["role"].upper()}: {item["content"]}' for item in recent)

    with st.chat_message("assistant", avatar="📦"):
        with st.spinner("Checking InPost data…"):
            try:
                normalised_reply = " ".join(
                    query.casefold().replace(",", " ").replace(".", " ")
                    .replace("!", " ").replace("?", " ").split()
                )
                yes_replies = {
                    "yes", "yes please", "yeah", "yep", "sure", "certainly",
                    "please", "go ahead", "that would be helpful", "address",
                    "the address", "full address", "full addresses", "show address",
                    "show me the address", "what is the address", "where is it"
                }
                no_replies = {"no", "no thanks", "no thank you", "nope", "not now", "that's fine"}

                if st.session_state.pending_follow_up and normalised_reply in yes_replies:
                    records = st.session_state.pending_follow_up.get("records", [])
                    lines = []
                    for record in records:
                        parts = [
                            record.get("Name", ""),
                            record.get("Street", ""),
                            record.get("Building", ""),
                            record.get("Town_City", ""),
                            record.get("Postcode", ""),
                        ]
                        address = ", ".join(str(part).strip() for part in parts if str(part).strip())
                        if address:
                            lines.append(address)
                    message = "Of course. " + (
                        "The address is: " + "; ".join(lines)
                        if len(lines) == 1
                        else "Here are the addresses: " + "; ".join(lines)
                        if lines
                        else "The API doesn't provide full address details for these records."
                    )
                    answer = {"message": message}
                    st.session_state.pending_follow_up = None
                elif st.session_state.pending_follow_up and normalised_reply in no_replies:
                    answer = {"message": "No problem. What else would you like to know?"}
                    st.session_state.pending_follow_up = None
                else:
                    st.session_state.pending_follow_up = None
                    frame = machines_to_frame(load_machines())
                    instruction = parse_question(query, context=context)
                    answer = answer_with_instructions(frame, instruction)

                if answer.get("follow_up"):
                    st.session_state.pending_follow_up = {
                        "type": answer["follow_up"],
                        "records": answer.get("follow_up_data", []),
                    }

                st.markdown(answer.get("message", "I couldn't find an answer in the available InPost records."))
                metric = answer.get("metric")
                data = answer.get("data")
                note = answer.get("note")

                if metric is not None:
                    st.metric(answer.get("metric_label", "Result"), metric)
                if data is not None and not data.empty:
                    csv_data = data.to_csv(index=False).encode("utf-8-sig")
                    st.download_button(
                        "Download location report (CSV)",
                        data=csv_data,
                        file_name=answer.get("report_name", "inpost_locker_report.csv"),
                        mime="text/csv",
                        key=f"download_current_{len(st.session_state.chat_messages)}",
                    )
                if note:
                    st.caption(note)

                st.session_state.chat_messages.append({
                    "role": "assistant",
                    "content": answer.get("message", "Here are the results from the InPost API."),
                    "metric": metric,
                    "metric_label": answer.get("metric_label"),
                    "data": data,
                    "report_name": answer.get("report_name"),
                    "note": note,
                })
            except Exception as exc:
                friendly = f"I couldn't complete that search: {exc}"
                st.error(friendly)
                st.caption("Please try again. Temporary Gemini availability errors can usually be resolved by retrying.")
                st.session_state.chat_messages.append({"role": "assistant", "content": friendly})

st.markdown('<div class="muted" style="text-align:center;margin-top:1rem;">InPost Assistant · Powered by Gemini and live InPost API records</div>', unsafe_allow_html=True)
