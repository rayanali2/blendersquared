"""Bounded feedback interpreter. Each iteration makes a fresh CPU call."""

from sensor import *

CALLS = ["Call" + str(i) for i in range(1, 6)]
STATE = ["Phase", "Status", "Steps", *CALLS]


def loop():
    g = G(
        "AG Agent",
        dict(Geometry=GEO, Target=GEO, Handle="INT"),
        dict(Geometry=GEO, Log=GEO, **dict.fromkeys(STATE, "INT")),
    )
    src, t, handle = g.i["Geometry"], g.i["Target"], g.i["Handle"]
    initial = dict(Geometry=src, Log=g.line(5), **dict.fromkeys(STATE, 0))
    s, end = g.loop(5, initial)
    obj = s["Geometry"]
    phase = s["Phase"]
    run = g.eq(s["Status"], 0)
    record = g.call("AG Records", dict(Geometry=obj, Target=t, Handle=handle, Phase=phase)).outputs
    model = g.call("AG Policy", dict(Memory=record["Memory"])).outputs
    act = g.sel(run, model["Action"])
    tool = g.call("AG Tools", dict(Geometry=obj, Target=t, Opcode=act, Handle=handle)).outputs
    legal = allof(
        g,
        tool["Valid"],
        g.eq(model["Status"], 1),
        g.eq(handle, 1),
        g.any(g.eq(act, 6), g.both(g.eq(record["Valid"], 1), g.eq(g.eq(phase, 0), g.eq(act, 1)))),
    )
    accept = g.eq(act, 5)
    verified = g.call("AG Verify", dict(Geometry=obj, Target=t)).outputs[0]
    status = g.sel(accept, g.sel(verified, g.sel(g.eq(phase, 1), 4, 1), 3), g.sel(g.eq(act, 6), 2))
    status = g.sel(legal, status, 3)
    status = g.sel(g.both(g.eq(status, 0), g.eq(s["Iteration"], 4)), 3, status)
    status = g.sel(run, status, s["Status"])
    keep = g.both(run, legal)
    edited = g.switch(GEO, keep, obj, tool["Geometry"])
    geo = s["Log"]
    for name, v in dict(
        action=act, result=status, step=model["Steps"], **{k: record[k] for k in abi.FIELDS}
    ).items():
        geo = g.store(geo, name, v, selection=g.eq(g.index, s["Iteration"]))
    g.set(
        end,
        dict(
            Geometry=edited,
            Log=g.switch(GEO, run, s["Log"], geo),
            Phase=g.sel(keep, act, phase),
            Status=status,
            Steps=g.add(s["Steps"], g.sel(run, model["Steps"])),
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
