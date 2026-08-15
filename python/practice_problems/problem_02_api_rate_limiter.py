"""
=============================================================================
INTERVIEW PROBLEM 2: Tiered API Rate Limiter
Difficulty: Senior Software Engineer | Estimated time: 40 min
=============================================================================

CONTEXT
-------
You're building the rate-limiting layer for a developer-facing API platform
(think: Stripe, Vercel, Twilio — any product where external developers call
your API and pay for usage tiers).

Each API key belongs to a plan with per-minute and per-day request caps.
Rate limiting uses a sliding window: a request at time T is within the
per-minute cap if fewer than `rpm` requests occurred in the window [T-60, T],
and within the per-day cap if fewer than `rpd` requests occurred in [T-86400, T].

All timestamps are Unix time (float seconds).

DATA MODEL
----------

Plan limits are stored in state["plans"]:
  {
    "free":       {"rpm": 60,    "rpd": 1_000},
    "starter":    {"rpm": 300,   "rpd": 25_000},
    "pro":        {"rpm": 1_000, "rpd": 200_000},
    "enterprise": {"rpm": None,  "rpd": None},   # None = unlimited
  }

Each API key entry in state["keys"] looks like:
  {
    "id":          str,
    "owner":       str,
    "plan":        str,          # must be a key in state["plans"]
    "enabled":     bool,
    "request_log": [float, ...], # sorted list of timestamps of recent requests
                                 # entries older than 24h may be pruned at any time
  }

TrackerState:
  {
    "plans": { plan_name: {"rpm": int | None, "rpd": int | None} },
    "keys":  { key_id: ApiKey },
  }
=============================================================================
"""

from typing import Optional

# RUN TESTS:
#  pytest python/tests/test_problem_02_api_rate_limiter.py

DEFAULT_PLANS = {
    "free": {"rpm": 60, "rpd": 1_000},
    "starter": {"rpm": 300, "rpd": 25_000},
    "pro": {"rpm": 1_000, "rpd": 200_000},
    "enterprise": {"rpm": None, "rpd": None},
}
SECONDS_PER_MINUTE = 60
SECONDS_PER_DAY = 86400


def make_gateway(plans: Optional[dict] = None) -> dict:
    """Return a fresh gateway state. Uses DEFAULT_PLANS if none provided."""
    return {
        "plans": plans if plans is not None else DEFAULT_PLANS,
        "keys": {},
    }


# ---------------------------------------------------------------------------
# PART 1 — Key management  (~10 min)
# ---------------------------------------------------------------------------


def create_key(state: dict, key_id: str, owner: str, plan: str) -> dict:
    """
    Register a new API key. Return the key dict.
    Raise ValueError if key_id already exists or plan is not in state["plans"].
    """

    if key_id in state.get("keys", {}):
        raise ValueError(f"Key ID {key_id} already exists")

    if plan not in state.get("plans"):
        raise ValueError(f"Plan {plan} does not exist")

    key: dict = {
        "id": key_id,
        "owner": owner,
        "plan": plan,
        "enabled": True,
        "request_log": [],
    }
    state["keys"][key_id] = key

    return key


def revoke_key(state: dict, key_id: str) -> None:
    """
    Set key["enabled"] = False. Raise KeyError if key_id not found.
    (Keys are disabled rather than deleted so historical logs are preserved.)
    """

    state.get("keys", {})[key_id]["enabled"] = False


def update_plan(state: dict, key_id: str, new_plan: str) -> None:
    """
    Change a key's plan. Raise KeyError if key_id not found.
    Raise ValueError if new_plan is not in state["plans"].
    The request_log is preserved (no reset on plan change).
    """

    if new_plan not in state.get("plans"):
        raise ValueError(f"Plan {new_plan} does not exist")

    state.get("keys", {})[key_id]["plan"] = new_plan


# ---------------------------------------------------------------------------
# PART 2 — Sliding-window rate check  (~15 min)
# ---------------------------------------------------------------------------


def _count_in_window(request_log: list, now: float, window_seconds: int) -> int:
    """
    Return the number of entries in request_log that fall within
    the half-open window (now - window_seconds, now].

    Helper — feel free to use this in Parts 2 and 3, or inline it.
    """

    num_requests_in_window = 0
    lower_bound_time = now - window_seconds

    for request_time in request_log:
        if lower_bound_time < request_time <= now:
            num_requests_in_window += 1

    return num_requests_in_window


def is_allowed(state: dict, key_id: str, now: float) -> bool:
    """
    Return True if the key is allowed to make a request at time `now`.

    A request is NOT allowed if any of the following:
      - key_id doesn't exist in state["keys"]
      - key["enabled"] is False
      - the per-minute sliding window is at or above the plan's rpm cap
      - the per-day sliding window is at or above the plan's rpd cap

    A None limit means that dimension is unlimited.
    """

    keys: dict[str, dict] = state.get("keys", {})
    plans: dict[str, dict] = state.get("plans", {})
    key = keys.get(key_id, {})
    plan = plans.get(key.get("plan", ""), {})
    request_log: list[float] = key.get("request_log", [])
    rpm_cap = plan.get("rpm")
    rpd_cap = plan.get("rpd")

    key_id_exists = key_id in keys
    key_is_enabled = key.get("enabled", False)
    rpm_cap_met = (
        rpm_cap is not None
        and _count_in_window(request_log, now, SECONDS_PER_MINUTE) >= rpm_cap
    )
    rpd_cap_met = (
        rpd_cap is not None
        and _count_in_window(request_log, now, SECONDS_PER_DAY) >= rpd_cap
    )

    return key_id_exists and key_is_enabled and not (rpm_cap_met or rpd_cap_met)


def _is_allowed(state: dict, key_id: str, now: float) -> tuple[bool, str]:
    """
    Return True if the key is allowed to make a request at time `now`.

    A request is NOT allowed if any of the following:
      - key_id doesn't exist in state["keys"]
      - key["enabled"] is False
      - the per-minute sliding window is at or above the plan's rpm cap
      - the per-day sliding window is at or above the plan's rpd cap

    A None limit means that dimension is unlimited.
    """

    keys: dict[str, dict] = state.get("keys", {})
    plans: dict[str, dict] = state.get("plans", {})

    # Did not handle case where key_id not in keys correctly.
    # Had the check but executed rest of logic regardless of whether
    # the key existed, so it failed because the remaining logic depends on the key
    if key_id not in keys:
        return False, "key_not_found"

    key = keys.get(key_id, {})
    plan = plans.get(key.get("plan", ""), {})
    request_log: list[float] = key.get("request_log", [])
    rpm_cap = plan.get("rpm")
    rpd_cap = plan.get("rpd")

    if not key.get("enabled", False):
        return False, "key_disabled"

    if (
        rpm_cap is not None
        and _count_in_window(request_log, now, SECONDS_PER_MINUTE) >= rpm_cap
    ):
        return False, "rpm_exceeded"

    if (
        rpd_cap is not None
        and _count_in_window(request_log, now, SECONDS_PER_DAY) >= rpd_cap
    ):
        return False, "rpd_exceeded"

    # Forgot to handle success path, so the caller attempted to unpack None
    return True, ""


# ---------------------------------------------------------------------------
# PART 3 — Recording requests + pruning  (~5 min)
# ---------------------------------------------------------------------------


def record_request(state: dict, key_id: str, now: float) -> None:
    """
    Append `now` to key["request_log"] and prune any entries older than
    25 hours (90_000 seconds) to bound memory usage.

    Raise KeyError if key_id not found.
    Note: call this only AFTER confirming the request is allowed.
    """

    key: dict = state.get("keys")[key_id]  # Causes KeyError to be raised
    request_log: list[float] = key.get("request_log", [])
    PRUNE_TIME = now - 90_000

    while len(request_log) > 0 and request_log[0] < PRUNE_TIME:
        request_log.pop(0)

    request_log.append(now)


# ---------------------------------------------------------------------------
# PART 4 — Combined handler + usage stats  (~10 min)
# ---------------------------------------------------------------------------


def handle_request(state: dict, key_id: str, now: float) -> dict:
    """
    Attempt to process a request. Return a result dict:

    On success (request allowed):
      {"allowed": True, "key_id": key_id}
      Side effect: records the request.

    On failure:
      {"allowed": False, "reason": <one of the strings below>}
      No side effects.

    Reason strings:
      "key_not_found"   — key_id not in state["keys"]
      "key_disabled"    — key exists but enabled=False
      "rpm_exceeded"    — per-minute cap hit
      "rpd_exceeded"    — per-day cap hit (only if rpm is OK)
    """

    request_allowed, reason = _is_allowed(state, key_id, now)

    if request_allowed:
        record_request(state, key_id, now)
        return {"allowed": True, "key_id": key_id}
    else:
        return {"allowed": False, "reason": reason}


def get_usage(state: dict, key_id: str, now: float) -> dict:
    """
    Return current usage stats for a key:
    {
      "key_id":    str,
      "plan":      str,
      "rpm_used":  int,          # requests in the last 60 seconds
      "rpm_limit": int | None,   # None if unlimited
      "rpd_used":  int,          # requests in the last 24 hours
      "rpd_limit": int | None,
    }
    Raise KeyError if key_id not found.
    """

    key: dict = state.get("keys", {})[key_id]  # Causes KeyError to be raised
    plan_name: str = key.get("plan")
    request_log: list[float] = key.get("request_log", [])
    plan: dict = state.get("plans").get(plan_name)

    return {
        "key_id": key_id,
        "plan": plan_name,
        "rpm_used": _count_in_window(request_log, now, SECONDS_PER_MINUTE),
        "rpm_limit": plan.get("rpm"),
        "rpd_used": _count_in_window(request_log, now, SECONDS_PER_DAY),
        "rpd_limit": plan.get("rpd"),
    }
