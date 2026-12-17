import requests
import streamlit as st
import pandas as pd

API_URL = "https://api-uk.easypack24.net/v4/machines"
TIMEOUT = 30

@st.cache_data(ttl=900, show_spinner=False)
def load_machines():
    """Retrieve all pages exposed by the InPost UK machines endpoint."""
    session = requests.Session()
    session.headers.update({"Accept": "application/json", "User-Agent": "InPost-Locker-QA/1.0"})
    url = API_URL
    records_by_id = {}
    pages = 0
    while url:
        response = session.get(url, timeout=TIMEOUT)
        response.raise_for_status()
        payload = response.json()
        items = payload.get("items", []) if isinstance(payload, dict) else payload
        if not isinstance(items, list):
            raise ValueError("Unexpected response from InPost machines API.")
        for item in items:
            if isinstance(item, dict) and item.get("id") is not None:
                records_by_id[str(item["id"])] = item
        pages += 1
        links = payload.get("_links", {}) if isinstance(payload, dict) else {}
        next_link = links.get("next") if isinstance(links, dict) else None
        next_url = next_link.get("href") if isinstance(next_link, dict) else next_link
        url = requests.compat.urljoin(url, next_url) if next_url else None
        if pages >= 1000:
            raise RuntimeError("Pagination safety limit reached.")
    if not records_by_id:
        raise ValueError("The InPost API returned no machine records.")
    return list(records_by_id.values())


def machines_to_frame(records):
    rows = []
    for item in records:
        address = item.get("address") or {}
        location = item.get("location") or {}
        functions = item.get("functions") or []
        rows.append({
            "Locker_ID": item.get("id"),
            "Name": item.get("name"),
            "Street": address.get("street"),
            "Building": address.get("building_no"),
            "Town_City": address.get("city"),
            "Province": address.get("province"),
            "Postcode": address.get("post_code"),
            "Latitude": location.get("latitude"),
            "Longitude": location.get("longitude"),
            "Status": item.get("status"),
            "Location_Type": item.get("location_type"),
            "Machine_Type": item.get("type"),
            "Functions": ", ".join(functions) if isinstance(functions, list) else functions,
        })
    frame = pd.DataFrame(rows)
    for col in ["Town_City", "Postcode", "Status", "Name", "Street", "Province"]:
        frame[col] = frame[col].fillna("").astype(str)
    return frame
