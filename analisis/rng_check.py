"""RNG check on observed blackjack cards (CARDS.csv). Ranks: 2-9, 10 (any ten-value), A."""
import csv, math
from pathlib import Path

rows = list(csv.DictReader((Path(__file__).resolve().parent.parent / "datos" / "CARDS.csv").open(encoding="utf-8")))
P = {str(r): 1 / 13 for r in range(2, 10)}; P["10"] = 4 / 13; P["A"] = 1 / 13
def rank(c):
    c = c.rstrip("SHDC") if len(c) > 1 and c[-1] in "SHDC" else c
    return "10" if c in ("10", "J", "Q", "K", "T") else c
raw = [[c for c in r[k].split() if c != "?"] for r in rows for k in ("player_seq", "dealer_seq")]
seqs = [[rank(c) for c in s] for s in raw]
cards = [c for s in seqs for c in s]
n = len(cards)
chi = sum((sum(c == k for c in cards) - n * p) ** 2 / (n * p) for k, p in P.items())
print(f"cartas observadas: {n}")
print("frecuencias:", {k: sum(c == k for c in cards) for k in P}, " esperado por rango 2-9/A:", round(n / 13, 1), "diez:", round(4 * n / 13, 1))
print(f"chi2 frecuencias = {chi:.2f} (gl=9, critico 5% = 16.92)")
# consecutive same rank within each sequence
same = trans = 0
exp = 0.0
for s in seqs:
    for a, b in zip(s, s[1:]):
        trans += 1
        same += a == b
        exp += P[a]
var = sum(P[a] * (1 - P[a]) for s in seqs for a, _ in zip(s, s[1:]))
z = (same - exp) / math.sqrt(var) if var else 0
print(f"transiciones dentro de mano: {trans}, mismo rango seguido: {same}, esperado {exp:.1f}, z = {z:.2f}")

# adjacent rank (|a-b|<=1, A=1 or 11 treated as 1) vs expectation
num = lambda c: 1 if c == "A" else int(c)
adj = sum(abs(num(a) - num(b)) <= 1 for s in seqs for a, b in zip(s, s[1:]))
padj = lambda a: sum(p for k, p in P.items() if abs(num(k) - num(a)) <= 1)
eadj = sum(padj(a) for s in seqs for a, _ in zip(s, s[1:]))
print(f"rango adyacente (|a-b|<=1) seguido: {adj}, esperado {eadj:.1f}")
# identical cards (rank+suit) in a row, only where suits recorded
ident = tot_s = 0
for s in raw:
    for a, b in zip(s, s[1:]):
        if a[-1] in "SHDC" and b[-1] in "SHDC":
            tot_s += 1
            ident += a == b
print(f"cartas identicas (rango+palo) seguidas: {ident} de {tot_s} pares con palo (esperado {tot_s/52:.2f})")
