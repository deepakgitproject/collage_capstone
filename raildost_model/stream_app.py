import streamlit as st
import requests
import datetime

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

TOP_SET = {"rajdhani", "shatabdi", "vande bharat", "vandebharat", "vbd"}

PRIORITY_WEIGHTS = {
    "rajdhani": 10, "shatabdi": 10, "vande bharat": 10,
    "superfast": 7, "mail/express": 6, "express": 6,
    "local": 3, "emu": 3, "memu": 3, "demu": 3,
    "passenger": 2, "special": 2, "other": 1
}

def parse_delay_string(s):
    if not s: return 0
    s = s.lower().strip()
    if "on time" in s: return 0
    if ":" in s:
        try:
            h,m = map(int,s.split(":"))
            return h*60+m
        except:
            pass
    return int(''.join(ch for ch in s if ch.isdigit()) or 0)

def parse_time_to_eta_minutes(t_str):
    try:
        if not t_str: return 99
        now = datetime.datetime.now()
        h,m = map(int, t_str.split(":"))
        t = now.replace(hour=h, minute=m, second=0, microsecond=0)
        if t < now: t += datetime.timedelta(days=1)
        return int((t-now).total_seconds()//60)
    except:
        return 99

def fetch_static_type(train_number):
    try:
        url = f"{BASE}/trains/{train_number}?dataType=static"
        r = requests.get(url, timeout=7).json()
        train = r.get("data",{}).get("train",{}) or r.get("train",{})
        t = train.get("type") or train.get("typeDescription") or ""
        return t.lower() if t else "other"
    except:
        return "other"

def fetch_station_trains(station_code, hours=2):
    url = f"{BASE}/stations/{station_code}/live?hours={hours}&type=departures"
    try:
        r = requests.get(url, timeout=10).json()
    except:
        return []

    trains_raw = r.get("data",{}).get("trains",[])
    out = []
    for item in trains_raw:
        train = item.get("train",{})
        num = str(train.get("number","")).strip()
        name = train.get("name","N/A")

        raw_type = train.get("type","").upper().strip()
        category = TYPE_CODE_MAP.get(raw_type)
        if not category:
            category = fetch_static_type(num)

        live = item.get("live",{})
        delay = parse_delay_string(
            live.get("departureDelayDisplay") or live.get("arrivalDelayDisplay") or ""
        )
        eta_str = live.get("expectedDeparture") or live.get("expectedArrival")
        eta = parse_time_to_eta_minutes(eta_str)

        out.append({
            "number": num,
            "name": name,
            "category": category.lower(),
            "delay": delay,
            "eta": eta
        })
    return out

def ml_score(t):
    cat = t["category"]
    priority = PRIORITY_WEIGHTS.get(cat,1)
    delay = t["delay"]
    eta = t["eta"]
    eta_factor = max(0, 30 - eta)
    delay_boost = delay*1.05 + delay**1.02
    return priority*3 + delay*0.8 + eta_factor + delay_boost*0.25

def compute_order(trains, threshold):
    top = [t for t in trains if t["category"] in TOP_SET]
    top = sorted(top, key=lambda x: x["delay"], reverse=True)

    rem = [t for t in trains if t not in top]
    high_delay = [t for t in rem if t["delay"] >= threshold]
    high_delay = sorted(high_delay, key=lambda x: x["delay"], reverse=True)

    rest = [t for t in rem if t not in high_delay]
    rest = sorted(rest, key=ml_score, reverse=True)

    return top + high_delay + rest

# ---------------- STREAMLIT UI ----------------

st.title("🚆 Train Precedence Recommendation Engine")

station_code = st.text_input("Enter Station Code (e.g., NDLS, UMB)").upper().strip()
threshold = st.number_input("Enter delay threshold (minutes)", min_value=0, max_value=500, value=60)

if st.button("Fetch & Compute"):
    if not station_code:
        st.error("Please enter a station code.")
    else:
        trains = fetch_station_trains(station_code)
        if not trains:
            st.warning("No trains found or API returned empty.")
        else:
            st.subheader("📋 Live Trains")
            st.dataframe(trains)

            final = compute_order(trains, threshold)

            st.subheader("🔮 Recommended Order")
            for i, t in enumerate(final, 1):
                st.write(
                    f"**{i}. {t['number']} - {t['name']}** | {t['category'].title()} | Delay: {t['delay']}m | ETA: {t['eta']}m"
                )
