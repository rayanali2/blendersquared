"""Independent scalar implementation. No Blender, PyTorch or training dependencies."""

from pathlib import Path
import math, json

W = json.loads(Path(__file__).with_name("weights.json").read_text())


def prompt(p):
    return [p[0] + 6, p[1] + 8, p[2] + 7, p[3] + 9, 0]


def dot(a, b):
    return sum(x * y for x, y in zip(a, b, strict=True))


def mv(k, x):
    return [dot(r, x) for r in W[k]]


def add(a, b):
    return [x + y for x, y in zip(a, b, strict=True)]


def rms(x):
    s = (dot(x, x) / len(x) + 1.0e-5) ** -0.5
    return [s * i for i in x]


def step(ids):
    x = [add(W["token"][t], W["pos"][i]) for i, t in enumerate(ids)]
    norm = list(map(rms, x))
    q, k, v = [[mv(key, u) for u in norm] for key in "qkv"]
    scores = [dot(q[-1], r) / math.sqrt(len(r)) for r in k]
    exp = [math.exp(a - max(scores)) for a in scores]
    att = [e / sum(exp) for e in exp]
    mix = [dot(att, c) for c in zip(*v)]
    u = add(mv("o", mix), x[-1])
    n1 = rms(u)
    ff = [max(y, 0) for y in mv("up", n1)]
    z = add(u, mv("down", ff))
    n2 = rms(z)
    logits = mv("head", n2)
    return dict(
        x=x,
        n0=norm,
        q=q,
        k=k,
        v=v,
        score=scores,
        att=att,
        mix=mix,
        u=u,
        n1=n1,
        ff=ff,
        z=z,
        n2=n2,
        logit=logits,
    )


def generate(p):
    ids = prompt(p)
    outputs = []
    for i in range(14):
        vals = step(ids)
        ids.append(max(range(11), key=vals["logit"].__getitem__))
        outputs.append(vals)
    return ids[5:], outputs
