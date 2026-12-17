import pandas as pd

SEARCH_COLUMNS = [
    "Name", "Street", "Building", "Town_City", "Province",
    "Postcode", "Locker_ID", "Status", "Location_Type",
    "Machine_Type", "Functions", "Search_Text"
]

DISPLAY_COLUMNS = [
    "Locker_ID", "Name", "Street", "Building",
    "Town_City", "Postcode", "Status", "Location_Type", "Search_Text"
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
    """Calculate answers from filtered API records; never generate locker facts."""
    intent = instruction.get("intent", "search")
    retailer = instruction.get("retailer")
    towns = instruction.get("towns") or []
    town = instruction.get("town")
    subset = search_records(frame, instruction)

    if intent == "compare" and len(towns) >= 2:
        rows = []
        for name in towns[:2]:
            part = frame[_text_mask(frame, "Town_City", name, exact=True)]
            rows.append({
                "Town/city": name,
                "Locker records": len(part),
                "Unique postcodes": int(part["Postcode"].replace("", pd.NA).nunique())
            })
        return {
            "message": "Comparison based on InPost API machine records.",
            "data": pd.DataFrame(rows)
        }

    if intent == "unique_postcodes":
        count = int(subset["Postcode"].replace("", pd.NA).nunique())
        return {
            "message": "Distinct postcode count based on the matching InPost records.",
            "metric": count,
            "metric_label": f"Unique postcodes in {town}" if town else "Unique postcodes",
            "note": f"{len(subset)} machine records were included."
        }

    if intent == "count":
        return {
            "message": "Count based on matching InPost API machine records.",
            "metric": len(subset),
            "metric_label": f"Locker records in {town}" if town else "Matching locker records",
            "data": subset[DISPLAY_COLUMNS].reset_index(drop=True) if not subset.empty else None,
            "note": "Machine records are not the same as unique postcodes."
        }

    if intent == "status":
        if subset.empty:
            return {"message": "No matching locker records were found in the InPost API data."}
        return {
            "message": f"API status values for {len(subset)} matching locker record(s).",
            "data": subset[DISPLAY_COLUMNS].reset_index(drop=True),
            "note": "Status is shown exactly as supplied by InPost; it is not inferred."
        }

    if subset.empty:
        filters = []
        if retailer:
            filters.append(f"retailer: {retailer}")
        if town:
            filters.append(f"town: {town}")
        detail = " and ".join(filters)
        return {
            "message": (
                f"No matching records were found{(' for ' + detail) if detail else ''}. "
                "The InPost API may not include the retailer name in its machine records."
            )
        }

    return {
        "message": f"Found {len(subset)} matching InPost locker record(s).",
        "data": subset[DISPLAY_COLUMNS].reset_index(drop=True)
    }
