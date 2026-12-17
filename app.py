import streamlit as st
from streamlit_geolocation import streamlit_geolocation
from api import load_machines, machines_to_frame
from location_utils import nearby_lockers, geocode_postcode, google_maps_directions_url
from ai_parser import parse_question
from search_engine import answer_with_instructions

st.set_page_config(
    page_title="InPost Assistant",
    page_icon="📦",
    layout="centered",
    initial_sidebar_state="collapsed",
)

st.markdown("""
<style>
    .block-container {max-width: 780px; padding-top: 1.1rem; padding-bottom: 2.5rem;}
    [data-testid="stChatMessage"] {border: 1px solid rgba(120,110,180,.13); border-radius: 18px; padding: .9rem 1rem; margin-bottom: .7rem;}
    [data-testid="stChatInput"] {padding-top: .5rem;}
    [data-testid="stChatInput"] textarea {border-radius: 24px;}
    .inpost-header {background: linear-gradient(135deg,#6858e8,#7969ef); color: white;
        padding: 1.15rem 1.25rem; border-radius: 22px; margin-bottom: 1rem;
        box-shadow: 0 8px 24px rgba(90,75,190,.16);}
    .inpost-brand {font-size:1.45rem;font-weight:750;letter-spacing:-.03em;}
    .inpost-subtitle {font-size:.9rem;opacity:.9;margin-top:.2rem;}
    .welcome-card {background:rgba(125,112,230,.07);border:1px solid rgba(125,112,230,.15);
        border-radius:20px;padding:1.1rem 1.2rem;margin:.8rem 0 1rem;}
    .bot-dot {display:inline-flex;width:42px;height:42px;border-radius:50%;background:white;
        color:#6c5ce7;align-items:center;justify-content:center;font-size:1.35rem;margin-right:.55rem;}
    .small-muted {opacity:.65;font-size:.82rem;}
    div[data-testid="stMetric"] {background:rgba(125,112,230,.07);padding:.8rem;border-radius:14px;}
    div.stButton > button {border-radius:14px;min-height:2.7rem;border-color:rgba(110,95,210,.22);}
    div[data-testid="stExpander"] {border:1px solid rgba(120,110,180,.18);border-radius:16px;}
    @media (max-width: 640px) {
        .block-container {padding-left: .8rem;padding-right: .8rem;padding-top:.6rem;}
        .inpost-header {border-radius:16px;padding:1rem;}
    }
</style>
""", unsafe_allow_html=True)

st.markdown("""
<div class="inpost-header">
  <div style="display:flex;align-items:center;gap:.75rem;">
    <div style="font-size:2rem;">📦</div>
    <div>
      <div class="inpost-brand">InPost Assistant</div>
      <div class="inpost-subtitle">Your guide to parcel lockers across the UK</div>
    </div>
    <div style="margin-left:auto;font-size:1.35rem;">☰</div>
  </div>
</div>
""", unsafe_allow_html=True)

with st.sidebar:
    st.subheader("InPost Assistant")
    if st.button("＋ New conversation", use_container_width=True):
        st.session_state.chat_messages = []
        st.session_state.pending_follow_up = None
        st.rerun()
    if st.button("↻ Refresh InPost data", use_container_width=True):
        load_machines.clear()
        st.success("Fresh API data will be loaded on your next question.")
    st.divider()
    st.caption("Live source: InPost UK public machines API")
    st.caption("Locker status is shown exactly as supplied by InPost.")
    st.caption("Nearby distances are straight-line estimates. Google Maps calculates the route.")

for key, default in {
    "chat_messages": [],
    "pending_follow_up": None,
    "user_location": None,
    "location_source": None,
}.items():
    if key not in st.session_state:
        st.session_state[key] = default

# Optional location tools are kept separate from the main conversation.
with st.expander("📍 Find lockers near me", expanded=False):
    st.write("Share your device location or enter a UK postcode to find nearby lockers.")
    location_result = streamlit_geolocation(key="inpost_browser_location")
    if isinstance(location_result, dict):
        latitude = location_result.get("latitude")
        longitude = location_result.get("longitude")
        if latitude is not None and longitude is not None:
            st.session_state.user_location = (float(latitude), float(longitude))
            st.session_state.location_source = "device"

    postcode_col, postcode_button_col = st.columns([3, 1])
    with postcode_col:
        postcode_value = st.text_input("UK postcode", key="inpost_postcode", placeholder="e.g. TD9 9XX")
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
        radius = st.slider("Search radius", 1, 25, 5, 1, format="%d miles")
        try:
            with st.spinner("Checking nearby lockers…"):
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
                origin = "your device location" if st.session_state.location_source == "device" else st.session_state.location_source
                st.markdown(f"I found **{len(nearby)} lockers** within {radius} miles of {origin}.")
                for index, locker in nearby.head(5).iterrows():
                    name = str(locker.get("Name") or "InPost locker").strip()
                    distance = float(locker["Distance_Miles"])
                    address_parts = [
                        locker.get("Name"), locker.get("Street"), locker.get("Building"),
                        locker.get("Town_City"), locker.get("Postcode")
                    ]
                    address = ", ".join(
                        str(part).strip() for part in address_parts
                        if part is not None and str(part).strip() and str(part).lower() != "nan"
                    )
                    with st.container(border=True):
                        st.markdown(f"**{name}**")
                        st.write(f"Approximately **{distance:.1f} miles away**.")
                        if address:
                            st.caption(address)
                        walk_url = google_maps_directions_url(
                            *st.session_state.user_location,
                            float(locker["Latitude"]), float(locker["Longitude"]), "walking"
                        )
                        drive_url = google_maps_directions_url(
                            *st.session_state.user_location,
                            float(locker["Latitude"]), float(locker["Longitude"]), "driving"
                        )
                        left, right = st.columns(2)
                        with left:
                            st.link_button("🚶 Walking route", walk_url, use_container_width=True)
                        with right:
                            st.link_button("🚗 Driving route", drive_url, use_container_width=True)
                        st.caption("Would you also like to know the operational status?")
                        if st.button("Show operational status", key=f"nearby_status_{locker.get('Locker_ID', index)}"):
                            status = str(locker.get("Status") or "").strip()
                            if status and status.lower() != "nan":
                                st.info(f"According to the InPost API, the status of {name} is: {status}.")
                            else:
                                st.info(f"The InPost API does not provide an operational status for {name}.")
                st.caption("Distances are straight-line estimates. Google Maps provides the actual route, distance and estimated journey time. Your location is not saved to a database.")
        except Exception as exc:
            st.error(f"I couldn't retrieve nearby lockers: {exc}")
    else:
        st.caption("Your device location is requested only when you use the location control. A postcode is an alternative.")

if not st.session_state.chat_messages:
    st.markdown("""
    <div class="welcome-card">
      <div style="display:flex;align-items:center;">
        <span class="bot-dot">🤖</span>
        <div><strong>How can I help you today?</strong><div class="small-muted">Ask me a question or choose a suggestion below.</div></div>
      </div>
    </div>
    """, unsafe_allow_html=True)
    suggestions = [
        "How many lockers are in Kirkcaldy?",
        "Find lockers near me.",
        "Check a locker’s operational status.",
        "Find lockers at Aldi in Galashiels.",
    ]
    for row_start in (0, 2):
        left, right = st.columns(2)
        for col, prompt in zip((left, right), suggestions[row_start:row_start + 2]):
            with col:
                if st.button(prompt, use_container_width=True, key=f"suggestion_{row_start}_{prompt}"):
                    if prompt == "Find lockers near me.":
                        st.session_state.location_panel_hint = True
                    else:
                        st.session_state.pending_prompt = prompt
                    st.rerun()
    if st.session_state.pop("location_panel_hint", False):
        st.info("Open ‘Find lockers near me’ above to share your location or enter a postcode.")

# Replay the conversation in a compact chat layout.
for index, message in enumerate(st.session_state.chat_messages):
    with st.chat_message(message["role"], avatar="🤖" if message["role"] == "assistant" else None):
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
                key=f"download_history_{index}",
            )
        if message.get("note"):
            st.caption(message["note"])

pending_prompt = st.session_state.pop("pending_prompt", None)
user_prompt = st.chat_input("Message InPost Assistant…")
query = pending_prompt or user_prompt

if query:
    st.session_state.chat_messages.append({"role": "user", "content": query})
    with st.chat_message("user"):
        st.markdown(query)

    recent = st.session_state.chat_messages[-9:-1]
    context = "\n".join(f'{item["role"].upper()}: {item["content"]}' for item in recent)

    with st.chat_message("assistant", avatar="🤖"):
        with st.spinner("Checking InPost…"):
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
                        answer = {"message": "According to the InPost API, " + "; ".join(status_lines)}
                        st.session_state.pending_follow_up = None
                    else:
                        lines = []
                        for record in records:
                            parts = [
                                record.get("Name", ""), record.get("Street", ""),
                                record.get("Building", ""), record.get("Town_City", ""),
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

st.markdown('<div class="small-muted" style="text-align:center;padding-top:1rem;">InPost Assistant · Live InPost UK API</div>', unsafe_allow_html=True)
