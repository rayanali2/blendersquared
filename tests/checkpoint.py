"""Reload the export in the training architecture and check every generated prefix."""

import sys
from itertools import product
from pathlib import Path
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import learn, reference

torch.set_num_threads(1)
model = learn.Decoder().eval()
model.load_state_dict({k + ".weight": torch.tensor(v) for k, v in reference.W.items()})
worst = 0.0
total = 0
with torch.no_grad():
    for factors in product((5, 6), (5, 6), (8, 9), (8, 9)):
        seq = learn.example(factors)
        ids = seq[:5]
        for _ in range(14):
            logits = model(torch.tensor([ids]))[0, -1]
            target = reference.step(ids)["logit"]
            diff = (logits.double() - torch.tensor(target, dtype=torch.float64)).abs().max().item()
            assert diff < 1.0e-4
            worst = max(worst, diff)
            total += len(target)
            ids.append(int(logits.argmax()))
        assert ids == seq
print(
    "PASS PyTorch",
    torch.__version__,
    "export vs scalar reference",
    total,
    "logits max absolute error",
    worst,
)
