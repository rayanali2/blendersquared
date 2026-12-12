"""Compile a checkpoint as floating-point coefficients. Each stage is a GN tape transform."""

import bpy, json, math
from src.nodes import ROOT
import cpu, machine
from cpu import G

W = json.loads((ROOT / "weights.json").read_text())
D, H = 12, 16
PINS = ["Shape A", "Shape B", "Action A", "Action B"]
BUDGET = 227


def choose(g, typ, idx, items, label):
    n = g.node("GeometryNodeIndexSwitch", data_type=typ, label=label)
    while len(n.index_switch_items) < len(items):
        n.index_switch_items.new()
    return g.set(n, dict(enumerate([idx] + items))).outputs[0]


def put(g, tape, k, v):
    return g.store(tape, k, v, "FLOAT")


def read(g, key):
    return g.attr(key, "FLOAT")


def lanes(g, key, n=D):
    return [read(g, key + str(i)) for i in range(n)]


def balanced(g, x):
    while len(x) > 1:
        x = [g.math("ADD", x[i], x[i + 1]) if i + 1 < len(x) else x[i] for i in range(0, len(x), 2)]
    return x[0]


def stage(name, **inputs):
    return G("BC " + name, dict(Tape="GEOMETRY", **inputs), dict(Tape="GEOMETRY"))


def embedding():
    g = stage("Embedding")
    out = g.i["Tape"]
    ids = g.attr("id")
    for i in range(D):
        token = choose(g, "FLOAT", ids, [row[i] for row in W["token"]], f"Token lane {i}")
        pos = choose(g, "FLOAT", g.index, [row[i] for row in W["pos"]], f"Position {i}")
        out = put(g, out, "x" + str(i), g.math("ADD", token, pos))
    return g.finish(dict(Tape=out))


def norm(i, source):
    g = stage("RMS " + str(i))
    out = g.i["Tape"]
    x = lanes(g, source)
    power = balanced(g, [g.math("MULTIPLY", v, v) for v in x])
    scale = g.math("INVERSE_SQRT", g.math("MULTIPLY_ADD", power, 1 / D, 0.00001))
    for j, v in enumerate(x):
        out = put(g, out, "n" + str(i) + str(j), g.math("MULTIPLY", v, scale))
    return g.finish(dict(Tape=out))


def linear(key, src, dst, residual=""):
    g = stage("Linear " + key.upper())
    geo = g.i["Tape"]
    values = lanes(g, src, len(W[key][0]))
    for j, row in enumerate(W[key]):
        products = []
        for i, (v, w) in enumerate(zip(values, row, strict=True)):
            term = g.math("MULTIPLY", v, w)
            term.node.label = f"{key}[{j},{i}]"
            products.append(term)
        y = balanced(g, products)
        if residual:
            y = g.math("ADD", y, read(g, residual + str(j)))
        if key == "up":
            y = g.math("MAXIMUM", 0.0, y)
        geo = put(g, geo, dst + str(j), y)
    return g.finish(dict(Tape=geo))


def attention():
    g = stage("Attention", Position="INT")
    tape = g.i["Tape"]
    pos = g.i["Position"]
    mask = g.cmp("LESS_EQUAL", g.index, pos)

    def reduce(geo, x, op):
        return g.node(
            "GeometryNodeAttributeStatistic",
            {"Geometry": geo, "Selection": mask, "Attribute": x},
            "Prefix " + op,
            data_type="FLOAT",
            domain="POINT",
        ).outputs[op]

    q = [g.sample(tape, x, pos, "FLOAT") for x in lanes(g, "q")]
    score = g.math(
        "MULTIPLY",
        balanced(g, [g.math("MULTIPLY", a, b) for a, b in zip(q, lanes(g, "k"))]),
        1 / math.sqrt(D),
    )
    t = put(g, tape, "score", score)
    peak = reduce(t, read(g, "score"), "Max")
    u = g.math("EXPONENT", g.math("SUBTRACT", read(g, "score"), peak))
    t = put(g, t, "exp", u)
    den = reduce(t, read(g, "exp"), "Sum")
    alpha = g.switch("FLOAT", mask, 0.0, g.math("DIVIDE", read(g, "exp"), den))
    t = put(g, t, "att", alpha)
    out = t
    for k, v in enumerate(lanes(g, "v")):
        value = reduce(t, g.math("MULTIPLY", read(g, "att"), v), "Sum")
        out = put(g, out, "mix" + str(k), value)
    return g.finish(dict(Tape=out))


def numeric():
    emb = embedding()
    norms = [norm(i, n) for i, n in enumerate(["x", "u", "z"])]
    matrices = [linear(k, "n0", k) for k in "qkv"] + [
        linear("o", "mix", "u", "x"),
        linear("up", "n1", "ff"),
        linear("down", "ff", "z", "u"),
        linear("head", "n2", "logit"),
    ]
    att = attention()
    g = G(
        "BC Numeric Unit",
        dict(Tape="GEOMETRY", Opcode="INT", Bank="INT", Position="INT"),
        dict(Tape="GEOMETRY", Winner="INT"),
    )
    t = g.i["Tape"]
    pos = g.i["Position"]
    apply = lambda group: g.call(group, dict(Tape=t)).outputs[0]
    rms = choose(g, "GEOMETRY", g.i["Bank"], [apply(n) for n in norms], "RMS • source bank")
    mat = choose(
        g, "GEOMETRY", g.i["Bank"], [apply(n) for n in matrices], "Matrix bank • Q K V O FF1 FF2 LM"
    )
    mixed = g.call(att, dict(Tape=t, Position=pos)).outputs[0]
    out = choose(
        g, "GEOMETRY", g.add(g.i["Opcode"], -15), [apply(emb), rms, mat, mixed], "Tensor opcode"
    )
    scores = [g.sample(t, y, pos, "FLOAT") for y in lanes(g, "logit", 11)]
    best = scores[0]
    winner = 0
    for j, v in enumerate(scores[1:], 1):
        winner = g.sel(g.cmp("GREATER_THAN", v, best, "FLOAT"), j, winner)
        best = g.math("MAXIMUM", best, v)
    return g.finish(dict(Tape=out, Winner=winner))


def computer():
    numeric()
    cpu.cycle(tensor=True)
    g = G(
        "BC Tensor CPU",
        dict(ROM="GEOMETRY", Gas="INT", Debug="BOOLEAN", **dict.fromkeys(PINS, "INT")),
        dict(
            Output="GEOMETRY",
            Tape="GEOMETRY",
            Trace="GEOMETRY",
            Status="INT",
            Count="INT",
            Steps="INT",
        ),
    )
    gas = g.int("MINIMUM", machine.GAS, g.int("MAXIMUM", 1, g.i["Gas"]))
    ids = [g.add(g.i[name], offset) for name, offset in zip(PINS, (6, 8, 7, 9))] + [0]
    tape = g.store(g.line(19), "id", g.choose(g.index, ids, "Factor vocabulary and BOS"))
    initial = dict(
        Tape=tape,
        RAM=g.line(16),
        Output=g.line(14),
        Trace=g.line(gas),
        PC=0,
        Status=0,
        Count=0,
        Steps=0,
        **dict.fromkeys(cpu.REG, 0),
    )
    s, end = g.loop(gas, initial)
    u = g.call(
        "BC Tensor cycle",
        dict(ROM=g.i["ROM"], Gas=gas, Debug=g.i["Debug"], **{k: s[k] for k in initial}),
    )
    u.label = "Fetch • vector and scalar dispatch"
    u.width = 250
    g.set(end, {k: u.outputs[k] for k in initial})
    tree = g.finish(
        {k: end.outputs[k] for k in ("Output", "Tape", "Trace", "Status", "Count", "Steps")}
    )
    for node in (s["PC"].node, end, u):
        node.location.y = 680
    for k in ("Tape", "RAM", "Trace", "Output"):
        initial[k].node.label = k
    return tree


def firmware():
    cpu.rom("BC Program ROM", machine.FIRMWARE)
    g = G(
        "BC Firmware",
        dict.fromkeys(PINS, "INT"),
        dict(Status="INT", Count="INT", Steps="INT", **{f"T{i}": "INT" for i in range(14)}),
    )
    o = g.call(
        "BC Tensor CPU",
        dict(
            ROM=g.call("BC Program ROM").outputs[0],
            Gas=BUDGET,
            Debug=False,
            **{k: g.i[k] for k in PINS},
        ),
    ).outputs
    return g.finish(
        dict(
            Status=o["Status"],
            Count=o["Count"],
            Steps=o["Steps"],
            **{f"T{i}": g.read(o["Output"], "token", i) for i in range(14)},
        )
    )


def build():
    cpu.gates()
    cpu.machine()
    computer()
    firmware()
