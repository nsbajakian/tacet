from tacet.messages import Messages


def test_newest_unexpired_message_shows():
    m = Messages()
    assert m.current() is None
    m.post("first")
    m.post("second", level="warn")
    assert (m.current().text, m.current().level) == ("second", "warn")


def test_messages_expire():
    m = Messages()
    m.post("a", ttl=1.0)
    m.post("b", ttl=3.0)
    m.update(0.9)
    assert m.current().text == "b" and len(m) == 2
    m.update(0.2)  # a expires
    assert len(m) == 1
    m.update(3.0)
    assert m.current() is None


def test_older_message_returns_when_newest_expires():
    m = Messages()
    m.post("long", ttl=5.0)
    m.post("short", ttl=1.0)
    m.update(1.5)
    assert m.current().text == "long"


def test_queue_is_bounded():
    m = Messages()
    for i in range(50):
        m.post(str(i))
    assert len(m) <= 8 and m.current().text == "49"
