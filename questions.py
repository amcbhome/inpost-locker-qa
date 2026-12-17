import re
import pandas as pd

EXAMPLE_QUESTIONS = {
    "Find a locker": [
        "What is the address of the locker on Paton Street in Galashiels?",
        "How many lockers are in Kirkcaldy?",
        "What is the locker ID at Tesco in Galashiels?",
    ],
    "Locker status": [
        "What is the current status of the Paton Street locker in Galashiels?",
        "Show the status of all lockers in Kirkcaldy.",
        "Which lockers in the Scottish Borders are marked as non-operational?",
    ],
    "Count and compare lockers": [
        "How many lockers are in Kirkcaldy?",
        "Compare the number of lockers in Galashiels and Hawick.",
        "How many unique postcodes do the lockers in Kirkcaldy occupy?",
    ],
    "Calculate road distance": [
        "How many road miles from Melrose Post Office to the Paton Street locker in Galashiels?",
        "Which locker is closest to Hawick Post Office?",
        "Calculate driving distance between two named places.",
    ],
}

def _town_filter(frame, town):
    return frame[frame["Town_City"].str.casefold().str.strip() == town.casefold().strip()]

def _extract_town(question):
    match = re.search(r"\b(?:in|at|near|around)\s+([A-Za-z][A-Za-z .'-]+?)(?:\?|\.|,|\s+and\s+|$)", question, re.I)
    return match.group(1).strip() if match else None

def answer_question(question, category, frame):
    q = question.casefold()

    if category == "Calculate road distance":
        return {"message": "Road-distance questions are planned. Routing will be added after locker lookup and counting have been validated; no distance is estimated yet."}

    if category == "Find a locker":
        if "how many" in q or "count" in q:
            town = _extract_town(question)
            if not town:
                return {"message": "Please include a town or city, for example: How many lockers are in Kirkcaldy?"}
            subset = _town_filter(frame, town)
            return {
                "message": f"InPost API records matching {town}.",
                "metric": len(subset),
                "metric_label": f"Locker records in {town}",
                "data": subset[["Locker_ID", "Name", "Town_City", "Postcode", "Status"]].reset_index(drop=True),
                "note": "This counts machine records, not unique postcodes."
            }
        subset = frame.copy()
        street_match = re.search(r"\b(?:on|in)\s+([A-Za-z0-9 .'-]+?)\s+in\s+([A-Za-z .'-]+?)(?:\?|$)", question, re.I)
        if street_match:
            street, town = street_match.group(1).strip(), street_match.group(2).strip()
            subset = subset[
                subset["Street"].str.contains(re.escape(street), case=False, na=False)
                & subset["Town_City"].str.contains(re.escape(town), case=False, na=False)
            ]
        else:
            town = _extract_town(question)
            if town:
                subset = _town_filter(frame, town)
            else:
                terms = [w for w in re.findall(r"[A-Za-z0-9]+", question) if len(w) > 3 and w.casefold() not in {"what", "where", "locker", "address", "find", "the", "with"}]
                for term in terms:
                    hits = subset[
                        subset["Name"].str.contains(re.escape(term), case=False, na=False)
                        | subset["Street"].str.contains(re.escape(term), case=False, na=False)
                        | subset["Town_City"].str.contains(re.escape(term), case=False, na=False)
                        | subset["Locker_ID"].astype(str).str.contains(re.escape(term), case=False, na=False)
                    ]
                    if not hits.empty:
                        subset = hits
        cols = ["Locker_ID", "Name", "Street", "Building", "Town_City", "Postcode", "Status"]
        if subset.empty:
            return {"message": "No matching locker was found in the retrieved API records. Try a different street, town, shop name or locker ID."}
        return {"message": f"Found {len(subset)} matching locker record(s).", "data": subset[cols].reset_index(drop=True)}

    if category == "Locker status":
        subset = frame.copy()
        if "paton" in q:
            subset = subset[subset["Street"].str.contains("Paton", case=False, na=False)]
            subset = subset[subset["Town_City"].str.contains("Galashiels", case=False, na=False)]
        elif "scottish borders" in q:
            subset = subset[subset["Province"].str.contains("Scottish Borders", case=False, na=False)]
        else:
            town = _extract_town(question)
            if town:
                subset = _town_filter(subset, town)
        cols = ["Locker_ID", "Name", "Street", "Town_City", "Postcode", "Status"]
        if subset.empty:
            return {"message": "No matching lockers were found in the retrieved API records."}
        return {"message": f"API status values for {len(subset)} locker record(s).", "data": subset[cols].reset_index(drop=True), "note": "Status is reported exactly as returned by InPost; no status is inferred from opening hours."}

    if category == "Count and compare lockers":
        if "unique postcode" in q or "distinct postcode" in q:
            town = _extract_town(question)
            subset = _town_filter(frame, town) if town else frame
            count = int(subset["Postcode"].replace("", pd.NA).nunique())
            return {"message": "Distinct postcode count.", "metric": count, "metric_label": f"Unique postcodes in {town}" if town else "Unique postcodes", "note": f"{len(subset)} machine records were included."}
        comparison = re.search(r"\b(?:in|between)\s+([A-Za-z][A-Za-z .'-]+?)\s+and\s+([A-Za-z][A-Za-z .'-]+?)(?:\?|\.|$)", question, re.I)
        if comparison:
            towns = [comparison.group(1).strip(), comparison.group(2).strip()]
            rows = []
            for town in towns:
                part = _town_filter(frame, town)
                rows.append({"Town/city": town, "Locker records": len(part), "Unique postcodes": int(part["Postcode"].replace("", pd.NA).nunique())})
            return {"message": "Comparison based on InPost API machine records.", "data": pd.DataFrame(rows)}
        town = _extract_town(question)
        if town:
            subset = _town_filter(frame, town)
            return {"message": f"Count for {town}.", "metric": len(subset), "metric_label": f"Locker records in {town}", "note": f"{subset['Postcode'].replace('', pd.NA).nunique()} unique postcodes. Machine records and postcodes are different measures."}
        return {"message": "Please name a town or city, or two towns to compare."}

    return {"message": "I could not identify that question type."}
