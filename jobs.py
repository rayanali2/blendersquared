"""ABI 2 task measurements, bounded cleanup and panel construction."""

from cpu import G
from eyes import size, statistic
from sensor import GEO, summary, allof
import abi, fit


def assets(g, geo):
    split = g.node(
        "GeometryNodeSeparateGeometry",
        {"Geometry": geo, "Selection": g.eq(g.attr("ag_asset"), 1)},
        "Asset A / Asset B",
        domain="POINT",
    )
    return split.outputs[0], split.outputs[1]


def faces_only(g, geo):
    # Delete stray points, retaining every point attached to at least one face.
    degree = g.node("GeometryNodeInputMeshVertexNeighbors").outputs["Face Count"]
    return g.node(
        "GeometryNodeDeleteGeometry",
        dict(Geometry=geo, Selection=g.eq(degree, 0)),
        domain="POINT",
        mode="ALL",
    ).outputs[0]


def cleanup():
    g = G(
        "AG Asset Health",
        dict(Geometry=GEO),
        dict(Valid="BOOLEAN", Unique="BOOLEAN", Loose="INT", Surface=GEO),
    )
    src = g.i[0]
    live = faces_only(g, src)
    loose = g.int("SUBTRACT", size(g, src)["Point Count"], size(g, live)["Point Count"])
    ok = [
        g.cmp("LESS_EQUAL", size(g, src)[name], limit)
        for name, limit in [
            ("Point Count", 4096),
            ("Face Count", 4096),
            ("Face Corner Count", 16384),
        ]
    ]
    tag = g.attr("ag_asset")
    ids = g.any(g.eq(tag, 1), g.eq(tag, 2))
    ok.append(
        g.cmp("GREATER_THAN", statistic(g, src, ids, "Supported owners")["Min"], 0.5, "FLOAT")
    )
    unique = []
    for mesh in assets(g, live):
        ok.append(g.call("AG Mesh Limits", {0: mesh}).outputs[0])
        ok.append(g.eq(summary(g, mesh)["Branch"], 0))
        unique.append(g.call("AG Vertex Separation", {0: mesh}).outputs[0])
    g.finish(dict(Valid=allof(g, *ok), Unique=allof(g, *unique), Loose=loose, Surface=live))
    g = G("AG Scoped Edit", dict(Geometry=GEO, Opcode="INT"), dict(Geometry=GEO))
    edit = []
    for obj in assets(g, g.i[0]):
        weld = g.node(
            "GeometryNodeMergeByDistance",
            dict(Geometry=obj, Distance=0.00005),
            "Never cross asset boundaries",
        ).outputs[0]
        edit.append(g.switch(GEO, g.eq(g.i[1], 4), faces_only(g, obj), weld))
    g.finish(dict(Geometry=g.join(*edit)))
    g = G("AG Handoff Check", dict(Geometry=GEO, Original=GEO), dict(Pass="BOOLEAN"))
    out, src = g.i[0], g.i[1]
    scan = g.call("AG Asset Health", {0: out}).outputs
    ok = [scan["Valid"], scan["Unique"], g.eq(scan["Loose"], 0)]
    for old, new in zip(assets(g, src), assets(g, out)):
        ok.append(g.eq(size(g, old)["Face Count"], size(g, new)["Face Count"]))
        # Face index is preserved by deletion of loose vertices and seam merging.
        for value, typ in [
            (g.pos, "FLOAT_VECTOR"),
            (g.node("GeometryNodeInputMeshFaceArea").outputs[0], "FLOAT"),
        ]:
            other = g.sample(old, value, g.index, typ, "FACE")
            diff = (
                g.vec("DISTANCE", value, other)
                if typ == "FLOAT_VECTOR"
                else g.math("ABSOLUTE", g.math("SUBTRACT", value, other))
            )
            ok.append(
                g.cmp(
                    "LESS_EQUAL",
                    statistic(g, new, diff, "Preserve surface", domain="FACE")["Max"],
                    0.0001,
                    "FLOAT",
                )
            )
    g.finish(dict(Pass=allof(g, *ok)))


def records():
    g = G(
        "AG Job Records",
        dict(Geometry=GEO, Scope=GEO, Phase="INT", Intent="INT", Clearance="FLOAT"),
        dict(Memory=GEO, **dict.fromkeys(abi.FIELDS, "INT")),
    )
    piece, scope, phase, intent, gap = g.i[:5]
    handoff = g.eq(intent, 4)
    health = g.call("AG Asset Health", {0: piece}).outputs
    bounds = g.call("AG Fit Limits", dict(Scope=scope, Clearance=gap)).outputs["Valid"]
    valid = g.switch("BOOLEAN", handoff, bounds, health["Valid"])
    unique = g.switch("BOOLEAN", handoff, True, health["Unique"])
    s = summary(g, g.switch(GEO, handoff, scope, piece))
    panels = g.int("DIVIDE", size(g, piece)["Point Count"], 8)
    fields = {k: s[k] for k in ("V", "E", "F", "Boundary", "Islands", "Branch")}
    fields.update(
        Phase=phase,
        Intent=intent,
        Handle=1,
        Valid=g.sel(valid, 1),
        Unique=g.sel(unique, 1),
        Delta=g.sel(handoff, health["Loose"], panels),
        Hits=g.sel(handoff, health["Loose"], 0),
    )
    for k, dim in zip(
        "XYZ", g.node("ShaderNodeSeparateXYZ", {0: g.vec("SUBTRACT", s["Max"], s["Min"])}).outputs
    ):
        mm = g.node(
            "FunctionNodeFloatToInt", {0: g.math("MULTIPLY", dim, 1000.0)}, rounding_mode="ROUND"
        ).outputs[0]
        fields[k] = g.int("MINIMUM", 32767, g.int("MAXIMUM", 0, mm))
    ram = g.store(
        g.line(16),
        "word",
        g.choose(g.index, [fields[k] for k in abi.FIELDS], "Job observation ABI 2"),
    )
    return g.finish(dict(Memory=ram, **fields))


def build():
    fit.build()
    cleanup()
    records()
