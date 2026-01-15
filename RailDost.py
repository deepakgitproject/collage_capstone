import requests

def get_train_status(train_number):
    url = "https://railradar.in/api/v1/trains/live-map"
    
    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        data = response.json()

        if not data.get("success"):
            print("API returned an unsuccessful response.")
            return

        trains = data.get("data", [])
        for train in trains:
            if train.get("train_number") == str(train_number):
                print(f"🚆 Train Number: {train['train_number']}")
                print(f"📛 Train Name: {train['train_name']}")
                print(f"🏁 Current Station: {train.get('current_station_name', 'N/A')} ({train.get('current_station', 'N/A')})")
                print(f"➡️ Next Station: {train.get('next_station_name', 'N/A')} ({train.get('next_station', 'N/A')})")
                print(f"📅 Current Day: {train.get('current_day', 'N/A')}")
                print(f"🕒 Minutes Since Departure: {train.get('mins_since_dep', 'N/A')}")
                print(f"📍 Location: ({train.get('current_lat')}, {train.get('current_lng', train.get('current_Ing'))})")
                if 'delay' in train and train['delay'] is not None:
                    print(f"⏱️ Current Live Delay: {train['delay']} mins")
                else:
                    print("⏱️ Live delay data not provided by API (average delay shown below).")
                return
        
        print(f"No live data found for train number {train_number}.")
    
    except requests.exceptions.RequestException as e:
        print("Error fetching train data:", e)

def get_average_delay(train_number):
    url = f"https://railradar.in/api/v1/trains/{train_number}/average-delay"
    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        data = response.json()

        if not data.get("success"):
            print("API returned an unsuccessful response for average delay.")
            return

        avg_delay_data = data.get("data", {})
        train_info = avg_delay_data.get("train", {})
        station_delays = avg_delay_data.get("stationDelays", [])

        train_num = train_info.get("train_number", "N/A")
        train_name = train_info.get("train_name", "N/A")

        print("\n" + "="*50)
        print(f"⏱️  Average Delay Information for Train {train_num} - {train_name}")
        print("="*50)

        if not station_delays:
            print("⏱️ Average delay information not available.")
            return

        header = f"{'Station':<30} {'Avg Arrival Delay (mins)':>22} {'Avg Departure Delay (mins)':>26}"
        print(header)
        print("-"*len(header))

        total_arrival_delay = 0
        total_departure_delay = 0
        count = 0

        for station in station_delays:
            # Replace "N/A" station names by reading from nested dictionary if available
            station_name = station.get("station_name", "N/A")
            if station_name == "N/A":
                nested_station = station.get("station", {})
                station_name = nested_station.get("name", "N/A")
            avg_arrival = station.get("averageArrivalDelayMinutes", 0)
            avg_departure = station.get("averageDepartureDelayMinutes", 0)
            print(f"{station_name:<30} {avg_arrival:>22} {avg_departure:>26}")
            total_arrival_delay += avg_arrival
            total_departure_delay += avg_departure
            count += 1

        overall_avg_delay = (total_arrival_delay + total_departure_delay) / (2 * count) if count > 0 else None

        print("-"*len(header))
        if overall_avg_delay is not None:
            print(f"{'Overall Average Delay':<30} {overall_avg_delay:>48.2f} mins")
        else:
            print("⏱️ Overall average delay information not available.")

        print("="*50)

    except requests.exceptions.RequestException as e:
        print("Error fetching average delay data:", e)

def get_trains_between(from_station, to_station):
    from_station = from_station.strip().upper()
    to_station = to_station.strip().upper()
    url = f"https://railradar.in/api/v1/trains/between?from={from_station.lower()}&to={to_station.lower()}"
    try:
        response = requests.get(url, timeout=10)
        if response.status_code == 404:
            print(f"No data found for trains between {from_station} and {to_station} (404 Not Found).")
            return
        response.raise_for_status()
        data = response.json()

        if not data.get("success"):
            print("API returned an unsuccessful response for trains between stations.")
            return

        # Access trains list from nested structure
        trains = []
        data_content = data.get("data", {})
        if isinstance(data_content, dict):
            trains = data_content.get("trains", [])
        elif isinstance(data_content, list):
            trains = data_content
        else:
            trains = []

        if not trains:
            print(f"No trains found between {from_station} and {to_station}.")
            return

        print("\n" + "="*80)
        print(f"🚆 Trains between {from_station} and {to_station}")
        print("="*80)
        header = f"{'Train Number':<15} {'Name':<30} {'Type':<10} {'Duration':<10} {'Distance':<10} {'Avg Speed':<10}"
        print(header)
        print("-"*len(header))

        for train in trains:
            train_number = train.get("train_number", "N/A")
            train_name = train.get("train_name", "N/A")
            train_type = train.get("train_type", "N/A")
            duration = train.get("duration", "N/A")
            distance = train.get("distance", "N/A")
            avg_speed = train.get("average_speed", "N/A")
            print(f"{train_number:<15} {train_name:<30} {train_type:<10} {duration:<10} {distance:<10} {avg_speed:<10}")

        print("="*80)

    except requests.exceptions.RequestException as e:
        print("Error fetching trains between stations:", e)

def optimize_train_delay(train_number, from_station, to_station):
    print("\n" + "="*80)
    print(f"🔍 Operational Delay Optimization for Train {train_number} between {from_station} and {to_station}")
    print("="*80)
    # Fetch average delay data for the train
    url_delay = f"https://railradar.in/api/v1/trains/{train_number}/average-delay"
    try:
        response_delay = requests.get(url_delay, timeout=10)
        response_delay.raise_for_status()
        data_delay = response_delay.json()

        if not data_delay.get("success"):
            print("API returned an unsuccessful response for average delay during optimization.")
            return

        avg_delay_data = data_delay.get("data", {})
        station_delays = avg_delay_data.get("stationDelays", [])

        if not station_delays:
            print("No average delay data available for optimization.")
            return

        # Prepare list of stations with delays
        stations_info = []
        for station in station_delays:
            station_name = station.get("station_name", "N/A")
            if station_name == "N/A":
                nested_station = station.get("station", {})
                station_name = nested_station.get("name", "N/A")
            avg_arrival = station.get("averageArrivalDelayMinutes", 0) or 0
            avg_departure = station.get("averageDepartureDelayMinutes", 0) or 0
            stations_info.append({
                "name": station_name,
                "avg_arrival": avg_arrival,
                "avg_departure": avg_departure
            })

        # 1. Identify most delay-prone stations (highest avg departure delay)
        sorted_by_departure_delay = sorted(stations_info, key=lambda x: x["avg_departure"], reverse=True)
        most_delay_prone = sorted_by_departure_delay[:3]  # top 3 stations

        print("\n🚩 Most Delay-Prone Stations (by average departure delay):")
        for station in most_delay_prone:
            print(f"- {station['name']}: {station['avg_departure']} mins avg departure delay")

        # 2. Determine route sections where delay increases significantly
        print("\n🔎 Sections with Significant Increase in Delay:")
        significant_increase_threshold = 2  # minutes
        for i in range(1, len(stations_info)):
            prev_station = stations_info[i-1]
            curr_station = stations_info[i]
            # Calculate delay increase from previous departure to current arrival
            delay_increase = curr_station["avg_arrival"] - prev_station["avg_departure"]
            if delay_increase >= significant_increase_threshold:
                print(f"- Between {prev_station['name']} and {curr_station['name']}: delay increases by {delay_increase:.2f} mins")

        # 3. Operational recommendations
        print("\n💡 Operational Recommendations for Loco Pilot:")
        for station in most_delay_prone:
            # Suggest reducing dwell time proportional to average departure delay if delay > 1 min
            delay = station["avg_departure"]
            if delay > 1:
                reduce_time = min(3, max(1, int(delay)))  # reduce between 1 to 3 mins
                print(f"- Reduce dwell time at {station['name']} by {reduce_time} minute{'s' if reduce_time > 1 else ''} to recover average delay.")

        # Suggest departing earlier at stations where arrival delay is high but departure delay is low (to offset schedule lag)
        for station in stations_info:
            arrival = station["avg_arrival"]
            departure = station["avg_departure"]
            if arrival > 1 and departure <= 1:
                depart_early = min(2, int(arrival))
                print(f"- Depart {depart_early} minute{'s' if depart_early > 1 else ''} earlier at {station['name']} to offset schedule lag.")

        # Suggest pre-departure checks at stations where delay increases sharply in next section
        for i in range(1, len(stations_info)):
            prev_station = stations_info[i-1]
            curr_station = stations_info[i]
            delay_diff = curr_station["avg_arrival"] - prev_station["avg_departure"]
            if delay_diff >= significant_increase_threshold:
                print(f"- Perform thorough pre-departure checks at {prev_station['name']} to minimize delay increase on route to {curr_station['name']}.")

    except requests.exceptions.RequestException as e:
        print("Error fetching average delay data for optimization:", e)
        return


# New function: analyze_station_conditions
def analyze_station_conditions(station_code, to_station=None, hours=8):
    """
    Analyze live station data for congestion and suggest operational actions.
    If congestion is high and to_station is provided, check alternate routes.
    """
    station_code = station_code.strip().upper()
    if to_station:
        to_station = to_station.strip().upper()
    url = f"https://railradar.in/api/v1/stations/{station_code}/live?hours={hours}"
    if to_station:
        url += f"&toStationCode={to_station}"
    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        data = response.json()

        if not data.get("success"):
            print("API returned an unsuccessful response for live station data.")
            return

        # Access trains list properly from nested data
        trains = []
        data_content = data.get("data", {})
        if isinstance(data_content, dict):
            trains = data_content.get("trains", [])
        elif isinstance(data_content, list):
            trains = data_content
        else:
            trains = []

        if not trains:
            print(f"No live train data found for station {station_code}.")
            return

        # Ensure trains is a list, not a string or other type
        if not isinstance(trains, list):
            print(f"Unexpected data format for trains at station {station_code}.")
            return

        total_delay = 0
        delay_count = 0
        delays = []
        for train in trains:
            delay = train.get("delay")
            # Sometimes delay can be None or not present
            if delay is not None:
                try:
                    delay_val = float(delay)
                    delays.append(delay_val)
                    total_delay += delay_val
                    delay_count += 1
                except Exception:
                    continue

        avg_delay = (total_delay / delay_count) if delay_count > 0 else 0
        max_delay = max(delays) if delays else 0
        min_delay = min(delays) if delays else 0

        # Congestion classification based on average delay
        if avg_delay < 5:
            congestion = "Lightly Congested"
            action = "Maintain current speed and schedule."
        elif avg_delay < 15:
            congestion = "Moderately Congested"
            action = "Monitor delays, consider minor speed-ups where safe."
        else:
            congestion = "Heavily Congested"
            action = "Consider slowing down, holding, or rerouting if possible."

        print("\n" + "="*60)
        print(f"📍 Live Station Condition Analysis for {station_code}")
        print("="*60)
        print(f"Number of live trains analyzed: {delay_count}")
        print(f"Average Delay: {avg_delay:.2f} mins")
        print(f"Min Delay: {min_delay:.2f} mins, Max Delay: {max_delay:.2f} mins")
        print(f"🚦 Congestion Status: {congestion}")
        print(f"💡 Suggested Operational Action: {action}")

        # If heavily congested and to_station is provided, check alternate routes
        if congestion == "Heavily Congested" and to_station:
            print("\n🔀 Checking alternate routes due to heavy congestion...")
            get_trains_between(station_code, to_station)

        print("="*60)

    except requests.exceptions.RequestException as e:
        print("Error fetching live station data:", e)

# Example usage
train_no = input("Enter Train Number: ")
get_train_status(train_no)
get_average_delay(train_no)
from_station = input("Enter From Station Code: ")
to_station = input("Enter To Station Code: ")
get_trains_between(from_station, to_station)
optimize_train_delay(train_no, from_station, to_station)

# Analyze station conditions
station_to_analyze = input("Enter Station Code to Analyze: ")
destination_station = input("Enter Destination Station Code (optional): ")
analyze_station_conditions(station_to_analyze, destination_station or None)