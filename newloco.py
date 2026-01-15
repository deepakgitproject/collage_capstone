import requests

# ============================================================
# TRAIN PRIORITY SCORE
# ============================================================
priority_score = {
    "rajdhani": 6, "shatabdi": 6, "duronto": 6,
    "superfast": 5,
    "express": 4, "mail": 4,
    "passenger": 3,
    "local": 2, "emu": 2, "memu": 2,
    "freight": 1, "goods": 1
}

# ============================================================
# FETCH TRAINS AT A STATION (LIVE)
# ============================================================
def fetch_station_trains(station_code):
    url = f"https://railradar.in/api/v1/stations/{station_code}/live?hours=2"
    try:
        r = requests.get(url, timeout=10)
        r.raise_for_status()
        data = r.json()

        if not data.get("success"):
            print("❌ API error.")
            return []

        trains = data["data"].get("trains", [])
        train_list = []

        for t in trains:
            train_info = t.get("train", {})
            live = t.get("live", {})

            train_list.append({
                "number": train_info.get("number"),
                "name": train_info.get("name"),
                "type": train_info.get("type", "unknown").lower(),
                "exp_arrival": live.get("expectedArrival", "N/A"),
                "delay_arr": live.get("arrivalDelayDisplay", "N/A"),
                "exp_dept": live.get("expectedDeparture", "N/A"),
                "delay_dept": live.get("departureDelayDisplay", "N/A")
            })

        return train_list

    except Exception as e:
        print("Error fetching station trains:", e)
        return []


# ============================================================
# GET LIVE DELAY FOR A TRAIN
# ============================================================
def get_live_delay(train_number):
    try:
        url = f"https://railradar.in/api/v1/trains/{train_number}?dataType=live&journeyDate=2025-11-17"
        r = requests.get(url, timeout=10)
        r.raise_for_status()
        data = r.json()

        live = data.get("liveData", {})
        delay = live.get("overallDelayMinutes", 0)
        return delay

    except:
        return 0


# ============================================================
# GET ETA TO NEXT STATION (LIVE-MAP)
# ============================================================
def get_eta_next(train_number):
    try:
        url = "https://railradar.in/api/v1/trains/live-map"
        r = requests.get(url, timeout=10)
        r.raise_for_status()

        for t in r.json():
            if str(t.get("train_number")) == str(train_number):
                return t.get("next_arrival_minutes", 5)

        return 5
    except:
        return 5


# ============================================================
# PRECEDENCE ENGINE
# ============================================================
def precedence_decision(A, B):
    pA = priority_score.get(A["type"], 0)
    pB = priority_score.get(B["type"], 0)

    # RULE 1 — PRIORITY
    if pA != pB:
        winner = A if pA > pB else B
        loser = B if pA > pB else A
        return winner, loser, f"{winner['number']} is higher priority ({winner['type']})"

    # RULE 2 — DELAY
    if A["delay"] != B["delay"]:
        winner = A if A["delay"] > B["delay"] else B
        loser = B if A["delay"] > B["delay"] else A
        return winner, loser, "More delayed train gets priority"

    # RULE 3 — ETA
    winner = A if A["eta"] < B["eta"] else B
    loser = B if A["eta"] < B["eta"] else A
    return winner, loser, "Earlier arriving train should go first"


# ============================================================
# MAIN PROGRAM
# ============================================================
print("\n========== TRAIN PRECEDENCE (STATION MODE) ==========")

station = input("Enter Station Code: ").upper().strip()

station_trains = fetch_station_trains(station)

if not station_trains:
    print("No trains found.")
    exit()

# PRINT LIST
print("\n📍 Live Trains at Station", station)
print("------------------------------------------------------")
for i, t in enumerate(station_trains, start=1):
    print(f"[{i}] {t['number']}  {t['name']}  ({t['type']})  Arr:{t['exp_arrival']}  Dep:{t['exp_dept']}  Delay:{t['delay_arr']}")
print("------------------------------------------------------")

# USER SELECT TRAIN INDEX
A_i = int(input("Choose Train A (index): ")) - 1
B_i = int(input("Choose Train B (index): ")) - 1

trainA = station_trains[A_i]
trainB = station_trains[B_i]

# FETCH LIVE DELAY & ETA
trainA["delay"] = get_live_delay(trainA["number"])
trainB["delay"] = get_live_delay(trainB["number"])

trainA["eta"] = get_eta_next(trainA["number"])
trainB["eta"] = get_eta_next(trainB["number"])

# FINAL DECISION
winner, loser, reason = precedence_decision(trainA, trainB)

print("\n================= 🟢 PRECEDENCE DECISION =================")
print(f"🚆 Train {winner['number']} goes FIRST")
print(f"🚦 Train {loser['number']} will WAIT for 2–3 minutes")
print(f"📌 Reason: {reason}")
print("==========================================================")
