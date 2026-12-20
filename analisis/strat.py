"""STRATEGY role: P(reach 1,000,000 before broke) from 349,000 under a 20,000 cap.
Exact absorbing Markov chain on balance in units of 1,000 (state 0 = broke, 1000 = goal).
Run: PYTHONIOENCODING=utf-8 python strat.py   (reads casino.py read-only; writes nothing outside this folder)
"""
import os, sys, itertools, json
for _v in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"): os.environ.setdefault(_v, "1")  # multi-thread BLAS was 300x slower here
from collections import defaultdict
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import casino as C  # noqa: E402  (engine: best, dealer_dist, round_probs, RULES)

START, GOAL, CAP = 349, 1000, 20
T_BJ, T_RL = 28.0, 50.0
OUT = Path(__file__).parent

# ---------- 1. blackjack per-hand outcome distributions ----------
def bj_dist(doubles):
    tot = defaultdict(float)
    for up, pu in C.P.items():
        _, pbj = C.dealer_dist(up, C.RULES["h17"])
        for c1, p1 in C.P.items():
            for c2, p2 in C.P.items():
                p = pu * p1 * p2
                if {c1, c2} == {10, 11}:
                    tot[C.RULES["bj_pay"]] += p * (1 - pbj); tot[0] += p * pbj; continue
                tot[-1] += p * pbj  # dealer BJ revealed at first action: base bet only (peek-equivalent)
                # n=3 makes the engine skip the double option (it only offers D when n == 2)
                a, o = C.best(C.val(c1) + C.val(c2), 11 in (c1, c2), 2 if doubles else 3, 0, up)
                for k, v in o[a].items():
                    tot[k] += p * (1 - pbj) * v
    return {int(round(k)): v for k, v in sorted(tot.items())}

BJ_D, BJ_ND = bj_dist(True), bj_dist(False)
ev = lambda d: sum(k * v for k, v in d.items())
assert abs(sum(BJ_D.values()) - 1) < 1e-12 and abs(sum(BJ_ND.values()) - 1) < 1e-12
assert abs(ev(BJ_D) - C.house_edge()) < 1e-12  # matches engine's own house_edge()

# ---------- actions: (name, stake_needed, duration, payvec or dist) ----------
# Roulette bets as pocket-level net payout vectors (38 pockets). Disjoint coverage.
RB = {"pleno": (1, 35), "caballo": (2, 17), "calle": (3, 11), "cuadro": (4, 8), "cinco": (5, 6),
      "seisena": (6, 5), "docena": (12, 2), "sencilla": (18, 1)}

def rvec(bets):
    """bets: list of (type, stake) on disjoint pockets -> net per pocket."""
    S = sum(s for _, s in bets); v = np.full(38, -S, dtype=np.int64); i = 0
    for t, s in bets:
        k, m = RB[t]; v[i:i + k] += s * (m + 1); i += k
    assert i <= 38
    return v

actions = []  # dict(name, need, dur, kind, deltas, probs, vec)
def add_r(name, bets):
    v = rvec(bets); d, c = np.unique(v, return_counts=True)
    actions.append(dict(name=name, need=sum(s for _, s in bets), dur=T_RL, kind="r", deltas=d, probs=c / 38, vec=v))
def add_bj(b, dbl):
    d = BJ_D if dbl else BJ_ND
    actions.append(dict(name=f"BJ {b}k" + (" (dobla)" if dbl else " (sin doblar)"), need=2 * b if dbl else b, dur=T_BJ,
                        kind="b", deltas=np.array([k * b for k in d]), probs=np.array(list(d.values())), vec=None))

for b in range(1, CAP + 1):
    add_bj(b, False)
    if 2 * b <= CAP: add_bj(b, True)
for t in RB:
    for s in range(1, CAP + 1): add_r(f"{t} {s}k", [(t, s)])
for t1, t2 in itertools.combinations_with_replacement(RB, 2):  # two bets on disjoint pockets
    if RB[t1][0] + RB[t2][0] > 38: continue
    for s1 in range(1, CAP):
        for s2 in range(1, CAP + 1 - s1):
            if t1 == t2 and s2 < s1: continue
            add_r(f"{t1} {s1}k + {t2} {s2}k", [(t1, s1), (t2, s2)])
N_ACT = len(actions)
K = max(len(a["deltas"]) for a in actions)
D = np.zeros((N_ACT, K), np.int64); Pm = np.zeros((N_ACT, K))
for i, a in enumerate(actions):
    D[i, :len(a["deltas"])] = a["deltas"]; Pm[i, :len(a["probs"])] = a["probs"]
NEED = np.array([a["need"] for a in actions]); DUR = np.array([a["dur"] for a in actions])
X = np.arange(GOAL + 1)

def chain(pol):
    """pol[x] = action index for x in 1..GOAL-1. Returns V (P success), T (expected steps), S (expected seconds)."""
    n = GOAL + 1; Pmat = np.zeros((n, n))
    for x in range(1, GOAL):
        a = pol[x]
        for d, p in zip(D[a], Pm[a]):
            if p: Pmat[x, min(x + d, GOAL)] += p
    tr = np.arange(1, GOAL); Q = Pmat[np.ix_(tr, tr)]; A = np.eye(len(tr)) - Q
    V = np.linalg.solve(A, Pmat[tr, GOAL]); T = np.linalg.solve(A, np.ones(len(tr)))
    S = np.linalg.solve(A, DUR[pol[tr]])
    pad = lambda v, hi: np.concatenate([[0.0], v, [hi]])
    return pad(V, 1.0), pad(T, 0.0), pad(S, 0.0)

def fixed(idx_of_x):
    pol = np.zeros(GOAL + 1, np.int64)
    for x in range(1, GOAL): pol[x] = idx_of_x(x)
    return pol

IDX = {a["name"]: i for i, a in enumerate(actions)}
def bj_fixed(b):  # stake min(b, x); double only if 2*stake <= min(CAP, x)
    return fixed(lambda x: IDX[f"BJ {min(b, x)}k" + (" (dobla)" if 2 * min(b, x) <= min(CAP, x) else " (sin doblar)")])
def r_fixed(t, s):
    return fixed(lambda x: IDX[f"{t} {min(s, x)}k"])
def combo_fixed(a, s):  # straight 10 (a) + split 7/8 (s); if short, straight first
    def f(x):
        aa = min(a, x); ss = min(s, x - aa)
        if aa and ss: return IDX[f"pleno {aa}k + caballo {ss}k"] if f"pleno {aa}k + caballo {ss}k" in IDX else IDX[f"caballo {ss}k + pleno {aa}k"]
        return IDX[f"pleno {aa}k"] if aa else IDX[f"caballo {ss}k"]
    return fixed(f)

# ---------- 4. optimal balance-dependent policy (policy iteration) ----------
def optimise(mask_fn=lambda a: True, cap=CAP):
    ok = np.array([mask_fn(a) for a in actions])
    feas = (NEED[:, None] <= np.minimum(X, cap)[None, :]) & ok[:, None]  # (A, x)
    pol = np.zeros(GOAL + 1, np.int64)
    for x in range(1, GOAL): pol[x] = np.flatnonzero(feas[:, x])[0]
    for it in range(200):
        V, _, _ = chain(pol)
        Q = np.zeros(feas.shape)
        for k in range(D.shape[1]):  # chunk by outcome to keep memory small
            Q += Pm[:, k, None] * V[np.clip(X[None, :] + D[:, k, None], 0, GOAL)]
        Q = np.where(feas, Q, -1.0)
        newpol = pol.copy()
        for x in range(1, GOAL):
            b = int(Q[:, x].argmax())
            if Q[b, x] > Q[pol[x], x] + 1e-13: newpol[x] = b
        if (newpol == pol).all(): return pol, V, it
        pol = newpol
    raise RuntimeError("no convergence")

def report_row(name, pol):
    V, T, S = chain(pol)
    return dict(option=name, p=V[START], steps=T[START], hours=S[START] / 3600)

if __name__ == "__main__":
    res = {}
    print("== 1. Blackjack por mano (unidades de apuesta base) ==")
    for nm, d in (("con dobles", BJ_D), ("sin dobles", BJ_ND)):
        var = sum(k * k * v for k, v in d.items()) - ev(d) ** 2
        print(f"{nm}: EV {ev(d) * 100:+.3f} %  var {var:.4f}  " + "  ".join(f"{k:+d}:{v * 100:.3f}%" for k, v in d.items()))
    res["bj_d"], res["bj_nd"] = BJ_D, BJ_ND

    rows = []
    print("\n== 2. Blackjack fijo ==")
    for b in (5, 10, 15, 20):
        r = report_row(f"BJ fijo {b}.000" + (" (dobla a %d.000)" % (2 * b) if 2 * b <= CAP else " (sin doblar)"), bj_fixed(b)); rows.append(r); print(r)
    print("\n== 3. Ruleta al tope ==")
    for t in ("pleno", "caballo", "docena", "sencilla"):
        r = report_row(f"Ruleta {t} 20.000 fijo", r_fixed(t, 20)); rows.append(r); print(r)
    combos = []
    for a in range(0, CAP + 1):
        for s in range(0, CAP + 1 - a):
            if a + s == 0: continue
            combos.append((report_row(f"Auto: pleno 10 x{a}.000 + caballo 7/8 x{s}.000", combo_fixed(a, s)), a, s))
    combos.sort(key=lambda z: -z[0]["p"])
    print("top 5 combos automatizables fijos:"); [print(c[0]) for c in combos[:5]]
    print("peor combo con 20 total:", min((c for c in combos if c[1] + c[2] == 20), key=lambda z: z[0]["p"])[0])
    rows.append(combos[0][0])
    grid = sorted((report_row(f"Ruleta {t} {s}.000 fijo", r_fixed(t, s)) for t in RB for s in range(1, CAP + 1)), key=lambda z: -z["p"])
    print("mejores apuestas simples fijas (tipo x tamano 1..20):"); [print(g) for g in grid[:4]]
    rows.append(grid[0])

    print(f"\n== 4. Politica optima ({N_ACT} acciones) ==")
    pol, V, it = optimise()
    r = report_row("Optima por saldo (todas las apuestas, tope 20.000)", pol); rows.append(r); print(r, "iter", it)
    used = defaultdict(list)
    for x in range(1, GOAL): used[actions[pol[x]]["name"]].append(x)
    for nm, xs in sorted(used.items(), key=lambda z: z[1][0]):
        segs, st = [], xs[0]  # compress ranges
        for p_, q in zip(xs, xs[1:] + [None]):
            if q != p_ + 1: segs.append(f"{st}-{p_}" if st != p_ else f"{st}"); st = q
        print(f"  {nm:35s} saldos(k): {', '.join(segs)}")
    print("  accion en 349:", actions[pol[START]]["name"])
    stake = np.array([NEED[pol[x]] for x in range(1, GOAL)])
    rises = [(x, NEED[pol[x]], NEED[pol[x - 1]]) for x in range(2, GOAL) if NEED[pol[x - 1]] > NEED[pol[x]]]
    print(f"  saldos donde 1.000 menos de saldo => mas apuesta: {len(rises)}; ejemplos {rises[:6]}")
    res["policy"] = {x: actions[pol[x]]["name"] for x in range(1, GOAL)}
    # automation-only optimum
    polA, _, _ = optimise(lambda a: a["kind"] == "r" and all(w in ("pleno", "caballo") for w in a["name"].replace("+", " ").split() if w.isalpha()))
    rA = report_row("Optima por saldo, solo pleno 10 + caballo 7/8", polA); rows.append(rA); print(rA)
    # roulette-only and bj-only optimum for reference
    rB = report_row("Optima por saldo, solo blackjack", optimise(lambda a: a["kind"] == "b")[0]); rows.append(rB); print(rB)
    # bold straight (just enough to reach goal, max 20)
    bold = fixed(lambda x: IDX[f"pleno {min(CAP, x, -(-(GOAL - x) // 35))}k"])
    rS = report_row("Pleno 'justo' (min(20, saldo, ceil((1000-saldo)/35)))", bold); rows.append(rS); print(rS)

    print("\n== 5. Sin tope (mesa max 500.000), solo referencia ==")
    big = []  # single bets with stakes up to 500
    for t in ("sencilla", "pleno", "caballo", "docena"):
        for s in range(1, 501): big.append((t, s))
    base_n = len(actions)
    for t, s in big:
        if f"{t} {s}k" not in IDX: add_r(f"{t} {s}k", [(t, s)]); IDX[f"{t} {s}k"] = len(actions) - 1
    K2 = max(len(a["deltas"]) for a in actions)
    D = np.zeros((len(actions), K2), np.int64); Pm = np.zeros((len(actions), K2))
    for i, a in enumerate(actions): D[i, :len(a["deltas"])] = a["deltas"]; Pm[i, :len(a["probs"])] = a["probs"]
    NEED = np.array([a["need"] for a in actions]); DUR = np.array([a["dur"] for a in actions])
    boldrb = fixed(lambda x: IDX[f"sencilla {min(x, GOAL - x, 500)}k"])
    r5 = report_row("Sin tope: bold play rojo/negro (Dubins-Savage), max 500.000", boldrb); rows.append(r5); print(r5)
    pol5, _, _ = optimise(lambda a: a["kind"] == "r" and "+" not in a["name"], cap=500)
    r5b = report_row("Sin tope: optima por saldo, apuestas simples hasta 500.000", pol5); rows.append(r5b); print(r5b)
    print("  accion en 349 sin tope:", actions[pol5[START]]["name"])

    res["rows"] = rows
    (OUT / "results.json").write_text(json.dumps(res, indent=1, ensure_ascii=False, default=float), encoding="utf-8")
    np.save(OUT / "policy_opt.npy", pol); np.save(OUT / "policy_bold.npy", bold); np.save(OUT / "policy_auto.npy", polA)
    print("\n== ranking ==")
    for r in sorted(rows, key=lambda z: -z["p"]):
        print(f"{r['p'] * 100:8.4f} %  {r['steps']:9.1f} pasos  {r['hours']:7.2f} h   {r['option']}")
