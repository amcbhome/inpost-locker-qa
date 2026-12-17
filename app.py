import streamlit as st
from api import load_machines, machines_to_frame
from questions import answer_question, EXAMPLE_QUESTIONS

st.set_page_config(page_title="InPost Locker Q&A", page_icon="📦", layout="wide")
st.title("📦 InPost Locker Q&A")
st.caption("Ask questions about InPost UK locker locations, API status, counts and road distances.")

# --------------------------------------------------
# GEMINI CONNECTION TEST
# --------------------------------------------------

import streamlit as st
from google import genai

with st.expander("Gemini API connection test"):

    if st.button("Test Gemini connection"):

        try:
            api_key = st.secrets["GEMINI_API_KEY"]

            client = genai.Client(api_key=api_key)

            response = client.models.generate_content(
                model="gemini-4-hydrogen",
                contents=(
                    "Reply with exactly: "
                    "Gemini connection successful."
                )
            )

            if response.text:
                st.success("Gemini API connected successfully.")
                st.write(response.text)
            else:
                st.warning("Connected, but no text was returned.")

            client.close()

        except KeyError:
            st.error("GEMINI_API_KEY is missing from Streamlit Secrets.")

        except Exception as exc:
            st.error(f"Gemini connection failed: {exc}")
            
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
            answer = answer_question(query, category, frame)
            st.subheader("Answer")
            if answer.get("message"):
                st.info(answer["message"])
            if answer.get("metric") is not None:
                st.metric(answer.get("metric_label", "Result"), answer["metric"])
            data = answer.get("data")
            if data is not None and not data.empty:
                st.dataframe(data, use_container_width=True, hide_index=True)
            if answer.get("note"):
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
