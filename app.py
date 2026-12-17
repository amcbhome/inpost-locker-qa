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
    /* Remove Streamlit's floating toolbar so it cannot cover the app title on mobile. */
    header[data-testid="stHeader"] {display:none !important; height:0 !important; min-height:0 !important;}
    [data-testid="stToolbar"] {display:none !important;}
    #MainMenu, footer {visibility:hidden !important; height:0 !important;}
    .block-container {max-width: 760px; padding-top: max(1.5rem, env(safe-area-inset-top)) !important; padding-bottom: 5.5rem;}
    [data-testid="stChatMessage"] {border: 0; border-radius: 18px; padding: .35rem .25rem; margin-bottom: .45rem;}
    [data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]) {flex-direction: row-reverse;}
    [data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]) [data-testid="stMarkdownContainer"] {
        background:#eee7ff; border:1px solid #dfd2ff; border-radius:18px; padding:.65rem .85rem;}
    [data-testid="stChatMessage"]:not(:has([data-testid="chatAvatarIcon-user"])) [data-testid="stMarkdownContainer"] {
        background:#f3f5f7; border-radius:18px; padding:.65rem .85rem;}
    [data-testid="stChatInput"] {padding-top: .35rem;}
    [data-testid="stChatInput"] textarea {border-radius: 22px;}
    [data-testid="stBottomBlockContainer"] {position: fixed; bottom: 0; z-index: 1000; width: 100%; background: var(--background-color); padding: .4rem max(calc((100vw - 760px)/2), .65rem) .55rem;}
    .st-key-inpost_header {position:relative; z-index:5; margin-top:.65rem; background:linear-gradient(120deg,#5426a8 0%,#7046d8 55%,#8b55df 100%);
        color:white; padding:1rem 1.05rem; border-radius:16px; margin-bottom:.45rem;
        box-shadow:0 5px 16px rgba(84,38,168,.18);}
    .inpost-header-content {display:flex;align-items:center;gap:.75rem;width:100%;min-height:76px;}
    .inpost-header-icon {display:flex;align-items:center;justify-content:center;flex:0 0 auto;font-size:2rem;line-height:1;}
    .inpost-header-title {display:flex;align-items:center;min-height:76px;}
    .inpost-brand {display:flex;align-items:center;font-size:1.4rem;font-weight:800;letter-spacing:-.03em;line-height:1.2;margin:0;padding:0;color:white;}
    .inpost-subtitle {font-size:.88rem;opacity:.92;margin-top:.22rem;line-height:1.35;color:white;}
    .st-key-about_corner {position:fixed; right:max(calc((100vw - 760px)/2), .8rem); bottom:5.8rem;
        z-index:1101; width:auto !important; background:transparent !important; padding:0 !important;}
    .st-key-about_corner [data-testid="stPopover"] > button {
        background:#087f78 !important; color:white !important; border:1px solid #087f78 !important;
        border-radius:999px !important; min-height:2.35rem; padding:.35rem 1rem;
        box-shadow:0 3px 12px rgba(8,127,120,.22);}
    .st-key-about_corner [data-testid="stPopover"] > button:hover {
        background:#066a64 !important; color:white !important; border-color:#066a64 !important;}
    .welcome-card {background:linear-gradient(120deg,#f1ecff,#e7f8f5);
        border:1px solid #ddd1ff;border-radius:16px;padding:.75rem .95rem;margin:.35rem 0 .55rem;}
    .bot-dot {display:inline-flex;width:40px;height:40px;border-radius:50%;background:#6b42c8;
        color:white;align-items:center;justify-content:center;font-size:1.25rem;margin-right:.55rem;}
    .small-muted {opacity:.68;font-size:.8rem;}
    .location-banner {background:linear-gradient(110deg,#087f78,#12a89b);color:white;
        border-radius:15px;padding:.85rem 1rem;margin:.4rem 0 .65rem;}
    .distance-pill {display:inline-block;background:#e6f5ef;color:#087f55;padding:.22rem .65rem;
        border-radius:20px;font-size:.82rem;font-weight:700;}
    div[data-testid="stMetric"] {background:#f0ebff;padding:.75rem;border-radius:13px;}
    div.stButton > button {border-radius:12px;min-height:2.55rem;border:1px solid #d7cafa;}
    div[data-testid="stExpander"] {border:0;}
    @media (max-width: 640px) {
        .block-container {padding-left:.65rem;padding-right:.65rem;padding-top:max(1.5rem, env(safe-area-inset-top)) !important;}
        .st-key-inpost_header {border-radius:12px;padding:.9rem .85rem;margin-top:.25rem;}
    }
</style>
""", unsafe_allow_html=True)

with st.container(key="inpost_header"):
    st.markdown("""
    <div class="inpost-header-content">
      <div class="inpost-header-icon">📦</div>
      <div class="inpost-header-title">
        <div class="inpost-brand">InPost Assistant</div>
      </div>
    </div>
    """, unsafe_allow_html=True)


for key, default in {
    "chat_messages": [],
    "pending_follow_up": None,
    "user_location": None,
    "location_source": None,
}.items():
    if key not in st.session_state:
        st.session_state[key] = default






# Location search is available on demand from the About menu, not on the main screen.
if st.session_state.pop("open_location_search", False):
    st.session_state.show_location_search = True
if "show_location_search" not in st.session_state:
    st.session_state.show_location_search = False

if st.session_state.show_location_search:
    st.markdown("""
    <div class="location-banner">
      <div style="font-size:1.15rem;font-weight:700;">📍 Find a locker near you</div>
      <div style="font-size:.88rem;opacity:.9;">Use your device location or enter a UK postcode.</div>
    </div>
    """, unsafe_allow_html=True)

    location_col, postcode_col, postcode_button_col = st.columns([1.2, 2, 1])
    with location_col:
        location_result = streamlit_geolocation()
        if isinstance(location_result, dict):
            latitude = location_result.get("latitude")
            longitude = location_result.get("longitude")
            if latitude is not None and longitude is not None:
                st.session_state.user_location = (float(latitude), float(longitude))
                st.session_state.location_source = "device"
    with postcode_col:
        postcode_value = st.text_input("Postcode", key="inpost_postcode", placeholder="e.g. TD9 9XX", label_visibility="collapsed")
    with postcode_button_col:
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
        radius_col, clear_col = st.columns([3, 1])
        with radius_col:
            radius = st.slider("Search radius", 1, 25, 5, 1, format="%d miles")
        with clear_col:
            st.write("")
            if st.button("Clear location", use_container_width=True):
                st.session_state.user_location = None
                st.session_state.location_source = None
                st.rerun()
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
                st.markdown(f"**I found {len(nearby)} lockers** within {radius} miles of {origin}.")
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
                        st.markdown(f"<span class='distance-pill'>↗ {distance:.1f} miles away</span>", unsafe_allow_html=True)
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
                        status = str(locker.get("Status") or "").strip()
                        if status and status.lower() != "nan":
                            st.caption(f"InPost API status: {status}")
                        else:
                            st.caption("Operational status is not supplied by the InPost API.")
                st.caption("Distances are straight-line estimates. Google Maps calculates the actual route and journey time.")
        except Exception as exc:
            st.error(f"I couldn't retrieve nearby lockers: {exc}")
    else:
        st.caption("Location is optional. Your device will only share coordinates when you approve the browser request.")
    if st.button("Close location search"):
        st.session_state.show_location_search = False
        st.rerun()

st.markdown("""
    <div class="welcome-card">
      <div style="display:flex;align-items:center;gap:.8rem;">
        <span class="bot-dot">🤖</span>
        <div>
          <div style="font-size:1.15rem;font-weight:750;">How can I help you today?</div>
          <div class="small-muted">Ask me anything about InPost lockers.</div>
        </div>
      </div>
    </div>
    """, unsafe_allow_html=True)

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

with st.container(key="about_corner"):
    with st.popover("About"):
        st.markdown("### Live InPost UK API")
        st.markdown(
            "This assistant queries InPost's UK public locker-machine API. "
            "It retrieves locker records and answers questions using the latest data available to the app."
        )
        st.markdown("**API endpoint**")
        st.code("https://api-uk.easypack24.net/v4/machines", language="text")
        st.markdown(
            "**Request:** HTTP GET\\n"
            "**Format:** JSON\\n"
            "**API version:** v4 — machines endpoint"
        )
        st.markdown("**What the API provides**")
        st.markdown(
            "- Locker ID and name\\n"
            "- Street, building number, town/city and postcode\\n"
            "- Latitude and longitude, where supplied\\n"
            "- Operational status, where supplied\\n"
            "- Location type, machine type and available functions"
        )
        st.markdown("**How the data is queried**")
        st.markdown(
            "The app downloads the machine records, follows the API's next-page links, "
            "and removes duplicate records using the locker ID. The response is cached for "
            "15 minutes; use Refresh data to clear that cache before your next question. "
            "Your question is interpreted by Gemini into search filters, then those filters "
            "are applied to the downloaded InPost records."
        )
        st.markdown("**Important limitations**")
        st.caption(
            "This is a locker-location and machine-information API, not parcel tracking. "
            "The assistant can only report fields returned by InPost; a missing status, address "
            "or location is not inferred. Retailer names may not be identified for every locker."
        )
        st.divider()
        if st.button("↻ Refresh API data", use_container_width=True):
            load_machines.clear()
            st.success("API cache cleared. Fresh data will be requested on your next question.")
        if st.button("＋ New chat", use_container_width=True):
            st.session_state.chat_messages = []
            st.session_state.pending_follow_up = None
            st.rerun()
