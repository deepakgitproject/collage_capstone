import requests
import datetime

BASE = "https://railradar.in/api/v1"

# map short type codes seen in station JSON to readable categories
TYPE_CODE_MAP = {
    "MEX": "Mail/Express",
    "EXP": "Express",
    "SF": "SuperFast",
    "TOD": "Special",       # TOD often means special trains
    "TEJ": "Tejas",
    "HUM": "Humsafar",
    "VBD": "Vande Bharat",
    # add more mappings as you encounter codes
}

# top priority set (per your rule)
TOP_PRIORITY = {"rajdhani", "shatabdi", "vande bharat", "vandebharat", "vbd", "vandebharat"}

CATEGORY_PRIORITY = {
    "rajdhani": 10, "shatabdi": 10, "vande bharat": 10, "vandebharat": 10,
    "superfast": 7, "mail/express": 6, "express": 6, "humsafar": 6, "tejas": 6,
    "local": 3, "emu": 3, "memu": 3, "demu": 3,
    "passenger": 2, "special": 2, "other": 1
}

def parse_delay_string(s):
    """Parse strings like 'On Time' or '07:59' (hrs:mins) or '04:11' => minutes."""
    if not s:
        return 0
    s = str(s).strip().lower()
    if "on time" in s or s in ("0", "0m", "0 min"):
        return 0
    # if format contains ':' treat as H:M or M:S — interpret as H:MM -> hours*60 + minutes
    if ":" in s:
        parts = s.split(":")
        if len(parts) == 2:
            try:
                h = int(parts[0])
                m = int(parts[1])
                return h * 60 + m
            except:
                pass
    # fallback: try int
    try:
        return int(''.join(ch for ch in s if ch.isdigit()))
    except:
        return 0

def parse_time_to_eta_minutes(t_str):
    """Given 'HH:MM' (24h) or None, return minutes from now (best-effort). If parsing fails return 99."""
    try:
        if not t_str:
            return 99
        t_str = t_str.strip()
        # sometimes API provides "02:29" (next day) — compute minutes to next occurrence
        now = datetime.datetime.now()
        hh, mm = map(int, t_str.split(":"))
        candidate = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
        if candidate < now - datetime.timedelta(minutes=1):
            # time already passed today, assume next day
            candidate += datetime.timedelta(days=1)
        diff = candidate - now
        mins = int(diff.total_seconds() // 60)
        return max(1, mins)
    except:
        return 99

def fetch_static_type(train_number):
    """Fallback: call static endpoint to get full type name."""
    try:
        url = f"{BASE}/trains/{train_number}?dataType=static"
        r = requests.get(url, timeout=8)
        r.raise_for_status()
        payload = r.json()
        # payload structure may have data.train or train
        train = payload.get("data", {}).get("train") or payload.get("train") or {}
        t = train.get("type") or train.get("train_type") or train.get("typeDescription") or ""
        if not t:
            return "other"
        return str(t).strip()
    except:
        return "other"

def fetch_station_trains_fix(station_code, hours=2):
    """Fetch departures+arrivals and parse delays/ETA and category robustly."""
    station_code = station_code.strip().upper()
    url = f"{BASE}/stations/{station_code}/live?hours={hours}&type=departures"
    try:
        r = requests.get(url, timeout=10)
        r.raise_for_status()
        payload = r.json()
    except Exception as e:
        print("Error fetching station live:", e)
        return []

    if not payload.get("success"):
        print("API returned success=false for station live.")
        return []

    data = payload.get("data", {})
    trains_raw = data.get("trains", []) if isinstance(data, dict) else []

    out = []
    for item in trains_raw:
        train = item.get("train", {}) or {}
        num = str(train.get("number") or train.get("trainNumber") or "").strip()
        name = train.get("name") or train.get("trainName") or "N/A"
        # first try station-provided type code
        raw_type_code = (train.get("type") or "").strip()
        category = None
        if raw_type_code:
            # normalize
            code = raw_type_code.strip().upper()
            if code in TYPE_CODE_MAP:
                category = TYPE_CODE_MAP[code]
            else:
                # some codes are short forms that can be normalized
                lower = raw_type_code.lower()
                if lower in ("mex","exp","sf","tod"):
                    category = TYPE_CODE_MAP.get(code, lower.title())
                else:
                    category = None

        # if category still None, call static endpoint
        if not category:
            category = fetch_static_type(num)

        # parse delays
        live = item.get("live", {}) or {}
        arr_delay_raw = live.get("arrivalDelayDisplay") or live.get("arrivalDelay") or ""
        dep_delay_raw = live.get("departureDelayDisplay") or live.get("departureDelay") or ""
        # prefer departure delay for departures
        delay_min = parse_delay_string(dep_delay_raw if dep_delay_raw else arr_delay_raw)

        # parse ETA - expectedDeparture or expectedArrival
        eta_raw = live.get("expectedDeparture") or live.get("expectedArrival") or item.get("schedule", {}).get("departure") or item.get("schedule", {}).get("arrival")
        eta_min = parse_time_to_eta_minutes(eta_raw)

        out.append({
            "number": num,
            "name": name,
            "category": category.lower() if isinstance(category, str) else "other",
            "delay": int(delay_min),
            "eta": int(eta_min)
        })

    return out

# simple precedence scoring example (keeps your top-3 override + threshold)
TOP_SET = {"rajdhani", "shatabdi", "vande bharat", "vandebharat", "vbd"}

PRIORITY_WEIGHTS = {
    "rajdhani": 10, "shatabdi": 10, "vande bharat": 10,
    "superfast": 7, "mail/express": 6, "express": 6, "mails":6,
    "local": 3, "emu": 3, "memu": 3, "demu": 3,
    "passenger": 2, "special": 2, "other": 1
}

def ml_style_score(rec, threshold):
    cat = rec.get("category","other")
    priority = PRIORITY_WEIGHTS.get(cat, 1)
    delay = rec.get("delay",0)
    eta = rec.get("eta",99)
    eta_factor = max(0, 30 - eta)
    delay_boost = delay * 1.05 + (delay ** 1.02)
    score = (priority * 3.0) + (delay * 0.8) + eta_factor + (delay_boost * 0.25)
    return score

def compute_order(trains, threshold):
    # top group (must go first always)
    top_group = [t for t in trains if t["category"] in TOP_SET]
    # sort top_group by delay desc (per your Q3)
    top_group = sorted(top_group, key=lambda x: x["delay"], reverse=True)

    # threshold group (delay >= threshold)
    remaining = [t for t in trains if t not in top_group]
    thresh_group = [t for t in remaining if t["delay"] >= threshold]
    thresh_group = sorted(thresh_group, key=lambda x: x["delay"], reverse=True)

    # rest by ml-style score
    rest = [t for t in remaining if t not in thresh_group]
    rest = sorted(rest, key=lambda x: ml_style_score(x, threshold), reverse=True)

    return top_group + thresh_group + rest

def pretty_print_list(trains):
    print("\nFound trains:")
    for idx, t in enumerate(trains,1):
        cat = t["category"].title()
        print(f"[{idx}] {t['number']}  {t['name'][:28]:28}  {cat:12}  Delay:{t['delay']:3}m  ETA:{t['eta']:3}m")
    print()

# -------------------------
# run (example: NDLS)
# -------------------------
if __name__ == "__main__":
    st = input("Station code: ").strip().upper()
    data = fetch_station_trains_fix(st, hours=2)
    if not data:
        print("No trains or API returned empty.")
    else:
        pretty_print_list(data)
        thr = input("Enter threshold (minutes) or press Enter for default 60: ").strip()
        thr_val = int(thr) if thr.isdigit() else 60
        final = compute_order(data, thr_val)
        print("\n--- Recommended order ---")
        for pos, t in enumerate(final,1):
            reason = ("Top-priority" if t in final[:len([x for x in data if x['category'] in TOP_SET])] else
                      ("Delay>=threshold" if t["delay"]>=thr_val else "Score-based"))
            print(f"{pos}. {t['number']} {t['name'][:28]:28} | {t['category'].title():12} | Delay:{t['delay']:3}m | ETA:{t['eta']:3}m  -> {reason}")
