"""SplitMix64 (ADR-006): known outputs and bounds."""

from tacet.world.rng import SplitMix64


def test_known_first_outputs():
    a = SplitMix64(0)
    assert [a.next_u64() for _ in range(3)] == [
        0xE220A8397B1DCDAF,
        0x6E789E6AA1B965F4,
        0x06C45D188009454F,
    ]
    b = SplitMix64(1)
    assert [b.next_u64() for _ in range(3)] == [
        0x910A2DEC89025CC1,
        0xBEEB8DA1658EEC67,
        0xF893A2EEFB32555E,
    ]


def test_uniform_and_randint_bounds():
    r = SplitMix64(7)
    for _ in range(2000):
        assert 2.5 <= r.uniform(2.5, 4.0) < 4.0
        assert 3 <= r.randint(3, 6) <= 6
    assert {r.randint(3, 6) for _ in range(200)} == {3, 4, 5, 6}
