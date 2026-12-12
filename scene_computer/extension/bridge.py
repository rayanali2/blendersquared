"""Only evaluated modifier output crosses the Apply boundary. No host modeling path."""

from dataclasses import dataclass
from mathutils import Vector, Matrix
import math, bpy
from .contract import instruction, call, BRIDGE, MAX_PROGRAM
from .wire import transaction, measurement, read
from .revision import Revision, require, ok, failure, plain
from .monitor import Screen
from .intent import Unresolved
from .proposal import compile_plan

EDIT = {"move", "scale", "prune", "weld", "split", "snap"}
CREATE = {"duplicate", "box", "join"}


def verify(test, reason):
    require(test, "VERIFY_FAILED", reason)


@dataclass
class Shape:
    xyz: list
    edges: list
    faces: list

    @classmethod
    def capture(cls, m, matrix=None):
        return cls(
            [matrix @ v.co if matrix is not None else v.co.copy() for v in m.vertices],
            [tuple(e.vertices) for e in m.edges],
            [tuple(f.vertices) for f in m.polygons],
        )

    def same(self, other):
        verify(
            self.edges == other.edges
            and self.faces == other.faces
            and len(self.xyz) == len(other.xyz),
            "Unexpected topology change",
        )
        verify(
            all((x - y).length < 2e-5 + 1e-6 * x.length for x, y in zip(self.xyz, other.xyz)),
            "Unexpected vertex position",
        )

    def correspondence(self, reference):
        from mathutils.kdtree import KDTree

        tree = KDTree(len(reference.xyz))
        for i, p in enumerate(reference.xyz):
            tree.insert(p, i)
        tree.balance()
        return [tree.find(p)[1:] for p in self.xyz]

    def matches(self, reference):
        # AG Verify is also required. Cross-check connectivity on a bijection of
        # measured world coordinates instead of trusting the node result flag.
        pairs = self.correspondence(reference)
        ids = [i for i, d in pairs if d <= 2e-6]
        verify(
            len(ids) == len(self.xyz) == len(set(ids)) == len(reference.xyz),
            "Reference vertex mismatch",
        )

        def canon(parts, table):
            return sorted(tuple(sorted(table[i] for i in part)) for part in parts)

        for key in ("edges", "faces"):
            verify(
                canon(getattr(self, key), ids) == canon(getattr(reference, key), range(len(ids))),
                "Reference connectivity mismatch",
            )

    def combined(self, first, second):
        # A node join may reorder its inputs. Require the same oriented faces,
        # undirected edges and vertex multiplicities in world space.
        from collections import Counter

        def multisets(s):
            xyz = [tuple(p) for p in s.xyz]

            def face(indices):
                ring = tuple(xyz[i] for i in indices)
                return min(ring[i:] + ring[:i] for i in range(len(ring)))

            return (
                Counter(xyz),
                Counter(tuple(sorted((xyz[i], xyz[j]))) for i, j in s.edges),
                Counter(face(f) for f in s.faces),
            )

        for got, a, b in zip(multisets(self), multisets(first), multisets(second)):
            verify(got == a + b, "Join changed geometry")

    def bounds(self):
        return [Vector([f(p[i] for p in self.xyz) for i in range(3)]) for f in (min, max)]

    def check(self, m):
        verify(
            len(self.xyz) == m["vertices"]
            and len(self.faces) == m["faces"]
            and len(self.edges) == m["edges"]
            and self.faces,
            "Native counts differ or no surface",
        )
        verify(
            all(math.isfinite(x) and abs(x) <= 1000 for p in self.xyz for x in p),
            "Unsupported coordinates",
        )
        for p, k in zip(self.bounds(), ("min", "max")):
            verify((p - Vector(m[k])).length < 1e-5, "Native bounds differ")

    def surface(self, other, tol):
        verify(len(self.faces) == len(other.faces), "Face count changed")
        for face, ref in zip(self.faces, other.faces):
            verify(
                len(face) == len(ref)
                and all((self.xyz[i] - other.xyz[j]).length <= tol for i, j in zip(face, ref)),
                "Surface moved or was rewired",
            )


def local_layers(source, out):
    """Undo slot union introduced by transporting unrelated meshes in one GN geometry."""
    verify(len(source.polygons) == len(out.polygons), "Face mapping changed")
    slots = list(source.materials)
    assignments = [f.material_index for f in source.polygons]
    # Only metadata is restored. Coordinates and connectivity remain the VM output.
    if list(out.materials) != slots:
        out.materials.clear()
        for slot in slots:
            out.materials.append(slot)
    for f, idx in zip(out.polygons, assignments):
        if f.material_index != idx:
            f.material_index = idx
    verify([f.material_index for f in out.polygons] == assignments, "Material assignment changed")
    for attr in list(out.attributes):
        if not attr.is_required and attr.name not in source.attributes:
            out.attributes.remove(attr)
    for layer in source.uv_layers:
        actual = out.uv_layers.get(layer.name)
        verify(
            actual is not None
            and len(actual.data) == len(layer.data)
            and all((u.uv - v.uv).length <= 2e-6 for u, v in zip(actual.data, layer.data)),
            "UV mapping changed",
        )


def check_edit(c, old, new, reference):
    op = c["op"]
    if op == "box":
        half = Vector(c["vector"]) * 0.5
        verify(
            (len(new.xyz), len(new.edges), len(new.faces)) == (8, 12, 6)
            and len(set(map(tuple, new.xyz))) == 8
            and all((Vector(list(map(abs, p))) - half).length < 1e-5 for p in new.xyz),
            "Box dimensions differ",
        )
    elif op == "join":
        new.combined(old, reference)
    elif op == "duplicate":
        old.same(new)
    elif op in ("move", "scale"):
        lo, hi = old.bounds()
        center = (lo + hi) * 0.5
        expected = [
            p + Vector(c["vector"]) if op == "move" else center + (p - center) * c["value"]
            for p in old.xyz
        ]
        Shape(expected, old.edges, old.faces).same(new)
    elif op in ("prune", "weld", "split"):
        old.surface(new, c["value"] + 2e-6)
    elif op == "snap":
        verify(
            old.faces == new.faces and old.edges == new.edges and len(new.xyz) == len(old.xyz),
            "Snap changed connectivity",
        )
        changed = [(x, y) for x, y in zip(old.xyz, new.xyz) if (x - y).length > 1e-6]
        require(changed, "NO_PROGRESS", "No points snapped")
        from mathutils.kdtree import KDTree

        refs = KDTree(len(reference.xyz))
        for i, p in enumerate(reference.xyz):
            refs.insert(p, i)
        refs.balance()
        verify(
            all(
                (x - y).length <= c["value"] + 2e-6 and refs.find(y)[2] <= 2e-6 for x, y in changed
            ),
            "Invalid reference projection",
        )


def stamp(obj):
    """Only use a previous turn when its named result and geometry are still in scope."""
    from .revision import fingerprint
    from hashlib import sha256

    record = (
        obj.name_full,
        obj.data.name_full,
        tuple(tuple(r) for r in obj.matrix_world),
        fingerprint(obj.data),
    )
    return sha256(repr(record).encode()).hexdigest()


class Session(Revision):
    def __init__(self, context, *, control=False):
        self.scene = context.scene
        self.view = context.view_layer
        self.closed = self.accepted = False
        self.unit = self.scene.unit_settings.scale_length
        self.screen = Screen(self.scene, self.unit)
        self.revision, self._ids = self._snapshot(context)
        self.originals = dict(enumerate(sorted(context.selected_objects, key=lambda o: o.name), 1))
        require(1 <= len(self.originals) <= 4, "SCOPE", "Select one to four meshes")
        dg = context.evaluated_depsgraph_get()
        users = bpy.data.user_map(subset=set(self.originals.values()))
        state = getattr(self.scene, "b2_bridge", None)
        recent = getattr(state, "last_result", "")
        self.meta = {}
        self.shapes = {}
        self.program = []
        self._request = ""
        self.intent = None
        self.control = control
        self.turns = []
        self.seal = None
        self.rows = []
        self.obs = {}
        for k, o in self.originals.items():
            m = o.evaluated_get(dg)
            require(
                len(m.data.vertices) <= 4096
                and len(m.data.polygons) <= 4096
                and len(m.data.loops) <= 16384
                and len(m.data.polygons),
                "BUDGET",
                "Use small meshes with faces",
            )
            require(
                not any(a.name.startswith(("ag_", "b2_")) for a in m.data.attributes),
                "SCOPE",
                "Reserved attribute prefix",
            )
            edit = (
                plain(o)
                and o.matrix_world.to_3x3().determinant() > 1e-12
                and all(
                    isinstance(p, (bpy.types.Collection, bpy.types.Scene)) for p in users.get(o, ())
                )
            )
            self.meta[k] = dict(
                handle=k,
                name=o.name,
                editable=edit,
                created=False,
                changed=False,
                input_matrix_world=[list(row) for row in m.matrix_world],
                metres_per_unit=self.unit,
            )
            if recent and stamp(o) == recent:
                self.meta[k]["last_applied"] = True
            self.shapes[k] = Shape.capture(m.data, Matrix.Scale(self.unit, 4) @ m.matrix_world)
        # No language decision is possible until the native sensor has run.
        self.initial = self.dispatch(call("list"), initial=True)

    @property
    def request(self):
        return self._request

    @request.setter
    def request(self, text):
        require(
            not self.program or self.accepted, "INCOMPLETE", "Finish or discard the current turn"
        )
        self._request = text
        self.obs = {
            k: {
                key: v
                for key, v in item.items()
                if key not in ("off_reference", "shared_reference", "verified", "queried")
            }
            for k, item in self.obs.items()
        }
        self.start_obs = self.obs
        self.start_shapes = self.shapes
        self.intent = None
        self.accepted = False
        self.seal = None

    def bind(self, proposal):
        import json

        require(
            self.request and self.intent is None and not self.control, "SCOPE", "Set a new request"
        )
        data = json.loads(json.dumps(proposal, allow_nan=False))
        self.intent = compile_plan(self.request, self.start_obs, data)
        self.obs = {k: dict(v) for k, v in self.start_obs.items()}
        self.annotate_repair(self.obs, self.shapes)
        self.turns.append((len(self.program), self.request, data))

    def annotate_repair(self, obs, shapes, c=None):
        if not self.intent:
            return
        for goal in self.intent.goals:
            if goal.effect != "match":
                continue
            k = goal.owner
            pairs = shapes[k].correspondence(shapes[goal.reference])
            obs[k]["shared_reference"] = len(pairs) - len({index for index, _ in pairs})
            obs[k]["off_reference"] = sum(distance > 2e-6 for _, distance in pairs)
            obs[k]["verified"] = bool(
                c
                and (
                    (c["op"] == "verify" and c["target"] == k)
                    or (self.obs[k].get("verified") and (c["op"] not in EDIT or c["target"] != k))
                )
            )

    def digest(self):
        from hashlib import sha256
        import json

        order = [
            ([tuple(v) for v in shape.xyz], shape.edges, shape.faces)
            for shape in self.shapes.values()
        ]
        return sha256(
            json.dumps(
                [self.program, self.rows, self.turns, self.meta, order], allow_nan=False
            ).encode()
        ).hexdigest()

    def observe(self):
        return self.obs

    def execute(self, c):
        current = self.check()
        if current["code"] != "OK":
            return current
        self.accepted = False
        try:
            c = instruction(c)
        except ValueError as e:
            return dict(code=str(e), message="Unsupported or malformed native instruction")
        try:
            require(self.intent or self.control, "NO_INTENT", "Bind a request before editing")
            if self.intent:
                self.intent.authorize(c, self.start_obs, self.obs)
            return self.dispatch(c)
        except Unresolved as exc:
            return dict(code="INTENT", message=str(exc))
        except Exception as e:
            return failure(e)

    def dispatch(self, c, initial=False):
        op, t, b = c["op"], c["target"], c["other"]
        meta = {k: dict(v) for k, v in self.meta.items()}
        for h in (t, b):
            require(h == 0 or h in meta, "BAD_HANDLE", "Choose an available handle")
        handle = t
        if op in CREATE:
            handle = len(meta) + 1
            require(handle <= 16, "BUDGET", "Too many outputs")
            name = {"box": "Box", "join": "Joined"}.get(op) or meta[t]["name"] + " copy"
            meta[handle] = dict(handle=handle, name=name, created=True, changed=True, editable=True)
        if op in EDIT:
            require(meta[t]["editable"], "READ_ONLY", "Duplicate the evaluated mesh before editing")
            meta[t]["changed"] = True
        program = self.program + [c]
        require(len(program) <= MAX_PROGRAM, "BUDGET", "Apply or discard before continuing")
        shapes, obs = {}, {}
        with transaction(self.scene, self.originals, self.unit, program, self.request) as port:
            rows = port.trace()
            verify(
                len(rows) == len(program) and rows[:-1] == self.rows,
                "Earlier instructions did not replay",
            )
            row = rows[-1]
            verify(
                (
                    row["pc"],
                    row["executed"],
                    row["bound"],
                    row["reference"],
                    row["cpu"],
                    row["cycles"],
                    row["output"],
                )
                == (len(program) - 1, BRIDGE[op], t, b, 1, 10, handle),
                "VM dispatch mismatch",
            )
            if row["result"] != 1:
                return dict(
                    code={2: "NO_PROGRESS", 3: "VERIFY_FAILED"}.get(row["result"], "VM_FAULT"),
                    native=row,
                    message="No change retained. Reconsider the measured inputs.",
                )
            for k, record in meta.items():
                m = port.sample(0, k)
                verify(
                    read(m, "b2_Count") == len(meta)
                    and read(m, "b2_Result") == 1
                    and read(m, "b2_Steps") == sum(r["cycles"] for r in rows),
                    "Machine status mismatch",
                )
                obs[k] = dict(**record, **measurement(m))
                shapes[k] = shape = Shape.capture(m)
                shape.check(obs[k])
                if k == handle and op in EDIT | CREATE:
                    check_edit(c, self.shapes.get(t), shape, self.shapes.get(b))
                    verify(row["after"] == len(shape.xyz), "Trace count mismatch")
                else:
                    self.shapes[k].same(shape)
                if record["changed"]:
                    verify(all(p.area > 1e-12 for p in m.polygons), "Degenerate faces")
            for k, item in obs.items():
                if self.obs.get(k, {}).get("queried") or (op in ("inspect", "measure") and k == t):
                    item["queried"] = True
            self.annotate_repair(obs, shapes, c)
            if op == "accept":
                if self.intent:
                    self.intent.check(self.start_obs, self.start_shapes, shapes)
                panel = port.sample(2)
                verify(
                    read(panel, "b2_Steps") == sum(r["cycles"] for r in rows)
                    and len(panel.polygons) > 1000,
                    "Monitor evaluation failed",
                )
                self.screen.update(panel, [shapes[k] for k in meta if meta[k]["changed"]])
        self.obs, self.shapes, self.meta = obs, shapes, meta
        if not initial:
            self.program, self.rows = program, rows
        self.accepted = op == "accept"
        if self.accepted:
            self.seal = self.digest()
        if op == "refuse":
            return dict(code="REFUSED", native=row)
        if op == "measure":
            a, d = obs[t], obs[b]
            gaps = [max(0, a["min"][i] - d["max"][i], d["min"][i] - a["max"][i]) for i in range(3)]
            return ok(
                native=row,
                distance=math.hypot(*gaps),
                axis_gaps=gaps,
                bottom_minus_top=a["min"][2] - d["max"][2],
                source="Host reduction of VM bounds",
            )
        if handle:
            return ok(native=row, handle=handle, object=obs[handle])
        return (
            ok(native=row, objects=obs)
            if op == "list"
            else ok(native=row, changed=[v["name"] for v in meta.values() if v["changed"]])
        )

    def discard(self):
        self.screen.close()
        self.closed = True
        self.accepted = False
        return ok()

    def apply(self):
        check = self.check()
        if check["code"] != "OK":
            return check
        if not self.accepted:
            return dict(code="NOT_ACCEPTED")
        try:
            verify(self.seal == self.digest(), "Accepted program or preview changed")
            if self.intent:
                self.intent.check(self.start_obs, self.start_shapes, self.shapes)
            else:
                verify(self.control, "Missing request constraints")
        except Exception as exc:
            return failure(exc)
        meshes, created, saved = [], [], []
        plans = {}
        try:
            with transaction(
                self.scene, self.originals, self.unit, self.program, self.request
            ) as port:
                verify(port.trace() == self.rows, "Native replay changed")
                for k, record in self.meta.items():
                    if not record["changed"]:
                        continue
                    m = port.sample(0, k)
                    self.shapes[k].same(Shape.capture(m))
                    out = bpy.data.meshes.new_from_object(
                        port.obj.evaluated_get(bpy.context.evaluated_depsgraph_get()),
                        preserve_all_data_layers=True,
                        depsgraph=bpy.context.evaluated_depsgraph_get(),
                    )
                    meshes.append(out)
                    self.shapes[k].same(Shape.capture(out))
                    for name in list(out.attributes.keys()):
                        if name.startswith(("ag_", "b2_")):
                            out.attributes.remove(out.attributes[name])
                    out.name = record["name"] + " • evaluated"
                    ob = self.originals.get(k)
                    # Only a world metres -> object coordinates basis change is allowed.
                    if ob:
                        local_layers(ob.data, out)
                        matrix = ob.matrix_world.copy()
                        for c in self.program:
                            if c["target"] == k and c["op"] == "move":
                                matrix.translation += Vector(c["vector"]) / self.unit
                    else:
                        creator = next(
                            c
                            for c, row in zip(self.program, self.rows)
                            if row["output"] == k and c["op"] in CREATE
                        )
                        if creator["op"] == "box":
                            out.materials.clear()
                            for attr in list(out.attributes):
                                if not attr.is_required and attr.name != "UVMap":
                                    out.attributes.remove(attr)
                        elif creator["op"] == "duplicate" and creator["target"] in self.originals:
                            src = self.originals[creator["target"]]
                            if not src.modifiers:
                                local_layers(src.data, out)
                        matrix = Matrix.Translation(Vector(self.obs[k]["center"]) / self.unit)
                    out.transform(matrix.inverted() @ Matrix.Scale(1 / self.unit, 4))
                    out.update()
                    verify(not out.validate(clean_customdata=False), "Invalid evaluated output")
                    plans[k] = (out, matrix)
            verify(self.check()["code"] == "OK", "Revision changed")
            targets = {}
            for k, (out, matrix) in plans.items():
                ob = self.originals.get(k)
                if ob:
                    saved.append((ob, ob.data, ob.matrix_world.copy()))
                    ob.data = out
                else:
                    ob = bpy.data.objects.new(self.meta[k]["name"], out)
                    created.append(ob)
                    self.scene.collection.objects.link(ob)
                ob.matrix_world = matrix
                targets[k] = ob
            self.view.update()
            dg = bpy.context.evaluated_depsgraph_get()
            for k, shape in self.shapes.items():
                ob = (targets.get(k) or self.originals[k]).evaluated_get(dg)
                shape.same(Shape.capture(ob.data, Matrix.Scale(self.unit, 4) @ ob.matrix_world))
            if created:
                for ob in created:
                    ob.select_set(True)
                self.view.objects.active = created[-1]
            self.accepted = False
            return ok(
                names=[o.name for o in targets.values()],
                last_result=stamp(next(iter(targets.values()))) if len(targets) == 1 else "",
                cycles=sum(s["cycles"] for s in self.rows),
                source="Geometry Nodes evaluated mesh",
            )
        except Exception as e:
            for ob, mesh, matrix in reversed(saved):
                ob.data = mesh
                ob.matrix_world = matrix
            for ob in created:
                bpy.data.objects.remove(ob, do_unlink=True)
            for mesh in meshes:
                if not mesh.users:
                    bpy.data.meshes.remove(mesh)
            self.view.update()
            return failure(e)
