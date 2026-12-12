"""Blender² integrated profile. Only the HTTP planner runs off Blender's main thread."""

import json
from queue import Empty, SimpleQueue
from threading import Thread
from time import monotonic
from types import SimpleNamespace

try:
    import bpy
except ModuleNotFoundError:
    # Permit importing the contract and planner in standalone Python tests.
    bpy = None

MAX_STEPS = 10
MAX_HISTORY = 12
MAX_REPLAY = 16
TIMEOUT = 240.0
_job = None
_workers = []


def dump(value):
    return json.dumps(value, allow_nan=False, ensure_ascii=False, separators=(",", ":"))


def unpack(value, default):
    try:
        if value and len(value) <= 1_000_000:
            item = json.loads(value)
            if type(item) is type(default):
                return item
    except (ValueError, RecursionError):
        pass
    return default


def history(state):
    return [
        t
        for t in unpack(state.history, [])[-MAX_HISTORY:]
        if isinstance(t, dict)
        and isinstance(t.get("request"), str)
        and isinstance(t.get("calls"), list)
        and isinstance(t.get("result"), str)
    ]


def scope_ok(job):
    if bpy.context.scene != job.scene or bpy.context.mode != "OBJECT":
        raise ValueError("STALE · Return to Object Mode and run again")
    success(job.session.check())


def success(result):
    if result["code"] != "OK":
        raise ValueError(f"{result['code']} · {result.get('message','Check selection and retry')}")
    return result


def refresh():
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            if area.type == "VIEW_3D":
                area.tag_redraw()


def label(msg, text):
    msg.status = " ".join(str(text).split())[:240]
    refresh()


def save_turn(job, outcome):
    state = job.scene.b2_bridge
    job.trace["result"] = outcome
    state.trace = dump(job.trace)
    entries = history(state)
    entries.append(dict(request=job.request, calls=job.trace["calls"], result=outcome))
    state.history = dump(entries[-MAX_HISTORY:])


def conclude(state, outcome, count):
    entries = history(state)
    for entry in reversed(entries):
        if count and entry["result"].startswith("Preview"):
            entry["result"] = outcome
            count -= 1
    state.history = dump(entries)
    trace = unpack(state.trace, {})
    trace["result"] = outcome
    state.trace = dump(trace)
    state.checkpoint = ""


def drop():
    global _job
    current, _job = _job, None
    if current is not None:
        current.session.discard()


def stop(outcome):
    job = _job
    try:
        if job.running:
            save_turn(job, outcome)
        label(job.scene.b2_bridge, outcome)
    finally:
        drop()


def fetch(planner, queue):
    # This function has no Blender references. Dropping the queue detaches a
    # cancelled request, even when the server is still processing the HTTP call.
    try:
        queue.put((planner.next(), None))
    except Exception as exc:
        queue.put((None, str(exc)[:240] or type(exc).__name__))


def submit(job):
    _workers[:] = [w for w in _workers if w.is_alive()]
    if len(_workers) >= 3:
        raise ValueError("Wait for the previous local model requests to finish")
    if len(job.trace["calls"]) >= MAX_STEPS:
        raise ValueError("BUDGET · No accepted result in ten calls")
    job.queue = SimpleQueue()
    thread = Thread(
        target=fetch, args=(job.planner, job.queue), name="Blender² local planner", daemon=True
    )
    thread.start()
    _workers.append(thread)
    label(job.scene.b2_bridge, f"Planning step {len(job.trace['calls'])+1} of {MAX_STEPS}")


def receive(job, reply):
    from .contract import instruction as validate

    call, error = reply
    scope_ok(job)
    if error is not None:
        job.trace["planner"] = list(job.planner.trace)
        raise ValueError(error)
    call = validate(call)
    if job.session.intent is None:
        job.session.bind(job.planner.proposal)
        job.trace["proposal"] = job.planner.proposal
        job.trace["interpretation"] = job.planner.attempts
        job.trace["intent"] = job.session.intent.describe(job.session.start_obs)
    result = job.session.execute(call)
    after = {} if call["op"] == "refuse" else job.session.observe()
    job.planner.record(call, result, after)
    t = job.trace
    t["planner"] = list(job.planner.trace)
    t["calls"].append(call)
    t["results"].append(result)
    t["after"] = after
    state = job.scene.b2_bridge
    state.trace = dump(t)
    if result["code"] == "STALE":
        success(result)
    if call["op"] == "refuse":
        stop("Refused · " + (job.session.intent.reason or "Clarify the target or request"))
        return
    if result["code"] == "OK":
        job.program.append(call)
        if len(job.program) > MAX_REPLAY:
            raise ValueError("BUDGET · Apply or discard the previous preview first")
        if call["op"] == "accept":
            if not job.session.accepted:
                raise ValueError("Preview was not accepted by the scene adapter")
            scope_ok(job)
            checkpoint = dict(
                version=4,
                requests=job.session.turns,
                request=job.request,
                revision=job.session.revision,
                program=job.program,
                digest=job.session.digest(),
                after=after,
                turns=job.turns,
            )
            state.checkpoint = dump(checkpoint)
            state.monitor = True
            names = [v["name"] for v in after.values() if v.get("changed")]
            save_turn(job, "Preview · " + (", ".join(names) if names else "No changes"))
            job.running = False
            label(state, "Preview ready · Apply, discard or ask for a change")
            return
    submit(job)


def tick():
    job = _job
    if job is None:
        return None
    if not job.running:
        # A scene switch releases virtual geometry. Its saved checkpoint can
        # still be restored explicitly after returning to the original scene.
        if bpy.context.scene != job.scene:
            drop()
            return None
        return 0.35
    try:
        if monotonic() - job.start > TIMEOUT:
            raise ValueError("TIMEOUT · Planning stopped after four minutes")
        try:
            reply = job.queue.get_nowait()
        except Empty:
            return 0.08
        receive(job, reply)
    except Exception as exc:
        if _job is job:
            stop(str(exc)[:240] or type(exc).__name__)
    return 0.08 if _job is not None else None


def run(context):
    global _job
    from .bridge import Session
    from .planner import Planner

    scene = context.scene
    state = scene.b2_bridge
    settings = context.window_manager.b2_bridge
    request = state.request.strip()
    model = settings.model.strip()
    if not request or not model:
        raise ValueError("Enter a request and a local model alias")
    if _job:
        scope_ok(_job)
        session = _job.session
        program = list(_job.program)
        turns = _job.turns + 1
    else:
        if state.checkpoint:
            raise ValueError("Restore or discard the saved preview before starting")
        # The undo baseline includes the original selection and last committed
        # geometry, never an object produced by a planner call.
        if bpy.ops.ed.undo_push.poll():
            bpy.ops.ed.undo_push(message="Before Blender² edit")
        session = Session(context)
        program = []
        turns = 1
    _job = job = SimpleNamespace(
        scene=scene,
        session=session,
        running=True,
        request=request,
        start=monotonic(),
        program=program,
        turns=turns,
        trace=dict(
            request=request,
            model=model,
            runtime="Local llama.cpp → Geometry Nodes",
            sensor=session.initial,
            port=settings.port,
            revision=session.revision,
            calls=[],
            results=[],
            planner=[],
        ),
    )
    session.request = request
    observation = session.observe()
    job.trace["before"] = observation
    job.trace["intent"] = None
    job.planner = Planner(request, history(state), observation, model, settings.port)
    state.trace = dump(job.trace)
    submit(job)
    if not bpy.app.timers.is_registered(tick):
        bpy.app.timers.register(tick, first_interval=0.08)


def restore(context):
    """A file never executes a saved request on open. Replay requires an explicit click."""
    global _job
    from .bridge import Session
    from .contract import instruction as validate

    state = context.scene.b2_bridge
    data = unpack(state.checkpoint, {})
    program = data.get("program")
    if (
        data.get("version") != 4
        or not isinstance(program, list)
        or not 1 <= len(program) <= MAX_REPLAY
        or type(data.get("turns")) is not int
        or not 1 <= data["turns"] <= MAX_REPLAY
    ):
        raise ValueError("Invalid checkpoint · Discard and rerun")
    calls = [validate(c) for c in program]
    if calls[-1]["op"] != "accept" or any(c["op"] == "refuse" for c in calls):
        raise ValueError("Invalid saved preview")
    session = Session(context)
    try:
        if session.revision != data["revision"]:
            raise ValueError("STALE · Inputs changed, discard and rerun")
        turns = data.get("requests")
        if type(turns) != list or len(turns) != data["turns"]:
            raise ValueError("Invalid turn records")
        starts = [0] + [i + 1 for i, c in enumerate(calls[:-1]) if c["op"] == "accept"]
        if [t[0] for t in turns] != starts or turns[-1][1] != data["request"]:
            raise ValueError("Invalid request boundaries")
        for i, call in enumerate(calls):
            if i in starts:
                text = turns[starts.index(i)][1]
                if type(text) != str or not 0 < len(text) <= 1000:
                    raise ValueError("Invalid request")
                session.request = text
                session.bind(turns[starts.index(i)][2])
            success(session.execute(call))
        success(session.check())
        if (
            not session.accepted
            or session.digest() != data.get("digest")
            or dump(session.observe()) != dump(data["after"])
        ):
            raise ValueError("STALE · Replay produced a different result")
    except Exception:
        session.discard()
        raise
    _job = SimpleNamespace(
        scene=context.scene, session=session, running=False, program=calls, turns=data["turns"]
    )
    if not bpy.app.timers.is_registered(tick):
        bpy.app.timers.register(tick, first_interval=0.35)
    label(state, "Preview restored · Check before applying")


def can_run(context):
    return context.mode == "OBJECT" and (
        (_job is None and not context.scene.b2_bridge.checkpoint)
        or (_job is not None and _job.scene == context.scene and not _job.running)
    )


def ready(context):
    return _job and _job.scene == context.scene and not _job.running


if bpy:
    from bpy.props import StringProperty, IntProperty, PointerProperty
    from bpy.app.handlers import persistent

    class B2B_Settings(bpy.types.PropertyGroup):
        model: StringProperty(
            name="Model", default="blender-local", maxlen=128, options={"SKIP_SAVE"}
        )
        port: IntProperty(name="Port", default=8088, min=1024, max=65535, options={"SKIP_SAVE"})

    class B2B_State(bpy.types.PropertyGroup):
        monitor: bpy.props.BoolProperty(
            name="Show monitor",
            default=True,
            options={"SKIP_SAVE"},
            update=lambda self, context: refresh(),
        )
        request: StringProperty(name="Request", maxlen=1000, options=set())
        history: StringProperty(default="[]", options=set())
        expanded: bpy.props.BoolProperty(
            name="Program and CPU", default=False, options={"SKIP_SAVE"}
        )
        last_result: StringProperty(default="", options=set())
        trace: StringProperty(default="{}", options=set())
        checkpoint: StringProperty(options=set())
        status: StringProperty(options={"SKIP_SAVE"})

    class B2BRIDGE_OT_run(bpy.types.Operator):
        bl_idname = "b2bridge.run"
        bl_label = "Run"
        bl_description = "Send this request, recent turns and scope measurements to local llama.cpp"

        @classmethod
        def poll(cls, context):
            return bool(can_run(context) and context.scene.b2_bridge.request.strip())

        def execute(self, context):
            try:
                run(context)
                return {"FINISHED"}
            except Exception as exc:
                if _job:
                    stop(str(exc))
                else:
                    label(context.scene.b2_bridge, str(exc))
                self.report({"WARNING"}, str(exc))
                return {"CANCELLED"}

    class B2BRIDGE_OT_cancel(bpy.types.Operator):
        bl_idname = "b2bridge.cancel"
        bl_label = "Cancel"
        bl_description = "Release this working copy and ignore any pending model response"

        @classmethod
        def poll(cls, context):
            return bool(_job and _job.running)

        def execute(self, context):
            stop("Cancelled · No edits applied")
            return {"FINISHED"}

    class B2BRIDGE_OT_apply(bpy.types.Operator):
        bl_idname = "b2bridge.apply"
        bl_label = "Apply"
        bl_description = "Recheck the selection and commit this preview to editable data"
        bl_options = {"UNDO"}

        @classmethod
        def poll(cls, context):
            return bool(ready(context) and context.mode == "OBJECT")

        def execute(self, context):
            state = context.scene.b2_bridge
            try:
                scope_ok(_job)
                result = success(_job.session.apply())
            except Exception as exc:
                stop(str(exc))
                self.report({"WARNING"}, str(exc))
                return {"CANCELLED"}
            state.last_result = result["last_result"]
            names = result.get("names", [])
            conclude(
                state, "Applied · " + (", ".join(names) if names else "No changes"), _job.turns
            )
            trace = unpack(state.trace, {})
            trace["commit"] = result
            state.trace = dump(trace)
            drop()
            label(state, "Applied · Use Blender Undo to revert")
            return {"FINISHED"}

    class B2BRIDGE_OT_discard(bpy.types.Operator):
        bl_idname = "b2bridge.discard"
        bl_label = "Discard"
        bl_description = "Remove the preview and its checkpoint without changing source meshes"

        @classmethod
        def poll(cls, context):
            return bool(ready(context) or (_job is None and context.scene.b2_bridge.checkpoint))

        def execute(self, context):
            state = context.scene.b2_bridge
            checkpoint = unpack(state.checkpoint, {})
            n = checkpoint.get("turns", 1)
            conclude(state, "Discarded", max(1, min(n, MAX_REPLAY)) if type(n) is int else 1)
            drop()
            label(state, "Discarded · No edits applied")
            return {"FINISHED"}

    class B2BRIDGE_OT_restore(bpy.types.Operator):
        bl_idname = "b2bridge.restore"
        bl_label = "Restore preview"
        bl_description = "Check selection and replay saved tools on a working copy"

        @classmethod
        def poll(cls, context):
            return bool(
                _job is None and context.mode == "OBJECT" and context.scene.b2_bridge.checkpoint
            )

        def execute(self, context):
            try:
                restore(context)
                return {"FINISHED"}
            except Exception as exc:
                label(context.scene.b2_bridge, str(exc))
                self.report({"WARNING"}, str(exc))
                return {"CANCELLED"}

    class B2BRIDGE_OT_reset_history(bpy.types.Operator):
        bl_idname = "b2bridge.reset_history"
        bl_label = "Clear history"
        bl_description = "Forget the requests and measurements stored in this scene"

        @classmethod
        def poll(cls, context):
            return _job is None and not context.scene.b2_bridge.checkpoint

        def execute(self, context):
            state = context.scene.b2_bridge
            for key in ("history", "trace", "request", "status", "last_result"):
                state.property_unset(key)
            refresh()
            return {"FINISHED"}

    class B2BRIDGE_PT_agent(bpy.types.Panel):
        bl_label = "Blender² Scene Computer"
        bl_category = "Blender²"
        bl_space_type = "VIEW_3D"
        bl_region_type = "UI"

        def draw(self, context):
            layout = self.layout
            state = context.scene.b2_bridge
            settings = context.window_manager.b2_bridge
            active = _job and _job.scene == context.scene
            busy = bool(_job and _job.running)
            width = max(18, int(context.region.width / context.preferences.system.ui_scale / 7) - 8)
            layout.label(text="Local planner  →  Node CPU", icon="DESKTOP")
            cfg = layout.column(align=True)
            cfg.enabled = not busy
            cfg.prop(settings, "model")
            cfg.prop(settings, "port", text="127.0.0.1")
            box = layout.box()
            scope = sorted(o.name for o in context.selected_objects)
            box.label(text=f"Selection  ·  {len(scope)}", icon="RESTRICT_SELECT_OFF")
            if scope:
                box.label(text=", ".join(scope)[:width])
            else:
                box.label(text="No objects selected")
            if context.mode != "OBJECT":
                layout.label(text="Switch to Object Mode", icon="INFO")
            preview = bool(ready(context))
            form = layout.column(align=True)
            form.enabled = not busy
            form.label(text="Follow-up" if preview else "Request")
            form.prop(state, "request", text="")
            if busy:
                layout.operator("b2bridge.cancel", icon="CANCEL")
            elif active or not state.checkpoint:
                form.operator(
                    "b2bridge.run", text="Update preview" if preview else "Run", icon="PLAY"
                )
            if state.checkpoint and not busy:
                row = layout.row(align=True)
                if preview:
                    row.operator("b2bridge.apply", icon="CHECKMARK")
                else:
                    row.operator("b2bridge.restore", icon="FILE_REFRESH")
                row.operator("b2bridge.discard", icon="X")
                if preview:
                    layout.prop(state, "monitor", toggle=True, icon="DESKTOP")
                    layout.label(text="Geometry Nodes  ·  preview", icon="MESH_CUBE")
            if state.status:
                import textwrap

                for line in textwrap.wrap(state.status, width)[:4]:
                    layout.label(text=line)
            trace = unpack(state.trace, {})
            if preview:
                # Use the current verified session, never a stored model response.
                session = _job.session
                plan = session.intent
                info = plan.describe(session.start_obs)
                panel = layout.box()
                panel.label(
                    text=f"World XYZ · {info['create_count']} new · {len(info['preserve'])} preserved"
                )
                for alias, g, k in plan.bindings(session.start_obs):
                    subject = session.meta[k]["name"]
                    panel.label(text=f"{alias}  {g.effect.title()}  #{k} {subject}"[:width])
                    if g.side:
                        panel.label(text=f"Clearance {g.side} from #{g.reference} · {g.gap:g} m")
                    elif g.anchors:
                        ids = ", ".join(session.meta[i]["name"] for i in g.anchors)
                        panel.label(text=f"Top of {ids} + {g.gap:g} m"[:width])
                    elif g.effect in ("move", "duplicate"):
                        panel.label(text="Δ  " + ", ".join(f"{x:+g}" for x in g.offset) + " m")
                    elif g.effect == "measure":
                        panel.label(text=f"Measure to #{g.reference}")
                    elif g.effect == "join":
                        panel.label(text=f"Sources #{g.owner} + #{g.reference} · preserve both")
                    elif g.reference:
                        panel.label(text=f"Match #{g.reference} · preserve reference")
                    elif g.effect == "scale":
                        panel.label(text=f"Factor {g.factor:g}")
                if not plan.goals:
                    panel.label(text="No edit required")
            calls = trace.get("calls")
            results = trace.get("results")
            if isinstance(calls, list) and isinstance(results, list) and calls:
                log = layout.box()
                log.label(text="Latest native calls", icon="LINENUMBERS_ON")
                for i, (call, result) in enumerate(zip(calls[:MAX_STEPS], results[:MAX_STEPS]), 1):
                    if isinstance(call, dict) and isinstance(result, dict):
                        target = call.get("target", 0)
                        detail = f" #{target}" if target else ""
                        row = log.row()
                        row.label(text=f"{i:02d}  {call.get('op','?')}{detail}"[:width])
                        row.label(
                            text=str(result.get("code", "?"))[:width]
                            + (
                                f"  ·  {result['native']['cycles']} cycles"
                                if "native" in result
                                else ""
                            )
                        )
                    if isinstance(result, dict) and "axis_gaps" in result:
                        log.label(
                            text="Bounds gap XYZ · "
                            + " / ".join(f"{x:.3g}" for x in result["axis_gaps"])
                            + " m"
                        )
                    if (
                        isinstance(result, dict)
                        and "object" in result
                        and call.get("op") == "inspect"
                    ):
                        m = result["object"]
                        log.label(
                            text=f"{m['vertices']} points · {m['loose']} loose · {m['islands']} islands"
                        )
            if preview:
                layout.prop(state, "expanded", toggle=True, icon="CONSOLE")
                if state.expanded:
                    tape = layout.box()
                    tape.label(text="Accepted program · Geometry Nodes")
                    for cmd, rec in zip(session.program, session.rows):
                        tape.label(
                            text=f"{rec['pc']:02}  {cmd['op']}  #{rec['bound']}  ref {rec['reference']} → #{rec['output']}"
                        )
                        if any(cmd["vector"]):
                            tape.label(
                                text="XYZ  " + " / ".join(f"{a:g}" for a in cmd["vector"]) + " m"
                            )
                        if cmd["value"]:
                            tape.label(text=f"Value  {cmd['value']:g}")
                        tape.label(
                            text=f"OP {rec['executed']}   CPU {rec['cpu']}   {rec['cycles']} cycles   {rec['before']} → {rec['after']} V"
                        )
                measured = unpack(state.checkpoint, {}).get("after", {})
                for item in [v for v in measured.values() if v.get("changed")][:3]:
                    stats = layout.box()
                    stats.label(text=item["name"][:width], icon="MESH_DATA")
                    stats.label(text=" × ".join(f"{v:.3g}" for v in item["dimensions"]) + " m")
                    stats.label(text=f"{item['vertices']} vertices  ·  {item['faces']} faces")
            turns = history(state)
            if turns:
                box = layout.box()
                box.label(text=f"Recent requests  ·  {len(turns)}", icon="TIME")
                for item in turns[-3:]:
                    box.label(text=f"{item['result']}  ·  {item['request']}"[:width])
                box.operator("b2bridge.reset_history", icon="TRASH")

    CLASSES = (
        B2B_Settings,
        B2B_State,
        B2BRIDGE_OT_run,
        B2BRIDGE_OT_cancel,
        B2BRIDGE_OT_apply,
        B2BRIDGE_OT_discard,
        B2BRIDGE_OT_restore,
        B2BRIDGE_OT_reset_history,
        B2BRIDGE_PT_agent,
    )

    @persistent
    def invalidate(*args):
        drop()

    HOOKS = (bpy.app.handlers.load_pre, bpy.app.handlers.undo_pre, bpy.app.handlers.redo_pre)

    def register():
        for cls in CLASSES:
            bpy.utils.register_class(cls)
        bpy.types.Scene.b2_bridge = PointerProperty(type=B2B_State)
        bpy.types.WindowManager.b2_bridge = PointerProperty(type=B2B_Settings)
        for event in HOOKS:
            event.append(invalidate)

    def unregister():
        if bpy.app.timers.is_registered(tick):
            bpy.app.timers.unregister(tick)
        drop()
        for event in HOOKS:
            if invalidate in event:
                event.remove(invalidate)
        del bpy.types.WindowManager.b2_bridge
        del bpy.types.Scene.b2_bridge
        for cls in reversed(CLASSES):
            bpy.utils.unregister_class(cls)
