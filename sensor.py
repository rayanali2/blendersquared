"""Geometry service, world-space records, indexed VM I/O."""

from cpu import G
import cpu, machine, tensor, abi

GEO = "GEOMETRY"


def allof(g, *v):
    out = v[0]
    for x in v[1:]:
        out = g.both(out, x)
    return out


def q(g, x):
    return g.node(
        "FunctionNodeFloatToInt", {0: g.math("MULTIPLY", x, 1000.0)}, rounding_mode="ROUND"
    ).outputs[0]


def focus(g, s, t):
    return g.call("AG Scan", dict(Geometry=s, Target=t)).outputs


def summary(g, s):
    return g.call("AG Summary", dict(Geometry=s)).outputs


def measure():
    g = G(
        "AG Records",
        dict(Geometry=GEO, Target=GEO, Handle="INT", Phase="INT"),
        dict(Memory=GEO, **dict.fromkeys(abi.FIELDS, "INT")),
    )
    s, t, phase = g.i["Geometry"], g.i["Target"], g.i["Phase"]
    quick = g.eq(phase, 0)
    metrics = summary(g, s)
    scan = focus(g, s, t)
    exists = g.both(g.cmp("GREATER_THAN", metrics["F"], 0), g.cmp("LESS_EQUAL", metrics["V"], 4096))
    delta = g.int("MINIMUM", 32767, g.int("MAXIMUM", 0, q(g, scan["Delta"])))
    delta = g.sel(
        g.cmp("GREATER_THAN", scan["Delta"], 0.001, "FLOAT"), g.int("MAXIMUM", 2, delta), 0
    )
    data = {k: metrics[k] for k in ["V", "E", "F", "Islands", "Boundary", "Branch"]}
    data.update(
        Handle=g.i["Handle"],
        Intent=1,
        Phase=phase,
        Valid=g.sel(quick, g.sel(exists, 1), g.sel(scan["Valid"], 1)),
        Unique=g.sel(quick, 1, g.sel(scan["Unique"], 1)),
        Delta=g.sel(quick, 0, delta),
        Hits=g.sel(quick, 0, scan["Hits"]),
    )
    for k, x in zip("XYZ", g.node("ShaderNodeSeparateXYZ", {0: scan["Site"]}).outputs):
        data[k] = g.sel(quick, 0, q(g, x))
    for k, v in data.items():
        data[k] = g.int("MAXIMUM", -32767, g.int("MINIMUM", 32767, v))
    ram = g.store(
        g.line(16), "word", g.choose(g.index, [data[k] for k in abi.FIELDS], "Observation ABI 1")
    )
    # Sidecar fields are available for spreadsheet inspection outside the integer ISA.
    for key in ["Min", "Max"]:
        ram = g.store(ram, "ag_" + key.lower(), metrics[key], "FLOAT_VECTOR")
    ram = g.store(ram, "field", g.index)
    return g.finish(dict(Memory=ram, **data))


def program(title, source, rom):
    code = machine.assemble(source)
    cpu.rom(rom, code)
    g = G(
        title,
        dict(Memory=GEO),
        dict(Action="INT", Status="INT", Steps="INT", Trace=GEO, Tape=GEO, Output=GEO),
    )
    o = g.call(
        "BC Tensor CPU",
        dict(Memory=g.i["Memory"], ROM=g.call(rom).outputs[0], Debug=True, Gas=len(code)),
    ).outputs
    return g.finish(
        dict(
            Action=g.read(o["Output"], "token", 0),
            **{k: o[k] for k in ["Steps", "Status", "Trace", "Tape", "Output"]}
        )
    )


def build():
    cpu.gates()
    cpu.machine()
    tensor.computer()
    measure()
    program("AG Probe", abi.DIAGNOSTIC, "AG Observe ROM")
    program("AG Policy", abi.POLICY, "AG Policy ROM")


def objinfo(g, o):
    n = g.node(
        "GeometryNodeObjectInfo",
        {"Object": o},
        "Relative to untransformed carrier",
        transform_space="RELATIVE",
    )
    return n.outputs


def source(pairs):
    g = G("AG Scope", dict(Case="INT"), dict(Geometry=GEO, Target=GEO))
    out = {}
    for k, name in enumerate(["Geometry", "Target"]):
        variants = []
        for pair in pairs:
            n = objinfo(g, pair[k])
            geo = n["Geometry"]
            for label in ["Location", "Scale"]:
                geo = g.store(geo, "ag_" + label.lower(), n[label], "FLOAT_VECTOR")
            rot = g.node("FunctionNodeRotationToEuler", {0: n["Rotation"]}).outputs[0]
            geo = g.store(geo, "ag_rotation", rot, "FLOAT_VECTOR")
            variants.append(geo)
        out[name] = tensor.choose(g, GEO, g.i["Case"], variants, name + " object")
    return g.finish(out)
