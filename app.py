import streamlit as st
from api import load_machines, machines_to_frame
from questions import EXAMPLE_QUESTIONS
from ai_parser import parse_question
from search_engine import answer_with_instructions

st.set_page_config(page_title="InPost Locker Q&A", page_icon="📦", layout="wide")
st.title("📦 InPost Locker Q&A")
st.caption("Ask questions about InPost UK locker locations, API status, counts and road distances.")

with st.sidebar:
    st.header("Question type")
    category = st.radio("Choose what you want to find out", [
        "Find a locker", "Locker status", "Count and compare lockers", "Calculate road distance"
    ])
    st.divider()
    st.caption("Data is retrieved from the InPost UK API.")
    if st.button("Refresh InPost data", use_container_width=True):
        load_machines.clear()
        st.rerun()

st.subheader(category)
descriptions = {
    "Find a locker": "Look up a locker by street, town, shop or locker ID.",
    "Locker status": "Read the status returned by InPost. Opening hours are not used to infer status.",
    "Count and compare lockers": "Count machine records and compare towns. Machine records and unique postcodes are separate measures.",
    "Calculate road distance": "Estimate driving distance between named places or a place and a locker."
}
st.write(descriptions[category])
question = st.selectbox("Try an example question", EXAMPLE_QUESTIONS[category])

with st.form("question_form"):
    custom_question = st.text_input("Or type your own question", placeholder="e.g. How many lockers are in Kirkcaldy?")
    submitted = st.form_submit_button("Ask", type="primary")

query = custom_question.strip() if submitted and custom_question.strip() else (question if submitted else "")
if query:
    with st.spinner("Retrieving InPost data and analysing your question..."):
        try:
            frame = machines_to_frame(load_machines())
            if category == "Calculate road distance":
                st.info("Road-distance routing is not implemented yet. Locker search and analysis are now AI-assisted.")
                answer = None
            else:
                instruction = parse_question(query, category)
                with st.expander("How Gemini interpreted your question"):
                    st.json(instruction)
                answer = answer_with_instructions(frame, instruction)
            st.subheader("Answer")
            if answer and answer.get("message"):
                st.info(answer["message"])
            if answer and answer.get("metric") is not None:
                st.metric(answer.get("metric_label", "Result"), answer["metric"])
            data = answer.get("data") if answer else None
            if data is not None and not data.empty:
                st.dataframe(data, use_container_width=True, hide_index=True)
            if answer and answer.get("note"):
                st.caption(answer["note"])
        except Exception as exc:
            st.error(f"Unable to complete the request: {exc}")
            st.caption("Check the InPost API connection and try again.")

with st.expander("About this project"):
    st.markdown("""
    - Source: InPost UK public machines API.
    - Status is displayed as supplied by the API; it is not inferred from opening hours.
    - Counts refer to machine records, not unique postcodes, unless stated otherwise.
    - Records without coordinates remain available for tables and counts.
    - Road-distance routing is planned and is not yet implemented.
    """)
