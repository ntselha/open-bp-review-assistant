"""5. BP threshold check (atomic protocol).

Citable sources
    Whelton PK, Carey RM, Aronow WS, et al. 2017 ACC/AHA/AAPA/ABC/ACPM/AGS/
    APhA/ASH/ASPC/NMA/PCNA Guideline for the Prevention, Detection,
    Evaluation, and Management of High Blood Pressure in Adults.
    Hypertension. 2018;71(6):1269-1324.
    https://doi.org/10.1161/HYP.0000000000000066
    Shimbo et al. (2020), home-BP equivalents.

    Home BP of 130/80 or higher corresponds to stage 1 hypertension, so a
    mean at or above EITHER number counts as "above threshold". Programs can
    set their own numbers in config.yaml (threshold: systolic, diastolic).

Input:  mean_systolic float|None, mean_diastolic float|None,
        sufficient bool (from the adherence record),
        threshold dict {systolic, diastolic}
Output: BP category str: "above threshold" | "below threshold" | "not assessable"
        (not assessable when readings are insufficient or missing)

Severe single readings (find_severe_readings)
    Whelton et al. (2017) describe BP above 180 and/or 120 as a severe
    elevation that needs prompt attention. A weekly mean can hide one such
    reading, so any single plausible reading at or above the severe numbers
    in config.yaml (severe: systolic, diastolic) is listed separately.
    Input:  DataFrame of the patient's plausible readings in the review week
            (reading_datetime, systolic, diastolic), severe dict
    Output: list of dicts {reading_datetime str, systolic int, diastolic int},
            oldest first; empty if none
"""

from __future__ import annotations

CATEGORIES = ("above threshold", "below threshold", "not assessable")


def find_severe_readings(readings, severe: dict) -> list[dict]:
    hit = readings[(readings["systolic"] >= severe["systolic"])
                   | (readings["diastolic"] >= severe["diastolic"])]
    hit = hit.sort_values("reading_datetime")
    return [{"reading_datetime": t.strftime("%Y-%m-%d %H:%M"),
             "systolic": int(s), "diastolic": int(d)}
            for t, s, d in zip(hit["reading_datetime"], hit["systolic"], hit["diastolic"])]


def bp_threshold_check(mean_systolic, mean_diastolic, sufficient: bool,
                       threshold: dict) -> str:
    if not sufficient or mean_systolic is None or mean_diastolic is None:
        return "not assessable"
    if mean_systolic >= threshold["systolic"] or mean_diastolic >= threshold["diastolic"]:
        return "above threshold"
    return "below threshold"
