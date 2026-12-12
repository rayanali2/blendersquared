"""Shared read-only selection and revision checks for native transactions."""

from array import array
from hashlib import sha256
import json
import bpy

MAX_HANDLES = 16
MAX_VERTICES = 65536
MAX_TOTAL = 131072
MAX_CORNERS = 393216
EPS = 1e-6


class Problem(ValueError):
    def __init__(self, code, message):
        self.code = code
        super().__init__(message)


def require(ok, code, message):
    if not ok:
        raise Problem(code, message)


def failure(exc):
    if isinstance(exc, Problem):
        return dict(code=exc.code, message=str(exc))
    if isinstance(exc, ReferenceError):
        return dict(code="STALE", message="The scene changed. Inspect a fresh selection.")
    return dict(code="ERROR", message="Blender could not complete the operation: " + str(exc)[:200])


def ok(**fields):
    return dict(code="OK", **fields)


def plain(obj):
    """Editing restrictions prevent indirect writes through parent/child chains."""
    return not (
        obj.library
        or obj.override_library
        or obj.data.library
        or obj.modifiers
        or obj.constraints
        or obj.parent
        or obj.children
        or obj.animation_data
        or obj.data.animation_data
        or obj.data.shape_keys
        or obj.data.has_custom_normals
        or obj.rigid_body
        or obj.hide_select
        or obj.instance_type != "NONE"
        or len(obj.users_scene) != 1
        or any(s.link == "OBJECT" for s in obj.material_slots)
    )


def budget(mesh):
    require(
        len(mesh.vertices) <= MAX_VERTICES
        and len(mesh.loops) <= MAX_CORNERS
        and len(mesh.edges) <= MAX_CORNERS,
        "BUDGET",
        "Mesh exceeds the geometry limit.",
    )


def fingerprint(mesh):
    """Digest geometry, custom attributes and material assignments without a scene dump."""
    budget(mesh)
    digest = sha256()

    def put(data):
        digest.update(str(data).encode("utf8") + b"\0")

    def numeric(items, attr, n, kind):
        data = array(kind, [0]) * (len(items) * n)
        items.foreach_get(attr, data)
        digest.update(data.tobytes())

    put((len(mesh.vertices), len(mesh.edges), len(mesh.polygons), len(mesh.loops)))
    numeric(mesh.vertices, "co", 3, "f")
    numeric(mesh.edges, "vertices", 2, "i")
    numeric(mesh.loops, "vertex_index", 1, "i")
    numeric(mesh.polygons, "loop_total", 1, "i")
    numeric(mesh.polygons, "material_index", 1, "i")
    put([m.name_full if m else None for m in mesh.materials])
    for a in sorted(mesh.attributes, key=lambda a: a.name):
        if a.name in {
            "position",
            ".edge_verts",
            ".corner_vert",
            ".corner_edge",
        } or a.name.startswith(".select_"):
            continue
        put((a.name, a.domain, a.data_type))
        if not a.data:
            continue
        item = a.data[0]
        for prop in ("value", "vector", "color", "quaternion", "matrix"):
            if hasattr(item, prop):
                p = item.bl_rna.properties[prop]
                if p.type in {"FLOAT", "INT", "BOOLEAN"}:
                    numeric(
                        a.data,
                        prop,
                        p.array_length or 1,
                        dict(FLOAT="f", INT="i", BOOLEAN="b")[p.type],
                    )
                else:
                    for d in a.data:
                        put(getattr(d, prop))
                break
    return digest.hexdigest()


def matrix_rows(m):
    return [list(row) for row in m]


class Revision:
    def _snapshot(self, context):
        require(
            context.scene == self.scene
            and context.view_layer == self.view
            and context.mode == "OBJECT",
            "STALE",
            "Scene, view layer or mode changed.",
        )
        context.view_layer.update()
        selected = sorted(context.selected_objects, key=lambda o: o.name)
        require(len(selected) <= MAX_HANDLES, "BUDGET", "Select at most 16 meshes.")
        require(all(o.type == "MESH" for o in selected), "UNSUPPORTED", "Select meshes only.")
        scale = context.scene.unit_settings
        records = [
            self.scene.name,
            self.view.name,
            scale.system,
            scale.scale_length,
            self.scene.frame_current,
        ]
        ids = []
        dg = context.evaluated_depsgraph_get()
        total = 0
        # A modifier, constraint, driver or node tree elsewhere can depend on
        # this object even without a parent chain. Keep those handles read-only.
        users = bpy.data.user_map(subset=set(selected)) if selected else {}
        for i, obj in enumerate(selected, 1):
            evaluated = obj.evaluated_get(dg)
            m = evaluated.data
            total += len(m.vertices)
            require(total <= MAX_TOTAL, "BUDGET", "Selection exceeds the vertex budget.")
            independent = all(
                isinstance(owner, (bpy.types.Collection, bpy.types.Scene))
                for owner in users.get(obj, ())
            )
            edit = (
                independent and plain(obj) and abs(obj.matrix_world.to_3x3().determinant()) > 1e-12
            )
            ids.append((obj.session_uid, obj.data.session_uid))
            records.append(
                (
                    obj.name_full,
                    obj.data.name_full,
                    matrix_rows(evaluated.matrix_world),
                    tuple((g.name, g.lock_weight) for g in obj.vertex_groups),
                    tuple(
                        (v.index, w.group, w.weight) for v in obj.data.vertices for w in v.groups
                    ),
                    fingerprint(obj.data),
                    fingerprint(m),
                    edit,
                )
            )
        return sha256(json.dumps(records, allow_nan=False).encode()).hexdigest(), ids

    def check(self):
        if self.closed:
            return dict(code="CLOSED", message="This preview is closed.")
        try:
            require(
                self._snapshot(bpy.context) == (self.revision, self._ids),
                "STALE",
                "Selection, geometry, frame, transforms or units changed.",
            )
            return ok(revision=self.revision)
        except Exception as exc:
            self.accepted = False
            return dict(code="STALE", message="Reinspect the current selection. " + str(exc)[:160])
