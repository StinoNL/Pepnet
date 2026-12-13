"""
PepNet v3.0 – The Overachiever Challenge 🎄
A Christmas game for Pepijn (Pep). Five epochs, five different mini-games.
Pep needs to hit the threshold to open his present; the rest of the family
plays along on a shared live leaderboard.

Run:  pip install streamlit
      streamlit run pepnet_gift.py
"""
import math
import random
import threading
import time

import streamlit as st

# ----------------------------- CONFIG ---------------------------------------
PEP_NAMES = {"pep", "pepijn"}   # names that count as Pep (case-insensitive)
PASS_SCORE = 70          # average score (0-100) needed to unlock
UNLOCK_MESSAGE = "You may now open your present! 🎁"   # keep it vague, no spoilers

LEVELS = [
    dict(key="detect", name="Epoch 1 · Object Detection", icon="📦",
         intro="You are the model. Click every 📦 box in the image. Watch out for the lookalikes "
               "(those are called *hard negatives*, Pep, you'd know). You have 18 seconds once you press Go."),
    dict(key="bbox", name="Epoch 2 · Bounding Boxes", icon="🔲",
         intro="The labelling team quit, so you're annotating yourself. Draw a tight bounding box around "
               "each cardboard box using the sliders. Box 1 is on a moving conveyor (motion blur). "
               "Box 2 is partly hidden behind a forklift: annotation guidelines say you box the **full** object, "
               "including the hidden part. Scored on IoU."),
    dict(key="classify", name="Epoch 3 · Binary Classification (sort of)", icon="🧠",
         intro="You speak two languages fluently: Machine Learning and Running. Nobody else at the table does. "
               "For each term, classify it: 🏃 Running, 🤖 ML, or 🤝 Both."),
    dict(key="golf", name="Epoch 4 · Hyperparameter Tuning (Golf)", icon="⛳",
         intro="Santa heard you want your own golf gear. Prove you deserve it. Tune two hyperparameters, "
               "**launch angle** and **power**, to land the ball on the pin. Mind the wind. "
               "You get 3 shots; your best one counts."),
    dict(key="ultra", name="Epoch 5 · Ultra Pacing Optimiser", icon="🏃",
         intro="100 km, five 20 km segments, one tank of energy. Pick your pace per segment. "
               "Go too fast and you bonk, and a bonk means a 13 min/km death shuffle to the finish. "
               "Hills cost extra energy. Fast but not stupid, Pep. Fast but not stupid."),
]

# ----------------------------- STYLE ----------------------------------------
st.set_page_config(page_title="PepNet v2.0", page_icon="📦", layout="centered")
st.markdown("""
<style>
.st-key-grid button { font-size: 1.7rem !important; padding: 0.1rem 0 !important; width: 100%; min-height: 3rem; }
.st-key-grid div[data-testid="stHorizontalBlock"] { flex-wrap: nowrap !important; gap: 0.3rem !important; }
.st-key-grid div[data-testid="stColumn"] { min-width: 0 !important; flex: 1 1 0 !important; }
.st-key-classify button { font-size: 1.3rem !important; min-height: 3.2rem; width: 100%; }
.res-grid { display: grid; gap: 4px; margin: 0.5rem 0 1rem 0; }
.res-cell { font-size: 1.6rem; text-align: center; border-radius: 8px; padding: 4px 0; border: 3px solid transparent; }
.tp { border-color: #2e9e4f; background: rgba(46,158,79,0.15); }
.fp { border-color: #d23c3c; background: rgba(210,60,60,0.15); }
.fn { border-color: #f0a020; border-style: dashed; }
.term { font-size: 2.4rem; font-weight: 700; text-align: center; margin: 1rem 0; }
.st-key-grid button p, .st-key-classify button p { font-size: inherit !important; }
.st-key-grid div[data-testid="stColumn"] { width: auto !important; }
@media (max-width: 640px) {
  .block-container, [data-testid="stMainBlockContainer"] { padding: 1.2rem 0.6rem 3rem 0.6rem !important; }
  h1 { font-size: 1.8rem !important; }
  .st-key-grid button { font-size: 1.3rem !important; min-height: 2.7rem; }
  .st-key-grid div[data-testid="stHorizontalBlock"] { gap: 0.15rem !important; }
  .res-cell { font-size: 1.2rem; }
  .term { font-size: 2rem; }
}
</style>
""", unsafe_allow_html=True)

# ----------------------------- STATE ----------------------------------------
def reset_game():
    st.session_state.phase = "intro"
    st.session_state.level = 0
    st.session_state.results = []
    st.session_state.lv = {}
    st.session_state.setdefault("player", "")

if "phase" not in st.session_state:
    reset_game()
ss = st.session_state


def is_pep(name):
    return name.strip().lower() in PEP_NAMES


# ----------------------------- SHARED LEADERBOARD ---------------------------
# Lives in server memory and is shared by everyone who opens the app.
# It resets when the app restarts (e.g. after a redeploy or a long sleep).
EPOCH_ICONS = ["📦", "🔲", "🧠", "⛳", "🏃"]


@st.cache_resource
def leaderboard():
    return {"lock": threading.Lock(), "entries": {}}


def record_score(name, results):
    lb = leaderboard()
    final = round(sum(r["score"] for r in results) / len(results), 1)
    key = name.strip().lower()
    with lb["lock"]:
        prev = lb["entries"].get(key)
        attempts = (prev["attempts"] if prev else 0) + 1
        if prev is None or final > prev["final"]:
            lb["entries"][key] = dict(name=name.strip(), final=final, attempts=attempts,
                                      scores=[r["score"] for r in results])
        else:
            prev["attempts"] = attempts


def pep_best():
    entries = leaderboard()["entries"]
    scores = [e["final"] for k, e in entries.items() if k in PEP_NAMES]
    return max(scores) if scores else None


def render_leaderboard():
    entries = sorted(leaderboard()["entries"].values(), key=lambda e: -e["final"])
    if not entries:
        st.caption("No scores yet. Be the first!")
        return
    medals = ["🥇", "🥈", "🥉"]
    rows = []
    for i, e in enumerate(entries):
        row = {"#": medals[i] if i < 3 else str(i + 1),
               "Name": e["name"] + (" 🎁" if is_pep(e["name"]) else ""),
               "Score": e["final"]}
        for icon, s in zip(EPOCH_ICONS, e["scores"]):
            row[icon] = round(s)
        row["Tries"] = e["attempts"]
        rows.append(row)
    st.dataframe(rows, hide_index=True)
    # Per-epoch bragging rights
    flex = []
    for i, icon in enumerate(EPOCH_ICONS):
        best = max(entries, key=lambda e: e["scores"][i])
        flex.append(f"{icon} {best['name']}")
    st.caption("Best per epoch: " + " · ".join(flex))


@st.fragment(run_every=5)
def live_leaderboard():
    render_leaderboard()


def finish_level(score, roast, details_md="", details_html=""):
    score = round(max(0.0, min(100.0, score)), 1)
    ss.results.append(dict(name=LEVELS[ss.level]["name"], score=score, roast=roast,
                           details_md=details_md, details_html=details_html))
    ss.phase = "level_result"


def go(phase):
    ss.phase = phase


# ============================================================================
# EPOCH 1 · OBJECT DETECTION
# ============================================================================
DET_TARGET, DET_GRID, DET_N, DET_SECONDS = "📦", 6, 8, 18
DET_DISTRACTORS = ["🎁", "🗃️", "🧳", "📫", "🧰", "🍫", "🗄️"]


def detect_start():
    size = DET_GRID * DET_GRID
    targets = set(random.sample(range(size), DET_N))
    ss.lv = dict(grid=[DET_TARGET if i in targets else random.choice(DET_DISTRACTORS) for i in range(size)],
                 targets=targets, selected=set(), start=time.time())


def detect_toggle(i):
    sel = ss.lv["selected"]
    sel.remove(i) if i in sel else sel.add(i)


def detect_submit():
    lv = ss.lv
    elapsed = time.time() - lv["start"]
    sel, tg = lv["selected"], lv["targets"]
    tp, fp, fn = len(sel & tg), len(sel - tg), len(tg - sel)
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * p * r / (p + r) if p + r else 0.0
    slow = elapsed > DET_SECONDS
    factor = 1.0 if not slow else max(0.5, 1 - 0.04 * (elapsed - DET_SECONDS))
    if f1 == 1 and not slow:
        roast = "Perfect. Annoyingly perfect. Leave some bread for the rest of us."
    elif p < 0.75:
        roast = "Loads of false positives. You see boxes everywhere, the way you see running routes everywhere."
    elif r < 0.75:
        roast = "Low recall: you missed a bunch. Too busy thinking about your golf swing?"
    elif slow:
        roast = "Accurate but slow. That pace is fine at km 80 of an ultra, not here."
    else:
        roast = "Decent. Not brilliant. Just decent. Like your 5K PR."
    cells = []
    for i, e in enumerate(lv["grid"]):
        cls = "tp" if i in sel and i in tg else "fp" if i in sel else "fn" if i in tg else ""
        cells.append(f'<div class="res-cell {cls}">{e}</div>')
    html = (f'<div class="res-grid" style="grid-template-columns: repeat({DET_GRID}, 1fr);">'
            + "".join(cells) + "</div>")
    md = (f"**Precision** {p:.0%} · **Recall** {r:.0%} · **F1** {f1:.2f} · **Time** {elapsed:.1f}s "
          f"(limit {DET_SECONDS}s)  \n🟩 correct · 🟥 false positive · 🟧 dashed = missed")
    finish_level(f1 * factor * 100, roast, md, html)


def detect_play():
    lv = ss.lv
    st.markdown(f"### Find all: {DET_TARGET}  \nlimit {DET_SECONDS}s · selected: {len(lv['selected'])}")
    with st.container(key="grid"):
        for r in range(DET_GRID):
            cols = st.columns(DET_GRID)
            for c in range(DET_GRID):
                i = r * DET_GRID + c
                cols[c].button(lv["grid"][i], key=f"cell_{i}", on_click=detect_toggle, args=(i,),
                               type="primary" if i in lv["selected"] else "secondary")
    st.write("")
    st.button("✅ Submit predictions", type="primary", on_click=detect_submit)


# ============================================================================
# EPOCH 2 · BOUNDING BOXES (IoU)
# ============================================================================
W, H = 400, 300


def bbox_start():
    # Box 1: left half, motion-blurred. Box 2: right half, partly behind a forklift.
    w1, h1 = random.randint(70, 110), random.randint(55, 85)
    x1, y1 = random.randint(20, 190 - w1), random.randint(60, 270 - h1)
    w2, h2 = random.randint(70, 100), random.randint(60, 90)
    x2, y2 = random.randint(215, 380 - w2), random.randint(40, 270 - h2)
    fork_w = int(w2 * 0.4)  # forklift covers the right 40% of box 2
    ss.lv = dict(gt=[(x1, y1, x1 + w1, y1 + h1), (x2, y2, x2 + w2, y2 + h2)],
                 forklift=(x2 + w2 - fork_w, y2 - 15, fork_w + 25, h2 + 30),
                 step=0, ious=[])


def iou(a, b):
    ix = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union else 0.0


def cardboard(x0, y0, x1, y1, extra=""):
    w, h = x1 - x0, y1 - y0
    return (f'<g {extra}><rect x="{x0}" y="{y0}" width="{w}" height="{h}" fill="#b5835a" stroke="#7a5230" stroke-width="2"/>'
            f'<rect x="{x0 + w / 2 - 6}" y="{y0}" width="12" height="{h}" fill="#d9c7a0"/>'
            f'<rect x="{x0}" y="{y0 + h * 0.18}" width="{w}" height="2" fill="#7a5230" opacity="0.5"/></g>')


def scene_svg(pred=None, show_gt=False):
    lv = ss.lv
    (a, b) = lv["gt"]
    fx, fy, fw, fh = lv["forklift"]
    parts = [f'<svg viewBox="0 0 {W} {H}" width="100%" xmlns="http://www.w3.org/2000/svg">',
             '<defs><filter id="mb" x="-30%" y="-10%" width="160%" height="120%">'
             '<feGaussianBlur stdDeviation="7 1"/></filter></defs>',
             f'<rect width="{W}" height="{H}" fill="#cfd3d6"/>',
             f'<rect y="{H - 40}" width="{W}" height="40" fill="#9aa0a6"/>',
             '<rect x="10" y="40" width="185" height="8" fill="#555"/>',  # conveyor
             '<line x1="200" y1="0" x2="200" y2="300" stroke="#e8c547" stroke-width="4" stroke-dasharray="12 10"/>',
             cardboard(*a, extra='filter="url(#mb)"'),
             cardboard(*b),
             # forklift
             f'<rect x="{fx}" y="{fy}" width="{fw}" height="{fh}" rx="6" fill="#f2b705" stroke="#8a6a00" stroke-width="2"/>',
             f'<rect x="{fx + 8}" y="{fy + 8}" width="{fw - 16}" height="{fh * 0.35}" fill="#3c4a57" opacity="0.8"/>',
             f'<circle cx="{fx + 12}" cy="{fy + fh}" r="9" fill="#222"/><circle cx="{fx + fw - 12}" cy="{fy + fh}" r="9" fill="#222"/>',
             f'<text x="{fx + fw / 2}" y="{fy + fh * 0.75}" font-size="10" text-anchor="middle" fill="#3a2e00">FORKLIFT</text>']
    if show_gt:
        for g in (a, b):
            parts.append(f'<rect x="{g[0]}" y="{g[1]}" width="{g[2] - g[0]}" height="{g[3] - g[1]}" '
                         f'fill="none" stroke="#2e9e4f" stroke-width="2.5"/>')
    for p in (pred or []):
        parts.append(f'<rect x="{p[0]}" y="{p[1]}" width="{p[2] - p[0]}" height="{p[3] - p[1]}" '
                     f'fill="rgba(210,60,60,0.12)" stroke="#d23c3c" stroke-width="2" stroke-dasharray="6 4"/>')
    parts.append("</svg>")
    return "".join(parts)


def bbox_lock(pred):
    lv = ss.lv
    lv.setdefault("preds", []).append(pred)
    lv["ious"].append(iou(pred, lv["gt"][lv["step"]]))
    lv["step"] += 1
    if lv["step"] == 2:
        scores = [max(0.0, min(1.0, (v - 0.5) / 0.42)) * 100 for v in lv["ious"]]
        avg_iou = sum(lv["ious"]) / 2
        if avg_iou > 0.9:
            roast = "Pixel-perfect. The labelling team is relieved they quit."
        elif lv["ious"][1] < 0.7:
            roast = "Box 2: you only boxed what you could see. The guidelines said FULL object. Read the docs, Pep."
        elif avg_iou > 0.75:
            roast = "Solid annotations. A bit loose, like your form at km 90."
        else:
            roast = "Those boxes are about as tight as your schedule has room for golf. Which is to say: not."
        md = (f"**IoU box 1 (motion blur):** {lv['ious'][0]:.2f} · **IoU box 2 (occluded):** {lv['ious'][1]:.2f}  \n"
              "🟩 green = ground truth · 🟥 red dashed = your boxes")
        finish_level(sum(scores) / 2, roast, md, scene_svg(pred=lv["preds"], show_gt=True))


def bbox_play():
    lv = ss.lv
    step = lv["step"]
    label = ["Box 1 · on the conveyor (motion blur)", "Box 2 · behind the forklift (box the FULL object)"][step]
    st.markdown(f"### {label}")
    default_x = (20, 190) if step == 0 else (210, 390)
    xr = st.slider("Left → right edge (x)", 0, W, default_x, key=f"x_{step}")
    yr = st.slider("Top → bottom edge (y)", 0, H, (60, 220), key=f"y_{step}")
    pred = (xr[0], yr[0], xr[1], yr[1])
    previous = lv.get("preds", [])
    st.markdown(scene_svg(pred=previous + [pred]), unsafe_allow_html=True)
    st.button("🔒 Lock in this box", type="primary", on_click=bbox_lock, args=(pred,))


# ============================================================================
# EPOCH 3 · RUNNING vs ML CLASSIFIER
# ============================================================================
TERMS = [
    ("Epoch", "ml", "One full pass over the training data. Not a running club."),
    ("Fartlek", "run", "Swedish 'speed play'. Yes, it sounds like something else. Grow up."),
    ("Stride", "both", "Step size of a convolution AND the thing your legs do. Both!"),
    ("Dropout", "ml", "Randomly switching off neurons. Running equivalent: DNF."),
    ("Negative split", "run", "Second half faster than the first. The rest of us call that 'impossible'."),
    ("Cross-validation", "ml", "Rotating train/test folds. Nothing to do with your knees."),
    ("Cross-training", "run", "Cycling, swimming... and apparently now golf."),
    ("Bonking", "run", "Running out of glycogen. Keep it clean, Pep."),
    ("Plateau", "both", "Loss stops improving AND your marathon time stops improving. Both!"),
    ("Gradient descent", "both", "Optimiser AND every downhill km of a trail ultra. Both!"),
    ("Overfitting", "ml", "Great on training data, terrible in production. Like your Christmas-dinner ultra stories."),
    ("Carb loading", "run", "Eating three plates of pasta 'for science'."),
]
CLASS_LABEL = {"run": "🏃 Running", "ml": "🤖 ML", "both": "🤝 Both"}


def classify_start():
    order = TERMS[:]
    random.shuffle(order)
    ss.lv = dict(order=order, idx=0, correct=0, feedback=None)


def classify_answer(choice):
    lv = ss.lv
    term, truth, quip = lv["order"][lv["idx"]]
    ok = choice == truth
    lv["correct"] += ok
    lv["feedback"] = (ok, term, truth, quip)
    lv["idx"] += 1
    if lv["idx"] == len(lv["order"]):
        acc = lv["correct"] / len(lv["order"])
        if acc == 1:
            roast = "100% accuracy. Nobody likes a show-off, Pep."
        elif acc >= 0.75:
            roast = "Good classifier. Still confused by the 'Both' class, but who isn't."
        else:
            roast = "Your classifier needs more training data. Or more sleep. Probably both."
        finish_level(acc * 100, roast,
                     f"**Accuracy:** {lv['correct']}/{len(lv['order'])} ({acc:.0%})")


def classify_play():
    lv = ss.lv
    fb = lv["feedback"]
    if fb:
        ok, term, truth, quip = fb
        (st.success if ok else st.error)(
            f"{'✅' if ok else '❌'} **{term}** → {CLASS_LABEL[truth]}. {quip}")
    term = lv["order"][lv["idx"]][0]
    st.progress(lv["idx"] / len(lv["order"]), text=f"Term {lv['idx'] + 1} of {len(lv['order'])}")
    st.markdown(f'<div class="term">{term}</div>', unsafe_allow_html=True)
    with st.container(key="classify"):
        c1, c2, c3 = st.columns(3)
        c1.button("🏃 Running", on_click=classify_answer, args=("run",))
        c2.button("🤖 ML", on_click=classify_answer, args=("ml",))
        c3.button("🤝 Both", on_click=classify_answer, args=("both",))


# ============================================================================
# EPOCH 4 · GOLF (hyperparameter tuning)
# ============================================================================
GOLF_SHOTS = 3


def golf_start():
    ss.lv = dict(pin=random.randint(130, 210), wind=round(random.uniform(-4, 4), 1), shots=[])


def golf_fly(angle, power, wind):
    a = math.radians(angle)
    x, y = 0.0, 0.0
    vx, vy = power * math.cos(a), power * math.sin(a)
    ax, dt = 0.3 * wind, 0.02
    path = [(x, y)]
    while True:
        vx += ax * dt
        vy -= 9.81 * dt
        x += vx * dt
        y += vy * dt
        if y < 0:
            break
        path.append((x, y))
    path.append((x, 0.0))
    return x, path


def golf_svg(pin, shots):
    sw, sh, xmax, ymax = 600, 240, 300, 140
    sx, sy = sw / xmax, (sh - 30) / ymax

    def pt(x, y):
        return f"{x * sx:.1f},{sh - 20 - y * sy:.1f}"

    parts = [f'<svg viewBox="0 0 {sw} {sh}" width="100%" xmlns="http://www.w3.org/2000/svg">',
             f'<rect width="{sw}" height="{sh}" fill="#dff1ff"/>',
             f'<rect y="{sh - 20}" width="{sw}" height="20" fill="#5aa95a"/>',
             f'<ellipse cx="{pin * sx}" cy="{sh - 20}" rx="22" ry="5" fill="#7cd17c"/>',
             f'<line x1="{pin * sx}" y1="{sh - 20}" x2="{pin * sx}" y2="{sh - 75}" stroke="#333" stroke-width="2"/>',
             f'<polygon points="{pin * sx},{sh - 75} {pin * sx + 22},{sh - 68} {pin * sx},{sh - 61}" fill="#d23c3c"/>',
             f'<text x="{pin * sx}" y="{sh - 4}" font-size="11" text-anchor="middle" fill="#fff">{pin} m</text>']
    colors = ["#1f6fd1", "#8e44ad", "#e67e22"]
    for i, s in enumerate(shots):
        pts = " ".join(pt(x, y) for x, y in s["path"][::4] + [s["path"][-1]])
        parts.append(f'<polyline points="{pts}" fill="none" stroke="{colors[i]}" stroke-width="2"/>')
        parts.append(f'<circle cx="{min(s["x"], xmax) * sx}" cy="{sh - 20}" r="4" fill="{colors[i]}"/>')
    parts.append("</svg>")
    return "".join(parts)


def golf_swing(angle, power):
    lv = ss.lv
    x, path = golf_fly(angle, power, lv["wind"])
    lv["shots"].append(dict(angle=angle, power=power, x=x, path=path, dist=abs(x - lv["pin"])))


def golf_finish():
    lv = ss.lv
    best = min(s["dist"] for s in lv["shots"])
    score = 100 if best < 1.5 else 100 - 2.5 * best
    if best < 1.5:
        roast = "HOLE IN ONE. Of course. Of COURSE. Leave some bread for the rest of us."
    elif best < 6:
        roast = "On the green. Fine, Santa will consider the golf gear."
    elif best < 20:
        roast = "Close-ish. Stick to running, maybe?"
    else:
        roast = "That ball is in the car park. Hyperparameter tuning: not your thing."
    md = "  \n".join(f"Shot {i + 1}: {s['angle']}° · {s['power']} m/s → landed at {s['x']:.1f} m "
                     f"({s['dist']:.1f} m from the pin)" for i, s in enumerate(lv["shots"]))
    finish_level(score, roast, md + f"  \n**Best:** {best:.1f} m from the pin",
                 golf_svg(lv["pin"], lv["shots"]))


def golf_play():
    lv = ss.lv
    wind = lv["wind"]
    arrow = "➡️ tailwind" if wind > 0 else "⬅️ headwind" if wind < 0 else "no wind"
    st.markdown(f"### Pin at **{lv['pin']} m** · wind **{abs(wind)} m/s** {arrow}  \n"
                f"Shots left: {GOLF_SHOTS - len(lv['shots'])}")
    st.markdown(golf_svg(lv["pin"], lv["shots"]), unsafe_allow_html=True)
    if lv["shots"]:
        last = lv["shots"][-1]
        st.caption(f"Last shot landed at {last['x']:.1f} m ({last['dist']:.1f} m from the pin)")
    if len(lv["shots"]) < GOLF_SHOTS:
        angle = st.slider("Launch angle (°)", 10, 60, 35)
        power = st.slider("Power (m/s)", 20.0, 60.0, 40.0, step=0.5)
        st.button("🏌️ Swing", type="primary", on_click=golf_swing, args=(angle, power))
    else:
        st.button("📊 Finish the hole", type="primary", on_click=golf_finish)


# ============================================================================
# EPOCH 5 · ULTRA PACING OPTIMISER
# ============================================================================
SEGMENTS = [  # name, energy cost multiplier, time multiplier
    ("Km 0–20 · Flat start", 1.0, 1.0),
    ("Km 20–40 · Rolling hills", 1.25, 1.1),
    ("Km 40–60 · The big climb", 1.7, 1.3),
    ("Km 60–80 · Descent", 0.7, 0.9),
    ("Km 80–100 · Flat to the finish", 1.0, 1.0),
]
PACES = [4.5 + 0.25 * i for i in range(19)]   # 4:30 … 9:00 min/km
BEST_MIN = 618.5                              # brute-forced optimum
BONK_PACE = 13.0


def fmt_pace(p):
    m = int(p)
    return f"{m}:{round((p - m) * 60):02d}"


def fmt_time(minutes):
    h = int(minutes // 60)
    m = int(minutes % 60)
    s = int(round((minutes - int(minutes)) * 60)) % 60
    return f"{h}:{m:02d}:{s:02d}"


def ultra_sim(paces):
    energy, total, bonk_km, rows = 100.0, 0.0, None, []
    for (name, cost, slow), p in zip(SEGMENTS, paces):
        per_km = 0.85 * cost * (60 / p / 10) ** 2
        seg_t = 0.0
        for km in range(20):
            if energy > 0:
                energy -= per_km
                seg_t += p * slow
            else:
                if bonk_km is None:
                    bonk_km = SEGMENTS.index((name, cost, slow)) * 20 + km
                seg_t += BONK_PACE * slow
        total += seg_t
        rows.append(dict(Segment=name, Pace=fmt_pace(p), Time=fmt_time(seg_t),
                         **{"Energy left": f"{max(energy, 0):.0f}%"}))
    return total, bonk_km, rows


def ultra_run(paces):
    total, bonk_km, rows = ultra_sim(paces)
    score = 100 if total <= BEST_MIN + 3 else 100 * (1 - (total - BEST_MIN - 3) / (BEST_MIN * 0.2))
    if bonk_km is not None:
        roast = f"You bonked at km {bonk_km}. Classic Pep: full gas from the start, death shuffle at the end."
    elif score >= 95:
        roast = "Near-optimal pacing. Your coach, your Garmin and Santa are all impressed. We are just tired."
    elif score >= 75:
        roast = "Finished strong with energy to spare. Too much energy to spare. You could've gone harder, ultra boy."
    else:
        roast = "You finished, but the aid-station volunteers had already packed up and gone home."
    md = f"**Finish time:** {fmt_time(total)} · **Santa's optimal plan:** {fmt_time(BEST_MIN)}"
    ss.lv["rows"] = rows
    finish_level(score, roast, md)


def ultra_play():
    st.markdown("### Plan your race")
    st.caption("Energy budget: roughly enough for 100 km at 6:00/km on the flat. Hills burn more. "
               "Downhill burns less. Run out = bonk.")
    paces = []
    labels = [fmt_pace(p) for p in PACES]
    for i, (name, cost, _) in enumerate(SEGMENTS):
        terrain = "🟢 easy" if cost < 1 else "🔴 brutal" if cost > 1.5 else "🟠 hilly" if cost > 1 else "⚪ flat"
        choice = st.select_slider(f"{name} ({terrain})", options=labels, value="6:00", key=f"pace_{i}")
        paces.append(PACES[labels.index(choice)])
    st.button("🏁 Start the race", type="primary", on_click=ultra_run, args=(paces,))


# ============================================================================
# FLOW
# ============================================================================
def ultra_start():
    ss.lv = {}


STARTERS = dict(detect=detect_start, bbox=bbox_start, classify=classify_start, golf=golf_start, ultra=ultra_start)
PLAYERS = dict(detect=detect_play, bbox=bbox_play, classify=classify_play, golf=golf_play, ultra=ultra_play)


def start_level():
    STARTERS[LEVELS[ss.level]["key"]]()
    ss.phase = "play"


def next_level():
    ss.level += 1
    if ss.level >= len(LEVELS):
        record_score(ss.player, ss.results)
        ss.phase = "final"
    else:
        ss.phase = "level_intro"


def start_game():
    name = ss.get("name_input", "").strip()
    if name:
        ss.player = name
        ss.phase = "level_intro"


def play_again():
    ss.level, ss.results, ss.lv = 0, [], {}
    ss.phase = "level_intro"


def board_expander(live=False, expanded=False):
    with st.expander("🏆 Family leaderboard", expanded=expanded):
        live_leaderboard() if live else render_leaderboard()


st.title("🎄 PepNet")
st.caption("The Overachiever Challenge · Christmas edition")

if ss.phase == "intro":
    st.markdown(f"""
Pepijn turned down a cosy job in his own team to teach cameras what a box looks like.
He runs ultras for fun. And now he wants golf gear too.
**Santa is concerned. Santa wants proof.** The rest of the family just wants to know if anyone can beat him.

**How it works**
- 5 epochs, 5 different challenges: detection, annotation, classification, golf and ultra pacing.
- Each epoch is scored 0–100, and your final score is the average.
- Every score goes on the live family leaderboard.
- **Pep:** you need **{PASS_SCORE}** or more to open your present. Everyone else: just try to beat him.

📱 Works on your phone. Turn it sideways if the grid feels cramped.
""")
    st.text_input("Your name", key="name_input", placeholder="e.g. Pep, Shannon, Mum…", max_chars=20)
    st.button("🚀 Start training", type="primary", on_click=start_game,
              disabled=not ss.get("name_input", "").strip())
    board_expander(live=True)

elif ss.phase == "level_intro":
    lvl = LEVELS[ss.level]
    st.progress(ss.level / len(LEVELS), text=f"{ss.player} · Epoch {ss.level + 1} of {len(LEVELS)}")
    st.subheader(f"{lvl['icon']} {lvl['name']}")
    st.markdown(lvl["intro"])
    st.button("Go ⏱️" if lvl["key"] == "detect" else "Let's go ▶️", type="primary", on_click=start_level)

elif ss.phase == "play":
    lvl = LEVELS[ss.level]
    st.subheader(f"{lvl['icon']} {lvl['name']}")
    PLAYERS[lvl["key"]]()

elif ss.phase == "level_result":
    res = ss.results[-1]
    st.subheader(f"{res['name']}: results")
    st.metric("Epoch score", f"{res['score']} / 100")
    if res["details_html"]:
        st.markdown(res["details_html"], unsafe_allow_html=True)
    if res["details_md"]:
        st.markdown(res["details_md"])
    if LEVELS[ss.level]["key"] == "ultra" and ss.lv.get("rows"):
        st.dataframe(ss.lv["rows"], hide_index=True)
    st.info(f"**Santa's code review:** {res['roast']}")
    last = ss.level + 1 >= len(LEVELS)
    st.button("Evaluate model 📊" if last else "Next epoch ➡️", type="primary", on_click=next_level)

elif ss.phase == "final":
    final = round(sum(r["score"] for r in ss.results) / len(ss.results), 1)
    st.subheader(f"📊 Model evaluation: {ss.player}")
    st.metric("Final score (mAP@Pep)", f"{final}", delta=f"{final - PASS_SCORE:+.1f} vs threshold {PASS_SCORE}")
    st.dataframe([{"Epoch": f"{icon} {r['name'].split('· ')[-1]}", "Score": r["score"]}
                  for icon, r in zip(EPOCH_ICONS, ss.results)], hide_index=True)

    if is_pep(ss.player):
        if final >= PASS_SCORE:
            st.balloons()
            st.snow()
            st.success(f"## Model approved for production ✅\n\n### {UNLOCK_MESSAGE}\n\n"
                       "Merry Christmas, Pep. Now leave some bread for the rest of us. 🎄")
        else:
            st.error("## Model rejected ❌\n\nNot production-ready. The present stays wrapped. "
                     "Retrain and try again (or go run another ultra to clear your head).")
            st.button("🔁 Retrain model", type="primary", on_click=play_again)
    else:
        pep = pep_best()
        if pep is None:
            st.info(f"### Score locked in: {final}\n\nPep hasn't played yet. "
                    "You've set the bar. Let's see if the overachiever can clear it.")
        elif final > pep:
            st.balloons()
            st.success(f"### 🎉 You beat Pep! ({final} vs {pep})\n\n"
                       "Finally. Someone took some bread back. Screenshot this, you'll need proof.")
        elif final == pep:
            st.warning(f"### A tie with Pep ({final}). Annoying for both of you.")
        else:
            st.error(f"### Pep wins ({pep} vs your {final})\n\n"
                     "Of course he does. He's good at everything. That's the whole point of this poem.")
        st.button("🔁 Play again", type="primary", on_click=play_again)

    board_expander(live=True, expanded=True)
