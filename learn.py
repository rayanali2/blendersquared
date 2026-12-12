"""Train one tiny, causal, pre-RMS decoder with a shared language head."""

from itertools import product
from pathlib import Path
import hashlib, json, random, sys
import torch
from torch import nn
import torch.nn.functional as F

ROOT = Path(__file__).resolve().parent
D = 12
H = 16
HOLD = ((5, 6, 8, 9), (6, 5, 9, 8))


def example(p):
    a, b, x, y = p
    return [
        11 + a - 5,
        13 + b - 5,
        15 + x - 8,
        17 + y - 8,
        0,
        1,
        2,
        3,
        a,
        2,
        4,
        b,
        7,
        3,
        x,
        7,
        4,
        y,
        10,
    ]


def norm(x):
    return x * torch.rsqrt((x * x).mean(dim=-1, keepdim=True) + 1e-5)


class Decoder(nn.Module):
    def __init__(self):
        super().__init__()
        self.token = nn.Embedding(19, D)
        self.pos = nn.Embedding(18, D)
        for name in ("q", "k", "v", "o", "up", "down", "head"):
            setattr(
                self,
                name,
                nn.Linear(
                    H if name == "down" else D,
                    11 if name == "head" else H if name == "up" else D,
                    bias=False,
                ),
            )

    def forward(self, ids):
        x = self.token(ids) + self.pos(torch.arange(ids.shape[-1]))
        a = norm(x)
        q, k, v = self.q(a), self.k(a), self.v(a)
        mask = torch.ones(ids.shape[-1], ids.shape[-1], dtype=torch.bool).triu(1)
        logits = (q @ k.transpose(-1, -2)) / D**0.5
        att = torch.softmax(logits.masked_fill(mask, -torch.inf), -1)
        u = x + self.o(att @ v)
        y = u + self.down(F.relu(self.up(norm(u))))
        return self.head(norm(y))


def train(seed):
    torch.manual_seed(seed)
    torch.set_num_threads(1)
    corpus = [example(p) for p in product((5, 6), (5, 6), (8, 9), (8, 9)) if p not in HOLD]
    ids = torch.tensor(corpus)
    model = Decoder()
    opt = torch.optim.AdamW(model.parameters(), lr=0.016, weight_decay=0.012)
    for epoch in range(600):
        opt.zero_grad()
        z = model(ids[:, :-1])[:, 4:]
        loss = F.cross_entropy(z.flatten(0, 1), ids[:, 5:].flatten())
        loss.backward()
        opt.step()
    with torch.no_grad():
        weights = {k.split(".")[0]: v.tolist() for k, v in model.state_dict().items()}
        raw = json.dumps(weights, separators=(",", ":")) + "\n"
        (ROOT / "weights.json").write_text(raw)
        correct = (z.argmax(-1) == ids[:, 5:]).sum().item()
        report = dict(
            seed=seed,
            torch=torch.__version__,
            epochs=epoch + 1,
            train=corpus,
            loss=loss.item(),
            correct=correct,
            total=ids[:, 5:].numel(),
            sha256=hashlib.sha256(raw.encode()).hexdigest(),
            parameters=sum(t.numel() for t in model.parameters()),
            holdout=[],
        )
        print({k: v for k, v in report.items() if k != "train"})
        for p in HOLD:
            seq = example(p)
            prefix = seq[:5]
            gaps = []
            for j in range(14):
                row = model(torch.tensor([prefix]))[0, -1]
                top = row.topk(2).values
                gaps.append(round(float(top[0] - top[1]), 5))
                prefix.append(int(row.argmax()))
            print("held", p, prefix, prefix == seq, "margins", gaps)
            report["holdout"].append(
                dict(prompt=p, expected=seq[5:], output=prefix[5:], margins=gaps)
            )
        (ROOT / "reports/training.json").write_text(json.dumps(report, indent=2))


if __name__ == "__main__":
    train(int(sys.argv[1]) if len(sys.argv) > 1 else 439)
