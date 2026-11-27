import settings


def step_points(value, steps):
    points = 0
    for threshold, step in steps:
        if value >= threshold:
            points = step
    return points


def rate(total_vehicles, wrong_total, speed_summary):
    measured = bool(speed_summary["count"])
    if measured:
        speed_points = step_points(speed_summary["over_who_share"], settings.SPEED_SHARE_STEPS)
        speed_points += step_points(speed_summary["median"], settings.MEDIAN_SPEED_STEPS)
        limit_share = speed_summary["over_limit_share"]
        if limit_share is not None and limit_share >= settings.LIMIT_SHARE_STEP[0]:
            speed_points += settings.LIMIT_SHARE_STEP[1]
        speed_points = min(speed_points, settings.SPEED_MAX_POINTS)
        speed_note = (f"{speed_summary['over_who_share']:.0%} of measured vehicles faster than "
                      f"{settings.WHO_LIMIT_KMH} km/h; median speed {speed_summary['median']:.1f} km/h")
    else:
        speed_points = 0
        speed_note = "Not measured (no distance given, or no vehicle crossed both lines)"
    per_100 = wrong_total / total_vehicles * 100 if total_vehicles else 0.0
    wrong_points = min(step_points(per_100, settings.WRONG_WAY_STEPS), settings.WRONG_WAY_MAX_POINTS)
    return {"rating": max(1, 10 - speed_points - wrong_points),
            "speed_points": speed_points, "speed_max": settings.SPEED_MAX_POINTS, "speed_note": speed_note,
            "speed_measured": measured,
            "wrong_points": wrong_points, "wrong_max": settings.WRONG_WAY_MAX_POINTS,
            "wrong_per_100": per_100, "wrong_note": f"{per_100:.1f} per 100 vehicles counted"}


def suggestions(speed_summary, wrong_per_100, wrong_kind):
    items = []
    if speed_summary["count"] and speed_summary["over_who_share"] >= settings.SUGGEST_SPEED_SHARE:
        items.append(f"Speeding is a major issue: most measured vehicles were faster than "
                     f"{settings.WHO_LIMIT_KMH} km/h. Consider speed breakers, speed cameras and speed-limit signs.")
    limit_share = speed_summary["over_limit_share"]
    if limit_share is not None and limit_share >= settings.SUGGEST_LIMIT_SHARE:
        items.append("A noticeable share of vehicles went over the legal speed limit. "
                     "Ask the traffic police for regular speed checks at this spot.")
    if wrong_per_100 >= settings.SUGGEST_WRONG_WAY_PER_100:
        if wrong_kind == "wrong-side":
            items.append("Wrong-side driving is common. Consider a central divider or clear lane markings, "
                         "'Keep Left' signs and enforcement at peak times.")
        else:
            items.append("Wrong-way driving is common. Consider 'No Entry' and one-way signs, closing the gap "
                         "used to enter against the traffic, and enforcement at peak times.")
    if not items:
        items.append("No major problem was found in this video. Record again at the busiest time of day to confirm.")
    return items
