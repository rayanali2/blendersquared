"""Deterministic shared-context perceptron. No fitting on the fourth sequence."""

import random, hashlib, json
from pathlib import Path

SEED = 23711
TRAIN = ((0, 0), (0, 1), (1, 1))
HOLD = (1, 0)


def corpus(p, a):
    return [1, p + 2, a + 4, 6]


def features(t, p, a):
    # Two equivalence classes share next-token tasks, regardless of previous choice.
    return [
        1,
        int(t == 0),
        int(t == 1),
        int(t in (2, 3)),
        int(t in (4, 5)),
        (2 * p - 1) * int(t == 1),
        (2 * a - 1) * int(t in (2, 3)),
    ]


def scores(W, f):
    return [sum(x * y for x, y in zip(row, f)) for row in W]


def best(v):
    return max(range(7), key=v.__getitem__)


def generate(W, p, a):
    out = []
    logits = []
    for _ in range(4):
        z = scores(W, features(out[-1] if out else 0, p, a))
        logits.append(z)
        out.append(best(z))
    return out, logits


def train():
    samples = []
    for p, a in TRAIN:
        seq = corpus(p, a)
        for t, n in zip([0] + seq, seq):
            samples.append((features(t, p, a), n))
    rng = random.Random(SEED)
    W = [[0] * 7 for _ in range(7)]
    for epoch in range(200):
        rng.shuffle(samples)
        mistakes = 0
        for f, y in samples:
            top = best(scores(W, f))
            if top != y:
                mistakes += 1
                for i, v in enumerate(f):
                    W[y][i] += v
                    W[top][i] -= v
        if not mistakes:
            break
    assert not mistakes
    return W, epoch + 1


def report():
    W, n = train()
    folder = Path(__file__).resolve().parent
    raw = json.dumps(W, separators=(",", ":")) + "\n"
    (folder / "weights.json").write_text(raw)
    manifest = dict(
        seed=SEED,
        training={str(k): corpus(*k) for k in TRAIN},
        epochs=n,
        sha256=hashlib.sha256(raw.encode()).hexdigest(),
        weights=W,
        train_tokens=sum(x == y for k in TRAIN for x, y in zip(generate(W, *k)[0], corpus(*k))),
        train_total=12,
    )
    # Stage-wise majority on the training corpus, no prompt information.
    baseline = [max(range(7), key=list(col).count) for col in zip(*(corpus(*k) for k in TRAIN))]
    out, logits = generate(W, *HOLD)
    manifest.update(
        held_out=HOLD,
        expected=corpus(*HOLD),
        held_output=out,
        held_logits=logits,
        frequency=baseline,
        baseline_held_correct=sum(x == y for x, y in zip(baseline, corpus(*HOLD))),
    )
    (folder / "reports/model.json").write_text(json.dumps(manifest, indent=2))
    print(manifest)


if __name__ == "__main__":
    report()
