"""Host assembler and independent interpreter. Never imported by the runtime."""

OPS = "HALT LI READ WRITE ADD SUB MUL AND OR GT JMP EMIT JNZ EQ DOT EMBED RMS PROJECT ATTEND ARGMAX CTX".split()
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
