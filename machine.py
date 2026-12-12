"""Host assembler and independent interpreter. Never imported by the runtime."""

OPS = "HALT LI READ WRITE ADD SUB MUL AND OR GT JMP EMIT JNZ EQ DOT EMBED RMS PROJECT ATTEND ARGMAX".split()
MAX = 32767
GAS = 400


def assemble(source):
    labels = {}
    rows = []
    for line in source.splitlines():
        line = line.partition("#")[0].strip()
        if not line:
            continue
        if line.endswith(":"):
            assert line[:-1] not in labels
            labels[line[:-1]] = len(rows)
        else:
            rows.append(line.split())

    def value(s):
        return labels[s] if s in labels else int(s)

    return [tuple(([OPS.index(op)] + [value(s) for s in args] + [0] * 3)[:4]) for op, *args in rows]


LOOP = assemble("""
LI 0 0
LI 1 1
LI 2 6
LI 3 0
next:
ADD 3 3 0
WRITE 3 0
ADD 0 0 1
GT 4 2 0
JNZ 4 next
READ 5 1
EMIT 3
HALT
""")
PRINT = assemble("""
LI 0 3
LI 1 1
loop:
MUL 2 0 0
AND 3 2 1
OR 4 2 3
EMIT 4
SUB 0 0 1
JNZ 0 loop
HALT
""")
FAULTS = {
    "opcode": [(42, 0, 0, 0)],
    "pc": assemble("JMP -1"),
    "address": assemble("LI 1 16\nREAD 0 1"),
    "write": assemble("LI 1 -1\nWRITE 0 1"),
    "gas": assemble("JMP 0"),
    "register": assemble("LI 18 1"),
    "overflow": assemble("LI 0 256\nMUL 0 0 0"),
    "missing_weights": assemble("DOT 2 1\nHALT"),
    "output": assemble("EMIT 0\nJMP 0"),
}


def run(code, weights=None, p=0, a=0, gas=GAS, *, factors=None):
    """Scalar reference, plus architectural traces of the shipped tensor firmware.

    The reference collapses the vector stages into a scalar forward pass at
    ARGMAX. Only the shipped tensor ordering is supported by this interpreter.
    Arbitrary numeric ROMs can still be assembled and executed in the graph.
    """
    if factors is not None:
        import reference

        if code != FIRMWARE or p or a:
            raise ValueError("Expected the production firmware and zeroed registers")
        context = reference.prompt(factors)
    elif any(15 <= row[0] <= 19 for row in code):
        raise ValueError("Tensor firmware requires factors")

    r = [0] * 16
    r[14] = p
    r[15] = a
    memory = [0] * 16
    trace = []
    output = []
    scores = []
    pc = 0
    status = 0
    for step in range(gas):
        here = pc
        op, d, x, y = code[pc] if 0 <= pc < len(code) else (0, 0, 0, 0)
        store = -1
        emit = -1
        val = None
        if not 0 <= pc < len(code):
            status = 2
        elif not 0 <= op < len(OPS):
            status = 3
        elif (
            (op not in (0, 10) and not 0 <= d < 16)
            or (op in (2, 3, 4, 5, 6, 7, 8, 9, 13, 14) and not 0 <= x < 16)
            or (op in (4, 5, 6, 7, 8, 9, 13) and not 0 <= y < 16)
        ):
            status = 4
        elif op in (2, 3) and not 0 <= r[x] < 16 or op == 14 and not 0 <= r[x] < 7:
            status = 5
        elif op == 14 and (weights is None or any(abs(w) > 127 for w in weights[r[x]])):
            status = 9
        elif op == 11 and (
            len(output) >= (14 if factors is not None else 4) or not 0 <= r[d] <= 255
        ):
            status = 6
        else:
            if op == 0:
                status = 1
            elif op == 1:
                val = x
            elif op == 2:
                val = memory[r[x]]
            elif op == 3:
                store = r[x]
                memory[store] = r[d]
            elif op == 4:
                val = r[x] + r[y]
            elif op == 5:
                val = r[x] - r[y]
            elif op == 6:
                val = r[x] * r[y]
            elif op == 7:
                val = r[x] & r[y]
            elif op == 8:
                val = r[x] | r[y]
            elif op == 9:
                val = int(r[x] > r[y])
            elif op == 11:
                emit = r[d]
                if factors is not None:
                    context.append(emit)
                output.append((emit, pc, r[10], step + 1))
            elif op == 13:
                val = int(r[x] == r[y])
            elif op == 14:
                val = sum(i * j for i, j in zip(weights[r[x]], r[:7]))
                scores.append(val)
            elif op == 19:
                row = reference.step(context)["logit"]
                val = max(range(len(row)), key=row.__getitem__)
                scores.extend(row)
            if val is not None:
                if not -MAX <= val <= MAX:
                    status = 7
                else:
                    r[d] = val
            if status == 0:
                pc = d if op == 10 else x if op == 12 and r[d] else here + 1
        if not status and step + 1 == gas:
            status = 8
        trace.append([here, op, *r, store, memory[store] if store >= 0 else 0, emit, status])
        if status:
            break
    return dict(
        trace=trace, output=output, ram=memory, logits=scores, status=status, steps=len(trace)
    )


SOURCE = """
LI 12 1
LI 13 14
generate:
EMBED
RMS 0
PROJECT 0
PROJECT 1
PROJECT 2
ATTEND
PROJECT 3
RMS 1
PROJECT 4
PROJECT 5
RMS 2
PROJECT 6
ARGMAX
EMIT 0
SUB 13 13 12
JNZ 13 generate
HALT
"""
FIRMWARE = assemble(SOURCE)
