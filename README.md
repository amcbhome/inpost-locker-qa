# InPost Locker Q&A

A Streamlit application for asking practical questions about InPost UK parcel lockers.

## Current features
- Retrieve and cache InPost UK machine records from the InPost v4 machines endpoint.
- Find lockers by street, town, name or locker ID.
- Display API status without inferring availability from opening hours.
- Count locker machine records and distinct postcodes.
- Compare locker counts across towns.
- Find nearby lockers using opt-in browser geolocation or a UK postcode.
- Sort nearby lockers by distance and choose a 1–25 mile search radius.
- Open separate walking or driving directions in Google Maps.
- Keep records without coordinates in ordinary counts and searches.

## Location and route notes
- Browser location is requested only when the user opens the nearby-lockers section and presses the location control.
- A postcode can be used instead through the public postcodes.io lookup service.
- The app calculates straight-line distance from the starting point to each locker. It does not present this as walking or road distance.
- Google Maps calculates the actual walking or driving route, route distance and estimated journey time after the user opens a directions link.
- Location coordinates are held in Streamlit session state for the current session and are not written to a database by this app.

## Run locally
~~~bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
~~~

## Deploy
Deploy app.py from this repository using Streamlit Community Cloud.

## Data notes
- Counts refer to machine records, not unique postcodes.
- Several lockers may share one postcode.
- InPost API status is the source of truth for status display.
- Public API availability, pagination and response structure may change.
