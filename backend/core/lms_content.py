"""Source policy parsing shared by readiness and actual playback enforcement."""

import math


def playback_policy(values):
    try:
        duration = float(values.get("durationSeconds") or float(values.get("durationMinutes") or 0) * 60)
        required = float(values.get("requiredProgressPercentage") or 0)
    except (TypeError, ValueError):
        return None
    # The LMS authoring contract defaults this setting to zero: no watch gate.
    # Do not invent a duration or mandatory percentage for those activities.
    if math.isfinite(required) and required == 0:
        return 0, 0
    if (
        not math.isfinite(duration)
        or not math.isfinite(required)
        or not 0 < duration <= 7 * 24 * 3600
        or not 0 < required <= 100
    ):
        return None
    return duration, required
