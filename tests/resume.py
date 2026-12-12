"""Open the saved session in a separate Blender process and exercise the other scopes."""

import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent))
from gui import (
    EVENTS,
    FILM,
    REPORT,
    SAVE,
    apply_check,
    capture,
    click,
    context,
    expect,
    inspect,
    launch,
    validate_host,
)


def actions():
    yield 1.0
    validate_host()
    last = json.loads((REPORT / "gui.json").read_text())[-1]
    state = inspect()
    assert all(last[k] == v for k, v in state.items()), (last, state)
    expect(state, 0, 4, 1)
    capture("reopened")
    if FILM:
        import filming

        yield from filming.focus(context)
    capture("resume-close")
    idle = yield from click(8, "tube-reset")
    expect(idle, 0, 0, 0)
    for command, name, status in (
        (2, "gap", 1),
        (3, "clean", 4),
        (5, "ambiguous", 2),
        (4, "recovery", 1),
    ):
        selected = yield from click(command, name + "-input")
        expect(selected, command - 1, 0, 0)
        preview = yield from click(6, name + "-preview")
        expect(preview, command - 1, 3, status)
        if status == 1:
            committed = yield from click(7, name + "-applied")
            apply_check(preview, committed)
        else:
            blocked = yield from click(7, name + "-blocked")
            assert blocked == preview, (blocked, preview)
    assert all(e["fixtures"] == state["fixtures"] for e in EVENTS)
    (REPORT / "resume.json").write_text(json.dumps(EVENTS, indent=2) + "\n")
    if FILM:
        yield from filming.pullback(context, capture, SAVE.parent)
    print("REOPEN PASS", flush=True)


launch(actions)
