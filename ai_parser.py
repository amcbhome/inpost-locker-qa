import json
import re
import streamlit as st
from google import genai

MODEL_NAME = "gemini-3.5-flash-lite"

SYSTEM_INSTRUCTIONS = """
You convert conversational questions about InPost parcel lockers into search instructions.
Return ONLY valid JSON. Do not answer the user's question and do not invent facts.

Schema:
{
  "intent": "list | report | count | status | compare | unique_postcodes | search",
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
- Use intent "report" ONLY when the user explicitly asks for a report, downloadable file, CSV, export or download.
- Yes/no questions such as "are there any", "do you have any", or "are any at Aldi?" mean intent "search", not "list".
- "how many" or "count" means "count".
- Questions asking for current operational state mean "status".
- Comparing two named towns means "compare" and put both in towns.
- Asking how many different postcodes means "unique_postcodes".
- Resolve follow-up references such as "there", "them", "what about Aldi?" and "list them" using the conversation context.
- Carry forward a town or other filter only when the new message clearly refers to the previous search.
- If the user changes the retailer but keeps the town, retain the town and replace the retailer.
- If the user changes the town, retain the retailer only when the follow-up clearly asks for the same type of search.
- Never invent a town, retailer, locker ID or status.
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


def parse_question(question: str, category: str = "", context: str = "") -> dict:
    """Translate a chat message and recent conversation into structured filters."""
    if not question or not question.strip():
        raise ValueError("Please enter a question.")

    prompt = f"""{SYSTEM_INSTRUCTIONS}

Recent conversation:
{context or "No previous conversation."}

Latest user message: {question}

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
        raise ValueError("Gemini returned invalid search instructions. Please try rephrasing.") from exc

    allowed_intents = {"list", "report", "count", "status", "compare", "unique_postcodes", "search"}
    if parsed.get("intent") not in allowed_intents:
        parsed["intent"] = "search"

    defaults = {
        "town": None, "towns": [], "retailer": None, "street": None,
        "postcode": None, "locker_id": None, "status": None, "keywords": []
    }
    for key, default in defaults.items():
        parsed.setdefault(key, default)

    if not isinstance(parsed["towns"], list):
        parsed["towns"] = []
    if not isinstance(parsed["keywords"], list):
        parsed["keywords"] = []

    return parsed
