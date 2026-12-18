"""Pool logic against a recording fake canvas; the Tk smoke test is in test_app_tk."""

from tacet.render.pool import LinePool, OvalPool, Pools, TextPool


class FakeCanvas:
    def __init__(self):
        self.n = 0
        self.calls: list[tuple] = []
        self.state: dict[int, str] = {}

    def _create(self, *a, **kw):
        self.n += 1
        self.state[self.n] = kw.get("state", "normal")
        return self.n

    create_line = create_oval = create_text = _create

    def coords(self, item, *c):
        self.calls.append(("coords", item))

    def itemconfigure(self, item, **kw):
        self.calls.append(("conf", item, tuple(sorted(kw))))
        if "state" in kw:
            self.state[item] = kw["state"]

    def tag_raise(self, *a):
        pass


def test_items_created_once_and_reused():
    c = FakeCanvas()
    p = LinePool(c, size=10)
    assert c.n == 10
    for _ in range(50):
        p.begin()
        for k in range(7):
            p.line(0, 0, k, k, "#fff", 1)
        p.end()
    assert c.n == 10


def test_unused_items_are_hidden_and_shown_again():
    c = FakeCanvas()
    p = LinePool(c, size=5)
    p.begin()
    for _ in range(5):
        p.line(0, 0, 1, 1, "x")
    p.end()
    assert all(s == "normal" for s in c.state.values())
    p.begin()
    p.line(0, 0, 1, 1, "x")
    p.end()
    assert [c.state[i] for i in range(1, 6)] == ["normal", "hidden", "hidden", "hidden", "hidden"]
    p.begin()
    p.line(0, 0, 1, 1, "x")
    p.line(0, 0, 1, 1, "x")
    p.end()
    assert c.state[2] == "normal"


def test_pool_grows_by_64_when_exhausted():
    c = FakeCanvas()
    p = LinePool(c, size=4)
    p.begin()
    for _ in range(5):
        p.line(0, 0, 1, 1, "x")
    assert len(p) == 4 + 64


def test_style_only_reconfigured_on_change():
    c = FakeCanvas()
    p = LinePool(c, size=2)
    for color in ("a", "a", "b"):
        p.begin()
        p.line(0, 0, 1, 1, color, 1)
        p.end()
    fills = [x for x in c.calls if x[0] == "conf" and "fill" in x[2]]
    assert len(fills) == 2


def test_text_pool_caches_text_and_position():
    c = FakeCanvas()
    p = TextPool(c, size=2)
    for s in ("hi", "hi", "ho"):
        p.begin()
        p.text(1, 2, s, "c", "f")
        p.end()
    texts = [x for x in c.calls if x[0] == "conf" and "text" in x[2]]
    assert len(texts) == 2
    assert len([x for x in c.calls if x[0] == "coords"]) == 1


def test_polyline_and_oval_pools():
    c = FakeCanvas()
    LinePool(c, 1).polyline((0, 0, 1, 1, 2, 0), "x")
    o = OvalPool(c, 1)
    o.circle(5, 5, 2, outline="x")
    assert ("coords", c.n) in c.calls


def test_pools_container_counts():
    c = FakeCanvas()
    pools = Pools(c)
    pools.begin()
    pools.lines.line(0, 0, 1, 1, "x")
    pools.hud_lines.line(0, 0, 1, 1, "x")
    assert pools.lines_used() == 2 and pools.item_count() == c.n
