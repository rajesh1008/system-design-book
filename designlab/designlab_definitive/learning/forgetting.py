"""Catastrophic forgetting in miniature: logistic regression trained on task A, then fine-tuned on task B,
with and without replay of task A data. Pure Python, deterministic."""
import math, random

def make(rng, n, center_pos, center_neg):
    xs = []
    for _ in range(n):
        y = rng.random() < 0.5; c = center_pos if y else center_neg
        xs.append(([c[0] + rng.gauss(0, 0.7), c[1] + rng.gauss(0, 0.7)], int(y)))
    return xs

def train(w, data, epochs=30, lr=0.1, rng=None):
    w = list(w)
    for _ in range(epochs):
        rng.shuffle(data)
        for x, y in data:
            z = w[0] + w[1] * x[0] + w[2] * x[1]; p = 1 / (1 + math.exp(-max(-30, min(30, z))))
            g = p - y; w[0] -= lr * g; w[1] -= lr * g * x[0]; w[2] -= lr * g * x[1]
    return w

def acc(w, data):
    return sum(((w[0] + w[1] * x[0] + w[2] * x[1]) > 0) == bool(y) for x, y in data) / len(data)

def experiment(seed=79, replay_shares=(0.1, 0.2, 0.5)):
    rng = random.Random(seed)
    # Task A separates along x; task B along y with a shifted origin (a different "skill")
    A_tr, A_te = make(rng, 600, (1.5, 0), (-1.5, 0)), make(rng, 600, (1.5, 0), (-1.5, 0))
    B_tr, B_te = make(rng, 600, (0, 1.5), (2.0, -2.0)), make(rng, 600, (0, 1.5), (2.0, -2.0))
    wA = train([0, 0, 0], list(A_tr), rng=rng)
    wB = train(wA, list(B_tr), rng=rng)
    r = lambda w: {"task_A": round(acc(w, A_te), 3), "task_B": round(acc(w, B_te), 3)}
    out = {"after_A": r(wA), "after_B_no_replay": r(wB)}
    for share in replay_shares:
        mix = list(B_tr) + rng.sample(A_tr, int(len(B_tr) * share / (1 - share)))
        out[f"after_B_replay_{int(share * 100)}pct"] = r(train(wA, mix, rng=rng))
    out["joint_training_reference"] = r(train([0, 0, 0], list(A_tr) + list(B_tr), rng=rng))
    return out
