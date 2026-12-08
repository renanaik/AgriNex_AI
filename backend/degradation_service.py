"""
Historical Soil Degradation & Fertility Trend Analysis Service.

Analyzes chronological SoilTest records for a single farm field to detect:
- Nutrient drawdown (Nitrogen, Phosphorus, Potassium)
- Organic matter depletion
- Soil pH drift toward acidification (<5.5-6.0) or alkalinization (>7.8-8.2)
- Moisture decline

Always reports honest `insufficient_data` when fewer than 2 tests exist.
"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Sequence


_PARAM_META = [
    {"key": "nitrogen", "label": "Nitrogen (N)", "unit": "mg/kg", "stable_abs": 3.0, "stable_pct": 5.0},
    {"key": "phosphorus", "label": "Phosphorus (P)", "unit": "mg/kg", "stable_abs": 2.0, "stable_pct": 5.0},
    {"key": "potassium", "label": "Potassium (K)", "unit": "mg/kg", "stable_abs": 5.0, "stable_pct": 5.0},
    {"key": "ph", "label": "Soil pH", "unit": "", "stable_abs": 0.15, "stable_pct": None},
    {"key": "organic_matter", "label": "Organic Matter", "unit": "%", "stable_abs": 0.1, "stable_pct": 5.0},
    {"key": "moisture", "label": "Moisture", "unit": "%", "stable_abs": 2.0, "stable_pct": 8.0},
]


def _read_attr(item: Any, key: str) -> Any:
    if isinstance(item, dict):
        return item.get(key)
    return getattr(item, key, None)


def _to_utc(dt: Any) -> datetime:
    if dt is None:
        return datetime.now(timezone.utc)
    if isinstance(dt, str):
        parsed = datetime.fromisoformat(dt.replace("Z", "+00:00"))
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _classify_trend(delta: float, pct_change: Optional[float], stable_abs: float, stable_pct: Optional[float]) -> str:
    if abs(delta) <= stable_abs:
        return "stable"
    if stable_pct is not None and pct_change is not None and abs(pct_change) < stable_pct and abs(delta) < stable_abs * 2:
        return "stable"
    return "increasing" if delta > 0 else "decreasing"


def analyze_soil_degradation(soil_tests: Sequence[Any]) -> Dict[str, Any]:
    """
    Compute chronological soil parameter trends and degradation warnings.

    Accepts ORM SoilTest objects or dicts in any order; sorts chronologically
    ascending (earliest -> latest) by tested_at.
    """
    if not soil_tests:
        return {
            "has_sufficient_data": False,
            "test_count": 0,
            "status": "insufficient_data",
            "status_label": "Insufficient History",
            "insufficient_message": (
                "No lab soil tests have been recorded for this farm yet. "
                "Record at least 2 soil tests across different dates to track nutrient drawdown, organic matter loss, or pH drift."
            ),
            "period": None,
            "parameters": {},
            "alerts": [],
            "series": [],
            "summary": "At least 2 chronological soil tests are required before soil degradation trends can be computed.",
        }

    ordered = sorted(
        list(soil_tests),
        key=lambda item: (_to_utc(_read_attr(item, "tested_at")), int(_read_attr(item, "id") or 0)),
    )

    series: List[Dict[str, Any]] = []
    for item in ordered:
        dt = _to_utc(_read_attr(item, "tested_at"))
        series.append({
            "test_id": _read_attr(item, "id"),
            "tested_at": dt.isoformat(),
            "date_label": dt.strftime("%Y-%m-%d"),
            "nitrogen": _read_attr(item, "nitrogen"),
            "phosphorus": _read_attr(item, "phosphorus"),
            "potassium": _read_attr(item, "potassium"),
            "ph": _read_attr(item, "ph"),
            "organic_matter": _read_attr(item, "organic_matter"),
            "moisture": _read_attr(item, "moisture"),
            "status": _read_attr(item, "status"),
        })

    first_dt = _to_utc(_read_attr(ordered[0], "tested_at"))
    last_dt = _to_utc(_read_attr(ordered[-1], "tested_at"))
    span_days = max(0, (last_dt - first_dt).days)
    period = {
        "start_date": first_dt.isoformat(),
        "end_date": last_dt.isoformat(),
        "span_days": span_days,
    }

    if len(ordered) < 2:
        return {
            "has_sufficient_data": False,
            "test_count": len(ordered),
            "status": "insufficient_data",
            "status_label": "Insufficient History (1 Test)",
            "insufficient_message": (
                "Only 1 soil test is recorded for this farm. At least 2 chronological soil tests "
                "are required to measure nutrient depletion, organic matter decline, or pH drift."
            ),
            "period": period,
            "parameters": {},
            "alerts": [],
            "series": series,
            "summary": "Baseline soil test recorded. Add a follow-up test in a later stage or season to unlock trend comparisons.",
        }

    parameters: Dict[str, Any] = {}
    for meta in _PARAM_META:
        key = meta["key"]
        pts = [
            {"test_id": row["test_id"], "tested_at": row["tested_at"], "date_label": row["date_label"], "value": float(row[key])}
            for row in series
            if row[key] is not None
        ]
        if len(pts) < 2:
            parameters[key] = {
                "key": key,
                "label": meta["label"],
                "unit": meta["unit"],
                "earliest_value": pts[0]["value"] if pts else None,
                "latest_value": pts[-1]["value"] if pts else None,
                "delta": None,
                "pct_change": None,
                "trend": "insufficient_data",
                "risk_level": "ok",
                "points": pts,
            }
            continue

        start_val = pts[0]["value"]
        end_val = pts[-1]["value"]
        delta = round(end_val - start_val, 2)
        pct_change = round(((end_val - start_val) / abs(start_val)) * 100.0, 1) if abs(start_val) > 1e-6 else None
        trend = _classify_trend(delta, pct_change, meta["stable_abs"], meta["stable_pct"])

        parameters[key] = {
            "key": key,
            "label": meta["label"],
            "unit": meta["unit"],
            "earliest_value": round(start_val, 2),
            "latest_value": round(end_val, 2),
            "delta": delta,
            "pct_change": pct_change,
            "trend": trend,
            "risk_level": "ok",
            "points": pts,
        }

    alerts: List[Dict[str, Any]] = []

    # 1. Nitrogen degradation check
    n_p = parameters["nitrogen"]
    if n_p["delta"] is not None and n_p["trend"] == "decreasing":
        pct = n_p["pct_change"] or 0.0
        latest = n_p["latest_value"]
        if pct <= -20.0 or (latest is not None and latest < 70 and n_p["delta"] <= -10):
            n_p["risk_level"] = "concern"
            alerts.append({
                "code": "nitrogen_depletion",
                "parameter": "nitrogen",
                "severity": "high",
                "title": "Significant Nitrogen Depletion",
                "explanation": (
                    f"Available Nitrogen dropped from {n_p['earliest_value']} to {latest} mg/kg "
                    f"({n_p['delta']} mg/kg, {pct}%), indicating rapid crop uptake or leaching loss."
                ),
            })
        elif pct <= -10.0:
            n_p["risk_level"] = "watch"
            alerts.append({
                "code": "nitrogen_decline_watch",
                "parameter": "nitrogen",
                "severity": "moderate",
                "title": "Declining Nitrogen Trend",
                "explanation": (
                    f"Nitrogen declined by {abs(pct)}% ({n_p['earliest_value']} -> {latest} mg/kg). "
                    "Monitor crop N supply before the next sowing cycle."
                ),
            })

    # 2. Phosphorus degradation check
    p_p = parameters["phosphorus"]
    if p_p["delta"] is not None and p_p["trend"] == "decreasing":
        pct = p_p["pct_change"] or 0.0
        latest = p_p["latest_value"]
        if pct <= -20.0 or (latest is not None and latest < 15 and p_p["delta"] <= -5):
            p_p["risk_level"] = "concern"
            alerts.append({
                "code": "phosphorus_depletion",
                "parameter": "phosphorus",
                "severity": "high",
                "title": "Phosphorus Drawdown Alert",
                "explanation": (
                    f"Phosphorus fell from {p_p['earliest_value']} to {latest} mg/kg ({pct}%). "
                    "Low available P can limit root establishment and early vigour."
                ),
            })
        elif pct <= -10.0:
            p_p["risk_level"] = "watch"
            alerts.append({
                "code": "phosphorus_decline_watch",
                "parameter": "phosphorus",
                "severity": "moderate",
                "title": "Gradual Phosphorus Decline",
                "explanation": f"Phosphorus declined by {abs(pct)}% ({p_p['earliest_value']} -> {latest} mg/kg).",
            })

    # 3. Potassium degradation check
    k_p = parameters["potassium"]
    if k_p["delta"] is not None and k_p["trend"] == "decreasing":
        pct = k_p["pct_change"] or 0.0
        latest = k_p["latest_value"]
        if pct <= -20.0 or (latest is not None and latest < 100 and k_p["delta"] <= -15):
            k_p["risk_level"] = "concern"
            alerts.append({
                "code": "potassium_depletion",
                "parameter": "potassium",
                "severity": "high",
                "title": "Potassium Depletion Risk",
                "explanation": (
                    f"Exchangeable Potassium decreased from {k_p['earliest_value']} to {latest} mg/kg ({pct}%), "
                    "which can weaken drought resistance and grain filling."
                ),
            })
        elif pct <= -10.0:
            k_p["risk_level"] = "watch"
            alerts.append({
                "code": "potassium_decline_watch",
                "parameter": "potassium",
                "severity": "moderate",
                "title": "Declining Potassium Trend",
                "explanation": f"Potassium declined by {abs(pct)}% ({k_p['earliest_value']} -> {latest} mg/kg).",
            })

    # 4. Organic Matter depletion check
    om_p = parameters["organic_matter"]
    if om_p["delta"] is not None and om_p["trend"] == "decreasing":
        pct = om_p["pct_change"] or 0.0
        latest = om_p["latest_value"]
        if pct <= -15.0 or (om_p["delta"] <= -0.3) or (latest is not None and latest < 0.75):
            om_p["risk_level"] = "concern"
            alerts.append({
                "code": "organic_matter_loss",
                "parameter": "organic_matter",
                "severity": "high",
                "title": "Organic Matter Loss",
                "explanation": (
                    f"Organic matter dropped from {om_p['earliest_value']}% to {latest}% ({om_p['delta']}% points). "
                    "Declining soil organic carbon reduces water retention and microbial buffering."
                ),
            })
        elif pct <= -8.0:
            om_p["risk_level"] = "watch"
            alerts.append({
                "code": "organic_matter_watch",
                "parameter": "organic_matter",
                "severity": "moderate",
                "title": "Early Organic Matter Decline",
                "explanation": f"Organic matter slipped from {om_p['earliest_value']}% to {latest}%. Consider compost or residue return.",
            })

    # 5. pH drift check (acidification or alkalinization)
    ph_p = parameters["ph"]
    if ph_p["delta"] is not None and abs(ph_p["delta"]) >= 0.3:
        latest = ph_p["latest_value"]
        if ph_p["delta"] <= -0.3 and latest is not None and latest < 6.2:
            ph_p["risk_level"] = "concern" if latest < 5.6 else "watch"
            alerts.append({
                "code": "ph_acidification_drift",
                "parameter": "ph",
                "severity": "high" if latest < 5.6 else "moderate",
                "title": "Soil Acidification Drift",
                "explanation": (
                    f"Soil pH drifted downward from {ph_p['earliest_value']} to {latest} ({ph_p['delta']}). "
                    "Acidification reduces phosphorus availability and increases aluminum toxicity risk."
                ),
            })
        elif ph_p["delta"] >= 0.3 and latest is not None and latest > 7.6:
            ph_p["risk_level"] = "concern" if latest > 8.2 else "watch"
            alerts.append({
                "code": "ph_alkalinization_drift",
                "parameter": "ph",
                "severity": "high" if latest > 8.2 else "moderate",
                "title": "Rising Soil Alkalinity",
                "explanation": (
                    f"Soil pH rose from {ph_p['earliest_value']} to {latest} (+{ph_p['delta']}). "
                    "Rising alkalinity can lock up micronutrients (Fe, Zn) and phosphorus."
                ),
            })

    # 6. Moisture decline check
    moist_p = parameters["moisture"]
    if moist_p["delta"] is not None and moist_p["delta"] <= -8.0 and (moist_p["latest_value"] or 100) < 15.0:
        moist_p["risk_level"] = "watch"
        alerts.append({
            "code": "moisture_deficit_trend",
            "parameter": "moisture",
            "severity": "moderate",
            "title": "Declining Soil Moisture",
            "explanation": f"Soil moisture dropped from {moist_p['earliest_value']}% to {moist_p['latest_value']}%.",
        })

    # Overall classification
    high_alerts = sum(1 for a in alerts if a["severity"] == "high")
    mod_alerts = sum(1 for a in alerts if a["severity"] == "moderate")
    improving_count = sum(
        1 for k in ("nitrogen", "phosphorus", "potassium", "organic_matter")
        if parameters[k]["trend"] == "increasing"
    )

    if high_alerts >= 1 or mod_alerts >= 2:
        overall_status = "degrading"
        status_label = "Degradation Detected"
    elif mod_alerts == 1 and improving_count == 0:
        overall_status = "watch"
        status_label = "Early Warning Signs"
    elif alerts and improving_count >= 1:
        overall_status = "mixed_changes"
        status_label = "Mixed Fertility Shifts"
    elif improving_count >= 2:
        overall_status = "improving"
        status_label = "Improving Fertility"
    else:
        overall_status = "stable"
        status_label = "Stable Soil Profile"

    if alerts:
        top_titles = ", ".join(a["title"] for a in alerts[:3])
        summary = (
            f"Across {len(ordered)} soil tests spanning {span_days} day(s), {len(alerts)} trend warning(s) were detected: "
            f"{top_titles}."
        )
    else:
        summary = (
            f"Across {len(ordered)} soil tests spanning {span_days} day(s), no major nutrient depletion, organic matter loss, "
            "or adverse pH drift was detected."
        )

    return {
        "has_sufficient_data": True,
        "test_count": len(ordered),
        "status": overall_status,
        "status_label": status_label,
        "insufficient_message": None,
        "period": period,
        "parameters": parameters,
        "alerts": alerts,
        "series": series,
        "summary": summary,
    }
