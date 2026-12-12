

def choose(g, typ, idx, items, label):
    n = g.node("GeometryNodeIndexSwitch", data_type=typ, label=label)
    while len(n.index_switch_items) < len(items):
        n.index_switch_items.new()
    return g.set(n, dict(enumerate([idx] + items))).outputs[0]
