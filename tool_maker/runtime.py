"""Lower Tool Maker programs to Scene Computer ROMs and native spatial kernels."""

import importlib.util
import json
from pathlib import Path
import sys

import bpy

from .contract import OPS, MAX_OBJECTS, MAX_SITES, validate


def _backend():
    if (Path(__file__).parent / "scene_computer").exists():
        from .scene_computer import cpu, machine
        from .scene_computer.src.nodes import TYPES

        TYPES["COLLECTION"] = "Collection"
        return cpu, machine
    # The source checkout preserves Scene Computer's standalone script imports.
    root = Path(__file__).resolve().parents[1] / "scene_computer"

    def load(name):
        spec = importlib.util.spec_from_file_location(name, root / (name + ".py"))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    machine = load("machine")
    aliases = {"machine": machine, "src.nodes": load("src/nodes")}
    aliases["src.nodes"].TYPES["COLLECTION"] = "Collection"
    previous = {k: sys.modules.get(k) for k in aliases}
    try:
        sys.modules.update(aliases)
        return load("cpu"), machine
    finally:
        for k, v in previous.items():
            if v is None:
                sys.modules.pop(k)
            else:
                sys.modules[k] = v


cpu, machine = _backend()
Base = cpu.G


class Kernel(Base):
    def geo(self, name, inputs, **kw):
        return self.node("GeometryNode" + name, inputs, **kw).outputs[0]

    def count(self, geo, component="MESH"):
        key = "Instance Count" if component == "INSTANCES" else "Point Count"
        return self.node(
            "GeometryNodeAttributeDomainSize", {0: geo}, component=component
        ).outputs[key]

    def empty(self):
        return self.geo("DeleteGeometry", {0: self.line(1), "Selection": True})

    def peak(self, geo, val, domain="POINT"):
        return self.node(
            "GeometryNodeAttributeStatistic",
            {0: geo, "Attribute": val},
            domain=domain,
            data_type="FLOAT",
        ).outputs["Max"]

    def point(self, pos):
        return self.geo("SetPosition", {0: self.line(1), "Position": pos})

    def columns(self, geo, **fields):
        for k, v in fields.items():
            kind = (
                "FLOAT_VECTOR"
                if k in ("lo", "hi")
                else "FLOAT" if k in ("tm_observed", "tm_required") else "INT"
            )
            geo = self.store(geo, k, v, kind)
        return geo

    def feature(self, slot, op):
        instances = self.geo(
            "CollectionInfo",
            {"Collection": self.i[slot], "Separate Children": True},
            transform_space="RELATIVE",
        )
        count = self.count(instances, "INSTANCES")
        bad = self.any(self.eq(count, 0), self.cmp("GREATER_THAN", count, MAX_OBJECTS))
        s, end = self.loop(
            self.int("MINIMUM", count, MAX_OBJECTS),
            dict(Sites=self.empty(), Invalid=self.sel(bad, 1)),
        )
        i = s["Iteration"]
        single = self.geo(
            "SeparateGeometry",
            {0: instances, "Selection": self.eq(self.index, i)},
            domain="INSTANCE",
        )
        real = self.geo("RealizeInstances", {0: single})
        box = self.node("GeometryNodeBoundBox", {0: real, "Use Radius": False}).outputs
        center = self.vec("SCALE", self.vec("ADD", box["Min"], box["Max"]), 0.5)
        bounds = self.columns(self.point(center), lo=box["Min"], hi=box["Max"])
        tips = self.eq(op, OPS["tips"])
        extract = self.eq(op, OPS["bounds"])
        cyclic = self.geo("InputSplineCyclic", {})
        short = self.cmp(
            "LESS_THAN", self.node("GeometryNodeSplineLength").outputs["Point Count"], 2
        )
        invalid_spline = self.any(
            cyclic, short, self.cmp("NOT_EQUAL", self.attr("curve_type"), 1)
        )
        invalid_curve = self.any(
            self.eq(self.count(real, "CURVE"), 0),
            self.cmp(
                "GREATER_THAN", self.peak(real, invalid_spline, "CURVE"), 0, "FLOAT"
            ),
        )
        selection = self.geo("CurveEndpointSelection", {"Start Size": 1, "End Size": 1})
        ends = self.geo(
            "SeparateGeometry", {0: real, "Selection": selection}, domain="POINT"
        )
        curve = self.geo("CurveToMesh", {"Curve": ends})
        mesh = self.geo("SeparateComponents", {0: real})
        invalid = self.switch(
            "BOOLEAN", tips, self.eq(self.count(mesh), 0), invalid_curve
        )
        extents = self.node("ShaderNodeSeparateXYZ", {0:self.vec("SUBTRACT",box["Max"],box["Min"])}).outputs
        degenerate = self.any(*(self.cmp("LESS_EQUAL", extents[j], 0., "FLOAT") for j in range(3)))
        invalid = self.any(invalid,self.both(extract,degenerate))
        source = self.switch("GEOMETRY", tips, mesh, curve)
        n = self.count(source)
        # Copy positions only. Never leak source attributes or topology into findings.
        verts = self.geo(
            "SetPosition",
            {
                0: self.line(self.int("MINIMUM", MAX_SITES, n)),
                "Position": self.sample(source, self.pos, self.index, "FLOAT_VECTOR"),
            },
        )
        values = self.switch("GEOMETRY", extract, verts, bounds)
        records = self.columns(values, handle=self.add(i, 1))
        overflow = self.both(
            self.bool("NOT", extract), self.cmp("GREATER_THAN", n, MAX_SITES)
        )
        self.set(
            end,
            dict(
                Sites=self.join(records, s["Sites"]),
                Invalid=self.sel(self.any(overflow, invalid), 1, s["Invalid"]),
            ),
        )
        result = end.outputs["Sites"]
        size = self.count(result)
        return result, self.any(
            self.eq(end.outputs["Invalid"], 1),
            self.eq(size, 0),
            self.cmp("GREATER_THAN", size, MAX_SITES),
        )

    def compare(self, a, b, op, scale, tolerance):
        overlap = self.eq(op, OPS["overlap"])
        threshold = self.math("ADD", tolerance, 1e-5)
        initial = self.columns(
            a,
            tm_a=self.attr("handle"),
            tm_b=0,
            tm_observed=1e30,
            tm_required=tolerance,
            hits=0,
            tm_candidate=0,
        )
        s, end = self.loop(
            self.int("MINIMUM", MAX_SITES, self.count(b)),
            dict(Best=initial, Pairs=self.empty()),
        )
        j = s["Iteration"]

        def read(key):
            return self.sample(b, self.attr(key, "FLOAT_VECTOR"), j, "FLOAT_VECTOR")

        position = self.sample(b, self.pos, j, "FLOAT_VECTOR")
        distance = self.math(
            "MULTIPLY", scale, self.vec("DISTANCE", self.pos, position)
        )
        owner = self.read(b, "handle", j)
        closer = self.cmp(
            "LESS_THAN", distance, self.attr("tm_observed", "FLOAT"), "FLOAT"
        )
        hit = self.cmp("LESS_EQUAL", distance, threshold, "FLOAT")
        best = self.columns(
            s["Best"],
            tm_b=self.sel(closer, owner, self.attr("tm_b")),
            tm_observed=self.math(
                "MINIMUM", distance, self.attr("tm_observed", "FLOAT")
            ),
            # One-based feature index. Separate tips can share an object handle.
            tm_candidate=self.sel(hit, self.add(j, 1), self.attr("tm_candidate")),
            hits=self.add(self.attr("hits"), self.sel(hit, 1)),
        )
        low = self.vec("MAXIMUM", self.attr("lo", "FLOAT_VECTOR"), read("lo"))
        high = self.vec("MINIMUM", self.attr("hi", "FLOAT_VECTOR"), read("hi"))
        xyz = self.node(
            "ShaderNodeSeparateXYZ", {0: self.vec("SUBTRACT", high, low)}
        ).outputs
        depth = self.math(
            "MULTIPLY",
            scale,
            self.math("MINIMUM", xyz[0], self.math("MINIMUM", xyz[1], xyz[2])),
        )
        duplicate = self.both(
            *[
                self.cmp(
                    "LESS_EQUAL",
                    self.vec("DISTANCE", self.attr(key, "FLOAT_VECTOR"), read(key)),
                    0.0,
                    "FLOAT",
                )
                for key in ("lo", "hi")
            ]
        )
        fail = self.cmp("GREATER_THAN", depth, threshold, "FLOAT")
        pair = self.columns(
            initial,
            tm_b=owner,
            tm_observed=depth,
            tm_status=self.sel(duplicate, 2, self.sel(fail, 1)),
        )
        pair = self.store(pair, "b_lo", read("lo"), "FLOAT_VECTOR")
        pair = self.store(pair, "b_hi", read("hi"), "FLOAT_VECTOR")
        self.set(end, dict(Best=best, Pairs=self.join(s["Pairs"], pair)))
        hits = self.attr("hits")
        # Only a unique in-range candidate can be claimed. A missing site
        # must not compete with the site that owns its nearest distant tip.
        claims = self.node(
            "GeometryNodeAccumulateField",
            {"Value": self.sel(self.eq(hits, 1), 1), "Group ID": self.attr("tm_candidate")},
            domain="POINT", data_type="INT",
        ).outputs["Total"]
        ambiguous = self.any(self.cmp("GREATER_THAN", hits, 1), self.cmp("GREATER_THAN", claims, 1))
        nearest = self.columns(
            end.outputs["Best"],
            tm_claims=claims,
            tm_status=self.sel(
                self.eq(hits, 0), 1, self.sel(ambiguous, 2)
            ),
        )
        return self.switch("GEOMETRY", overlap, nearest, end.outputs["Pairs"])

    def evidence(self, rows, overlap, scale):
        def markers(base, where, size):
            instances = self.geo(
                "InstanceOnPoints",
                {
                    "Points": self.geo("SetPosition", {0: rows, "Position": where}),
                    "Instance": base,
                    "Scale": size,
                },
            )
            return self.geo("RealizeInstances", {0: instances})

        boxes = []
        for prefix in ("", "b_"):
            low, high = [self.attr(prefix + k, "FLOAT_VECTOR") for k in ("lo", "hi")]
            box = self.geo("MeshCube", {})
            shape = markers(
                box,
                self.vec("SCALE", self.vec("ADD", low, high), 0.5),
                self.vec("SUBTRACT", high, low),
            )
            edges = self.geo("MeshToCurve", {0: shape})
            circle = self.geo(
                "CurvePrimitiveCircle",
                {"Resolution": 6, "Radius": self.math("DIVIDE", 0.014, scale)},
            )
            boxes.append(self.geo("CurveToMesh", {0: edges, "Profile Curve": circle}))
        dots = markers(
            self.geo("MeshIcoSphere", {"Radius": self.math("DIVIDE", 0.07, scale)}),
            self.pos,
            (1, 1, 1),
        )
        return self.switch("GEOMETRY", overlap, dots, self.join(*boxes))


def procedural_step(g,mesh,op,value,factor):
    if op=="sample":
        count=g.int("MINIMUM",128,g.int("MAXIMUM",2,value))
        sites=g.geo("CurveToPoints",{"Curve":mesh,"Count":count},mode="COUNT")
        return g.geo("PointsToVertices",{"Points":sites})
    length=g.math("MULTIPLY",value,factor)
    if op in ("above","below"):
        z=g.node("ShaderNodeSeparateXYZ",{0:g.pos}).outputs[2]
        exclude=g.cmp("LESS_THAN" if op=="above" else "GREATER_THAN",z,length,"FLOAT")
        return g.geo("DeleteGeometry",{0:mesh,"Selection":exclude},domain="POINT")
    if op=="blocks":
        cube=g.geo("MeshCube",{"Size":g.xyz(length,length,length)})
        copies=g.geo("InstanceOnPoints",{"Points":mesh,"Instance":cube})
        return g.geo("RealizeInstances",{0:copies})
    if op=="pipe":
        circle=g.geo("CurvePrimitiveCircle",{"Resolution":12,"Radius":length},mode="RADIUS")
        return g.geo("CurveToMesh",{"Curve":mesh,"Profile Curve":circle,"Fill Caps":True})
    if op=="lift":
        return g.geo("SetPosition",{0:mesh,"Offset":g.xyz(0,0,length)})
    if op=="hull_box":
        box=g.node("GeometryNodeBoundBox",{0:mesh}).outputs
        center=g.vec("SCALE",g.vec("ADD",box["Min"],box["Max"]),.5)
        extra=g.math("MULTIPLY",2,length)
        size=g.vec("ADD",g.vec("SUBTRACT",box["Max"],box["Min"]),g.xyz(extra,extra,extra))
        return g.geo("SetPosition",{0:g.geo("MeshCube",{"Size":size}),"Offset":center})
    raise ValueError("Unknown procedural instruction")


def mesh_tool(program, collection, group, run, rom):
    from .contract import MESH_OPS, PROCEDURAL
    ports = {"Geometry": "GEOMETRY", "A": "COLLECTION", "Metres per unit": "FLOAT"}
    params = {"A": collection, "Metres per unit": bpy.context.scene.unit_settings.scale_length}
    for i, step in enumerate(program["steps"], 1):
        if step["op"] in PROCEDURAL:
            key=PROCEDURAL[step["op"]][3]
            name=f"{i} {key}"
            ports[name]="INT" if key=="count" else "FLOAT"
            params[name]=int(step[key]) if key=="count" else float(step[key])
        if "offset_m" in step:
            name = f"{i} {step['op']} m"
            ports[name] = "VECTOR"
            params[name] = step["offset_m"]
    g = group("Mesh computer", ports, dict(Geometry="GEOMETRY"))
    result = run(g, rom)
    instances = g.geo("CollectionInfo", {"Collection": g.i["A"]}, transform_space="RELATIVE")
    mesh = g.geo("RealizeInstances", {0: instances})
    factor = g.math("DIVIDE", 1, g.i["Metres per unit"])
    for index, step in enumerate(program["steps"]):
        token = g.read(result["Output"], "token", index)
        op = step["op"]
        if op in PROCEDURAL:
            key=PROCEDURAL[op][3]
            candidate=procedural_step(g,mesh,op,g.i[f"{index+1} {key}"],factor)
        elif op == "envelope":
            candidate = g.geo("BoundBox", {0: mesh})
        else:
            offset = g.vec("SCALE", g.i[f"{index + 1} {op} m"], factor)
            moved = g.geo("SetPosition", {0: mesh, "Offset": offset})
            candidate = g.switch("GEOMETRY", g.eq(token, MESH_OPS["duplicate"][0]),
                                 moved, g.join(mesh, moved))
        mesh = g.switch("GEOMETRY", g.eq(token, MESH_OPS[op][0]), g.empty(), candidate)
        mesh = g.store(mesh, f"tm_token_{index}", token, "INT")
    tree = g.finish(dict(Geometry=mesh))
    obj = bpy.data.objects.new("Tool Maker • Mesh", bpy.data.meshes.new("Live output"))
    bpy.context.scene.collection.objects.link(obj)
    obj.lock_location = obj.lock_rotation = obj.lock_scale = (True, True, True)
    obj["tm_program"] = json.dumps(program)
    mod = obj.modifiers.new("Mesh computer", "NODES")
    mod.node_group = tree
    for name, value in params.items():
        key = tree.interface.items_tree[name].identifier
        if ports[name] == "VECTOR":
            mod[key][:] = list(map(float, value))
        else:
            mod[key] = value
    obj.update_tag()
    return obj


def compile_tool(program, collection_a, collection_b=None):
    validate(program)
    code = program.get("code")
    names = {}

    class Local(Kernel):
        def __init__(self, name, *args):
            unique = "TM • " + name
            suffix = 1
            while unique in bpy.data.node_groups:
                unique = f"TM • {name} {suffix}"
                suffix += 1
            names[name] = unique
            super().__init__(unique, *args)
            self.tree.use_fake_user = False

        def call(self, name, inputs=None):
            return super().call(names.get(name, name), inputs)

    cpu.G = Local
    try:
        cpu.gates()
        unit = cpu.machine()

        def firmware(label, source):
            return cpu.rom(label, machine.assemble(source + "\nHALT"))

        if program["version"] == 2:
            from .contract import MESH_OPS
            instructions = [MESH_OPS[step["op"]][0] for step in program["steps"]]
            rom = firmware("Mesh dispatch", "\n".join(f"LI 0 {op}\nEMIT 0" for op in instructions))

            def execute(graph, source):
                return graph.call(unit, dict(ROM=graph.call(source).outputs[0],
                                             Gas=10, P=0, Debug=False)).outputs

            return mesh_tool(program, collection_a, Local, execute, rom)

        dispatch = firmware(
            "Dispatch", "\n".join(f"LI 0 {OPS[k]}\nEMIT 0" for k in code[:3])
        )
        branch = firmware(
            "Report",
            (
                "JNZ 14 paint\nJMP report\npaint:\nLI 0 7\nEMIT 0\nreport:\n"
                if len(code) == 6
                else ""
            )
            + "LI 0 8\nEMIT 0",
        )
    finally:
        cpu.G = Base
    g = Local(
        "Spatial computer",
        {
            "Geometry": "GEOMETRY",
            "A": "COLLECTION",
            "B": "COLLECTION",
            "Tolerance m": "FLOAT",
            "Metres per unit": "FLOAT",
            "Monitor": "BOOLEAN",
        },
        dict(Geometry="GEOMETRY"),
    )

    def run(rom, flag):
        return g.call(
            unit, dict(ROM=g.call(rom).outputs[0], Gas=8, P=flag, Debug=False)
        ).outputs

    start = run(dispatch, 0)
    x, y, op = [g.read(start["Output"], "token", i) for i in range(3)]
    a, bad_a = g.feature("A", x)
    b, bad_b = g.feature("B", y)
    scale = g.i["Metres per unit"]
    tol = g.i["Tolerance m"]
    # Use positive validity tests so unordered NaNs never become a green result.
    units_ok = g.both(
        g.cmp("GREATER_THAN", scale, 0, "FLOAT"),
        g.cmp("LESS_EQUAL", scale, 3e38, "FLOAT"),
    )
    tolerance_ok = g.both(
        g.cmp("GREATER_EQUAL", tol, 0, "FLOAT"),
        g.cmp("LESS_EQUAL", tol, 10, "FLOAT"),
    )
    bad = g.any(
        bad_a,
        bad_b,
        g.bool("NOT", units_ok),
        g.bool("NOT", tolerance_ok),
    )
    scale = g.switch("FLOAT", units_ok, 1.0, scale)
    tol = g.switch("FLOAT", tolerance_ok, 0.0, tol)
    rows = g.compare(a, b, op, scale, tol)
    rows = g.switch("GEOMETRY", bad, rows, g.empty())
    rows = g.store(rows, "tm_finding", 1)
    status = g.sel(bad, 2, g.peak(rows, g.attr("tm_status")))
    finish = run(branch, g.sel(g.eq(status, 1), 1))
    paint = g.eq(g.read(finish["Output"], "token", 0), OPS["highlight"])
    steps = g.add(g.add(start["Count"], finish["Count"]), 1 if len(code) == 6 else 0)
    mask = g.add(47 if len(code) == 6 else 15, g.sel(paint, 16))
    state = g.columns(
        g.line(1),
        tm_status=status,
        tm_steps=steps,
        tm_mask=mask,
        tm_required=tol,
        tm_a=0,
        tm_b=0,
        tm_observed=0.0,
    )
    failures = g.geo(
        "SeparateGeometry", {0: rows, "Selection": g.eq(g.attr("tm_status"), 1)}
    )
    evidence = g.evidence(failures, g.eq(op, OPS["overlap"]), scale)
    evidence = g.switch("GEOMETRY", paint, g.empty(), evidence)
    evidence = g.store(evidence, "tm_finding", 0)

    def material(geometry, name, color):
        mat = bpy.data.materials.new(name)
        mat.diffuse_color = (*color, 1)
        mat.use_nodes = True
        shader = mat.node_tree.nodes.get("Principled BSDF")
        shader.inputs["Base Color"].default_value = (*color, 1)
        shader.inputs["Emission Color"].default_value = (*color, 1)
        shader.inputs["Emission Strength"].default_value = 0.4
        return g.geo("SetMaterial", {0: geometry, "Material": mat})

    evidence = material(evidence, "Tool Maker • Conflict", (1, 0.065, 0.015))
    message = g.switch(
        "STRING",
        g.eq(status, 2),
        g.switch("STRING", g.eq(status, 1), "PASS", "FAIL"),
        "NEEDS REVIEW",
    )
    # Connect every literal as a socket. Setting the default on a multi-input
    # loses its value as soon as Blender receives its first link.
    unit_scale = g.math("DIVIDE", 1.0, scale)
    def strip(parts, offset, size):
        strings = g.node("GeometryNodeStringJoin", {"Delimiter": "  "})
        for value in reversed(parts):
            if isinstance(value,str):
                literal = g.node("FunctionNodeInputString")
                literal.string = value
                value = literal.outputs[0]
            g.set(strings, {"Strings":value})
        curves = g.geo("StringToCurves", {"String":strings.outputs[0],"Size":g.math("MULTIPLY",size,unit_scale)})
        text = g.geo("FillCurve", {0:g.geo("RealizeInstances",{0:curves})})
        return g.geo("SetPosition",{0:text,"Offset":g.vec("SCALE",offset,unit_scale)})

    def number(field, digits=0):
        return g.node("FunctionNodeValueToString", {"Value":field,"Decimals":digits}).outputs[0]
    title = strip([message],(-.78,-1.23,.04),.38)
    title = g.switch("GEOMETRY",g.eq(status,0),
        material(title,"Tool Maker • Attention",(1,.34,.09)),
        material(title,"Tool Maker • Clear",(.12,1,.54)))
    predicate = g.switch("STRING",g.eq(op,OPS["overlap"]),"PROXIMITY","OVERLAP")
    line = strip([predicate," / ",number(tol,3),"m    •    STEPS",number(steps),"  MASK",number(mask)],(-.78,-1.55,.04),.194)
    line = material(line,"Tool Maker • Trace",(.55,.85,1))
    plate = g.geo("MeshCube",{"Size":g.vec("SCALE",(5.1,.96,.04),unit_scale)})
    plate = g.geo("SetPosition",{0:plate,"Offset":g.vec("SCALE",(1.54,-1.23,0),unit_scale)})
    plate = material(plate,"Tool Maker • Display",(.009,.025,.05))
    monitor = g.join(plate,title,line)
    visible = g.switch("GEOMETRY", g.i["Monitor"], g.empty(), monitor)
    tree = g.finish(dict(Geometry=g.join(visible, evidence, rows, state)))
    obj = bpy.data.objects.new(
        "Tool Maker • Report", bpy.data.meshes.new("Read-only output")
    )
    bpy.context.scene.collection.objects.link(obj)
    obj.lock_location = obj.lock_rotation = obj.lock_scale = (True, True, True)
    obj.show_in_front = True
    obj["tm_program"] = json.dumps(program)
    mod = obj.modifiers.new("Spatial computer", "NODES")
    mod.node_group = tree
    params = {
        "A": collection_a,
        "B": collection_b,
        "Tolerance m": float(program["tolerance_m"]),
        "Metres per unit": bpy.context.scene.unit_settings.scale_length,
        "Monitor": True,
    }
    for k, v in params.items():
        mod[tree.interface.items_tree[k].identifier] = v
    obj.update_tag()
    return obj
