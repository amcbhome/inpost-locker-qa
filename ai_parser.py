import json
import re
import streamlit as st
from google import genai

# Flash-Lite is Google's lower-latency, cost-sensitive model for lightweight
# tasks such as converting a question into structured search filters.
MODEL_NAME = "gemini-3.5-flash-lite"

SYSTEM_INSTRUCTIONS = """
You convert questions about InPost parcel lockers into search instructions.
Return ONLY valid JSON. Do not answer the user's question and do not invent facts.

Use this schema:
{
  "intent": "list | count | status | compare | unique_postcodes | search",
  "town": string or null,
  "towns": array of town names,
  "retailer": string or null,
  "street": string or null,
  "postcode": string or null,
  "locker_id": string or null,
  "status": string or null,
  "keywords": array of short search terms
}

Rules:
- Extract the actual town only. In "at an Aldi location in Galashiels", town is "Galashiels" and retailer is "Aldi".
- "list", "show", "find", "where" normally mean intent "list".
- "how many" or "count" means "count".
- Questions asking for current operational state mean "status".
- Comparing two named towns means "compare" and put both in towns.
- Asking how many different postcodes means "unique_postcodes".
- Never infer a town, retailer, locker ID or status that the user did not specify.
- If the user asks about a retailer, put its brand in retailer, not keywords.
- Use an empty array for towns or keywords when none apply.
- Return null for unknown scalar fields.
"""

@st.cache_resource
def _client():
    key = st.secrets.get("GEMINI_API_KEY")
    if not key:
        raise RuntimeError("GEMINI_API_KEY is missing from Streamlit Secrets.")
    return genai.Client(api_key=key)


def parse_question(question: str, category: str = "") -> dict:
    """Use Gemini to translate a natural-language question into search filters."""
    if not question or not question.strip():
        raise ValueError("Please enter a question.")

    prompt = f"""{SYSTEM_INSTRUCTIONS}

Selected application category: {category or "not specified"}
User question: {question}

Return one JSON object matching the schema. Do not include Markdown fences.
"""

    response = _client().models.generate_content(
        model=MODEL_NAME,
        contents=prompt,
        config={
            "temperature": 0,
            "response_mime_type": "application/json",
        },
    )

    raw = (response.text or "").strip()
    raw = re.sub(r"^\s*```(?:json)?\s*|\s*```$", "", raw, flags=re.I)
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError("Gemini returned an invalid search instruction. Please rephrase the question.") from exc

    allowed_intents = {"list", "count", "status", "compare", "unique_postcodes", "search"}
    if parsed.get("intent") not in allowed_intents:
        parsed["intent"] = "search"

    parsed.setdefault("town", None)
    parsed.setdefault("towns", [])
    parsed.setdefault("retailer", None)
    parsed.setdefault("street", None)
    parsed.setdefault("postcode", None)
    parsed.setdefault("locker_id", None)
    parsed.setdefault("status", None)
    parsed.setdefault("keywords", [])

    if not isinstance(parsed["towns"], list):
        parsed["towns"] = []
    if not isinstance(parsed["keywords"], list):
        parsed["keywords"] = []

    return parsed
