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
import abi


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


def train(seed=439):
    torch.manual_seed(seed)
    torch.set_num_threads(1)
    demos = json.loads((ROOT / "trajectories.json").read_text())
    corpus = [
        (abi.encode(words), act)
        for name, trace in demos.items()
        if name != "loose"
        for words, act, verified in trace
    ]
    # Additional synthetic negative controls. These never supply an object or case ID.
    for phase, valid, branch, delta, unique in product(
        range(5), range(2), range(2), range(3), range(2)
    ):
        if not valid or (phase > 0 and delta == 2):
            corpus.append(([phase, 5 + valid, 7 + branch, 9 + delta, 12 + unique, 14], 6))
        elif phase == 3 and delta == 1 and branch == 1 and unique:
            corpus.append(([phase, 6, 8, 10, 13, 14], 2))
    # Additional teacher states. Each row describes a current observation,
    # previous call and request. Runtime has no access to these labels.
    for intent in (2, 3, 5):
        for phase, action in [
            (0, 1),
            (1, 7),
            (7, 5 if intent == 2 else 8),
            (8, 9 if intent == 3 else 5),
            (9, 5),
        ]:
            for valid in (0, 1):
                # Word 2 is the number of existing panels during construction.
                count = {7: 1, 8: 3, 9: 5}.get(phase, 0)
                words = [valid, 0, count, 1] + [0] * 10 + [phase, intent]
                corpus.append((abi.encode(words), action if valid else 6))
    # Cleanup. A full mixed job is held out; single-issue examples teach
    # pruning and welding. Corrective post-prune observations teach re-evaluation.
    for phase in [0, 1, 4, 10]:
        for loose, unique in product([0, 1], [0, 1]):
            if phase == 1 and loose and not unique:
                continue
            job = 1 if phase == 0 else (10 if loose else (4 if not unique else 5))
            for valid in (0, 1):
                words = [valid, 0, loose, unique] + [0] * 10 + [phase, 4]
                corpus.append((abi.encode(words), job if valid else 6))
    inputs = torch.tensor([row for row, y in corpus])
    labels = torch.tensor([y for row, y in corpus])
    model = Decoder()
    opt = torch.optim.AdamW(model.parameters(), lr=0.012, weight_decay=0.01)
    for epoch in range(950):
        opt.zero_grad()
        z = model(inputs)[:, -1]
        loss = F.cross_entropy(
            z, labels, weight=torch.bincount(labels, minlength=11).float().clamp_min(1).reciprocal()
        )
        loss.backward()
        opt.step()
    with torch.no_grad():
        z = model(inputs)[:, -1]
        correct = int((z.argmax(-1) == labels).sum())
        if correct != len(corpus):
            raise ValueError((seed, correct, len(corpus)))
        raw = (
            json.dumps(
                {k.split(".")[0]: v.tolist() for k, v in model.state_dict().items()},
                separators=(",", ":"),
            )
            + "\n"
        )
        (ROOT / "weights.json").write_text(raw)
        report = dict(
            seed=seed,
            torch=torch.__version__,
            parameters=sum(v.numel() for v in model.parameters()),
            epochs=epoch + 1,
            loss=loss.item(),
            correct=correct,
            sha256=hashlib.sha256(raw.encode()).hexdigest(),
            excluded="loose",
            corpus=corpus,
        )
        print({k: v for k, v in report.items() if k != "corpus"})
        for name, trace in demos.items():
            ids = torch.tensor([abi.encode(row) for row, _, _ in trace])
            out = model(ids)[:, -1].argmax(-1).tolist()
            print(name, out)
            assert out == [act for _, act, _ in trace]
        (ROOT / "reports/training.json").write_text(json.dumps(report, indent=1))


if __name__ == "__main__":
    train()
