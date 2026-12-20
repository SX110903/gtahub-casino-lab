"""Independent Monte Carlo cross-check for strat.py.
Roulette: draws a pocket 0..37 and pays by pocket coverage (not by the aggregated probabilities).
Blackjack: deals cards one by one (infinite deck) and plays casino.best's action; dealer drawn card by card.
Run: PYTHONIOENCODING=utf-8 python mc.py
"""
import math, random, time
import numpy as np
import strat as S
C = S.C

RANKS = [2, 3, 4, 5, 6, 7, 8, 9, 10, 11]
W = [1, 1, 1, 1, 1, 1, 1, 1, 4, 1]

def bj_hand(rnd, dbl):
    """Net in base units of one hand, card by card."""
    draw = lambda: rnd.choices(RANKS, W)[0]
    up, hole, p1, p2 = draw(), draw(), draw(), draw()
    dbj, pnat = {up, hole} == {10, 11}, {p1, p2} == {10, 11}
    if pnat: return 0 if dbj else C.RULES["bj_pay"]
    if dbj: return -1  # revealed at first action, base bet only
    hard, ace, n, stake = C.val(p1) + C.val(p2), 11 in (p1, p2), 2, 1
    while True:
        a = C.best(hard, ace, n if dbl else max(n, 3), 0, up)[0]
        if a == "S": break
        c = draw(); hard += C.val(c); ace = ace or c == 11
        if a == "D": stake = 2; break
        n += 1
        if C.tot(hard, ace) > 21: return -stake
    t = C.tot(hard, ace)
    if t > 21: return -stake
    dh, da = C.val(up) + C.val(hole), 11 in (up, hole)
    while True:
        dt = C.tot(dh, da)
        if dt > 21: return stake
        if dt >= 18 or (dt == 17 and not (da and dh + 10 <= 21 and C.RULES["h17"])): break
        c = draw(); dh += C.val(c); da = da or c == 11
    return stake if t > dt else -stake if t < dt else 0

def check_bj(n=1_000_000, seed=1):
    rnd = random.Random(seed)
    for dbl, exact in ((True, S.BJ_D), (False, S.BJ_ND)):
        cnt = {}
        for _ in range(n):
            r = int(bj_hand(rnd, dbl)); cnt[r] = cnt.get(r, 0) + 1
        mean = sum(k * v for k, v in cnt.items()) / n
        sd = math.sqrt(sum(k * k * v for k, v in cnt.items()) / n - mean ** 2) / math.sqrt(n)
        chi = sum((cnt.get(k, 0) - n * p) ** 2 / (n * p) for k, p in exact.items())
        print(f"BJ {'con' if dbl else 'sin'} dobles, {n} manos carta a carta: EV {mean * 100:+.3f} % ± {1.96 * sd * 100:.3f} "
              f"(exacto {S.ev(exact) * 100:+.3f} %), chi2 = {chi:.2f} con {len(exact) - 1} gl; "
              + " ".join(f"{k:+d}:{cnt.get(k, 0) / n * 100:.3f}%" for k in exact))

def run(pol, n=200_000, seed=7):
    rng, rnd = np.random.default_rng(seed), random.Random(seed)
    PAY = np.array([a["vec"] if a["vec"] is not None else np.zeros(38, np.int64) for a in S.actions])
    ISBJ = np.array([a["kind"] == "b" for a in S.actions])
    x = np.full(n, S.START, np.int64); steps = np.zeros(n, np.int64); secs = np.zeros(n)
    alive = np.ones(n, bool)
    while alive.any():
        i = np.flatnonzero(alive); a = pol[x[i]]
        net = PAY[a, rng.integers(0, 38, len(i))]
        for j in np.flatnonzero(ISBJ[a]):  # rare: card-level hand
            act = S.actions[a[j]]; b = act["need"] // 2 if "(dobla)" in act["name"] else act["need"]
            net[j] = int(bj_hand(rnd, "(dobla)" in act["name"]) * b)
        x[i] += net; steps[i] += 1; secs[i] += S.DUR[a]
        alive[i] = (x[i] > 0) & (x[i] < S.GOAL)
    win = x >= S.GOAL
    return win, steps, secs, x

if __name__ == "__main__":
    t0 = time.time(); check_bj(); print(f"({time.time() - t0:.0f} s)\n")
    tests = [("Optima por saldo (tope 20.000)", np.load(S.OUT / "policy_opt.npy")),
             ("Optima solo pleno 10 + caballo 7/8", np.load(S.OUT / "policy_auto.npy")),
             ("Pleno 'justo'", np.load(S.OUT / "policy_bold.npy")),
             ("Pleno 12.000 fijo", S.r_fixed("pleno", 12)),
             ("Caballo 20.000 fijo", S.r_fixed("caballo", 20)),
             ("Pleno 20.000 fijo", S.r_fixed("pleno", 20))]
    for k, (name, pol) in enumerate(tests):
        V, T, Sx = S.chain(pol); n = 200_000
        win, steps, secs, x = run(pol, n, seed=100 + k)
        p = win.mean(); se = math.sqrt(V[S.START] * (1 - V[S.START]) / n)
        print(f"{name}: MC {p * 100:.3f} % (exacto {V[S.START] * 100:.3f} %, z = {(p - V[S.START]) / se:+.2f}); "
              f"pasos medios MC {steps.mean():.2f} (exacto {T[S.START]:.2f}); horas MC {secs.mean() / 3600:.3f} (exacto {Sx[S.START] / 3600:.3f}); "
              f"saldo final si falla: max {x[~win].max()}k; perdida mediana si falla {(S.START - np.median(x[~win])) * 1000:,.0f}; "
              f"pasos mediana si falla {np.median(steps[~win]):.0f}, si gana {np.median(steps[win]):.0f}; "
              f"saldo final medio si gana {x[win].mean():.1f}k")
