"""
Strava API explorer.

Fetches and pretty-prints data from key Strava endpoints.

Usage:
    python explore.py                    # show athlete profile
    python explore.py activities         # list recent activities
    python explore.py activity <id>      # show a single activity in detail
    python explore.py gear               # list gear (bikes, shoes)
    python explore.py stats              # athlete stats summary
    python explore.py zones              # heart rate and power zones
"""

import json
import sys

import requests

from auth import get_access_token

BASE_URL = "https://www.strava.com/api/v3"


def api_get(path: str, **params) -> dict | list:
    token = get_access_token()
    resp = requests.get(
        f"{BASE_URL}{path}",
        headers={"Authorization": f"Bearer {token}"},
        params=params,
    )
    resp.raise_for_status()
    return resp.json()


def pp(data):
    print(json.dumps(data, indent=2))


# --- Endpoints ---

def athlete():
    """Authenticated athlete profile."""
    data = api_get("/athlete")
    print(f"\n=== Athlete: {data['firstname']} {data['lastname']} ===")
    pp(data)
    return data


def stats(athlete_id: int):
    """Athlete activity stats totals."""
    data = api_get(f"/athletes/{athlete_id}/stats")
    print(f"\n=== Stats ===")
    pp(data)
    return data


def activities(per_page: int = 10, page: int = 1):
    """List recent activities (summary objects)."""
    data = api_get("/athlete/activities", per_page=per_page, page=page)
    print(f"\n=== Recent Activities ({len(data)} returned) ===")
    for act in data:
        distance_km = act.get("distance", 0) / 1000
        moving_time_min = act.get("moving_time", 0) // 60
        print(
            f"  [{act['id']}] {act['start_date_local'][:10]}  "
            f"{act['type']:<12}  {act['name']:<40}  "
            f"{distance_km:.1f} km  {moving_time_min} min"
        )
    return data


def activity(activity_id: int):
    """Detailed activity — includes segment efforts, splits, laps, best efforts."""
    data = api_get(f"/activities/{activity_id}")
    print(f"\n=== Activity: {data['name']} ===")
    pp(data)
    return data


def activity_streams(activity_id: int):
    """
    Time-series streams for an activity.
    Available keys: time, latlng, distance, altitude, velocity_smooth,
                    heartrate, cadence, watts, temp, moving, grade_smooth
    """
    keys = "time,latlng,distance,altitude,velocity_smooth,heartrate,cadence,watts,grade_smooth"
    data = api_get(
        f"/activities/{activity_id}/streams",
        keys=keys,
        key_by_type=True,
    )
    print(f"\n=== Streams for activity {activity_id} ===")
    print(f"Available stream types: {list(data.keys())}")
    for stream_type, stream in data.items():
        vals = stream.get("data", [])
        print(f"  {stream_type}: {len(vals)} data points  (first 3: {vals[:3]})")
    return data


def gear():
    """List all gear associated with the athlete."""
    ath = api_get("/athlete")
    bikes = ath.get("bikes", [])
    shoes = ath.get("shoes", [])
    print(f"\n=== Gear ===")
    print("Bikes:")
    for b in bikes:
        pp(b)
    print("Shoes:")
    for s in shoes:
        pp(s)
    return {"bikes": bikes, "shoes": shoes}


def zones(athlete_id: int):
    """Heart rate and power zones."""
    data = api_get(f"/athletes/{athlete_id}/zones")
    print(f"\n=== Zones ===")
    pp(data)
    return data


# --- CLI ---

def main():
    args = sys.argv[1:]
    command = args[0] if args else "athlete"

    if command == "athlete":
        athlete()

    elif command == "activities":
        per_page = int(args[1]) if len(args) > 1 else 10
        activities(per_page=per_page)

    elif command == "activity":
        if len(args) < 2:
            print("Usage: python explore.py activity <activity_id>")
            sys.exit(1)
        activity(int(args[1]))

    elif command == "streams":
        if len(args) < 2:
            print("Usage: python explore.py streams <activity_id>")
            sys.exit(1)
        activity_streams(int(args[1]))

    elif command == "gear":
        gear()

    elif command == "stats":
        ath = api_get("/athlete")
        stats(ath["id"])

    elif command == "zones":
        ath = api_get("/athlete")
        zones(ath["id"])

    else:
        print(__doc__)
        sys.exit(1)


if __name__ == "__main__":
    main()
