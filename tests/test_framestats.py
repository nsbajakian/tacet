from tacet.framestats import FrameStats


def test_empty():
    s = FrameStats()
    assert (s.fps, s.work_ms, s.p95_interval_ms()) == (0.0, 0.0, 0.0)


def test_fps_work_and_p95():
    s = FrameStats()
    for i in range(100):
        s.record(0.033 if i < 95 else 0.05, 0.004)
    assert abs(s.fps - 100 / (95 * 0.033 + 5 * 0.05)) < 1e-6
    assert abs(s.work_ms - 4.0) < 1e-9
    assert s.p95_interval_ms() == 50.0


def test_window_is_bounded():
    s = FrameStats(window=10)
    for _ in range(50):
        s.record(0.03, 0.001)
    assert len(s.intervals) == 10
