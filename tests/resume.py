"""Independent real window. Confirm the pre-save state and use the armed control again."""

from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).parent))
from gui import (
    FILM,
    SAVE,
    context,
    EVENTS,
    REPORT,
    capture,
    click,
    edited,
    inspect,
    installed,
    launch,
)


def actions():
    yield 1.0
    last = json.loads((REPORT / "gui.json").read_text())[-1]
    state = inspect()
    assert all(last[k] == v for k, v in state.items())
    installed(state, 1)
    capture("reopened")
    if FILM:
        import filming

        yield from filming.focus(context)
        capture("resume-close")
    updated = yield from click(7)
    edited(state, updated, 1)
    capture("reopened-edited")
    (REPORT / "resume.json").write_text(json.dumps(EVENTS, indent=2) + "\n")
    if FILM:
        yield from filming.pullback(context, capture, SAVE.parent)
    print("REOPEN PASS", flush=True)


launch(actions)
