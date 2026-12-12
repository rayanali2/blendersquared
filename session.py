"""One-shot native state transitions. Source objects remain read-only."""

import bpy
import agent, agent_screen
from sensor import *
from src.tools import pointer, asset, rect
from eyes import statistic, size


def signed(g, k):
    return g.read(g.i[0], k, 0)


def snapshots(g, src, target):
    # Geometry fingerprints detect stale or replaced inputs. Apply also reruns all inference and validation.
    data = {}
    for j, obj in enumerate([src, target]):
        a = summary(g, obj)
        for key in ("V", "E", "F", "Islands", "Branch", "Boundary"):
            data[f"snapshot{j}_{key}"] = (a[key], "INT")
        for domain in ["POINT", "EDGE", "FACE"]:
            w = g.add(g.index, 1)
            val = g.vec("SCALE", g.pos, w)
            v = statistic(
                g, obj, val, "Ordered " + domain + " fingerprint", domain=domain, vector=True
            )["Sum"]
            data[f"snapshot{j}_{domain}"] = (v, "FLOAT_VECTOR")
    return data


def unchanged(g, prev, stored):
    tests = []
    for k, (v, ty) in stored.items():
        old = g.sample(prev, g.attr(k, ty), 0, ty)
        tests.append(
            g.eq(v, old)
            if ty == "INT"
            else g.cmp("LESS_THAN", g.vec("DISTANCE", old, v), 0.000001, "FLOAT")
        )
    return allof(g, *tests)


def transition():
    g = G("AG Command", dict(Geometry=GEO, Command="INT"), dict(Geometry=GEO))
    old, cmd = g.i[0], g.i[1]
    field = lambda name: g.read(old, name, 0)
    case = field("case")
    scope = g.call("AG Scope", dict(Case=case)).outputs
    src, t = scope[0], scope[1]
    out = g.call("AG Agent", dict(Geometry=src, Target=t, Handle=1)).outputs
    snap = snapshots(g, src, t)
    choose = allof(g, g.cmp("GREATER_EQUAL", cmd, 1), g.cmp("LESS_EQUAL", cmd, 5))
    clear = g.any(choose, g.eq(cmd, 8))
    fresh = g.store(g.line(1), "case", g.sel(choose, g.add(cmd, -1), case))
    fresh = g.store(fresh, "ag_terminal", 439)
    ready = g.eq(field("stage"), 0)
    result = out["Geometry"]
    result = g.switch(GEO, g.eq(size(g, result)["Point Count"], 0), result, fresh)
    data = dict(
        ag_terminal=439,
        case=case,
        stage=3,
        status=out["Status"],
        steps=out["Steps"],
        **{k.lower(): out[k] for k in agent.CALLS},
    )
    for key, val in data.items():
        result = g.store(result, key, val)
    for key, (val, ty) in snap.items():
        result = g.store(result, key, val, ty)
    # Recheck both source observations and the saved candidate immediately before commit.
    can = allof(g, g.eq(cmd, 7), g.eq(field("stage"), 3), g.eq(field("status"), 1))
    valid = allof(
        g,
        unchanged(g, old, snap),
        g.eq(out["Status"], 1),
        g.call("AG Verify", dict(Geometry=old, Target=t)).outputs[0],
        *[g.eq(field(k.lower()), out[k]) for k in agent.CALLS],
    )
    commit = g.switch(GEO, valid, g.store(old, "status", 5), g.store(old, "stage", 4))
    output = g.switch(GEO, can, old, commit)
    output = g.switch(
        GEO, g.both(g.eq(cmd, 6), g.bool("NOT", g.eq(field("stage"), 4))), output, result
    )
    output = g.switch(GEO, clear, output, fresh)
    active = allof(
        g,
        g.eq(field("ag_terminal"), 439),
        g.cmp("GREATER_EQUAL", case, 0),
        g.cmp("LESS_THAN", case, 5),
    )
    tree = g.finish(dict(Geometry=g.switch(GEO, active, old, output)))
    tree.is_modifier = True
    for item in tree.interface.items_tree:
        if item.name == "Command":
            item.force_non_field = True


def session():
    g = G(
        "AG Session",
        dict(Geometry=GEO),
        dict(Source=GEO, Preview=GEO, **dict.fromkeys(agent_screen.FIELDS, "INT")),
    )
    old = g.i[0]
    read = lambda key: g.read(old, key.lower(), 0)
    case, stage = read("Case"), read("Stage")
    a, t = g.call("AG Scope", dict(Case=case)).outputs
    scan = focus(g, a, t)
    preview = g.switch(GEO, g.eq(stage, 0), old, a)
    check = focus(g, preview, t)
    summary1, summary2 = summary(g, a), summary(g, preview)
    fields = {k: read(k) for k in agent_screen.FIELDS}
    fields.update(
        Before=q(g, scan["Delta"]),
        After=q(g, check["Delta"]),
        Islands=summary1["Islands"],
        Result=summary2["Islands"],
        Branch=summary1["Branch"],
        Boundary=summary1["Boundary"],
        Hits=scan["Hits"],
    )
    stale = allof(
        g,
        g.eq(stage, 3),
        g.eq(read("Status"), 1),
        g.bool("NOT", unchanged(g, old, snapshots(g, a, t))),
    )
    fields["Status"] = g.sel(stale, 5, fields["Status"])
    return g.finish(dict(Source=scan["Marked"], Preview=preview, **fields))


def click():
    p = pointer()
    g = G("AG Click", dict(Geometry=GEO), dict(Geometry=GEO))
    point = g.call(p).outputs
    cmd = 0
    for b in agent_screen.BUTTONS:
        x, y, w, h = [b[k] for k in ("x", "y", "w", "h")]
        hit = rect(g, point["X"], point["Y"], x - w / 2, x + w / 2, y - h / 2, y + h / 2)
        cmd = g.sel(hit, b["cmd"], cmd)
    edit = g.call("AG Command", dict(Geometry=g.i[0], Command=cmd)).outputs[0]
    return asset(
        g.finish(dict(Geometry=g.switch(GEO, point["Valid"], g.i[0], edit))),
        "Choose a scope, Run, review and Apply. Reset clears the working copy.",
        wait=True,
    )


def modifier():
    """Optional modifier for arbitrary object pairs. The source is the modifier input."""
    g = G(
        "AG Compare and Preview",
        dict(Geometry=GEO, Reference="OBJECT", **{"View mode": "INT"}),
        dict(Geometry=GEO),
    )
    src = g.i[0]
    dst = objinfo(g, g.i["Reference"])["Geometry"]
    o = g.call("AG Agent", dict(Geometry=src, Target=dst, Handle=1)).outputs
    observed = focus(g, src, dst)["Marked"]
    mem = g.call("AG Records", dict(Geometry=src, Target=dst, Handle=1, Phase=1)).outputs[0]
    trace = g.call("AG Probe", dict(Memory=mem)).outputs["Trace"]
    choice = tensor.choose(
        g,
        GEO,
        g.i["View mode"],
        [observed, o["Geometry"], o["Log"], mem, trace],
        "Source / candidate / calls / records / CPU",
    )
    result = g.store(choice, "ag_status", o["Status"])
    for k in agent.CALLS:
        result = g.store(result, "ag_" + k.lower(), o[k])
    tree = g.finish(dict(Geometry=result))
    tree.is_modifier = True
    item = tree.interface.items_tree["View mode"]
    item.force_non_field = True
    item.default_value = 0
    item.min_value = 0
    item.max_value = 4
    item.description = "0 marked input, 1 preview, 2 calls, 3 measured RAM, 4 diagnostic CPU trace. Only apply mode 1"
    tree.asset_mark()
    tree.asset_data.description = "Compare a mesh with a reference object. Work on a duplicate. Inspect ag_status before applying mode 1."
