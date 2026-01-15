import streamlit as st
import heapq
import random
from collections import defaultdict
import matplotlib
matplotlib.use("Agg")                # set non-GUI backend early
import matplotlib.pyplot as plt
import matplotlib.patches as patches

# --- Models & simulator (same logic as discussed) ---
class Segment:
    def __init__(self, id, length_m, speed_limit_mps=20):
        self.id = id
        self.length = length_m
        self.speed = speed_limit_mps
        self.occupied_until = 0.0

class Train:
    def __init__(self, tid, route, depart_time, max_speed=20, priority=1, dwell=30.0):
        self.tid = tid
        self.route = route[:]
        self.depart_time = depart_time
        self.max_speed = max_speed
        self.priority = priority
        self.dwell = dwell
        # runtime
        self.pos_idx = -1
        self.time = depart_time
        self.delay = 0.0
        self.finished = False
        # for visualization: list of (segment, enter_time, exit_time)
        self.vis = []

class EventQueue:
    def __init__(self):
        self.q = []
    def push(self, time, handler, *args):
        heapq.heappush(self.q, (time, handler, args))
    def pop(self):
        if not self.q: return None
        return heapq.heappop(self.q)
    def empty(self): return len(self.q) == 0

class Simulator:
    def __init__(self, segments, trains, headway_s=30.0):
        self.segments = {s.id: s for s in segments}
        self.trains = {t.tid: t for t in trains}
        self.eventq = EventQueue()
        self.headway = headway_s
        self.metrics = {"total_delay":0.0, "count":0}
    def schedule(self):
        for t in self.trains.values():
            self.eventq.push(t.depart_time, self.handle_departure, t.tid)
        while not self.eventq.empty():
            time, handler, args = self.eventq.pop()
            handler(time, *args)
    def handle_departure(self, time, tid):
        t = self.trains[tid]
        t.time = time
        self.try_enter_next_segment(time, t)
    def try_enter_next_segment(self, time, train):
        train.pos_idx += 1
        if train.pos_idx >= len(train.route):
            train.finished = True
            self.metrics["total_delay"] += train.delay
            self.metrics["count"] += 1
            return
        segid = train.route[train.pos_idx]
        seg = self.segments[segid]
        speed = min(seg.speed, train.max_speed)
        travel_time = seg.length / speed
        available = max(seg.occupied_until, time)
        if available > time:
            wait = available - time + self.headway
            train.delay += wait
            new_time = time + wait
            self.eventq.push(new_time, self.try_enter_next_segment, train)
            return
        seg.occupied_until = time + travel_time
        enter_time = time
        exit_time = time + travel_time
        train.vis.append((segid, enter_time, exit_time))
        # schedule exit + dwell (if station) - for simplicity apply dwell at every segment end
        self.eventq.push(exit_time + train.dwell, self.handle_exit_segment, train.tid, segid)
        train.time = time
    def handle_exit_segment(self, time, tid, segid):
        train = self.trains[tid]
        self.try_enter_next_segment(time, train)

# --- Utility functions for the app: build network, generate trains, run sim, plot gantt ---
def build_simple_line(n_segments=5, seg_len=1000, speed=20):
    segments = []
    for i in range(n_segments):
        segments.append(Segment(f"S{i}", length_m=seg_len, speed_limit_mps=speed))
    return segments

def generate_trains(n_trains=8, n_segments=5, spacing_s=120.0, jitter=0.0, dwell=30.0):
    trains = []
    for i in range(n_trains):
        route = [f"S{j}" for j in range(n_segments)]
        depart = i * spacing_s + (random.uniform(-jitter, jitter) if jitter>0 else 0.0)
        trains.append(Train(f"T{i}", route, depart_time=max(0, depart), max_speed=20, dwell=dwell))
    return trains

def run_and_collect(segments, trains, headway):
    sim = Simulator(segments, trains, headway_s=headway)
    sim.schedule()
    return sim

def plot_gantt(sim, title=None):
    # Each train's vis holds tuples (segment, enter, exit)
    fig, ax = plt.subplots(figsize=(10, max(3, len(sim.trains)*0.4)))
    yticks = []
    ylabels = []
    trains_sorted = sorted(sim.trains.values(), key=lambda t: t.tid)
    for idx, train in enumerate(trains_sorted):
        y = idx
        yticks.append(y)
        ylabels.append(train.tid)
        for segid, ent, ex in train.vis:
            rect = patches.Rectangle((ent, y-0.3), ex-ent, 0.6, alpha=0.8)
            ax.add_patch(rect)
            ax.text(ent + (ex-ent)/2, y, segid, ha='center', va='center', fontsize=8)
    ax.set_yticks(yticks)
    ax.set_yticklabels(ylabels)
    ax.set_xlabel("Time (s)")
    ax.set_title(title or "Train timeline (segments occupancy)")
    ax.grid(True, linestyle='--', linewidth=0.4)
    plt.tight_layout()
    return fig

# --- Streamlit UI ---
st.title("Mini Train Traffic Simulator — Streamlit demo")

st.sidebar.header("Scenario parameters")
n_segments = st.sidebar.slider("Number of segments", 2, 12, 6)
seg_len = st.sidebar.slider("Segment length (m)", 200, 3000, 1200, step=100)
n_trains = st.sidebar.slider("Number of trains", 1, 30, 10)
spacing = st.sidebar.slider("Base departure spacing (s)", 10, 600, 120)
jitter = st.sidebar.slider("Departure jitter (s)", 0, 300, 30)
headway = st.sidebar.slider("Headway buffer (s)", 0, 300, 30)
dwell = st.sidebar.slider("Dwell per segment (s)", 0, 300, 30)
seed = st.sidebar.number_input("Random seed", value=1, step=1)

# add a visible startup message so you can confirm app loaded
st.write("Hitachi mini-train app loaded (debug mode). If you see a blank page, check the terminal for errors.")
st.set_page_config(layout="wide")

if st.sidebar.button("Run simulation"):
    try:
        random.seed(seed)
        segments = build_simple_line(n_segments=n_segments, seg_len=seg_len, speed=20)
        trains = generate_trains(n_trains=n_trains, n_segments=n_segments, spacing_s=spacing, jitter=jitter, dwell=dwell)
        sim = run_and_collect(segments, trains, headway=headway)
        avg_delay = sim.metrics["total_delay"] / max(1, sim.metrics["count"])
        st.metric("Average delay (s)", f"{avg_delay:.1f}")
        st.metric("Trains finished", f"{sim.metrics['count']}")
        fig = plot_gantt(sim, title=f"Timeline: {n_trains} trains, headway {headway}s, dw {dwell}s")
        st.pyplot(fig)
        st.write("Per-train delays:")
        for t in sorted(sim.trains.values(), key=lambda x: x.tid):
            st.write(f"{t.tid}: total delay={t.delay:.1f}s, segments traversed={len(t.vis)}")
    except Exception as e:
        st.error("Simulation failed — see traceback below.")
        st.exception(e)
        import traceback
        st.text(traceback.format_exc())
else:
    st.info("Adjust parameters in the sidebar and click 'Run simulation' to generate a timeline and metrics.")

