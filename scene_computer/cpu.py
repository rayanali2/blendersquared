"""Compile integer datapath, ROM and state into native Geometry Nodes."""

from src.nodes import Graph
import bpy


class G(Graph):
    def int(self, op, a, b):
        return self.node("FunctionNodeIntegerMath", {0: a, 1: b}, operation=op).outputs[0]

    def add(self, a, b):
        return self.int("ADD", a, b)

    def mul(self, a, b):
        return self.int("MULTIPLY", a, b)

    def bit(self, op, a, b):
        return self.node("FunctionNodeBitMath", {0: a, 1: b}, operation=op).outputs[0]

    def eq(self, a, b):
        return self.cmp("EQUAL", a, b)

    def any(self, *xs):
        out = xs[0]
        for x in xs[1:]:
            out = self.bool("OR", out, x)
        return out

    def both(self, *xs):
        out = xs[0]
        for x in xs[1:]:
            out = self.bool("AND", out, x)
        return out

    def sel(self, cond, yes, no=0):
        return self.switch("INT", cond, no, yes)

    def choose(self, index, values, label=""):
        n = self.node("GeometryNodeIndexSwitch", data_type="INT", label=label)
        while len(n.index_switch_items) < len(values):
            n.index_switch_items.new()
        return self.set(n, dict(enumerate([index] + list(values)))).outputs[0]

    def line(self, size):
        return self.node("GeometryNodeMeshLine", {"Count": size}).outputs[0]

    def read(self, geo, key, index):
        return self.sample(geo, self.attr(key), index)

    def loop(self, iterations, values):
        a = self.node("GeometryNodeRepeatInput")
        b = self.node("GeometryNodeRepeatOutput")
        a.pair_with_output(b)
        b.repeat_items.clear()
        for k, v in values.items():
            b.repeat_items.new("GEOMETRY" if getattr(v, "type", None) == "GEOMETRY" else "INT", k)
        self.set(a, {"Iterations": iterations, **values})
        return a.outputs, b


def gates():
    g = G(
        "BC Full Adder",
        dict(A="BOOLEAN", B="BOOLEAN", C="BOOLEAN"),
        dict(Sum="BOOLEAN", Carry="BOOLEAN"),
    )
    x, y, c = [g.i[k] for k in "ABC"]
    p = g.bool("XOR", x, y)
    g.finish(dict(Sum=g.bool("XOR", p, c), Carry=g.any(g.both(x, y), g.both(p, c))))
    g = G(
        "BC Ripple 8",
        dict(A="INT", B="INT", Carry="BOOLEAN"),
        dict(Sum="INT", Carry="BOOLEAN"),
    )
    carry = g.i["Carry"]
    out = 0
    for i in range(8):
        bit = lambda k: g.eq(g.bit("AND", g.i[k], 1 << i), 1 << i)
        a = g.call("BC Full Adder", dict(A=bit("A"), B=bit("B"), C=carry))
        a.label = "Bit " + str(i)
        carry = a.outputs["Carry"]
        out = g.add(out, g.sel(a.outputs["Sum"], 1 << i))
    return g.finish(dict(Sum=out, Carry=carry))


def evalmesh(group, params={}):
    obj = bpy.data.objects.new("Test", bpy.data.meshes.new("Test"))
    bpy.context.scene.collection.objects.link(obj)
    mod = obj.modifiers.new("Probe", "NODES")
    mod.node_group = group
    for s in group.interface.items_tree:
        if s.in_out == "INPUT" and s.name in params:
            mod[s.identifier] = params[s.name]
    obj.update_tag()
    mesh = obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.copy()
    original = obj.data
    bpy.data.objects.remove(obj, do_unlink=True)
    bpy.data.meshes.remove(original)
    return mesh


def gate_test():
    gates()
    g = G("BC Exhaustive", {}, dict(Geometry="GEOMETRY"))
    a = g.bit("AND", g.index, 255)
    b = g.bit("AND", g.int("DIVIDE", g.index, 256), 255)
    c = g.cmp("GREATER_EQUAL", g.index, 65536)
    r = g.call("BC Ripple 8", dict(A=a, B=b, Carry=c)).outputs
    mesh = g.store(g.line(131072), "total", g.add(r["Sum"], g.sel(r["Carry"], 256)))
    for op in ("AND", "OR", "XOR"):
        mesh = g.store(
            mesh,
            op,
            g.sel(g.bool(op, g.eq(g.bit("AND", a, 1), 1), g.eq(g.bit("AND", b, 1), 1)), 1),
        )
    mesh = evalmesh(g.finish(dict(Geometry=mesh)))
    assert len(mesh.vertices) == 131072
    for k, op in [("AND", int.__and__), ("OR", int.__or__), ("XOR", int.__xor__)]:
        table = [mesh.attributes[k].data[x + 256 * y].value for x in (0, 1) for y in (0, 1)]
        print(k, table)
        assert table == [op(x, y) for x in (0, 1) for y in (0, 1)]
    assert all(
        v.value == (i % 256) + (i // 256 % 256) + (i // 65536)
        for i, v in enumerate(mesh.attributes["total"].data)
    )
    print("PASS all 131072 byte pairs with carry-in 0 and 1, sum and carry-out")
    g = G("BC RAM smoke", {}, dict(Geometry="GEOMETRY"))
    s, b = g.loop(16, {"RAM": g.line(16)})
    i = s["Iteration"]
    addr = g.int("SUBTRACT", 15, i)
    g.set(
        b,
        {"RAM": g.store(s["RAM"], "data", g.mul(i, 3), selection=g.eq(g.index, addr))},
    )
    out = b.outputs["RAM"]
    out = g.store(out, "sample", g.read(out, "data", g.int("SUBTRACT", 15, g.index)))
    mesh = evalmesh(g.finish(dict(Geometry=out)))
    values = [v.value for v in mesh.attributes["sample"].data]
    print(values)
    assert values == list(range(0, 48, 3))
    print("PASS indexed store and reverse sampled read via 16-step Repeat Zone")


from machine import GAS, MAX

REG = ["R" + str(i) for i in range(16)]
TRACE = ["pc", "op", *REG, "store", "value", "emit", "status"]


def rom(name, code, weights=None):
    g = G(name, {}, dict(ROM="GEOMETRY"))
    assert code and all(len(row) == 4 for row in code)
    if weights is not None:
        assert len(weights) == 7 and all(len(row) == 7 for row in weights)
    geo = g.line(len(code))
    for k, col in zip(("op", "d", "x", "y"), zip(*code)):
        geo = g.store(geo, k, g.choose(g.index, col, k))
    if weights:
        for i, col in enumerate(zip(*weights)):
            geo = g.store(geo, "w" + str(i), g.choose(g.index, col, "Weight column " + str(i)))
    return g.finish(dict(ROM=geo))


STATE = dict(
    RAM="GEOMETRY",
    Output="GEOMETRY",
    Trace="GEOMETRY",
    PC="INT",
    Status="INT",
    Count="INT",
    Steps="INT",
    **dict.fromkeys(REG, "INT"),
)


def dot7():
    g = G(
        "BC Dot 7",
        dict(ROM="GEOMETRY", Row="INT", **dict.fromkeys(REG[:7], "INT")),
        dict(Value="INT", Valid="BOOLEAN"),
    )
    total = 0
    ok = []
    for k in range(7):
        attr = g.node(
            "GeometryNodeInputNamedAttribute",
            {"Name": "w" + str(k)},
            "Weight " + str(k),
            data_type="INT",
        )
        w = g.sample(g.i["ROM"], attr.outputs[0], g.i["Row"])
        ok.extend(
            [
                g.sample(g.i["ROM"], attr.outputs["Exists"], g.i["Row"], "BOOLEAN"),
                g.cmp("LESS_EQUAL", w, 127),
                g.cmp("GREATER_EQUAL", w, -127),
            ]
        )
        total = g.add(total, g.mul(g.i["R" + str(k)], w))
    while len(ok) > 1:
        ok = [g.both(*ok[i : i + 2]) for i in range(0, len(ok), 2)]
    g.finish(dict(Value=total, Valid=ok[0]))


def machine():
    dot7()
    cycle()
    g = G(
        "BC CPU",
        dict(ROM="GEOMETRY", Gas="INT", Debug="BOOLEAN", P="INT", A="INT"),
        dict(
            RAM="GEOMETRY",
            Output="GEOMETRY",
            Trace="GEOMETRY",
            Status="INT",
            Count="INT",
            Steps="INT",
        ),
    )
    code = g.i["ROM"]
    gas = g.int("MINIMUM", GAS, g.int("MAXIMUM", 1, g.i["Gas"]))
    initial = dict(
        RAM=g.line(16),
        Output=g.line(4),
        Trace=g.line(gas),
        PC=0,
        Status=0,
        Count=0,
        Steps=0,
        **dict.fromkeys(REG, 0),
    )
    initial.update(R14=g.i["P"], R15=g.i["A"])
    s, end = g.loop(gas, initial)
    s["PC"].node.label = "Fetch next instruction"
    end.label = "Commit step"
    for k, title in [
        ("RAM", "16 signed words"),
        ("Output", "4 output bytes"),
        ("Trace", "Bounded diagnostic rows"),
    ]:
        initial[k].node.label = title
    unit = g.call(
        "BC Cycle",
        dict(ROM=code, Gas=gas, Debug=g.i["Debug"], **{k: s[k] for k in STATE}),
    )
    unit.label = "ALU • decode and write back"
    g.set(end, {k: unit.outputs[k] for k in STATE})
    tree = g.finish(
        {k: end.outputs[k] for k in ("RAM", "Output", "Trace", "Status", "Count", "Steps")}
    )
    unit.width = 245
    for node in (s["PC"].node, end, unit):
        node.location.y = 680
    return tree


def cycle(tensor=False):
    g = G(
        "BC Tensor cycle" if tensor else "BC Cycle",
        dict(
            ROM="GEOMETRY",
            Gas="INT",
            Debug="BOOLEAN",
            **STATE,
            **({"Tape": "GEOMETRY"} if tensor else {}),
        ),
        dict(**STATE, **({"Tape": "GEOMETRY"} if tensor else {})),
    )
    s = g.i
    gas = s["Gas"]
    code = s["ROM"]
    length = g.node("GeometryNodeAttributeDomainSize", {0: code}).outputs["Point Count"]
    pc = s["PC"]
    regs = [s[k] for k in REG]
    active = g.eq(s["Status"], 0)

    def bad(v, low, high):
        return g.any(g.cmp("LESS_THAN", v, low), g.cmp("GREATER_THAN", v, high))

    def safe(v, top):
        return g.sel(bad(v, 0, top), 0, v)

    pc_bad = g.any(g.cmp("LESS_THAN", pc, 0), g.cmp("GREATER_EQUAL", pc, length))
    fetch = g.sel(pc_bad, 0, pc)
    op, d, x, y = [g.sel(pc_bad, 0, g.read(code, k, fetch)) for k in ("op", "d", "x", "y")]
    rd, rx, ry = [g.choose(safe(k, 15), regs, "Register file") for k in (d, x, y)]
    isop = lambda i: g.eq(op, i)

    def between(a, b):
        return g.both(g.cmp("GREATER_EQUAL", op, a), g.cmp("LESS_EQUAL", op, b))

    binary = g.any(between(4, 9), isop(13))
    reg_bad = g.any(
        g.both(g.any(between(1, 9), between(11, 14)), bad(d, 0, 15)),
        g.both(g.any(between(2, 9), between(13, 14)), bad(x, 0, 15)),
        g.both(binary, bad(y, 0, 15)),
    )
    addr_bad = g.any(g.both(between(2, 3), bad(rx, 0, 15)), g.both(isop(14), bad(rx, 0, 6)))
    emit_bad = g.both(isop(11), g.any(bad(rd, 0, 255), bad(s["Count"], 0, 13 if tensor else 3)))
    result = g.call(
        "BC Dot 7", dict(ROM=code, Row=safe(rx, 6), **{k: s[k] for k in REG[:7]})
    ).outputs
    dot = result["Value"]
    malformed = g.switch("BOOLEAN", isop(14), False, g.bool("NOT", result["Valid"]))
    value = g.choose(
        safe(op, 14),
        [
            0,
            x,
            g.read(s["RAM"], "word", safe(rx, 15)),
            0,
            g.add(rx, ry),
            g.int("SUBTRACT", rx, ry),
            g.mul(rx, ry),
            g.bit("AND", rx, ry),
            g.bit("OR", rx, ry),
            g.sel(g.cmp("GREATER_THAN", rx, ry), 1),
            0,
            0,
            0,
            g.sel(g.eq(rx, ry), 1),
            dot,
        ],
        "ALU • signed words",
    )
    fault = g.sel(bad(value, -MAX, MAX), 7)
    for cond, n in [
        (malformed, 9),
        (emit_bad, 6),
        (addr_bad, 5),
        (reg_bad, 4),
        (bad(op, 0, 20 if tensor else 14), 3),
        (pc_bad, 2),
    ]:
        fault = g.sel(cond, n, fault)
    if tensor:
        fault = g.sel(
            g.any(g.both(isop(17), bad(d, 0, 6)), g.both(isop(16), bad(d, 0, 2))),
            10,
            fault,
        )
        index_error = g.any(
            bad(d, 0, 15), bad(x, 0, tensor.context - 1), bad(rd, 0, tensor.vocab - 1)
        )
        fault = g.sel(g.both(isop(20), index_error), 11, fault)
    steps = g.add(s["Steps"], 1)
    status = g.sel(g.eq(steps, gas), 8)
    status = g.sel(isop(0), 1, status)
    status = g.sel(g.eq(fault, 0), status, fault)
    valid = g.both(active, g.eq(fault, 0))
    write = g.both(valid, g.any(isop(1), isop(2), binary, isop(14)))
    new = [g.sel(g.both(write, g.eq(d, i)), value, reg) for i, reg in enumerate(regs)]
    extra = {}
    if tensor:
        head = g.add(s["Count"], tensor.context - 1)
        unit = g.call(
            "BC Numeric Unit",
            {"Tape": s["Tape"], "Opcode": op, "Bank": d, "Position": head},
        )
        new[0] = g.sel(g.both(valid, isop(19)), unit.outputs["Winner"], new[0])
        updated = g.switch(
            "GEOMETRY", g.both(valid, between(15, 18)), s["Tape"], unit.outputs["Tape"]
        )
        # CTX Rd, lane writes a role-specific token from an integer register.
        inserted = g.store(s["Tape"], "id", rd, selection=g.eq(g.index, x))
        updated = g.switch("GEOMETRY", g.both(valid, isop(20)), updated, inserted)
        put = g.store(s["Tape"], "id", rd, selection=g.eq(g.index, g.add(head, 1)))
        extra["Tape"] = g.switch("GEOMETRY", g.both(valid, isop(11)), updated, put)
    branch = g.both(isop(12), g.cmp("NOT_EQUAL", rd, 0))
    # The instrumented execution path actually increments the PC through
    # the ripple adder. Ordinary boot uses native integer arithmetic.
    ripple = g.call("BC Ripple 8", dict(A=pc, B=1, Carry=False))
    ripple.label = "Debug • increment PC through gates"
    low = g.add(ripple.outputs["Sum"], g.sel(ripple.outputs["Carry"], 256))
    sequential = g.sel(g.both(g.i["Debug"], g.cmp("LESS_THAN", pc, 256)), low, g.add(pc, 1))
    nextpc = g.sel(isop(10), d, g.sel(branch, x, sequential))
    store = g.both(valid, isop(3))
    emit = g.both(valid, isop(11))

    def record(key, cond, addr, columns):
        original = s[key]
        geo = original
        hit = g.eq(g.index, addr)
        for name, v in columns.items():
            geo = g.store(geo, name, v, selection=hit)
        return g.switch("GEOMETRY", cond, original, geo)

    mem = record("RAM", store, rx, dict(word=rd))
    out = record("Output", emit, s["Count"], dict(token=rd, pc=pc, score=regs[10], step=steps))
    if tensor:
        logged = out
        for j in range(tensor.classes):
            key = f"logit{j}"
            z = g.sample(s["Tape"], g.attr(key, "FLOAT"), head, "FLOAT")
            logged = g.store(logged, key, z, "FLOAT", selection=g.eq(g.index, s["Count"]))
        out = g.switch("GEOMETRY", g.both(emit, g.i["Debug"]), out, logged)
    tr = record(
        "Trace",
        g.both(active, g.i["Debug"]),
        s["Steps"],
        dict(
            zip(
                TRACE,
                [
                    pc,
                    op,
                    *new,
                    g.sel(store, rx, -1),
                    g.sel(store, rd),
                    g.sel(emit, rd, -1),
                    status,
                ],
            )
        ),
    )
    return g.finish(
        dict(
            RAM=mem,
            Output=out,
            Trace=tr,
            PC=g.sel(active, nextpc, pc),
            Status=g.sel(active, status, s["Status"]),
            Count=g.add(s["Count"], g.sel(emit, 1)),
            Steps=g.sel(active, steps, s["Steps"]),
            **dict(zip(REG, new)),
            **extra,
        )
    )
