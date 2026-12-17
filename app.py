import streamlit as st
from streamlit_geolocation import streamlit_geolocation
from api import load_machines, machines_to_frame
from location_utils import nearby_lockers, geocode_postcode, google_maps_directions_url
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
    st.caption("Nearby distances are straight-line estimates. Google Maps calculates walking and driving routes.")

if "chat_messages" not in st.session_state:
    st.session_state.chat_messages = []
if "pending_follow_up" not in st.session_state:
    st.session_state.pending_follow_up = None


if "user_location" not in st.session_state:
    st.session_state.user_location = None
if "location_source" not in st.session_state:
    st.session_state.location_source = None

# Location is requested only when the user actively presses the component button.
with st.expander("📍 Find lockers near me", expanded=False):
    st.write("Allow location access to find nearby lockers, or enter a postcode instead.")
    location_result = streamlit_geolocation(key="inpost_browser_location")
    if isinstance(location_result, dict):
        latitude = location_result.get("latitude")
        longitude = location_result.get("longitude")
        if latitude is not None and longitude is not None:
            st.session_state.user_location = (float(latitude), float(longitude))
            st.session_state.location_source = "device"

    postcode_col, postcode_button_col = st.columns([3, 1])
    with postcode_col:
        postcode_value = st.text_input("Or use a UK postcode", key="inpost_postcode", placeholder="e.g. TD9 9XX")
    with postcode_button_col:
        st.write("")
        postcode_submitted = st.button("Use postcode", use_container_width=True)

    if postcode_submitted:
        try:
            with st.spinner("Finding that postcode…"):
                lat, lon, resolved_postcode = geocode_postcode(postcode_value)
            st.session_state.user_location = (lat, lon)
            st.session_state.location_source = f"postcode {resolved_postcode}"
            st.success(f"Using {resolved_postcode} as your starting point.")
        except Exception as exc:
            st.error(str(exc))

    if st.session_state.user_location:
        radius = st.slider("Search radius", min_value=1, max_value=25, value=5, step=1, format="%d miles")
        try:
            with st.spinner("Checking nearby InPost lockers…"):
                location_frame = machines_to_frame(load_machines())
                nearby = nearby_lockers(
                    location_frame,
                    st.session_state.user_location[0],
                    st.session_state.user_location[1],
                    radius,
                )
            if nearby.empty:
                st.info(f"I couldn't find lockers with mapped coordinates within {radius} miles. Try a larger radius.")
            else:
                origin_label = "your device location" if st.session_state.location_source == "device" else st.session_state.location_source
                st.markdown(f"I found **{len(nearby)} lockers** within {radius} miles of {origin_label}.")
                for index, locker in nearby.head(5).iterrows():
                    name = str(locker.get("Name") or "InPost locker").strip()
                    town = str(locker.get("Town_City") or "").strip()
                    distance = float(locker["Distance_Miles"])
                    address_parts = [
                        locker.get("Name"), locker.get("Street"), locker.get("Building"),
                        locker.get("Town_City"), locker.get("Postcode")
                    ]
                    address = ", ".join(
                        str(part).strip() for part in address_parts
                        if part is not None and str(part).strip() and str(part).lower() != "nan"
                    )
                    st.markdown(f"**{index + 1}. {name}** — about **{distance:.1f} miles away** {'near ' + town if town else ''}.")
                    if address:
                        st.caption(address)
                    st.write("Would you prefer walking or driving directions?")
                    walk_url = google_maps_directions_url(
                        *st.session_state.user_location,
                        float(locker["Latitude"]), float(locker["Longitude"]), "walking"
                    )
                    drive_url = google_maps_directions_url(
                        *st.session_state.user_location,
                        float(locker["Latitude"]), float(locker["Longitude"]), "driving"
                    )
                    walk_col, drive_col = st.columns(2)
                    with walk_col:
                        st.link_button("Walking directions", walk_url, use_container_width=True)
                    with drive_col:
                        st.link_button("Driving directions", drive_url, use_container_width=True)

                    st.write("Would you also like to know the operational status of this locker?")
                    if st.button(
                        "Yes, show operational status",
                        key=f"nearby_status_{locker.get('Locker_ID', index)}",
                    ):
                        locker_status = str(locker.get("Status") or "").strip()
                        if locker_status and locker_status.lower() != "nan":
                            st.info(f"According to the InPost API, the status of {name} is: {locker_status}.")
                        else:
                            st.info(f"The InPost API does not provide an operational status for {name}.")

                st.caption(
                    "Distances are straight-line estimates, not road or walking distances. "
                    "Open a route in Google Maps for the actual route, distance and estimated journey time. "
                    "Your location is used in this session and is not saved to a database."
                )
        except Exception as exc:
            st.error(f"I couldn't retrieve nearby lockers: {exc}")
    else:
        st.caption("Your device location is not requested until you press the location component's button.")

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
                    "show me the address", "what is the address", "where is it",
                    "status", "locker status", "operational status", "yes status",
                    "yes please status", "is it operational", "is it working"
                }
                no_replies = {"no", "no thanks", "no thank you", "nope", "not now", "that's fine"}

                if st.session_state.pending_follow_up and normalised_reply in yes_replies:
                    pending = st.session_state.pending_follow_up
                    records = pending.get("records", [])

                    if pending.get("type") == "operational_status":
                        status_lines = []
                        for record in records:
                            name = str(record.get("Name") or "This locker").strip()
                            locker_status = str(record.get("Status") or "").strip()
                            if locker_status and locker_status.lower() != "nan":
                                status_lines.append(f"{name}: {locker_status}")
                            else:
                                status_lines.append(f"{name}: the InPost API does not provide a status.")
                        message = "According to the InPost API, " + "; ".join(status_lines)
                        answer = {"message": message}
                        st.session_state.pending_follow_up = None
                    else:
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
                        answer = {
                            "message": message + " Would you also like to know the operational status?",
                            "follow_up": "operational_status",
                            "follow_up_data": records,
                        }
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
