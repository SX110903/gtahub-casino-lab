# Independent check of the strategy agent's key numbers (exact absorbing chain, units of 1,000).
import numpy as np, math
G, S = 1000, 349
def solve(moves):
    # moves(b) -> list of (prob, delta); returns P(reach >= G) from S
    n = G  # transient states 1..G-1 (0 = ruin)
    A = np.eye(n); rhs = np.zeros(n)
    for b in range(1, G):
        for p, d in moves(b):
            t = b + d
            if t >= G: rhs[b] += p
            elif t > 0: A[b, t] -= p
    A[0, 0] = 1
    x = np.linalg.solve(A, rhs)
    return x[S]
straight = lambda k: (lambda b: [(1/38, 35*min(k, b)), (37/38, -min(k, b))])
split    = lambda k: (lambda b: [(2/38, 17*min(k, b)), (36/38, -min(k, b))])
def justo(b):
    k = min(20, math.ceil((G - b) / 35), b)
    return [(1/38, 35*k), (37/38, -k)]
bj = [(0.03563, -2), (0.44582, -1), (0.08627, 0), (0.38090, 1), (0.05138, 2)]  # agent's table, with doubles
bjm = lambda k: (lambda b: [(p, d*k) if 2*k <= b or d > -2 else (p, -b) for p, d in bj])
for name, m in [("pleno 12k fijo", straight(12)), ("pleno 20k fijo", straight(20)), ("caballo 20k fijo", split(20)),
                ("pleno justo", justo), ("BJ 5k", bjm(5)), ("BJ 10k", bjm(10))]:
    print(f"{name:18s} {100*solve(m):7.3f} %")
print("techo 349/1000 =", 34.9, "%")
