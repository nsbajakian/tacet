from tacet.input import DEFAULT_KEYS, Action, Controls, Input, build_key_map


def drain(i: Input) -> list[Action]:
    return i.drain_presses()


def test_press_queues_mapped_action_once():
    i = Input()
    i.key_press("space")
    assert drain(i) == [Action.FIRE]
    assert drain(i) == []


def test_auto_repeat_is_filtered():
    i = Input()
    for _ in range(5):  # Windows repeats presses with no release between
        i.key_press("t")
    assert drain(i) == [Action.TARGET]
    i.key_release("t")
    i.key_press("t")
    assert drain(i) == [Action.TARGET]


def test_letters_are_case_insensitive():
    i = Input()
    i.key_press("W")
    assert Action.PITCH_DOWN in drain(i) and "w" in i.held
    i.key_release("W")
    assert not i.held


def test_focus_loss_clears_held_keys():
    i = Input()
    i.key_press("q")
    i.key_press("space")
    assert i.controls() == Controls(roll=-1, fire=True)
    i.clear()
    assert i.held == set() and i.controls() == Controls()


def test_controls_from_held_keys():
    i = Input()
    for k in ("s", "e", "d", "up"):
        i.key_press(k)
    assert i.controls() == Controls(pitch=1, roll=1, yaw=1, throttle=1)  # S: nose up
    i.key_release("s")
    i.key_press("w")
    assert i.controls().pitch == -1
    i.key_press("a")
    i.key_press("down")
    assert i.controls().throttle == 0 and i.controls().yaw == 0  # opposing keys cancel


def test_default_flight_keys():
    k = DEFAULT_KEYS
    assert (k["w"], k["s"]) == (Action.PITCH_DOWN, Action.PITCH_UP)
    assert (k["a"], k["d"]) == (Action.YAW_LEFT, Action.YAW_RIGHT)
    assert (k["q"], k["e"]) == (Action.ROLL_LEFT, Action.ROLL_RIGHT)
    assert (k["up"], k["down"]) == (Action.THROTTLE_UP, Action.THROTTLE_DOWN)
    assert k["x"] is Action.ECM


def test_invert_pitch_swaps_w_and_s():
    i = Input(build_key_map(invert_pitch=True))
    i.key_press("w")
    assert i.controls().pitch == 1


def test_arrow_keys_also_navigate_menus():
    i = Input()
    i.key_press("down")
    assert drain(i) == [Action.THROTTLE_DOWN, Action.MENU_DOWN]
    i.key_press("return")
    assert Action.SELECT in drain(i)


def test_unmapped_key_is_other_but_modifiers_are_ignored():
    i = Input()
    i.key_press("z")
    i.key_press("Shift_L")
    assert drain(i) == [Action.OTHER] and "shift_l" not in i.held


def test_ctrl_q_chord_quits_and_is_not_held():
    i = Input()
    i.key_press("q", ctrl=True)
    assert drain(i) == [Action.QUIT] and not i.held
    i.key_press("x", ctrl=True)  # unmapped chord: nothing
    assert drain(i) == []


def test_quiet_keys():
    i = Input()
    i.key_press("grave")
    i.key_press("Pause")
    assert drain(i) == [Action.QUIET, Action.QUIET]


def test_settings_overrides_rebind_an_action():
    keys = build_key_map({"fire": "X", "bogus": "z", "target": ""})
    assert keys["x"] is Action.FIRE and "space" not in keys
    assert keys["t"] is Action.TARGET  # empty override ignored
    i = Input(keys)
    i.key_press("x")
    assert i.controls().fire


def test_default_map_covers_ui_style_controls():
    assert DEFAULT_KEYS["ctrl+q"] is Action.QUIT and DEFAULT_KEYS["escape"] is Action.BACK
    assert {DEFAULT_KEYS[k] for k in ("f1", "f2", "f3", "f4")} == {
        Action.HELP, Action.CHART, Action.MARKET, Action.STATUS,
    }  # fmt: skip
