"""Compile a bounded English command grammar to native Geometry Nodes."""

from string import ascii_uppercase

from cpu import G

CHARS = 96
WORDS = 12

# Word classes are disjoint, so each word has at most one nonzero code.
LEXICON = {
    "polite": "please",
    "modal": "can could would",
    "you": "you",
    "build": "make build create add fit generate model construct",
    "article": "a",
    "definite": "the my",
    "fitted": "fitted",
    "shelf": "shelf",
    "tray": "tray",
    "channel": "channel",
    "under": "under below beneath",
    "around": "around",
    "for": "for",
    "clean": "clean tidy",
    "up": "up",
    "cleanup": "cleanup",
    "prepare": "prepare prep",
    "these": "these",
    "selected": "selected",
    "selection": "selection",
    "items": "objects meshes assets items models",
    "handoff": "handoff",
}
CODE = {name: index for index, name in enumerate(LEXICON, 1)}
words = " ".join(LEXICON.values()).split()
assert len(words) == len(set(words))
INTENTS = dict(shelf=2, tray=3, clean=4, cleanup=4, prepare=4, channel=5)

# Sparse deterministic transition table. Columns are classes of input words.
# A missing transition always goes to state zero, which cannot be left.
VERB = dict(build="shape", clean="clean", cleanup="wash", prepare="prep")
SHAPE = dict(shelf="shelf", tray="tray", channel="channel")
RULES = {
    "start": dict(VERB, polite="verb", modal="modal"),
    "modal": dict(you="ask"),
    "ask": dict(VERB, polite="verb"),
    "verb": VERB,
    "shape": dict(SHAPE, article="noun", definite="noun", fitted="plain"),
    "noun": dict(SHAPE, fitted="plain"),
    "plain": SHAPE,
    "shelf": {"under": "fit", "for": "fit"},
    "tray": {"around": "fit", "for": "fit"},
    "channel": {"around": "fit", "for": "fit"},
    "wash_done": {"for": "handoff"},
    "prep_done": {"for": "handoff"},
    "handoff": dict(handoff="done"),
    "done": {},
    "end": {},
}
# The same noun phrase is accepted for all three ways of introducing scope.
for prefix, after in (("fit", "done"), ("wash", "wash_done"), ("prep", "prep_done")):
    adj, det, plural = (prefix + suffix for suffix in ("_adj", "_det", "_plural"))
    RULES[prefix] = dict(items=after, selection=after, definite=det, these=plural, selected=adj)
    RULES[det] = dict(selection=after, items=after, selected=adj)
    RULES[plural] = dict(items=after, selected=adj)
    RULES[adj] = dict(items=after)
RULES["clean"] = dict(RULES["wash"], up="wash")
ACCEPT = ("shelf", "tray", "channel", "wash_done", "done", "end")
for state in ACCEPT[:-1]:
    RULES[state]["polite"] = "end"
STATE = {name: index for index, name in enumerate(RULES, 1)}


def length(g, text):
    return g.node("FunctionNodeStringLength", {0: text}).outputs[0]


def part(g, text, start, count=CHARS):
    return g.node("FunctionNodeSliceString", {0: text, 1: start, 2: count}).outputs[0]


def one_of(g, value, constants, typ="INT"):
    return g.any(*(g.cmp("EQUAL", value, c, typ) for c in constants))


def trim(g, text):
    # After collapsing runs of spaces at most one space remains at each end.
    begins = g.node("FunctionNodeMatchString", {0: text, 1: " "}, operation="STARTS_WITH")
    text = part(g, text, g.sel(begins.outputs[0], 1))
    ends = g.node("FunctionNodeMatchString", {0: text, 1: " "}, operation="ENDS_WITH")
    return part(g, text, 0, g.int("SUBTRACT", length(g, text), g.sel(ends.outputs[0], 1)))


def normalize():
    g = G("AG Normalize", dict(Text="STRING"), dict(Text="STRING"))
    text = g.i["Text"]

    def replace(source, target):
        return g.node(
            "FunctionNodeReplaceString", {0: text, 1: source, 2: target}, f"{source!r} → {target!r}"
        ).outputs[0]

    for letter in ascii_uppercase:
        text = replace(letter, letter.lower())
    for space in ("\t", "\r", "\n"):
        text = replace(space, " ")
    for _ in range((CHARS - 1).bit_length()):
        text = replace("  ", " ")
    text = trim(g, text)
    n = length(g, text)
    last = part(g, text, g.int("MAXIMUM", 0, g.add(n, -1)), 1)
    punct = one_of(g, last, ".!?", "STRING")
    return g.finish(dict(Text=trim(g, part(g, text, 0, g.int("SUBTRACT", n, g.sel(punct, 1))))))


def total(g, values):
    # Sum the mutually exclusive alternatives with a balanced reduction tree.
    while len(values) > 1:
        values = [g.add(a, b) for a, b in zip(values[::2], values[1::2])] + (
            values[-1:] if len(values) % 2 else []
        )
    return values[0]


def lexical():
    g = G("AG Read Word", dict(Text="STRING"), dict(Rest="STRING", Token="INT", Intent="INT"))
    text = g.i["Text"]
    space = g.node("FunctionNodeFindInString", {0: text, 1: " "}).outputs
    n = g.sel(g.eq(space["Count"], 0), length(g, text), space["First Found"])
    word = part(g, text, 0, n)
    tail = part(g, text, g.add(n, 1))
    tokens = []
    for key, vocabulary in LEXICON.items():
        match = one_of(g, word, vocabulary.split(), "STRING")
        v = g.sel(match, CODE[key])
        v.node.label = key
        tokens.append(v)
    token = total(g, tokens)
    intent = g.choose(token, [0] + [INTENTS.get(k, 0) for k in LEXICON], "Goal word")
    return g.finish(dict(Rest=tail, Token=token, Intent=intent))


def grammar():
    g = G("AG Grammar", dict(State="INT", Token="INT"), dict(Next="INT"))
    state, token = g.i["State"], g.i["Token"]
    # Merge rows that allow the same transition on the same word class.
    edges = {}
    for source, row in RULES.items():
        for key, dest in row.items():
            edges.setdefault((key, dest), []).append(STATE[source])
    valid = {key: g.eq(token, code) for key, code in CODE.items()}
    conditions = {}
    transitions = []
    for (key, dest), origins in edges.items():
        if tuple(origins) not in conditions:
            conditions[tuple(origins)] = one_of(g, state, origins)
        match = g.both(conditions[tuple(origins)], valid[key])
        value = g.sel(match, STATE[dest])
        value.node.label = f"{key} → {dest}"
        transitions.append(value)
    return g.finish(dict(Next=total(g, transitions)))


def build():
    """Return the native group. Intent zero means no valid command."""
    normalize()
    lexical()
    grammar()
    g = G("AG Request", dict(Request="STRING"), dict(Intent="INT", Reason="INT"))
    raw = g.i["Request"]
    over = g.cmp("GREATER_THAN", length(g, raw), CHARS)
    text = g.call("AG Normalize", {"Text": part(g, raw, 0)}).outputs["Text"]
    empty = g.eq(length(g, text), 0)
    start = g.node("GeometryNodeRepeatInput")
    end = g.node("GeometryNodeRepeatOutput")
    start.pair_with_output(end)
    end.repeat_items.clear()
    for name in ("Text", "State", "Intent", "Unknown"):
        end.repeat_items.new("STRING" if name == "Text" else "INT", name)
    g.set(start, dict(Iterations=WORDS, Text=text, State=STATE["start"], Intent=0, Unknown=0))
    s = start.outputs
    idle = g.eq(length(g, s["Text"]), 0)
    word = g.call("AG Read Word", {"Text": s["Text"]}).outputs
    step = g.call("AG Grammar", dict(State=s["State"], Token=word["Token"])).outputs["Next"]
    unknown = g.sel(idle, 0, g.sel(g.eq(word["Token"], 0), 1))
    g.set(
        end,
        dict(
            Text=word["Rest"],
            State=g.sel(idle, s["State"], step),
            Intent=g.int("MAXIMUM", word["Intent"], s["Intent"]),
            Unknown=g.add(unknown, s["Unknown"]),
        ),
    )
    out = end.outputs
    left = g.cmp("GREATER_THAN", length(g, out["Text"]), 0)
    accepted = one_of(g, out["State"], [STATE[state] for state in ACCEPT])
    reason = g.sel(accepted, 0, 4)
    reason = g.sel(g.eq(out["Unknown"], 0), reason, 3)
    reason = g.sel(empty, 1, reason)
    reason = g.sel(g.any(over, left), 2, reason)
    return g.finish(dict(Intent=g.sel(g.eq(reason, 0), out["Intent"]), Reason=reason))
