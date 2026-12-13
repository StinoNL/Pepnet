"""
PepNet v1.0 – Warehouse Vision Challenge 🎄
A Christmas game for Pepijn (Pep). Beat the score, earn the right to open your present.

Run:  pip install streamlit
      streamlit run pepnet_gift.py
"""
import random
import time

import streamlit as st

# ----------------------------- CONFIG ---------------------------------------
PLAYER = "Pep"
PASS_SCORE = 80          # mAP@Pep needed to unlock (0-100)
UNLOCK_MESSAGE = "You may now open your present! 🎁"   # keep it vague, no spoilers

ROUNDS = [
    dict(name="Epoch 1 · Warm-up", target="📦", label="boxes", grid=5, n=6, seconds=12,
         distractors=["🍌", "🐧", "⚽", "🎄", "🦆", "🍕"],
         intro="Easy one. Find the boxes. Even a logistic regression could do this."),
    dict(name="Epoch 2 · Hard negatives", target="📦", label="boxes", grid=6, n=8, seconds=15,
         distractors=["🎁", "🗃️", "🧳", "📫", "🧰", "🍫"],
         intro="Now with things that *look* like boxes. Welcome to real-world data."),
    dict(name="Epoch 3 · Safety violation", target="🏃", label="people RUNNING in the warehouse", grid=6, n=7, seconds=15,
         distractors=["🚶", "🧍", "🕺", "🤸", "🧎", "💃"],
         intro="Running in the warehouse is forbidden. Yes Pep, that includes you. Flag every runner."),
    dict(name="Epoch 4 · Domain shift", target="🏌️", label="golfers", grid=6, n=6, seconds=15,
         distractors=["🏃", "🤾", "🧗", "🏇", "🤺", "🏂"],
         intro="Santa heard you want to get into golf. Let's see if you can even recognise a golfer."),
    dict(name="Epoch 5 · Night shift", target="📦", label="boxes", grid=7, n=10, seconds=20,
         distractors=["🎁", "🗃️", "🧳", "📫", "🧰", "🗄️", "🛍️"],
         intro="Final epoch. Bigger image, more clutter, less time. Production is watching."),
]

# ----------------------------- STYLE ----------------------------------------
st.set_page_config(page_title="PepNet v1.0", page_icon="📦", layout="centered")
st.markdown("""
<style>
div[data-testid="stButton"] button { font-size: 1.7rem; padding: 0.15rem 0; width: 100%; min-height: 3rem; }
div[data-testid="stHorizontalBlock"] { flex-wrap: nowrap !important; gap: 0.3rem !important; }
div[data-testid="stColumn"], div[data-testid="column"] { min-width: 0 !important; flex: 1 1 0 !important; }
.res-grid { display: grid; gap: 4px; margin: 0.5rem 0 1rem 0; }
.res-cell { font-size: 1.6rem; text-align: center; border-radius: 8px; padding: 4px 0; border: 3px solid transparent; }
.tp { border-color: #2e9e4f; background: rgba(46,158,79,0.15); }
.fp { border-color: #d23c3c; background: rgba(210,60,60,0.15); }
.fn { border-color: #f0a020; border-style: dashed; }
</style>
""", unsafe_allow_html=True)

# ----------------------------- STATE ----------------------------------------
def reset_game():
    st.session_state.phase = "intro"
    st.session_state.round = 0
    st.session_state.results = []
    st.session_state.selected = set()

if "phase" not in st.session_state:
    reset_game()

ss = st.session_state


def new_round():
    cfg = ROUNDS[ss.round]
    size = cfg["grid"] * cfg["grid"]
    targets = set(random.sample(range(size), cfg["n"]))
    ss.grid = [cfg["target"] if i in targets else random.choice(cfg["distractors"]) for i in range(size)]
    ss.targets = targets
    ss.selected = set()
    ss.start = time.time()
    ss.phase = "playing"


def toggle(i):
    if i in ss.selected:
        ss.selected.remove(i)
    else:
        ss.selected.add(i)


def roast(p, r, slow, f1):
    if f1 == 1 and not slow:
        return "Perfect. Annoyingly perfect. Leave some bread for the rest of us."
    if slow and f1 >= 0.9:
        return "Accurate, but slow. Pace like that is fine at km 80 of an ultra, not here."
    if p < 0.7:
        return "Loads of false positives. Your model sees boxes everywhere, like you see running routes everywhere."
    if r < 0.7:
        return "Low recall: you missed a bunch. Too busy practising your golf swing?"
    if slow:
        return "Too slow! The forklift already left."
    return "Decent. Not brilliant. Just decent. Like your 5K PR."


def submit():
    cfg = ROUNDS[ss.round]
    elapsed = time.time() - ss.start
    tp = len(ss.selected & ss.targets)
    fp = len(ss.selected - ss.targets)
    fn = len(ss.targets - ss.selected)
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    slow = elapsed > cfg["seconds"]
    time_factor = 1.0 if not slow else max(0.5, 1 - 0.04 * (elapsed - cfg["seconds"]))
    score = round(f1 * time_factor * 100, 1)
    ss.results.append(dict(round=cfg["name"], precision=precision, recall=recall, f1=f1,
                           seconds=elapsed, limit=cfg["seconds"], score=score,
                           tp=tp, fp=fp, fn=fn, roast=roast(precision, recall, slow, f1),
                           grid=ss.grid, targets=ss.targets, selected=set(ss.selected), size=cfg["grid"]))
    ss.phase = "result"


def next_round():
    ss.round += 1
    ss.phase = "final" if ss.round >= len(ROUNDS) else "round_intro"


def result_grid(res):
    cells = []
    for i, emoji in enumerate(res["grid"]):
        cls = ""
        if i in res["selected"] and i in res["targets"]:
            cls = "tp"
        elif i in res["selected"]:
            cls = "fp"
        elif i in res["targets"]:
            cls = "fn"
        cells.append(f'<div class="res-cell {cls}">{emoji}</div>')
    return (f'<div class="res-grid" style="grid-template-columns: repeat({res["size"]}, 1fr);">'
            + "".join(cells) + "</div>")

# ----------------------------- SCREENS --------------------------------------
st.title("📦 PepNet v1.0")
st.caption("Warehouse Vision Challenge · Christmas edition 🎄")

if ss.phase == "intro":
    st.markdown(f"""
**Welcome, {PLAYER}.**

You turned down a cosy job in your own team to teach cameras what a box looks like.
Bold choice. Santa wants proof it was the right one.

**How it works**
- You are the object detector. Each epoch you get an image (a grid) and a target class.
- Click every object of the target class. Click again to deselect.
- Hit **Submit predictions** when you're done.
- Scoring per epoch: **F1** (precision × recall), with a penalty if you're slower than the time limit.
- Your final score is the average over 5 epochs: **mAP@Pep**.

Reach **{PASS_SCORE}** or more and your model is approved for production. Fail, and it's back to training.
""")
    if st.button("🚀 Start training", type="primary"):
        ss.phase = "round_intro"
        st.rerun()

elif ss.phase == "round_intro":
    cfg = ROUNDS[ss.round]
    st.subheader(cfg["name"])
    st.progress(ss.round / len(ROUNDS), text=f"Epoch {ss.round + 1} of {len(ROUNDS)}")
    st.markdown(f"{cfg['intro']}\n\n**Target class:** {cfg['target']} ({cfg['label']})  \n"
                f"**Time limit:** {cfg['seconds']} seconds (the clock starts when you press Go)")
    if st.button("Go ⏱️", type="primary"):
        new_round()
        st.rerun()

elif ss.phase == "playing":
    cfg = ROUNDS[ss.round]
    st.subheader(f"{cfg['name']}")
    st.markdown(f"### Find all: {cfg['target']}  \n*{cfg['label']}* · limit {cfg['seconds']}s · selected: {len(ss.selected)}")
    g = cfg["grid"]
    for r in range(g):
        cols = st.columns(g)
        for c in range(g):
            i = r * g + c
            cols[c].button(ss.grid[i], key=f"cell_{ss.round}_{i}", on_click=toggle, args=(i,),
                           type="primary" if i in ss.selected else "secondary")
    st.write("")
    if st.button("✅ Submit predictions", type="primary"):
        submit()
        st.rerun()

elif ss.phase == "result":
    res = ss.results[-1]
    st.subheader(f"{res['round']}: results")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Precision", f"{res['precision']:.0%}")
    c2.metric("Recall", f"{res['recall']:.0%}")
    c3.metric("Time", f"{res['seconds']:.1f}s", delta=f"limit {res['limit']}s", delta_color="off")
    c4.metric("Epoch score", f"{res['score']}")
    st.markdown(result_grid(res), unsafe_allow_html=True)
    st.caption("🟩 correct detection (TP) · 🟥 false positive · 🟧 dashed = missed (FN)")
    st.info(f"**Santa's code review:** {res['roast']}")
    label = "Next epoch ➡️" if ss.round + 1 < len(ROUNDS) else "Evaluate model 📊"
    if st.button(label, type="primary"):
        next_round()
        st.rerun()

elif ss.phase == "final":
    final = round(sum(r["score"] for r in ss.results) / len(ss.results), 1)
    st.subheader("📊 Model evaluation")
    st.metric("mAP@Pep", f"{final}", delta=f"{final - PASS_SCORE:+.1f} vs threshold {PASS_SCORE}")
    st.table([{"Epoch": r["round"], "Precision": f"{r['precision']:.0%}", "Recall": f"{r['recall']:.0%}",
               "Time": f"{r['seconds']:.1f}s", "Score": r["score"]} for r in ss.results])
    if final >= PASS_SCORE:
        st.balloons()
        st.snow()
        st.success(f"## Model approved for production ✅\n\n### {UNLOCK_MESSAGE}\n\n"
                   "Merry Christmas, Pep. Now go leave some bread for the rest of us. 🎄")
    else:
        st.error("## Model rejected ❌\n\nThis model is not production-ready. "
                 "The present stays wrapped. Retrain and try again "
                 "(or go run another ultra to clear your head).")
        if st.button("🔁 Retrain model", type="primary"):
            reset_game()
            st.rerun()
