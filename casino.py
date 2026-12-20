"""GTAHUB Orion casino analysis: exact blackjack engine (infinite deck), roulette EV, hand log + stats.

Usage:
  python casino.py edge                      # house edge of current RULES under the risk cap
  python casino.py bj A,7 9 [--split]        # best action for player cards vs dealer upcard
  python casino.py probs                     # probability of every outcome, per upcard and per starting hand
  python casino.py chart                     # basic-strategy chart for current RULES
  python casino.py roulette                  # EV of every roulette bet
  python casino.py log k=v k=v ...           # append a hand to HANDS.csv and refresh STATISTICS.json
  python casino.py stats                     # print stats
  python casino.py test                      # self-check
"""
import csv, json, math, sys, datetime
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).parent
DATA = HERE / "datos"
CAPITAL_START = 374_000
MAX_SESSION_LOSS = CAPITAL_START  # el usuario quitó el límite de pérdidas (20-12)
FLOOR = CAPITAL_START - MAX_SESSION_LOSS  # 0
BASE_BET = 5_000
MAX_RISK_HAND = None  # user removed the cap (2026-12-20 08:4x): self-regulated, flat 1.000 base

# Rules: edit when observed in game (see STRATEGY.md for which ones are confirmed).
RULES = dict(
    h17=False,         # felt says dealer stands on all 17s (to be confirmed)
    bj_pay=1.0,        # OBSERVED hand 4: natural paid 1:1 although felt says 3 to 2
    peek=True,         # dealer checks hole card for BJ (to be confirmed)
    das=True,          # cap removed; to be confirmed in game
    max_split=0,       # OBSERVED hand 14: pair 4,4 offers no split option (only hit/stand/double)
    split_aces_one_card=True,
    surrender=False,
)

P = {r: 1 / 13 for r in range(2, 10)}
P[10] = 4 / 13
P[11] = 1 / 13  # 11 = ace


def val(r):
    return 1 if r == 11 else r


def tot(hard, ace):
    return hard + 10 if ace and hard + 10 <= 21 else hard


def parse_card(s):
    s = s.strip().upper()
    if s in ("A", "AS", "1", "11"):
        return 11
    if s in ("J", "Q", "K", "T", "10"):
        return 10
    return int(s)


@lru_cache(None)
def dealer_from(hard, ace, h17):
    soft = ace and hard + 10 <= 21
    t = hard + 10 if soft else hard
    if t > 21:
        return (("bust", 1.0),)
    if t >= 18 or (t == 17 and not (soft and h17)):
        return ((t, 1.0),)
    res = defaultdict(float)
    for r, p in P.items():
        for k, v in dealer_from(hard + val(r), ace or r == 11, h17):
            res[k] += p * v
    return tuple(res.items())


@lru_cache(None)
def dealer_dist(up, h17):
    """Dealer final totals given upcard, conditioned on no dealer blackjack; plus P(dealer BJ)."""
    res, pbj = defaultdict(float), 0.0
    for h, p in P.items():
        if {up, h} == {10, 11}:
            pbj += p
            continue
        for k, v in dealer_from(val(up) + val(h), up == 11 or h == 11, h17):
            res[k] += p * v
    return {k: v / (1 - pbj) for k, v in res.items()}, pbj


def stand_dist(t, up):
    if t > 21:
        return {-1: 1.0}
    dd, _ = dealer_dist(up, RULES["h17"])
    w = sum(v for k, v in dd.items() if k == "bust" or k < t)
    l = sum(v for k, v in dd.items() if k != "bust" and k > t)
    return {1: w, -1: l, 0: max(0.0, 1 - w - l)}


def ev(d):
    return sum(k * v for k, v in d.items())


@lru_cache(None)
def best(hard, ace, n, split, up):
    """Optimal play (no dealer BJ). split: 0 normal hand, 1 split hand, 2 split aces. Returns (action, {action: dist})."""
    t = tot(hard, ace)
    opts = {"S": stand_dist(t, up)}
    if t < 21 and split != 2:
        hit = defaultdict(float)
        for r, p in P.items():
            nh, na = hard + val(r), ace or r == 11
            if tot(nh, na) > 21:
                hit[-1] += p
            else:
                a, o = best(nh, na, n + 1, split, up)
                for k, v in o[a].items():
                    hit[k] += p * v
        opts["H"] = dict(hit)
    if n == 2 and (split == 0 or (split == 1 and RULES["das"])) and t < 21:
        dbl = defaultdict(float)
        for r, p in P.items():
            for k, v in stand_dist(tot(hard + val(r), ace or r == 11), up).items():
                dbl[2 * k] += p * v
        opts["D"] = dict(dbl)
    if RULES["surrender"] and n == 2 and split == 0:
        opts["R"] = {-0.5: 1.0}
    a = max(opts, key=lambda k: ev(opts[k]))
    return a, opts


def split_ev(c, up):
    """EV (in base units, both hands) of splitting pair c,c once; per-hand outcome dist."""
    hand = defaultdict(float)
    for r, p in P.items():
        if c == 11 and RULES["split_aces_one_card"]:
            a, o = best(1 + val(r), True, 2, 2, up)
        else:
            a, o = best(val(c) + val(r), c == 11 or r == 11, 2, 1, up)
        for k, v in o[a].items():
            hand[k] += p * v
    return 2 * ev(hand), dict(hand)


def decide(cards, up, can_split=True):
    """Best action for current hand. Returns dict with action, ev per option, outcome probs."""
    hard = sum(val(c) for c in cards)
    ace = 11 in cards
    n = len(cards)
    a, o = best(hard, ace, n, 0, up)
    evs = {k: ev(v) for k, v in o.items()}
    probs = {k: (sum(x for kk, x in v.items() if kk > 0), sum(x for kk, x in v.items() if kk < 0),
                 v.get(0, 0.0)) for k, v in o.items()}
    if can_split and n == 2 and cards[0] == cards[1] and RULES["max_split"] >= 1:
        sev, hd = split_ev(cards[0], up)
        evs["P"] = sev
        probs["P"] = (sum(x for kk, x in hd.items() if kk > 0), sum(x for kk, x in hd.items() if kk < 0), hd.get(0, 0.0))
    _, pbj = dealer_dist(up, RULES["h17"])
    if not RULES["peek"]:  # ENHC: extra stake on D/P is lost to a dealer BJ
        stake = {"S": 1, "H": 1, "D": 2, "P": 2, "R": 1}
        evs = {k: (1 - pbj) * v - pbj * stake[k] for k, v in evs.items()}
    best_a = max(evs, key=evs.get)
    return dict(action=best_a, evs=evs, probs=probs, p_dealer_bj=pbj)


def house_edge():
    """Expected value per round of the full game (base units), optimal play under RULES."""
    total = 0.0
    for up, pu in P.items():
        _, pbj = dealer_dist(up, RULES["h17"])
        for c1, p1 in P.items():
            for c2, p2 in P.items():
                p = pu * p1 * p2
                if {c1, c2} == {10, 11}:
                    total += p * (1 - pbj) * RULES["bj_pay"]
                    continue
                d = decide([c1, c2], up)
                e = d["evs"][d["action"]]
                total += p * (e if not RULES["peek"] else (1 - pbj) * e - pbj)
    return total


def hand_probs(c1, c2, up):
    """Outcome probabilities of one starting hand vs upcard, optimal play, counted from the deal
    (dealer BJ included). Keys: (kind, net). Assumes peek and no split (as observed)."""
    _, pbj = dealer_dist(up, RULES["h17"])
    if {c1, c2} == {10, 11}:
        return {("natural", RULES["bj_pay"]): 1 - pbj, ("natural vs BJ", 0): pbj}
    a, o = best(val(c1) + val(c2), 11 in (c1, c2), 2, 0, up)
    d = {("BJ crupier", -1): pbj}
    for k, v in o[a].items():
        d[("doble" if a == "D" else "normal", k)] = (1 - pbj) * v
    return d


def round_probs():
    """Outcome distribution of a whole round, per upcard and overall."""
    by_up = {}
    for up in P:
        d = defaultdict(float)
        for c1, p1 in P.items():
            for c2, p2 in P.items():
                for k, v in hand_probs(c1, c2, up).items():
                    d[k] += p1 * p2 * v
        by_up[up] = d
    total = defaultdict(float)
    for up, pu in P.items():
        for k, v in by_up[up].items():
            total[k] += pu * v
    return by_up, total


def probs_report():
    pct = lambda x: f"{x * 100:5.1f}"
    up_name = lambda u: "A" if u == 11 else str(u)
    by_up, total = round_probs()
    out = ["## Reparto de resultados de una mano (estrategia óptima, reglas GTAHUB)", "",
           "| Resultado | Neto | Probabilidad |", "|---|---|---|"]
    for (kind, net), v in sorted(total.items(), key=lambda x: (-x[0][1], x[0][0])):
        out.append(f"| {kind} | {net:+g} | {pct(v)} % |")
    out += [f"| **EV** | | **{sum(k[1] * v for k, v in total.items()) * 100:+.2f} %** |", "",
            "## Por carta visible del crupier", "",
            "| Crupier | Ganas | Empatas | Pierdes | EV | Crupier se pasa |", "|---|---|---|---|---|---|"]
    for up in sorted(by_up, key=lambda u: (u == 11, u)):
        d = by_up[up]
        w = sum(v for k, v in d.items() if k[1] > 0)
        l = sum(v for k, v in d.items() if k[1] < 0)
        dd, pbj = dealer_dist(up, RULES["h17"])
        out.append(f"| {up_name(up)} | {pct(w)} % | {pct(1 - w - l)} % | {pct(l)} % | "
                   f"{sum(k[1] * v for k, v in d.items()) * 100:+.1f} % | {pct(dd.get('bust', 0) * (1 - pbj))} % |")
    out += ["", "## Por mano inicial (ganas / empatas / pierdes, %, y jugada)", "",
            "| Mano | " + " | ".join(up_name(u) for u in sorted(P, key=lambda u: (u == 11, u))) + " |",
            "|---|" + "---|" * len(P)]
    rows = [(f"{t}", (min(10, t - 2), t - min(10, t - 2))) for t in range(4, 21)]  # hard 4..20 (pairs = hard)
    rows += [("A,A", (11, 11))] + [(f"A,{x}", (11, x)) for x in range(2, 10)] + [("BJ", (11, 10))]
    for name, (c1, c2) in rows:
        cells = []
        for up in sorted(P, key=lambda u: (u == 11, u)):
            d = hand_probs(c1, c2, up)
            w = sum(v for k, v in d.items() if k[1] > 0)
            l = sum(v for k, v in d.items() if k[1] < 0)
            a = "BJ" if name == "BJ" else best(val(c1) + val(c2), 11 in (c1, c2), 2, 0, up)[0]
            cells.append(f"{w * 100:.0f}/{max(0.0, 1 - w - l) * 100:.0f}/{l * 100:.0f} {a}")
        out.append(f"| {name} | " + " | ".join(cells) + " |")
    return "\n".join(out)


LABEL = {"S": "PLANTARSE", "H": "PEDIR", "D": "DOBLAR", "P": "SEPARAR", "R": "RENDIRSE"}


def chart():
    ups = [2, 3, 4, 5, 6, 7, 8, 9, 10, 11]
    head = "      " + " ".join(f"{('A' if u == 11 else u):>2}" for u in ups)
    out = ["DURAS", head]
    for t in range(8, 18):
        cards = [10, t - 10] if t >= 12 else [t - 2, 2] if t - 2 != 2 else [3, 5]
        out.append(f"{t:>5} " + " ".join(f"{decide(cards, u, False)['action']:>2}" for u in ups))
    out += ["BLANDAS", head]
    for x in range(2, 10):
        out.append(f"  A,{x} " + " ".join(f"{decide([11, x], u, False)['action']:>2}" for u in ups))
    out += ["PAREJAS", head]
    for x in [2, 3, 4, 5, 6, 7, 8, 9, 10, 11]:
        out.append(f"{('A' if x == 11 else x):>3},{('A' if x == 11 else x):<2}" + " ".join(f"{decide([x, x], u)['action']:>2}" for u in ups))
    return "\n".join(out)


ROULETTE = {  # American wheel (0 and 00) observed in game: 38 pockets
    "pleno (1 numero, 35:1)": (1, 35), "caballo (2, 17:1)": (2, 17), "transversal (3, 11:1)": (3, 11),
    "cuadro (4, 8:1)": (4, 8), "cinco 0-00-1-2-3 (6:1)": (5, 6), "seisena (6, 5:1)": (6, 5),
    "docena/columna (12, 2:1)": (12, 2), "rojo/negro/par/impar/1-18/19-36 (18, 1:1)": (18, 1),
}


# ---------------- log + stats ----------------
FIELDS = ["hand_id", "timestamp", "game", "table", "capital_before", "bet_total", "player_cards", "dealer_visible",
          "decision", "p_win", "p_loss", "p_push", "ev_est", "result", "net", "capital_after", "notes"]


def read_hands():
    f = DATA / "HANDS.csv"
    if not f.exists():
        return []
    with f.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def log(kv):
    rows = read_hands()
    row = {k: "" for k in FIELDS}
    pc, up = kv.pop("pc", None), kv.pop("up", None)
    if pc and up:  # blackjack: fill probabilities/EV of the optimal first decision from the first two cards
        cards = [parse_card(x) for x in pc.split(",")]
        if sorted(cards) == [10, 11]:
            _, pbj = dealer_dist(parse_card(up), RULES["h17"])
            row.update(decision="BJ", p_win=f"{1 - pbj:.3f}", p_loss="0", p_push=f"{pbj:.3f}",
                       ev_est=f"{(1 - pbj) * RULES['bj_pay'] * BASE_BET:.0f}")
        else:
            d = decide(cards, parse_card(up))
            w, l, p = d["probs"][d["action"]]
            row.update(decision=d["action"], p_win=f"{w:.3f}", p_loss=f"{l:.3f}", p_push=f"{p:.3f}",
                       ev_est=f"{d['evs'][d['action']] * BASE_BET:.0f}")
    row.update(kv)
    row["hand_id"] = str(len(rows) + 1)
    row["timestamp"] = datetime.datetime.now().isoformat(timespec="seconds")
    with (DATA / "HANDS.csv").open("a", newline="", encoding="utf-8") as fh:
        csv.DictWriter(fh, FIELDS).writerow(row)
    s = stats()
    print(json.dumps({k: s[k] for k in ("hands", "net", "capital", "stop", "stop_reason")}, ensure_ascii=False))


def stats():
    rows = [r for r in read_hands() if r["net"] not in ("", "unknown")]
    nets = [float(r["net"]) for r in rows]
    bets = [float(r["bet_total"] or 0) for r in rows]
    evs = [float(r["ev_est"]) for r in rows if r["ev_est"] not in ("", "unknown")]
    n = len(nets)
    cum, peak, mdd = 0.0, 0.0, 0.0
    for x in nets:
        cum += x
        peak = max(peak, cum)
        mdd = max(mdd, peak - cum)
    mean = sum(nets) / n if n else 0.0
    sd = math.sqrt(sum((x - mean) ** 2 for x in nets) / (n - 1)) if n > 1 else 0.0
    half = 1.96 * sd / math.sqrt(n) if n > 1 else 0.0
    cap = float(rows[-1]["capital_after"]) if rows and rows[-1]["capital_after"] else CAPITAL_START + sum(nets)
    by_game = defaultdict(lambda: {"hands": 0, "net": 0.0, "wagered": 0.0})
    for r, x, b in zip(rows, nets, bets):
        g = by_game[r["game"]]
        g["hands"] += 1
        g["net"] += x
        g["wagered"] += b
    stop_reason = ""
    if cap <= FLOOR:
        stop_reason = f"saldo {cap:.0f} <= suelo {FLOOR}"
    elif -sum(nets) >= MAX_SESSION_LOSS:
        stop_reason = f"perdida {-sum(nets):.0f} >= {MAX_SESSION_LOSS}"
    s = dict(
        hands=n, wins=sum(x > 0 for x in nets), losses=sum(x < 0 for x in nets), pushes=sum(x == 0 for x in nets),
        net=sum(nets), wagered=sum(bets), roi=(sum(nets) / sum(bets) if sum(bets) else 0.0),
        mean_per_hand=mean, sd_per_hand=sd, ci95_mean=[mean - half, mean + half],
        max_drawdown=mdd, expected_net_from_ev=sum(evs), capital=cap, capital_start=CAPITAL_START,
        floor=FLOOR, max_session_loss=MAX_SESSION_LOSS, by_game=by_game,
        stop=bool(stop_reason), stop_reason=stop_reason, updated=datetime.datetime.now().isoformat(timespec="seconds"),
    )
    (DATA / "STATISTICS.json").write_text(json.dumps(s, indent=2, ensure_ascii=False), encoding="utf-8")
    return s


def test():
    saved = dict(RULES)
    RULES.update(h17=False, bj_pay=1.5, peek=True, das=True, max_split=1, surrender=False)
    best.cache_clear()
    def act(c, u):
        return decide([parse_card(x) for x in c.split(",")], parse_card(u))["action"]
    assert act("10,6", "10") == "H"
    assert act("10,2", "2") == "H" and act("10,2", "4") == "S"
    assert act("6,5", "6") == "D" and act("9,2", "10") == "D"
    assert act("8,8", "10") == "P" and act("9,9", "7") == "S"
    assert act("10,10", "6") == "S" and act("A,7", "9") == "H"
    tot_p = sum(dealer_dist(7, False)[0].values())
    assert abs(tot_p - 1) < 1e-9
    he = house_edge()
    assert -0.012 < he < -0.002, he
    print(f"ok, EV reglas estándar: {he * 100:.2f} %".replace(".", ","))
    RULES.clear(); RULES.update(saved); best.cache_clear()
    print(f"EV reglas GTAHUB observadas: {house_edge() * 100:.3f} %".replace(".", ","))
    _, total = round_probs()
    assert abs(sum(total.values()) - 1) < 1e-9
    assert abs(sum(k[1] * v for k, v in total.items()) - house_edge()) < 1e-9
    print("ok, reparto de resultados suma 1 y su EV coincide")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "test"
    if cmd == "test":
        test()
    elif cmd == "edge":
        print(f"EV por mano (unidades de apuesta base): {house_edge() * 100:.3f}%  reglas={RULES}")
    elif cmd == "probs":
        print(probs_report())
    elif cmd == "chart":
        print(chart())
    elif cmd == "bj":
        cards = [parse_card(x) for x in sys.argv[2].split(",")]
        d = decide(cards, parse_card(sys.argv[3]), can_split="--nosplit" not in sys.argv)
        print(f"{LABEL[d['action']]}  " + "  ".join(f"{k}:{v:+.4f}" for k, v in sorted(d["evs"].items(), key=lambda x: -x[1])))
        w, l, p = d["probs"].get(d["action"], (0, 0, 0))
        print(f"p_win={w:.3f} p_loss={l:.3f} p_push={p:.3f} p_dealerBJ={d['p_dealer_bj']:.3f}")
    elif cmd == "roulette":
        for name, (k, pay) in ROULETTE.items():
            print(f"{name:45s} EV = {(k * pay - (38 - k)) / 38 * 100:+.2f}%")
    elif cmd == "log":
        log(dict(a.split("=", 1) for a in sys.argv[2:]))
    elif cmd == "stats":
        print(json.dumps(stats(), indent=2, ensure_ascii=False))
