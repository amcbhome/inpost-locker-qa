
import requests
import streamlit as st
import pandas as pd

from urllib.parse import urljoin


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

API_URL = "https://api-uk.easypack24.net/v4/machines"

TIMEOUT = 30
CACHE_TTL = 900
MAX_PAGES = 1000


# --------------------------------------------------
# API RESPONSE PARSING
# --------------------------------------------------

def extract_machines(payload):
    """
    Extract machine records from supported InPost
    API response structures.

    Supported structures:

    1. {"items": [...]}

    2. {"_embedded": {"machines": [...]}}

    3. {"machines": [...]}

    4. Direct list [...]
    """

    if isinstance(payload, list):
        return payload

    if not isinstance(payload, dict):
        raise ValueError(
            "Unexpected InPost API response type."
        )

    # Structure 1: items
    if isinstance(payload.get("items"), list):
        return payload["items"]

    # Structure 2: HAL-style embedded machines
    embedded = payload.get("_embedded") or {}

    if isinstance(embedded, dict):
        machines = embedded.get("machines")

        if isinstance(machines, list):
            return machines

    # Structure 3: direct machines key
    if isinstance(payload.get("machines"), list):
        return payload["machines"]

    raise ValueError(
        "No recognised machine records found. "
        f"Response keys: {list(payload.keys())}"
    )


# --------------------------------------------------
# PAGINATION
# --------------------------------------------------

def extract_next_url(payload, current_url):
    """
    Extract the next-page URL from the API response.
    Supports relative and absolute URLs.
    """

    if not isinstance(payload, dict):
        return None

    links = payload.get("_links") or {}

    if not isinstance(links, dict):
        return None

    next_link = links.get("next")

    if not next_link:
        return None

    if isinstance(next_link, dict):
        next_url = next_link.get("href")
    else:
        next_url = next_link

    if not next_url:
        return None

    return urljoin(current_url, next_url)


# --------------------------------------------------
# LOAD INPOST MACHINES
# --------------------------------------------------

@st.cache_data(ttl=CACHE_TTL, show_spinner=False)
def load_machines():
    """
    Retrieve all available InPost UK machine records.

    Features:
    - API pagination
    - Multiple response formats
    - Duplicate removal
    - Request timeout
    - Diagnostic information
    """

    session = requests.Session()

    session.headers.update({
        "Accept": "application/json",
        "User-Agent": "InPost-Locker-QA/1.0"
    })

    url = API_URL

    records_by_id = {}

    pages = 0
    total_received = 0

    visited_urls = set()

    while url:

        if url in visited_urls:
            raise RuntimeError(
                "InPost API pagination loop detected."
            )

        visited_urls.add(url)

        if pages >= MAX_PAGES:
            raise RuntimeError(
                "InPost API pagination safety limit reached."
            )

        try:

            response = session.get(
                url,
                timeout=TIMEOUT
            )

            response.raise_for_status()

            payload = response.json()

        except requests.exceptions.Timeout as exc:

            raise RuntimeError(
                "The InPost API request timed out."
            ) from exc

        except requests.exceptions.HTTPError as exc:

            raise RuntimeError(
                f"InPost API HTTP error: "
                f"{response.status_code}"
            ) from exc

        except requests.exceptions.RequestException as exc:

            raise RuntimeError(
                f"Unable to connect to InPost API: {exc}"
            ) from exc

        except ValueError as exc:

            raise RuntimeError(
                "The InPost API returned invalid JSON."
            ) from exc

        # Extract records regardless of response structure.
        items = extract_machines(payload)

        pages += 1

        total_received += len(items)

        # Store records using their unique locker ID.
        for item in items:

            if not isinstance(item, dict):
                continue

            locker_id = item.get("id")

            if locker_id is None:
                continue

            records_by_id[str(locker_id)] = item

        # Retrieve next page, if available.
        url = extract_next_url(
            payload,
            response.url
        )

    session.close()

    if not records_by_id:

        raise ValueError(
            "The InPost API returned no machine records. "
            f"Pages retrieved: {pages}. "
            f"Records received: {total_received}."
        )

    # Diagnostic information.
    st.session_state["api_diagnostics"] = {
        "pages": pages,
        "records_received": total_received,
        "unique_records": len(records_by_id),
        "duplicates": total_received - len(records_by_id)
    }

    return list(records_by_id.values())


# --------------------------------------------------
# CONVERT MACHINES TO DATAFRAME
# --------------------------------------------------

def machines_to_frame(records):
    """
    Convert InPost machine records into a pandas
    DataFrame for filtering and analysis.
    """

    rows = []

    for item in records:

        address = item.get("address") or {}

        location = item.get("location") or {}

        functions = item.get("functions") or []

        # Protect against unexpected nested structures.
        if not isinstance(address, dict):
            address = {}

        if not isinstance(location, dict):
            location = {}

        if isinstance(functions, list):

            functions = ", ".join(
                str(function)
                for function in functions
            )

        else:

            functions = str(functions)

        # Preserve descriptive text from the complete API record. Retailer or\n        # site names may be nested in location metadata rather than item["name"].\n        searchable_parts = []\n\n        def collect_text(value):\n            if isinstance(value, dict):\n                for nested_value in value.values():\n                    collect_text(nested_value)\n            elif isinstance(value, list):\n                for nested_value in value:\n                    collect_text(nested_value)\n            elif isinstance(value, str) and value.strip():\n                searchable_parts.append(value.strip())\n\n        collect_text(item)\n        search_text = " | ".join(dict.fromkeys(searchable_parts))\n\n        rows.append({\n\n            "Search_Text": search_text,\n\n            "Locker_ID": item.get("id"),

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

            "Functions": functions

        })

    frame = pd.DataFrame(rows)

    # Ensure expected columns always exist.
    expected_columns = [
        "Search_Text",\n        "Locker_ID",\n        "Name",
        "Street",
        "Building",
        "Town_City",
        "Province",
        "Postcode",
        "Latitude",
        "Longitude",
        "Status",
        "Location_Type",
        "Machine_Type",
        "Functions"
    ]

    for column in expected_columns:

        if column not in frame.columns:
            frame[column] = None

    # Normalise text columns.
    text_columns = [
        "Town_City",
        "Postcode",
        "Status",
        "Name",
        "Street",
        "Province"
    ]

    for column in text_columns:

        frame[column] = (
            frame[column]
            .fillna("")
            .astype(str)
            .str.strip()
        )

    return frame[expected_columns]
