"""
=============================================================================
INTERVIEW PROBLEM 1: Geofence Alert Rule Engine
Difficulty: Senior Software Engineer | Estimated time: 45 min
=============================================================================

CONTEXT
-------
You're building a backend service for an IoT asset-tracking platform. Physical
assets (forklifts, shipping containers, field equipment) carry GPS sensors that
periodically report coordinates. The platform tracks which geographic "zone"
(geofence) each asset is currently inside, and fires configured alert rules
whenever an asset transitions between zones.

For this problem, zones are axis-aligned bounding boxes — no geospatial
libraries needed.

DATA MODEL
----------
All state lives in a single TrackerState dict (returned by make_tracker).

Zone:
  {"id": str, "name": str, "bounds": {"min_lat": float, "max_lat": float,
                                       "min_lng": float, "max_lng": float}}

Asset:
  {"id": str, "name": str, "lat": float | None, "lng": float | None, "zone_id": str | None}
  - lat/lng are None until the first GPS update arrives.
  - zone_id is the id of the zone the asset is currently in, or None.

AlertRule:
  {"id": str, "from_zone_id": str | None, "to_zone_id": str | None, "asset_id": str | None}
  - None in from_zone_id matches ANY previous zone (including None/"no zone").
  - None in to_zone_id  matches ANY new zone (including None/"no zone").
  - None in asset_id    matches ANY asset.

TriggeredAlert (appended to alert_log when a rule fires):
  {"rule_id": str, "asset_id": str, "from_zone_id": str | None,
   "to_zone_id": str | None, "timestamp": str}

TrackerState:
  {
    "zones":       {zone_id: Zone},
    "assets":      {asset_id: Asset},
    "alert_rules": [AlertRule],
    "alert_log":   [TriggeredAlert],
  }
=============================================================================
"""

from typing import Optional

# RUN TESTS:
#  pytest python/tests/test_problem_01_geofence_alert_engine.py


def make_tracker() -> dict:
    """Return a fresh, empty TrackerState."""
    return {"zones": {}, "assets": {}, "alert_rules": [], "alert_log": []}


# ---------------------------------------------------------------------------
# PART 1 — Zone membership  (warm-up, ~5 min)
# ---------------------------------------------------------------------------


def is_in_zone(asset: dict, zone: dict) -> bool:
    """
    Return True if the asset's lat/lng falls inside the zone's bounding box.
    - Bounds are inclusive on all edges.
    - Return False if the asset has no location (lat or lng is None).
    """

    # Did not handle this case initially
    if not asset or not zone:
        return False

    bounds: dict
    bounds = zone.get("bounds", {})
    asset_lat = asset.get("lat")
    asset_lng = asset.get("lng")

    if not asset_lat or not asset_lng:
        return False

    # Missed the <= being the right direction multiple times (e.g. <= instead of >=)
    # Directly accessed min_lat/max_lat/etc instead of stepping into bounds dict
    # (mainly just problems with remembering dict structure)
    assetInLatBounds = bounds.get("min_lat") <= asset_lat <= bounds.get("max_lat")
    assetInLngBounds = bounds.get("min_lng") <= asset_lng <= bounds.get("max_lng")

    if assetInLatBounds and assetInLngBounds:
        # Initially forgot Python syntax and used string concatenation which led to bugs
        print(f"asset {asset.get('name')} is in zone {zone.get('name')}")
        return True
    else:
        print(f"asset {asset.get('name')} is not in zone {zone.get('name')}.")
        return False


# ---------------------------------------------------------------------------
# PART 2 — Locate an asset  (~5 min)
# ---------------------------------------------------------------------------


def get_current_zone_id(state: dict, asset_id: str) -> Optional[str]:
    """
    Return the id of the first zone in state that contains the asset, or None.
    - Return None if the asset doesn't exist or has no location.
    - Iterate zones in insertion order (standard Python dict behaviour).
    """

    asset = state.get("assets", {}).get(asset_id)
    for zone_id, zone in state.get("zones").items():
        if is_in_zone(asset, zone):
            return zone_id


# ---------------------------------------------------------------------------
# PART 3 — Process a location update  (core logic, ~15 min)
# ---------------------------------------------------------------------------


def process_location_update(
    state: dict,
    asset_id: str,
    lat: float,
    lng: float,
    timestamp: str,
) -> list:
    """
    Handle a new GPS reading for an asset:

    1. Update the asset's lat and lng in state.
    2. Recompute zone_id via get_current_zone_id and store it on the asset.
    3. If zone_id changed (including None→zone or zone→None), evaluate all
       alert_rules and collect any that match.
    4. Append each matched rule as a TriggeredAlert to state["alert_log"].
    5. Return the list of newly triggered alerts (empty list if no zone change
       or no rule matches).

    Raise KeyError if asset_id is not in state["assets"].

    Alert-rule matching — a rule matches when ALL three conditions hold:
        rule["asset_id"]     is None  OR  rule["asset_id"]     == asset_id
        rule["from_zone_id"] is None  OR  rule["from_zone_id"] == old_zone_id
        rule["to_zone_id"]   is None  OR  rule["to_zone_id"]   == new_zone_id
    """

    assets: dict
    asset: dict
    old_zone_id: str
    alert_log: list
    triggered_alert: dict
    assets = state.get("assets")
    asset = assets[asset_id]  # Should raise KeyError if asset_id missing
    old_zone_id = asset.get("zone_id")
    alert_log = state.get("alert_log")

    # AI-generated code messed up the timing.
    # The update was meant to be done prior to recomputing the current zone.
    # This took a bit to find
    asset.update({"lat": lat, "lng": lng})
    new_zone_id = get_current_zone_id(state, asset_id)
    asset["zone_id"] = new_zone_id

    # Missed that the logic was defined in the docstring, so did my own originally
    # Failed to see that there is semantic way of evaluating alerts,
    # just assumed it would be done one way without realizing it was an assumption
    # Missed making needed updates after realizing this.
    if asset.get("zone_id") != old_zone_id:
        print(f"zone has changed from {old_zone_id} to {new_zone_id}")

        # Collect triggered alerts
        for rule in state.get("alert_rules"):
            rule_asset_id = rule.get("asset_id")
            rule_to_zone_id = rule.get("to_zone_id")
            rule_from_zone_id = rule.get("from_zone_id")

            if (
                (rule_asset_id is None or rule_asset_id == asset_id)
                and (rule_to_zone_id is None or new_zone_id == rule_to_zone_id)
                and (rule_from_zone_id is None or old_zone_id == rule_from_zone_id)
            ):
                # Added entries from rule into triggered_alert initially but id and 
                # rule_id are same value but different keys
                triggered_alert = {
                    "rule_id": rule.get("id"),
                    "asset_id": asset_id,
                    "from_zone_id": rule_from_zone_id,
                    "to_zone_id": rule_to_zone_id,
                    "timestamp": timestamp,
                }
                alert_log.append(triggered_alert)

    return alert_log


# ---------------------------------------------------------------------------
# PART 4 — CRUD helpers  (~15 min)
# ---------------------------------------------------------------------------


def add_zone(
    state: dict,
    zone_id: str,
    name: str,
    min_lat: float,
    max_lat: float,
    min_lng: float,
    max_lng: float,
) -> dict:
    """
    Create a zone, store it in state, and return it.
    Raise ValueError if zone_id already exists.
    """

    if zone_id in state.get("zones"):
        raise ValueError(f"Zone with id {zone_id} already exists.")

    zone = {
        "id": zone_id,
        "name": name,
        "bounds": {
            "min_lat": min_lat,
            "max_lat": max_lat,
            "min_lng": min_lng,
            "max_lng": max_lng,
        },
    }

    state.get("zones", {})[zone_id] = zone

    return zone


def remove_zone(state: dict, zone_id: str) -> None:
    """
    Remove a zone from state. Raise KeyError if not found.
    Any asset currently assigned to the removed zone should have its
    zone_id set to None. Do NOT fire alert rules for this forced change.
    """

    zones: dict
    zones = state["zones"]
    zones.pop(zone_id)  # Throws key error if not found

    for _, asset in state.get("assets", {}).items():
        if asset.get("zone_id") == zone_id:
            asset["zone_id"] = None


def add_asset(state: dict, asset_id: str, name: str) -> dict:
    """
    Create an asset with no initial location (lat=None, lng=None, zone_id=None),
    store it in state, and return it.
    Raise ValueError if asset_id already exists.
    """

    assets: dict
    asset: dict
    assets = state.get("assets", {})

    if asset_id in assets:
        raise ValueError(f"Asset {asset_id} already exists.")

    asset = {"id": asset_id, "name": name, "lat": None, "lng": None, "zone_id": None}
    assets[asset_id] = asset

    return asset


def add_alert_rule(
    state: dict,
    rule_id: str,
    from_zone_id: Optional[str],
    to_zone_id: Optional[str],
    asset_id: Optional[str],
) -> dict:
    """
    Add an alert rule to state and return it.
    Raise ValueError if rule_id already exists.
    """

    alert_rules: list[dict]
    alert_rule: dict
    alert_rules = state.get("alert_rules", [])

    for rule in alert_rules:
        if rule.get("id") == rule_id:
            raise ValueError(f"Alert rule with id {rule_id} already exists.")

    alert_rule = {
        "id": rule_id,
        "from_zone_id": from_zone_id,
        "to_zone_id": to_zone_id,
        "asset_id": asset_id,
    }
    alert_rules.append(alert_rule)
    # Originally made mistakes thinking alert_rules was dict

    return alert_rule
