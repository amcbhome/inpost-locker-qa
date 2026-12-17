# InPost Locker Q&A

A Streamlit application for asking practical questions about InPost UK parcel lockers.

## Current features
- Retrieve and cache InPost UK machine records from the InPost v4 machines endpoint.
- Find lockers by street, town, name or locker ID.
- Display API status without inferring availability from opening hours.
- Count locker machine records and distinct postcodes.
- Compare locker counts across towns.
- Keep records without coordinates in counts and tables.

## Planned feature
- Road-distance calculations using geocoding and a routing service. This is not yet implemented.

## Run locally
\`\`\`bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
\`\`\`

## Deploy
Deploy app.py from this repository using Streamlit Community Cloud.

## Data notes
- Counts refer to machine records, not unique postcodes.
- Several lockers may share one postcode.
- InPost API status is the source of truth for status display.
- Public API availability, pagination and response structure may change.
