"""Five calls, one shared interpreter. Geometry is observed again on every iteration."""

from sensor import G, GEO, allof
import jobs, abi

CALLS = ["Call" + str(i) for i in range(1, 6)]
STATE = ["Phase", "Status", "Steps", *CALLS]


def loop():
    jobs.build()
    g = G(
        "AG Agent",
        dict(Geometry=GEO, Target=GEO, Handle="INT", Intent="INT", Clearance="FLOAT"),
        dict(Geometry=GEO, Log=GEO, **dict.fromkeys(STATE, "INT")),
    )
    for item in g.tree.interface.items_tree:
        if item.name == "Intent":
            item.default_value = 1
        if item.name == "Clearance":
            item.default_value = 0.12
    src, t, handle, intent, gap = g.i[:5]
    repair, clean = g.eq(intent, 1), g.eq(intent, 4)
    fitting = g.any(*(g.eq(intent, i) for i in (2, 3, 5)))
    empty = g.node(
        "GeometryNodeDeleteGeometry", dict(Geometry=src, Selection=True), domain="POINT"
    ).outputs[0]
    initial = dict(
        Geometry=g.switch(GEO, fitting, src, empty), Log=g.line(5), **dict.fromkeys(STATE, 0)
    )
    s, end = g.loop(5, initial)
    obj, phase = s["Geometry"], s["Phase"]
    active = allof(g, g.eq(s["Status"], 0), g.any(repair, clean, fitting))
    geom = g.call("AG Records", dict(Geometry=obj, Target=t, Handle=handle, Phase=phase)).outputs
    job = g.call(
        "AG Job Records", dict(Geometry=obj, Scope=src, Phase=phase, Intent=intent, Clearance=gap)
    ).outputs
    words = {key: g.sel(repair, geom[key], job[key]) for key in abi.FIELDS}
    ram = g.switch(GEO, repair, job["Memory"], geom["Memory"])
    model = g.call("AG Policy", dict(Memory=ram)).outputs
    act = g.sel(active, model["Action"])
    tool = g.call("AG Tools", dict(Geometry=obj, Target=t, Opcode=act, Handle=handle)).outputs
    assembled = g.call(
        "AG Panels", dict(Geometry=obj, Scope=src, Opcode=act, Clearance=gap)
    ).outputs[0]
    adjusted = g.call("AG Scoped Edit", dict(Geometry=obj, Opcode=act)).outputs[0]
    accept, refuse = g.eq(act, 5), g.eq(act, 6)
    inspect = g.eq(act, 1)
    change = g.any(
        g.both(repair, g.any(*(g.eq(act, i) for i in (2, 3, 4)))),
        g.both(clean, g.any(g.eq(act, 4), g.eq(act, 10))),
        g.both(fitting, g.any(*(g.eq(act, i) for i in (7, 8, 9)))),
    )
    protocol = g.any(
        refuse,
        allof(
            g,
            g.eq(words["Valid"], 1),
            g.eq(g.eq(phase, 0), inspect),
            g.any(change, inspect, accept),
        ),
    )
    legal = allof(
        g,
        active,
        g.eq(model["Status"], 1),
        g.eq(handle, 1),
        protocol,
        g.switch("BOOLEAN", repair, True, tool["Valid"]),
    )
    checked = g.call("AG Verify", dict(Geometry=obj, Target=t)).outputs[0]
    fitted = g.call(
        "AG Fit Check", dict(Geometry=obj, Scope=src, Clearance=gap, Intent=intent)
    ).outputs[0]
    handed = g.call("AG Handoff Check", dict(Geometry=obj, Original=src)).outputs[0]
    verified = g.switch("BOOLEAN", repair, g.switch("BOOLEAN", clean, fitted, handed), checked)
    status = g.sel(accept, g.sel(verified, g.sel(g.eq(phase, 1), 4, 1), 3), g.sel(refuse, 2))
    status = g.sel(legal, status, 3)
    status = g.sel(g.both(g.eq(status, 0), g.eq(s["Iteration"], 4)), 3, status)
    status = g.sel(active, status, g.sel(g.eq(s["Status"], 0), 2, s["Status"]))
    keep = g.both(active, legal)
    candidate = g.switch(GEO, repair, g.switch(GEO, clean, assembled, adjusted), tool["Geometry"])
    edited = g.switch(GEO, g.both(keep, change), obj, candidate)
    log = s["Log"]
    for name, v in dict(action=act, result=status, step=model["Steps"], **words).items():
        log = g.store(log, name, v, selection=g.eq(g.index, s["Iteration"]))
    g.set(
        end,
        dict(
            Geometry=edited,
            Log=g.switch(GEO, active, s["Log"], log),
            Phase=g.sel(keep, act, phase),
            Status=status,
            Steps=g.add(s["Steps"], g.sel(active, model["Steps"])),
            **{k: g.sel(g.eq(s["Iteration"], i), act, s[k]) for i, k in enumerate(CALLS)}
        ),
    )
    out = end.outputs
    return g.finish(
        dict(
            Geometry=g.switch(GEO, g.eq(out["Status"], 1), src, out["Geometry"]),
            Log=out["Log"],
            **{k: out[k] for k in STATE}
        )
    )
