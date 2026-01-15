# .\emv\Scripts\activate

import streamlit as st
import requests
import datetime
import numpy as np
from sklearn.ensemble import RandomForestRegressor

BASE = "https://railradar.in/api/v1"

TYPE_CODE_MAP = {
    "MEX": "Mail/Express",
    "EXP": "Express",
    "SF": "SuperFast",
    "TOD": "Special",
    "TEJ": "Tejas",
    "HUM": "Humsafar",
    "VBD": "Vande Bharat",
}

CATEGORY_PRIORITY = {
    "rajdhani": 10, "shatabdi": 10, "vande bharat": 10,
    "superfast": 7, "mail/express": 6, "express": 6,
    "local": 3, "emu": 3, "memu": 3, "demu": 3,
    "passenger": 2, "special": 2, "other": 1
}

TOP_PRIORITY = {"rajdhani", "shatabdi", "vande bharat", "vandebharat", "vbd"}


def parse_delay_string(s):
    if not s:
        return 0
    s = str(s).lower().strip()
    if "on time" in s:
        return 0
    if ":" in s:
        try:
            h, m = map(int, s.split(":"))
            return h * 60 + m
        except:
            pass
    digits = "".join(ch for ch in s if ch.isdigit())
    return int(digits) if digits else 0


def parse_time_to_eta_minutes(t_str):
    try:
        if not t_str:
            return 99
        now = datetime.datetime.now()
        hh, mm = map(int, t_str.split(":"))
        target = now.replace(hour=hh, minute=mm, second=0)
        if target < now:
            target += datetime.timedelta(days=1)
        return max(1, int((target - now).total_seconds() // 60))
    except:
        return 99


def fetch_static_type(train_number):
    try:
        url = f"{BASE}/trains/{train_number}?dataType=static"
        r = requests.get(url, timeout=5).json()
        train = r.get("data", {}).get("train", {})
        t = train.get("type") or train.get("typeDescription")
        return t.lower() if t else "other"
    except:
        return "other"


def fetch_trains(st_code):
    url = f"{BASE}/stations/{st_code}/live?hours=2&type=departures"
    r = requests.get(url, timeout=10).json()
    raw = r.get("data", {}).get("trains", [])
    out = []

    for item in raw:
        train = item.get("train", {})
        num = str(train.get("number"))
        name = train.get("name", "N/A")

        raw_type = train.get("type", "").upper()
        category = TYPE_CODE_MAP.get(raw_type)
        if not category:
            category = fetch_static_type(num)

        live = item.get("live", {})
        delay = parse_delay_string(
            live.get("departureDelayDisplay")
            or live.get("arrivalDelayDisplay")
        )

        eta_raw = live.get("expectedDeparture") or live.get("expectedArrival")
        eta = parse_time_to_eta_minutes(eta_raw)

        out.append({
            "number": num,
            "name": name,
            "category": category.lower(),
            "delay": delay,
            "eta": eta
        })

    return out


# ===========================================================
# 🚀 ML MODEL (RandomForest)
# ===========================================================

def build_training_data():
    X, y = [], []
    for priority in CATEGORY_PRIORITY.values():
        for delay in range(0, 200, 20):
            for eta in range(1, 120, 15):
                score = priority*3 + delay*0.7 + max(0, 30-eta)
                X.append([priority, delay, eta])
                y.append(score)
    return np.array(X), np.array(y)


X, y = build_training_data()
model = RandomForestRegressor(n_estimators=80, random_state=42)
model.fit(X, y)


def ml_predict_score(rec):
    priority = CATEGORY_PRIORITY.get(rec["category"], 1)
    features = np.array([[priority, rec["delay"], rec["eta"]]])
    return float(model.predict(features)[0])


def precedence_order(trains, threshold):
    top = [t for t in trains if t["category"] in TOP_PRIORITY]
    top = sorted(top, key=lambda x: x["delay"], reverse=True)

    rem = [t for t in trains if t not in top]

    high_delay = [t for t in rem if t["delay"] >= threshold]
    high_delay = sorted(high_delay, key=lambda x: x["delay"], reverse=True)

    rest = [t for t in rem if t not in high_delay]
    rest = sorted(rest, key=lambda x: ml_predict_score(x), reverse=True)

    return top + high_delay + rest


# ===========================================================
# STREAMLIT UI
# ===========================================================

st.title("🚆 Train Precedence Recommendation Engine (ML Powered)")

station_code = st.text_input("Enter Station Code (Example: NDLS, CNB, BCT)").upper().strip()
threshold = st.number_input("Delay Threshold (minutes)", min_value=0, max_value=500, value=60)

if st.button("Run Precedence Model"):
    if not station_code:
        st.error("Please enter station code.")
    else:
        trains = fetch_trains(station_code)

        if not trains:
            st.warning("No trains found for this station.")
        else:
            st.subheader("📋 Live Trains at Station")
            st.dataframe(trains)

            st.subheader("🔮 Final Precedence Order (ML + Top 3 + Threshold)")
            final = precedence_order(trains, threshold)

            for i, t in enumerate(final, 1):
                st.markdown(
                    f"""
                    **{i}. {t['number']} — {t['name']}**  
                    • Category: `{t['category']}`  
                    • Delay: **{t['delay']} min**  
                    • ETA: **{t['eta']} min**
                    ---
                    """
                )
