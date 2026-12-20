"""EDGE AUDIT - GTAHUB Orion casino. Read-only over the analysis folder, stdlib only.
Run:  PYTHONIOENCODING=utf-8 python edge_audit.py
Data: snapshot/ copies of CARDS.csv (hands 1-100) and HANDS.csv (taken 18:44, 129 rows; the live log keeps growing). Hands 101-112 cards and dealer outcomes not in
CARDS.csv are transcribed below (EXTRA, DMAN) from the HANDS.csv text columns."""
import sys, csv, math, random
from collections import Counter
from pathlib import Path

sys.dont_write_bytecode = True  # no __pycache__ inside the analysis folder
SRC = Path(__file__).resolve().parent.parent
DATA = SRC / "datos"
sys.path.insert(0, str(SRC))
import casino as C  # noqa: E402

P = C.P
RNG = random.Random(20261220)
NSIM = 20000
TESTS = []  # (name, p) -> Holm


def rank(t):
    t = t.strip().upper()
    if len(t) > 1 and t[-1] in "SHDC":
        t = t[:-1]
    return 10 if t in ("J", "Q", "K", "T", "10") else 11 if t == "A" else int(t)


def suit(t):
    t = t.strip().upper()
    return t[-1] if len(t) > 1 and t[-1] in "SHDC" else None


def total(cs):
    return C.tot(sum(C.val(c) for c in cs), 11 in cs)


def soft(cs):
    h = sum(C.val(c) for c in cs)
    return 11 in cs and h + 10 <= 21


def chi2_sf(x, df):
    if x <= 0:
        return 1.0
    y = x / 2
    if df % 2 == 0:
        return math.exp(-y) * sum(y ** k / math.factorial(k) for k in range(df // 2))
    s = math.erfc(math.sqrt(y))
    s += math.exp(-y) * sum(y ** (k - 0.5) / math.gamma(k + 0.5) for k in range(1, (df - 1) // 2 + 1))
    return s


def norm_p2(z):
    return math.erfc(abs(z) / math.sqrt(2))


def pbinom_pmf(ps):
    d = [1.0]
    for p in ps:
        n = [0.0] * (len(d) + 1)
        for k, v in enumerate(d):
            n[k] += v * (1 - p)
            n[k + 1] += v * p
        d = n
    return d


def binom_cdf(k, n, p):
    return sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k + 1))


RANK_LIST = [2, 3, 4, 5, 6, 7, 8, 9, 10, 10, 10, 10, 11]


def draw():
    return RANK_LIST[RNG.randrange(13)]


def chi_gof(obs, n):
    return sum((obs.get(r, 0) - n * p) ** 2 / (n * p) for r, p in P.items())


# ------------------------------------------------------------------ load
hands_rows = {int(r["hand_id"]): r for r in csv.DictReader((DATA / "HANDS.csv").open(encoding="utf-8"))}
H = {}
for r in csv.DictReader((DATA / "CARDS.csv").open(encoding="utf-8")):
    H[int(r["hand_id"])] = dict(praw=r["player_seq"].split(), draw=r["dealer_seq"].split(), ordered=True)
# hands 101-112 (102 = roulette), from HANDS.csv player_cards / dealer_visible. Dealer: upcard + other panel cards (order unknown)
EXTRA = {101: ("6 6", "6", ""), 103: ("5 Q", "A", ""), 104: ("Q 10", "J", ""), 105: ("A 4 8", "5", "6 9"),
         106: ("6 10", "5", "A 8"), 107: ("3 A 10", "5", "4 7"), 108: ("6 3 8", "Q", ""), 109: ("8 6 K", "10", ""),
         110: ("6 Q", "4", "9 10"), 111: ("J 10", "4", "10 4"), 112: ("4 7 3", "8", "6 5"),
         114: ("4 10 10", "9", ""), 115: ("10 J", "8", ""), 116: ("8 K", "4", "9 3"), 117: ("7 7 4", "7", "6 7"),
         118: ("Q 3", "6", ""), 119: ("Q A", "3", "7 9"), 120: ("2 8 J", "K", "2 7"), 121: ("3 2 A 7 6", "7", "9 7"),
         122: ("2 6 Q", "8", "2 10"), 123: ("6 2 8 10", "A", ""), 124: ("Q J", "3", ""), 125: ("7 A 2", "J", "4 6"),
         126: ("6 3 4", "2", "9 A 8"), 127: ("A 8", "4", ""), 128: ("4 J 4", "A", ""), 129: ("J A", "3", "2 4 6")}
for h, (p, u, o) in EXTRA.items():
    H[h] = dict(praw=p.split(), draw=[u] + o.split(), ordered=False)
BJH = sorted(H)  # blackjack hands with cards: 1-101, 103-112
for h in BJH:
    d = H[h]
    d["p"] = [rank(t) for t in d["praw"]]
    d["up"] = rank(d["draw"][0])
    known = []
    for t in d["draw"]:
        if t == "?":
            break
        known.append(rank(t))
    d["dknown"] = known
    d["dq"] = "?" in d["draw"]
    d["pbust"] = total(d["p"]) > 21
print(f"filas en HANDS (snapshot): {len(hands_rows)}; manos de blackjack con cartas: {len(BJH)} (1-101, 103-112, 114-129)")

# ------------------------------------------------------------------ 2. RNG
print("\n=== 2. GENERADOR DE CARTAS ===")
clean = [c for h in BJH for c in (H[h]["p"][0], H[h]["p"][1], H[h]["up"])]
cnt = Counter(clean)
x = chi_gof(cnt, len(clean))
p = chi2_sf(x, 9)
TESTS.append(("T1 frecuencias (2 primeras del jugador + carta visible)", p))
print(f"T1 limpio n={len(clean)}: {dict(sorted(cnt.items()))}  chi2={x:.2f} gl=9 p={p:.3f}")
n10 = cnt[10]
e10 = len(clean) * 4 / 13
lo = binom_cdf(n10, len(clean), 4 / 13)
hi = 1 - binom_cdf(n10 - 1, len(clean), 4 / 13)
p = min(1, 2 * min(lo, hi))
TESTS.append(("T2 proporcion de dieces (limpio)", p))
print(f"T2 dieces {n10}/{len(clean)} = {n10/len(clean):.4f} (esperado {4/13:.4f}, {e10:.1f}) binomial exacta 2 colas p={p:.3f}")
ups = Counter(H[h]["up"] for h in BJH)
x = chi_gof(ups, len(BJH))
p = chi2_sf(x, 9)
TESTS.append(("T3 frecuencias carta visible del crupier", p))
print(f"T3 carta visible n={len(BJH)}: {dict(sorted(ups.items()))} chi2={x:.2f} p={p:.3f}")

allc = []
for h in BJH:
    allc += H[h]["p"] + ([rank(t) for t in H[h]["draw"] if t != "?"])
cnt_all = Counter(allc)
x = chi_gof(cnt_all, len(allc))
p = chi2_sf(x, 9)
TESTS.append(("T4 frecuencias todas las cartas vistas", p))
print(f"T4 todas n={len(allc)}: {dict(sorted(cnt_all.items()))} chi2={x:.2f} p={p:.3f}"
      f"  (solo CARDS.csv 1-100: n={sum(len(H[h]['p'])+len([t for t in H[h]['draw'] if t!='?']) for h in range(1,101))})")

# ordered sequences: player 1-112 (order known), dealer 1-100 known prefix
seqs = [H[h]["p"] for h in BJH] + [H[h]["dknown"] for h in BJH if H[h]["ordered"]]
mu = sum(r * p for r, p in P.items())
var = sum((r - mu) ** 2 * p for r, p in P.items())
same = exp = vs = 0.0
S = Q = 0.0
npairs = 0
for s in seqs:
    for a, b in zip(s, s[1:]):
        npairs += 1
        same += a == b
        exp += P[a]
        vs += P[a] * (1 - P[a])
        S += (a - mu) * (b - mu)
        Q += (a - mu) ** 2
z = (same - exp) / math.sqrt(vs)
p = norm_p2(z)
TESTS.append(("T5 mismo rango seguido (dentro de la mano)", p))
print(f"T5 pares consecutivos {npairs}: mismo rango {same:.0f} vs {exp:.1f} z={z:.2f} p={p:.3f}")
z = S / math.sqrt(var * Q)
p = norm_p2(z)
TESTS.append(("T6 correlacion lag-1 de valores (dentro de la mano)", p))
print(f"T6 correlacion lag-1 valores: r~{S/Q:.3f} z={z:.2f} p={p:.3f}  (estadistico martingala, valido con parada opcional)")
upstream = [H[h]["up"] for h in BJH]
S2 = sum((a - mu) * (b - mu) for a, b in zip(upstream, upstream[1:]))
Q2 = sum((a - mu) ** 2 for a in upstream[:-1])
z = S2 / math.sqrt(var * Q2)
p = norm_p2(z)
TESTS.append(("T7 correlacion carta visible mano i vs i+1", p))
print(f"T7 serie entre manos (carta visible i, i+1): r~{S2/Q2:.3f} z={z:.2f} p={p:.3f}")

grp = lambda r: 0 if r <= 6 else 1 if r <= 9 else 2 if r == 10 else 3
GP = [sum(P[r] for r in P if grp(r) == g) for g in range(4)]
holes = [(H[h]["up"], H[h]["dknown"][1]) for h in range(1, 101) if len(H[h]["dknown"]) >= 2]


def hole_stat(pairs):
    tab = Counter((grp(u), grp(o)) for u, o in pairs)
    ng = Counter(grp(u) for u, _ in pairs)
    return sum((tab[(g, k)] - ng[g] * GP[k]) ** 2 / (ng[g] * GP[k]) for g in ng for k in range(4)), ng


obs_h, ng = hole_stat(holes)
ge = 0
for _ in range(NSIM):
    sim = [(u, draw()) for u, _ in holes]
    ge += hole_stat(sim)[0] >= obs_h - 1e-12
p = (ge + 1) / (NSIM + 1)
TESTS.append(("T8 carta oculta vs carta visible", p))
tabh = Counter((grp(u), grp(o)) for u, o in holes)
print(f"T8 oculta|visible n={len(holes)} (grupos 2-6/7-9/10/A): tabla {[[tabh[(g,k)] for k in range(4)] for g in range(4)]}"
      f" stat={obs_h:.2f} p_MC={p:.3f}")


def pclass(c1, c2):
    t = total([c1, c2])
    return 0 if t <= 11 else 1 if t <= 16 else 2


def cont_stat(trip):
    tab = Counter((pclass(a, b), grp(u)) for a, b, u in trip)
    rr = Counter(pclass(a, b) for a, b, _ in trip)
    cc = Counter(grp(u) for _, _, u in trip)
    n = len(trip)
    return sum((tab[(i, j)] - rr[i] * cc[j] / n) ** 2 / (rr[i] * cc[j] / n) for i in rr for j in cc)


trip = [(H[h]["p"][0], H[h]["p"][1], H[h]["up"]) for h in BJH]
obs_c = cont_stat(trip)
ge = sum(cont_stat([(draw(), draw(), draw()) for _ in trip]) >= obs_c - 1e-12 for _ in range(NSIM))
p = (ge + 1) / (NSIM + 1)
TESTS.append(("T9 mano inicial del jugador vs carta visible", p))
print(f"T9 independencia total inicial jugador (<=11/12-16/17-21) x carta visible: chi2={obs_c:.2f} p_MC={p:.3f}")

# suits and identical cards
suited = [suit(t) for h in range(1, 101) for t in H[h]["praw"] + H[h]["draw"] if t != "?" and suit(t)]
sc = Counter(suited)
ns = len(suited)
x = sum((sc[s] - ns / 4) ** 2 / (ns / 4) for s in "SHDC")
p = chi2_sf(x, 3)
TESTS.append(("T10 palos uniformes", p))
print(f"T10 palos n={ns}: {dict(sc)} chi2={x:.2f} gl=3 p={p:.2e}")
red = sc["D"] + sc["H"]
pr_ = min(1, 2 * min(binom_cdf(red, ns, 0.5), 1 - binom_cdf(red - 1, ns, 0.5)))
print(f"    rojos (D+H) {red} / negros (S+C) {ns-red}: binomial 2 colas p={pr_:.3f} -> treboles leidos como picas (error de lectura)")
q = {s: sc[s] / ns for s in "SHDC"}
ident_ps, ident = [], 0
for h in range(1, 101):
    for s_ in (H[h]["praw"], [t for t in H[h]["draw"] if t != "?"]):
        for a, b in zip(s_, s_[1:]):
            if suit(a) and suit(b):
                ident_ps.append(q[suit(a)] / 13)
                ident += a.upper() == b.upper()
pm = pbinom_pmf(ident_ps)
p_up = sum(pm[ident:])
p_up_uniform = sum(pbinom_pmf([1 / 52] * len(ident_ps))[ident:])
TESTS.append(("T11 carta identica consecutiva (palo empirico)", min(1, 2 * min(p_up, sum(pm[:ident + 1])))))
print(f"T11 identicas consecutivas: {ident} de {len(ident_ps)} pares; esperado {sum(ident_ps):.2f} (palos empiricos) "
      f"p_sup={p_up:.3f}; con palos uniformes esperado {len(ident_ps)/52:.2f} p_sup={p_up_uniform:.3f}")
# identical pairs anywhere in the same hand
hk = []
obs_pairs = 0
for h in range(1, 101):
    toks = [t.upper() for t in H[h]["praw"] + H[h]["draw"] if t != "?" and suit(t)]
    hk.append(len(toks))
    obs_pairs += sum(c * (c - 1) // 2 for c in Counter(toks).values())
suits_l, w_l = list(q), [q[s] for s in q]


def sim_pairs():
    tot_ = 0
    for k in hk:
        cs = Counter((RNG.randrange(13), RNG.choices(suits_l, w_l)[0]) for _ in range(k))
        tot_ += sum(c * (c - 1) // 2 for c in cs.values())
    return tot_


sims = [sim_pairs() for _ in range(5000)]
p = (sum(s >= obs_pairs for s in sims) + 1) / 5001
TESTS.append(("T12 pares de cartas identicas en la misma mano", p))
print(f"T12 pares identicos en la misma mano: {obs_pairs} (media simulada {sum(sims)/len(sims):.2f}) p_sup_MC={p:.3f}")

# naturals of the player
nat = sum(sorted(H[h]["p"][:2]) == [10, 11] for h in BJH)
pn = 2 * P[10] * P[11]
p = min(1, 2 * min(binom_cdf(nat, len(BJH), pn), 1 - binom_cdf(nat - 1, len(BJH), pn)))
TESTS.append(("T13 naturales del jugador", p))
print(f"T13 naturales jugador {nat}/{len(BJH)} vs esperado {len(BJH)*pn:.2f} (p={pn:.4f}) binomial 2 colas p={p:.3f}")

# B11 five 2s: P(run >= 5 identical ranks in a player or dealer hand) with real strategy


def prun_player(up, L=5):
    from functools import lru_cache
    _, pbj = C.dealer_dist(up, False)

    @lru_cache(None)
    def f(hard, ace, n, last, run):
        if run >= L:
            return 1.0
        a = C.best(hard, ace, n, 0, up)[0]
        if a == "S":
            return 0.0
        res = 0.0
        for r, pr in P.items():
            nr = run + 1 if (r == last and r != 10) else 1
            nh, na = hard + C.val(r), ace or r == 11
            if nr >= L:
                res += pr
            elif a == "H" and C.tot(nh, na) <= 21:
                res += pr * f(nh, na, n + 1, r, nr)
        return res
    tot_ = 0.0
    for c1, p1 in P.items():
        for c2, p2 in P.items():
            if {c1, c2} == {10, 11}:
                continue
            tot_ += p1 * p2 * (1 - pbj) * f(C.val(c1) + C.val(c2), 11 in (c1, c2), 2, c2, 2 if (c1 == c2 and c1 != 10) else 1)
    return tot_


def prun_dealer(L=5):
    from functools import lru_cache

    @lru_cache(None)
    def f(hard, ace, last, run):
        if run >= L:
            return 1.0
        t = C.tot(hard, ace)
        if t >= 17:
            return 0.0
        return sum(pr * (1.0 if (r == last and r != 10 and run + 1 >= L) else
                         f(hard + C.val(r), ace or r == 11, r, run + 1 if (r == last and r != 10) else 1))
                   for r, pr in P.items())
    return sum(p1 * p2 * f(C.val(c1) + C.val(c2), 11 in (c1, c2), c2, 2 if (c1 == c2 and c1 != 10) else 1)
               for c1, p1 in P.items() for c2, p2 in P.items() if {c1, c2} != {10, 11})


pp = sum(pu * prun_player(u) for u, pu in P.items())
pd = prun_dealer()
ph = pp + pd
pany = 1 - (1 - ph) ** len(BJH)
print(f"B11 racha >=5 del mismo rango: por mano jugador {pp:.2e}, crupier {pd:.2e}; "
      f"P(alguna en {len(BJH)} manos) = {pany:.4f} (1 de {1/pany:.0f}); hallazgo post hoc")
TESTS.append(("T14 racha de 5 iguales (B11, mirando en cualquier sitio)", pany))

# ------------------------------------------------------------------ 3. dealer
print("\n=== 3. CRUPIER ===")
viol, checked = [], 0
for h in range(1, 101):
    d = H[h]
    k = d["dknown"]
    if d["pbust"]:
        if len(k) > 2:
            viol.append((h, "roba tras pasarse el jugador"))
        continue
    for i in range(2, len(k)):
        checked += 1
        if total(k[:i]) >= 17:
            viol.append((h, f"pide con {total(k[:i])} {'blando' if soft(k[:i]) else ''}"))
    if not d["dq"] and len(k) >= 2:
        checked += 1
        if total(k) < 17:
            viol.append((h, f"se planta con {total(k)}"))
s17 = [h for h in range(1, 101) if len(H[h]["dknown"]) >= 2 and not H[h]["pbust"]
       and any(total(H[h]["dknown"][:i]) == 17 and soft(H[h]["dknown"][:i]) for i in range(2, len(H[h]["dknown"]) + 1))]
print(f"Reglas del crupier: {checked} decisiones comprobadas, violaciones: {viol or 'ninguna'}; 17 blando visto en manos {s17}")
# B9: dealer panel misses the 4th card. prefix (known cards) + final total from HANDS text
B9 = {9: 21, 17: 23, 77: 19, 86: 26, 93: 19, 98: 25, 106: 22, 107: 19, 116: 24, 129: 19, 46: 17, 3: 24, 119: 19, 121: 23}
b9 = []
for h, fin in B9.items():
    pre = H[h]["dknown"] if H[h]["ordered"] else [rank(t) for t in H[h]["draw"]]
    t0 = total(pre)
    cand = [r for r in P if (total(pre + [r]) if total(pre + [r]) <= 21 else total(pre + [r])) == fin]
    ok = t0 < 17 and len(cand) > 0 and (fin > 21 or fin >= 17)
    if t0 == fin:  # all cards already on the panel: no missing card
        cand, ok = ["ninguna: el panel ya suma el total"], True
    b9.append((h, pre, t0, fin, cand, ok))
print("B9 (carta implicita): " + "; ".join(f"m{h} {t0}->{fin} falta {['A' if c==11 else c for c in cand]} {'OK' if ok else 'INCOHERENTE'}"
                                          for h, pre, t0, fin, cand, ok in b9))

# dealer outcome per hand (player not bust, dealer played). Exact from CARDS when complete, else DMAN (HANDS text)
R17 = set(range(17, 22))
DMAN = {2: {"bust", 17}, 3: "bust", 6: {18, 19, 20, 21}, 9: 21, 17: "bust", 20: R17, 23: R17, 25: {"bust", 17, 18, 19},
        29: R17, 35: {18, 19, 20, 21}, 39: {"bust", 17, 18, 19}, 42: {"bust", 17, 18, 19}, 45: {19, 20, 21}, 46: 17,
        48: {"bust", 17}, 55: "bust", 58: {"bust", 17, 18}, 60: R17, 62: {"bust", 17, 18, 19, 20}, 63: "bust",
        70: {"bust", 17, 18}, 74: 18, 77: 19, 78: {18, 19, 20, 21}, 80: {"bust", 17, 18, 19}, 86: "bust",
        88: {18, 19, 20, 21}, 91: {"bust", 17, 18, 19, 20}, 93: 19, 97: R17, 98: "bust",
        101: "bust", 104: 20, 105: 20, 106: "bust", 107: 19, 108: 20, 110: "bust", 111: 18, 112: 19,
        115: 18, 116: "bust", 117: 20, 118: "bust", 119: 19, 120: 19, 121: "bust", 122: 20, 124: "bust", 125: 20,
        126: 20, 127: 19, 128: 18, 129: 19}
for h, v in DMAN.items():  # panel cards of hands 105-129 must add up to the recorded final (B9 hands excepted)
    if h in EXTRA and h not in B9 and len(H[h]["draw"]) >= 3:
        t = total([rank(x) for x in H[h]["draw"]])
        assert (t > 21 and v == "bust") or t == v, (h, t, v)
SKIP = {4, 44, 75, 64, 103}  # player natural with dealer final unseen; 64/103 possible dealer BJ
outc = {}
for h in BJH:
    d = H[h]
    if d["pbust"] or h in SKIP:
        continue
    if h in DMAN:
        v = DMAN[h]
    elif d["ordered"] and not d["dq"] and len(d["dknown"]) >= 2:
        k = d["dknown"]
        if len(k) == 2 and sorted(k) == [10, 11]:
            continue  # dealer BJ (hand 50): not in the no-BJ model
        v = "bust" if total(k) > 21 else total(k)
    else:
        raise SystemExit(f"mano {h} sin anotar")
    outc[h] = v if isinstance(v, set) else {v}
det = {h: s for h, s in outc.items() if s <= {"bust"} or "bust" not in s}
amb = {h: s for h, s in outc.items() if h not in det}
pb = {h: C.dealer_dist(H[h]["up"], False)[0].get("bust", 0) for h in outc}
nb = sum(s == {"bust"} for s in det.values())
eb = sum(pb[h] for h in det)
pm = pbinom_pmf([pb[h] for h in det])
p = min(1, 2 * min(sum(pm[:nb + 1]), sum(pm[nb:])))
TESTS.append(("D1 tasa de pasarse del crupier", p))
lo_b, hi_b = nb / (len(det) + len(amb)), (nb + len(amb)) / (len(det) + len(amb))
e_all = sum(pb.values()) / len(outc)
print(f"D1 crupier jugo en {len(outc)} manos con dato: {len(det)} con 'se pasa/no se pasa' claro: {nb} se pasa vs {eb:.1f} esperado "
      f"({nb/len(det):.3f} vs {eb/len(det):.3f}); p={p:.3f}. Con {len(amb)} ambiguas: tasa entre {lo_b:.3f} y {hi_b:.3f}, modelo {e_all:.3f}")
by_up = {}
for h in det:
    u = H[h]["up"]
    a = by_up.setdefault(u, [0, 0, 0.0])
    a[0] += 1
    a[1] += det[h] == {"bust"}
    a[2] += pb[h]
print("   por carta visible (n, se pasa obs, esperado): " +
      ", ".join(f"{'A' if u==11 else u}:{a[0]}/{a[1]}/{a[2]:.1f}" for u, a in sorted(by_up.items())))
exact_nb = {h: next(iter(s)) for h, s in outc.items() if len(s) == 1 and s != {"bust"}}
obs_t = Counter(exact_nb.values())


def cond_nb(u):
    dd = C.dealer_dist(u, False)[0]
    nbp = 1 - dd.get("bust", 0)
    return {t: dd.get(t, 0) / nbp for t in R17}


exp_t = Counter()
for h in exact_nb:
    for t, v in cond_nb(H[h]["up"]).items():
        exp_t[t] += v
st = sum((obs_t[t] - exp_t[t]) ** 2 / exp_t[t] for t in R17)
dists = [cond_nb(H[h]["up"]) for h in exact_nb]
ge = 0
for _ in range(NSIM):
    sim = Counter(RNG.choices(list(d_), list(d_.values()))[0] for d_ in dists)
    ge += sum((sim[t] - exp_t[t]) ** 2 / exp_t[t] for t in R17) >= st - 1e-12
p = (ge + 1) / (NSIM + 1)
TESTS.append(("D2 total final del crupier (sin pasarse)", p))
print(f"D2 totales finales exactos sin pasarse n={len(exact_nb)}: obs {[obs_t[t] for t in sorted(R17)]} "
      f"esp {[round(exp_t[t],1) for t in sorted(R17)]} (17..21) chi2={st:.2f} p_MC={p:.3f}")

# dealer blackjack
bjst = {}
for h in BJH:
    d = H[h]
    if d["up"] not in (10, 11):
        continue
    if h in (103,):
        bjst[h] = "?"
    elif h == 104:
        bjst[h] = "no"  # final 20 visto
    elif not d["ordered"] and len(d["draw"]) >= 3:
        bjst[h] = "no"  # dealer drew a 3rd card
    elif d["ordered"] and len(d["dknown"]) >= 2:
        bjst[h] = "BJ" if sorted(d["dknown"][:2]) == [10, 11] else "no"
    elif len(d["p"]) >= 3:
        bjst[h] = "no"  # player got a hit/double card: B13 reveals a BJ before any card arrives
    else:
        bjst[h] = "?"
pbj_h = {h: (1 / 13 if H[h]["up"] == 10 else 4 / 13) for h in bjst}
lam0 = sum(pbj_h.values())
pm = pbinom_pmf(list(pbj_h.values()))
kc = sum(v == "BJ" for v in bjst.values())
ku = sum(v == "?" for v in bjst.values())
n10 = sum(H[h]["up"] == 10 for h in bjst)
nA = len(bjst) - n10
print(f"D3 BJ crupier: {n10} manos con 10 visible y {nA} con As; esperado {lam0:.2f} BJ; confirmados {kc} (mano "
      f"{[h for h,v in bjst.items() if v=='BJ']}), dudosos {ku} {[h for h,v in bjst.items() if v=='?']}")
p1 = sum(pm[:kc + 1])
p3 = sum(pm[:kc + ku + 1])
TESTS.append(("D3 frecuencia de BJ del crupier (cola baja, k=1)", p1))
print(f"   P(X<={kc})={p1:.4f}  P(X<={kc+ku})={p3:.4f} (binomial exacta de Poisson, una cola)")
print(f"   sobre todas las manos: {kc}/{len(BJH)} = {kc/len(BJH):.4f} (hasta {(kc+ku)/len(BJH):.4f}) vs {8/169:.4f}")


def f_ci(k, ps, a=0.025):
    def cdf_le(f, kk):
        return sum(pbinom_pmf([min(1, f * x) for x in ps])[:kk + 1])

    def bis(g):
        lo, hi = 0.0, 1 / max(ps)
        for _ in range(60):
            m = (lo + hi) / 2
            (lo, hi) = (m, hi) if g(m) else (lo, m)
        return (lo + hi) / 2
    up_ = bis(lambda f: cdf_le(f, k) > a)
    lo_ = 0.0 if k == 0 else bis(lambda f: 1 - cdf_le(f, k - 1) < a)
    return lo_, up_


# EV as function of dealer-BJ rate multiplier f (server hides/redraws a fraction 1-f of dealer BJs)
pnat = 2 * P[10] * P[11]
comp = {}
for u, pu in P.items():
    _, pbj = C.dealer_dist(u, False)
    enb = 0.0
    for c1, p1_ in P.items():
        for c2, p2_ in P.items():
            if {c1, c2} == {10, 11}:
                enb += p1_ * p2_ * C.RULES["bj_pay"]
            else:
                d = C.decide([c1, c2], u)
                enb += p1_ * p2_ * d["evs"][d["action"]]
    comp[u] = (pu, pbj, enb, -(1 - pnat))
ev_f = lambda f: sum(pu * (f * pbj * ebj + (1 - f * pbj) * enb) for pu, pbj, enb, ebj in comp.values())
HE = C.house_edge()
assert abs(ev_f(1) - HE) < 1e-12
q0 = 8 / 169
print(f"   EV segun tasa real de BJ del crupier: {q0*100:.3f}% -> {ev_f(1)*100:+.3f}%; 4.5% -> {ev_f(0.045/q0)*100:+.3f}%; "
      f"2% -> {ev_f(0.02/q0)*100:+.3f}%; 0% -> {ev_f(0)*100:+.3f}%; EV = 0 con tasa {ev_f(0)/(ev_f(0)-ev_f(1))*q0*100:.3f}%")
for lab, k in (("k=1", kc), (f"k={kc+ku}", kc + ku)):
    lo_, hi_ = f_ci(k, list(pbj_h.values()))
    print(f"   IC95% de la tasa (si {lab}): {lo_*q0*100:.2f}% a {hi_*q0*100:.2f}% -> EV {ev_f(hi_)*100:+.2f}% a {ev_f(lo_)*100:+.2f}%")
C.RULES["peek"] = False
he_enhc = C.house_edge()
C.RULES["peek"] = True
print(f"   Si doblar contra un BJ oculto pierde las 2 unidades (sin 'peek'): EV {he_enhc*100:+.3f}% (vs {HE*100:+.3f}%)")
d21 = sum(pu * (1 - pbj) * pnat * C.dealer_dist(u, False)[0].get(21, 0) for u, (pu, pbj, _, _) in comp.items())
print(f"   Si el natural contara como 21 normal (empata con 21 de 3+ cartas): EV {(HE-d21)*100:+.3f}%")
dn = []
for u in P:
    evd = 2 * sum(pr * C.ev(C.stand_dist(C.tot(11 + C.val(r), True), u)) for r, pr in P.items())
    dn.append(evd - 1)
print(f"   B2 doblar un natural (si el juego lo deja): cambia el EV de esa mano entre {min(dn):+.3f} y {max(dn):+.3f} unidades -> nunca conviene")

# ------------------------------------------------------------------ 4. payouts
print("\n=== 4. PAGOS Y SALDO ===")
rows = [hands_rows[k] for k in sorted(hands_rows)]
bad, gaps, mism = [], [], []
prev = None
for r in rows:
    h = int(r["hand_id"])
    cb, ca, net, bet = (float(r[k]) for k in ("capital_before", "capital_after", "net", "bet_total"))
    if ca - cb != net:
        bad.append((h, cb, ca, net))
    exp_net = {"gana": bet, "gana-1:1": bet, "pierde": -bet, "empate": 0}[r["result"]]
    if exp_net != net:
        mism.append((h, r["result"], bet, net))
    if prev is not None and cb != prev:
        gaps.append((h, prev, cb))
    prev = ca
nets = [float(r["net"]) for r in rows]
print(f"filas {len(rows)}; capital_after-capital_before != net: {bad or 'ninguna'}")
print(f"net incoherente con resultado y apuesta: {mism or 'ninguno'}")
print(f"saltos de saldo entre filas (antes != despues de la anterior): {gaps or 'ninguno'}")
print(f"saldo 374000 -> {rows[-1]['capital_after']}: diferencia {float(rows[-1]['capital_after'])-374000:+.0f}; suma de net {sum(nets):+.0f}")
nats = [(int(r["hand_id"]), r["bet_total"], r["net"]) for r in rows if r["result"] == "gana-1:1" or r["decision"] == "BJ"]
dbl = [(int(r["hand_id"]), r["result"], r["bet_total"], r["net"]) for r in rows if r["decision"].startswith("D")]
print(f"naturales (todas 1:1): {nats}")
print(f"dobles: {len(dbl)}: ganados {sum(d[1]=='gana' for d in dbl)}, empatados {sum(d[1]=='empate' for d in dbl)}, "
      f"perdidos {sum(d[1]=='pierde' for d in dbl)}; todos con net = +-apuesta total o 0")
print(f"empates: {[int(r['hand_id']) for r in rows if r['result']=='empate']} (todos net 0)")
dps, dres = [], Counter()
for r in rows:
    h = int(r["hand_id"])
    if r["decision"].startswith("D") and h in H:
        c1, c2, u = H[h]["p"][0], H[h]["p"][1], H[h]["up"]
        a = C.best(C.val(c1) + C.val(c2), 11 in (c1, c2), 2, 0, u)[0]
        dd = C.hand_probs(c1, c2, u)
        dps.append(sum(v for k, v in dd.items() if k[1] > 0))
        dres[r["result"]] += 1
        if a != "D":
            print(f"   mano {h}: se doblo pero la jugada optima era {a}")
pm = pbinom_pmf(dps)
print(f"D4 dobles: ganados {dres['gana']} de {len(dps)} vs esperado {sum(dps):.2f}; P(X<={dres['gana']})={sum(pm[:dres['gana']+1]):.3f}")
TESTS.append(("D4 dobles ganados", min(1, 2 * min(sum(pm[:dres['gana'] + 1]), sum(pm[dres['gana']:])))))

# outcome given the deal and overall result vs model
_, tot_d = C.round_probs()
mu0 = sum(k[1] * v for k, v in tot_d.items())
var0 = sum(k[1] ** 2 * v for k, v in tot_d.items()) - mu0 ** 2
dev = vv = 0.0
units = []
for h in BJH:
    r = hands_rows[h]
    base = float(r["bet_total"]) / (2 if r["decision"].startswith("D") else 1)
    o = float(r["net"]) / base
    units.append(o)
    dd = C.hand_probs(H[h]["p"][0], H[h]["p"][1], H[h]["up"])
    e = sum(k[1] * v for k, v in dd.items())
    dev += o - e
    vv += sum(k[1] ** 2 * v for k, v in dd.items()) - e ** 2
units.append(0.0)  # hand 113: push, cards unseen
z_c = dev / math.sqrt(vv)
dev5 = vv5 = 0.0
for h in BJH:
    if float(hands_rows[h]["bet_total"]) >= 5000:
        r = hands_rows[h]
        o = float(r["net"]) / (float(r["bet_total"]) / (2 if r["decision"].startswith("D") else 1))
        dd = C.hand_probs(H[h]["p"][0], H[h]["p"][1], H[h]["up"])
        e = sum(k[1] * v for k, v in dd.items())
        dev5 += o - e
        vv5 += sum(k[1] ** 2 * v for k, v in dd.items()) - e ** 2
n5 = sum(float(hands_rows[h]["bet_total"]) >= 5000 for h in BJH)
print(f"Z1b solo manos a 5.000 ({n5}): obs-esp = {dev5:+.2f} unidades, z={dev5/math.sqrt(vv5):.2f} (la casa no 'aprieta' al subir la apuesta)")
p = norm_p2(z_c)
TESTS.append(("Z1 resultado dado el reparto vs modelo", p))
n_u = len(units)
m_u = sum(units) / n_u
sd_u = math.sqrt(sum((u - m_u) ** 2 for u in units) / (n_u - 1))
z_u = (sum(units) - n_u * mu0) / math.sqrt(n_u * var0)
p = norm_p2(z_u)
TESTS.append(("Z2 resultado total por unidad vs EV -3,34%", p))
print(f"Z1 resultado dado el reparto ({len(BJH)} manos): obs-esp = {dev:+.2f} unidades, z={z_c:.2f}, p={norm_p2(z_c):.3f}")
print(f"Z2 por unidad base ({n_u} manos BJ): media {m_u:+.4f} (IC95 {m_u-1.96*sd_u/math.sqrt(n_u):+.3f} a {m_u+1.96*sd_u/math.sqrt(n_u):+.3f}) "
      f"vs modelo {mu0:+.4f}; z={z_u:.2f} p={norm_p2(z_u):.3f}")
pl = sum(v for k, v in tot_d.items() if k[1] < 0)
ls = cur = 0
for r in rows:
    cur = cur + 1 if float(r["net"]) < 0 else 0
    ls = max(ls, cur)
st_ = [1.0] + [0.0] * (ls - 1)
hit = 0.0
for _ in range(len(rows)):
    new = [0.0] * ls
    for s, v in enumerate(st_):
        new[0] += v * (1 - pl)
        if s + 1 >= ls:
            hit += v * pl
        else:
            new[s + 1] += v * pl
    st_ = new
print(f"Racha de derrotas mas larga {ls}; P(racha >= {ls} en {len(rows)} manos | p_perder={pl:.4f}) = {hit:.3f}")

# ------------------------------------------------------------------ 5. roulette
print("\n=== 5. RULETA ===")
rl = [r for r in rows if r["game"] == "ruleta"]
print(f"giros registrados con apuesta: {len(rl)} -> {[(r['hand_id'], r['decision'], r['dealer_visible'], r['net']) for r in rl]}")
print("historial visto al sentarse (FINDINGS): 2, 4, 10, 1, 34, 34 -> 7 resultados conocidos en total")
for k, pay in ((1, 35), (2, 17), (18, 1)):
    print(f"   EV apuesta {k} numeros {pay}:1 = {(k*pay-(38-k))/38*100:+.3f}%")
print(f"jackpot sillas blancas 18.000.000 / 36 = {18_000_000/36:,.0f} (= apuesta maxima 500.000 x pago total de un pleno 36)")
print(f"jackpot sillas negras 3.600.000 / 36 = {3_600_000/36:,.0f};  18.000.000/3.600.000 = {18_000_000/3_600_000:g}")

# ------------------------------------------------------------------ 6. power
print("\n=== 6. POTENCIA ===")
res_var = 0.0
for u, pu in P.items():
    for c1, p1_ in P.items():
        for c2, p2_ in P.items():
            dd = C.hand_probs(c1, c2, u)
            e = sum(k[1] * v for k, v in dd.items())
            res_var += pu * p1_ * p2_ * (sum(k[1] ** 2 * v for k, v in dd.items()) - e ** 2)
za, zb = 1.959964, 0.841621
n1 = ((za + zb) * math.sqrt(var0) / 0.01) ** 2
n2 = ((za + zb) * math.sqrt(res_var) / 0.01) ** 2
print(f"modelo: media {mu0:+.5f}, varianza por mano {var0:.4f} (sd {math.sqrt(var0):.4f}); varianza residual dado el reparto {res_var:.4f}")
print(f"detectar 1 punto de EV (2 colas 5%, potencia 80%): {n1:,.0f} manos ({n1*25/3600:,.0f}-{n1*30/3600:,.0f} h a 25-30 s); "
      f"solo 'resultado dado el reparto': {n2:,.0f} manos ({n2*25/3600:,.0f}-{n2*30/3600:,.0f} h)")
for p0 in (0.045, q0):
    for alt in ("1 cola", "2 colas"):
        a_ = 0.05 if alt == "1 cola" else 0.025
        first = None
        last_bad = 0
        for n in range(20, 3000):
            c = -1
            while binom_cdf(c + 1, n, p0) <= a_:
                c += 1
            powr = binom_cdf(c, n, 0.02) if c >= 0 else 0.0
            if powr >= 0.8 and first is None:
                first = n
            if powr < 0.8:
                last_bad = n
        print(f"BJ crupier 2% vs {p0*100:.2f}% ({alt}, alfa 5%, potencia 80%, binomial exacta): primera n={first}, "
              f"siempre >=80% desde n={last_bad+1} ({(last_bad+1)*25/3600:.1f}-{(last_bad+1)*30/3600:.1f} h); faltan "
              f"{last_bad+1-len(BJH)} manos sobre las {len(BJH)}, coste esperado a 1.000: {(last_bad+1-len(BJH))*-mu0*1000:,.0f} fichas")

# ------------------------------------------------------------------ Holm
print("\n=== HOLM (todas las pruebas) ===")
m = len(TESTS)
srt = sorted(TESTS, key=lambda t: t[1])
run = 0.0
for i, (name, p) in enumerate(srt):
    run = max(run, min(1.0, (m - i) * p))
    print(f"{name:58s} p={p:.4f}  p_Holm={run:.4f}")
