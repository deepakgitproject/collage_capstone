priority_score = {
    "Rajdhani": 6,
    "Shatabdi": 6,
    "Duronto": 6,
    "SuperFast": 5,
    "Express": 4,
    "Mail": 4,
    "Passenger": 3,
    "Local": 2,
    "EMU": 2,
    "MEMU": 2,
    "Freight": 1,
    "Goods": 1
}

def precedence_decision(A, B):
    # 1. Priority comparison
    pA = priority_score.get(A["type"], 0)
    pB = priority_score.get(B["type"], 0)
    
    if pA != pB:
        if pA > pB:
            winner = A
            loser = B
        else:
            winner = B
            loser = A
        return {
            "go_first": winner["number"],
            "wait_train": loser["number"],
            "wait_time_min": 3,
            "reason": f"{winner['number']} is higher priority ({winner['type']})"
        }
    
    # 2. Delay-based precedence
    if A["delay"] != B["delay"]:
        if A["delay"] > B["delay"]:
            return {
                "go_first": A["number"],
                "wait_train": B["number"],
                "wait_time_min": 2,
                "reason": "More delayed train gets precedence"
            }
        else:
            return {
                "go_first": B["number"],
                "wait_train": A["number"],
                "wait_time_min": 2,
                "reason": "More delayed train gets precedence"
            }
    
    # 3. ETA comparison
    if A["eta_next_min"] < B["eta_next_min"]:
        return {
            "go_first": A["number"],
            "wait_train": B["number"],
            "wait_time_min": 1,
            "reason": "Train arriving sooner should clear first"
        }
    else:
        return {
            "go_first": B["number"],
            "wait_train": A["number"],
            "wait_time_min": 1,
            "reason": "Train arriving sooner should clear first"
        }
