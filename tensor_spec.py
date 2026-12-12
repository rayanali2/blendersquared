"""Shape checks shared by the compiler and unrolled generation firmware."""

from dataclasses import dataclass
import math
import machine


@dataclass(frozen=True)
class Layout:
    width: int
    hidden: int
    vocab: int
    positions: int
    classes: int
    context: int

    @classmethod
    def inspect(cls, w, context):
        if not isinstance(w, dict) or set(w) != set("token pos q k v o up down head".split()):
            raise ValueError("Expected a single block with nine named matrices")
        if any(
            type(rows) != list or not rows or any(type(row) != list for row in rows)
            for rows in w.values()
        ):
            raise ValueError("Expected nonempty matrices")
        d, h, v, p, c = (
            len(w["token"][0]),
            len(w["up"]),
            len(w["token"]),
            len(w["pos"]),
            len(w["head"]),
        )
        if type(context) != int or not (
            1 <= context <= p <= 256 and 1 <= d <= 128 and 1 <= h <= 512 and 1 <= c <= v <= 256
        ):
            raise ValueError("Dimensions outside compiler limits")
        shapes = {key: (d, d) for key in "qkvo"}
        shapes.update(token=(v, d), pos=(p, d), up=(h, d), down=(d, h), head=(c, d))
        for key, (n, m) in shapes.items():
            if len(w[key]) != n or any(len(row) != m for row in w[key]):
                raise ValueError(f"{key} must be {n} by {m}")
            if any(
                type(x) not in (int, float) or not -3.4e38 <= x <= 3.4e38 or not math.isfinite(x)
                for row in w[key]
                for x in row
            ):
                raise ValueError(f"Invalid coefficient in {key}")
        return cls(d, h, v, p, c, context)

    def generate(self, prefix, count):
        """Only write the supplied prefix. EMIT feeds the next live embedding."""
        if len(prefix) != self.context or any(
            type(x) != int or not 0 <= x < self.vocab for x in prefix
        ):
            raise ValueError("Invalid prefix")
        if type(count) != int or not 1 <= count <= min(14, self.positions - self.context + 1):
            raise ValueError("Position or output capacity exceeded")
        setup = "".join(f"LI 1 {value}\nCTX 1 {i}\n" for i, value in enumerate(prefix))
        code = machine.assemble(setup + machine.FORWARD * count + "HALT")
        if len(code) > machine.GAS:
            raise ValueError("ROM exceeds gas limit")
        return code
