import pandas as pd

SEARCH_COLUMNS = [
    "Name", "Street", "Building", "Town_City", "Province",
    "Postcode", "Locker_ID", "Status", "Location_Type",
    "Machine_Type", "Functions", "Search_Text"
]

DISPLAY_COLUMNS = [
    "Locker_ID", "Name", "Street", "Building",
    "Town_City", "Postcode", "Status", "Location_Type"
]


def _text_mask(frame, column, value, exact=False):
    if not value or column not in frame.columns:
        return pd.Series(True, index=frame.index)
    values = frame[column].fillna("").astype(str)
    if exact:
        return values.str.casefold().str.strip() == str(value).casefold().strip()
    return values.str.contains(str(value), case=False, regex=False, na=False)


def search_records(frame, instruction):
    """Apply Gemini-extracted filters to real InPost API records."""
    result = frame.copy()
    town = instruction.get("town")
    towns = instruction.get("towns") or []
    retailer = instruction.get("retailer")
    street = instruction.get("street")
    postcode = instruction.get("postcode")
    locker_id = instruction.get("locker_id")
    status = instruction.get("status")
    keywords = instruction.get("keywords") or []

    if town:
        result = result[_text_mask(result, "Town_City", town, exact=True)]

    if towns:
        town_mask = pd.Series(False, index=result.index)
        for name in towns:
            town_mask |= _text_mask(result, "Town_City", name, exact=True)
        result = result[town_mask]

    if retailer:
        brand_mask = pd.Series(False, index=result.index)
        for column in SEARCH_COLUMNS:
            if column in result.columns:
                brand_mask |= _text_mask(result, column, retailer)
        result = result[brand_mask]

    if street:
        result = result[_text_mask(result, "Street", street)]

    if postcode:
        result = result[_text_mask(result, "Postcode", postcode)]

    if locker_id:
        result = result[_text_mask(result, "Locker_ID", locker_id)]

    if status:
        result = result[_text_mask(result, "Status", status)]

    for term in keywords:
        if not term:
            continue
        term_mask = pd.Series(False, index=result.index)
        for column in SEARCH_COLUMNS:
            if column in result.columns:
                term_mask |= _text_mask(result, column, term)
        result = result[term_mask]

    return result


def answer_with_instructions(frame, instruction):
    """Return conversational prose by default; provide records only for explicit list requests."""
    intent = instruction.get("intent", "search")
    retailer = instruction.get("retailer")
    towns = instruction.get("towns") or []
    town = instruction.get("town")
    subset = search_records(frame, instruction)

    place = town or (towns[0] if len(towns) == 1 else None)
    where = f" in {place}" if place else ""

    if intent == "compare" and len(towns) >= 2:
        summaries = []
        for name in towns[:2]:
            part = frame[_text_mask(frame, "Town_City", name, exact=True)]
            summaries.append(f"{name}: {len(part)} locker records")
        return {
            "message": "The comparison is " + "; ".join(summaries) + ", based on InPost API records."
        }

    if intent == "unique_postcodes":
        count = int(subset["Postcode"].replace("", pd.NA).nunique())
        return {
            "message": f"There are {count} distinct postcodes{where}, across {len(subset)} matching locker records."
        }

    if intent == "count":
        count = len(subset)
        noun = f"{retailer} locker" if retailer else "locker"
        plural = "" if count == 1 else "s"
        return {
            "message": f"There {'is' if count == 1 else 'are'} {count} {noun}{plural}{where}, according to the InPost API."
        }

    if intent == "status":
        if subset.empty:
            return {"message": f"I couldn't find any matching locker records{where}."}
        statuses = [
            str(value).strip()
            for value in subset["Status"].dropna().unique()
            if str(value).strip()
        ] if "Status" in subset.columns else []
        if len(statuses) == 1:
            return {
                "message": f"I found {len(subset)} matching locker record(s){where}. The status supplied by InPost is: {statuses[0]}."
            }
        if statuses:
            return {
                "message": f"I found {len(subset)} matching locker records{where}, with these API status values: {', '.join(statuses)}."
            }
        return {
            "message": f"I found {len(subset)} matching locker records{where}, but the API doesn't provide a status value for them."
        }

    if subset.empty:
        filters = []
        if retailer:
            filters.append(retailer)
        if place:
            filters.append(place)
        detail = " in ".join(filters) if len(filters) > 1 else (filters[0] if filters else "that search")
        return {
            "message": f"I couldn't find any matching locker records for {detail}. The InPost API may not identify every host retailer."
        }

    # A retailer availability question should be answered directly and can offer
    # an optional address follow-up, even if the model loosely classified it.
    if retailer and intent != "list":
        address_columns = [column for column in DISPLAY_COLUMNS if column in subset.columns]
        return {
            "message": f"Yes — I found {len(subset)} {retailer} locker record(s){where} in the InPost data. Would you like the full address(es)?",
            "follow_up": "full_addresses",
            "follow_up_data": subset[address_columns].fillna("").to_dict(orient="records")
        }

    if intent == "list":
        return {
            "message": f"I found {len(subset)} matching locker record(s){where}. I've prepared the location report for you to download.",
            "data": subset[DISPLAY_COLUMNS].reset_index(drop=True),
            "report_name": "inpost_locker_locations.csv"
        }

    # General questions, including "Are there any at [retailer]?", stay conversational.
    count = len(subset)
    if retailer:
        return {
            "message": f"Yes — I found {count} {retailer} locker record(s){where} in the InPost data."
        }
    if count == 1:
        row = subset.iloc[0]
        details = [
            str(row.get("Name", "")).strip(),
            str(row.get("Street", "")).strip(),
            str(row.get("Postcode", "")).strip(),
        ]
        detail = ", ".join(value for value in details if value)
        return {"message": f"I found one matching locker{where}{': ' + detail if detail else ''}."}
    return {"message": f"I found {count} matching locker records{where}. Ask me to list them if you'd like a downloadable location report."}
