"""Host assembler and independent interpreter. Never imported by the runtime."""

OPS = "HALT LI READ WRITE ADD SUB MUL AND OR GT JMP EMIT JNZ EQ DOT".split()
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


def run(code, weights=None, p=0, a=0, gas=GAS):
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
        elif op == 11 and (len(output) >= 4 or not 0 <= r[d] <= 255):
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
                output.append((emit, pc, r[10], step + 1))
            elif op == 13:
                val = int(r[x] == r[y])
            elif op == 14:
                val = sum(i * j for i, j in zip(weights[r[x]], r[:7]))
                scores.append(val)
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


# R0..6 numeric features, R7 context, R8 row, R9 score, R10 best score,
# R11 winner, R12 scratch, R13 remaining, R14/R15 prompt factors.
SOURCE = """
LI 0 1
LI 13 4
ADD 14 14 14
SUB 14 14 0
ADD 15 15 15
SUB 15 15 0
generate:
LI 12 0
EQ 1 7 12
EQ 2 7 0
LI 12 2
EQ 3 7 12
LI 12 3
EQ 6 7 12
OR 3 3 6
LI 12 4
EQ 4 7 12
LI 12 5
EQ 6 7 12
OR 4 4 6
MUL 5 2 14
MUL 6 3 15
LI 8 0
LI 10 -32767
row:
DOT 9 8
GT 12 9 10
JNZ 12 improve
JMP advance
improve:
LI 12 0
ADD 10 9 12
ADD 11 8 12
advance:
ADD 8 8 0
LI 12 7
GT 12 12 8
JNZ 12 row
EMIT 11
LI 12 0
ADD 7 11 12
SUB 13 13 0
JNZ 13 generate
HALT
"""
FIRMWARE = assemble(SOURCE)
