"""Tests for wordle.py"""
import pytest
import wordle


# ---------- fakes ----------

class FakeEntry:
    def __init__(self, text=""):
        self.text = text
        self.delete_calls = []

    def get(self):
        return self.text

    def delete(self, first, last=None):
        self.delete_calls.append((first, last))
        self.text = ""


class FakeLabel:
    def __init__(self, *a, **kw):
        self.kwargs = kw
        self.grid_calls = []
        self.config_calls = []

    def config(self, **kw):
        self.config_calls.append(kw)

    def grid(self, **kw):
        self.grid_calls.append(kw)


class FakeRoot:
    def __init__(self):
        self.quit_calls = 0

    def quit(self):
        self.quit_calls += 1


class FakeMessagebox:
    def __init__(self):
        self.errors = []
        self.infos = []

    def showerror(self, title, msg):
        self.errors.append((title, msg))

    def showinfo(self, title, msg):
        self.infos.append((title, msg))


class FakeTk:
    """Stands in for the `tk` module inside wordle."""
    END = "end"

    def __init__(self):
        self.labels = []

    def Label(self, *a, **kw):
        lbl = FakeLabel(*a, **kw)
        self.labels.append(lbl)
        return lbl


class Harness:
    def __init__(self, entry, root, feedback, mb, tk, shown):
        self.entry = entry
        self.root = root
        self.feedback = feedback
        self.messagebox = mb
        self.tk = tk
        self.shown = shown           # list of (guess, colors) from display_guess


@pytest.fixture
def game(monkeypatch):
    """Wire up wordle's module globals with fakes; restore after each test."""
    entry = FakeEntry()
    root = FakeRoot()
    feedback = FakeLabel()
    mb = FakeMessagebox()
    tk = FakeTk()
    shown = []

    monkeypatch.setattr(wordle, "entry", entry)
    monkeypatch.setattr(wordle, "root", root)
    monkeypatch.setattr(wordle, "feedback_label", feedback)
    monkeypatch.setattr(wordle, "messagebox", mb)
    monkeypatch.setattr(wordle, "tk", tk)
    monkeypatch.setattr(wordle, "attempts", 0)
    monkeypatch.setattr(wordle, "WORDS", ["crane", "slate", "apple", "allee", "ghost"])
    monkeypatch.setattr(wordle, "WORD_SET", {"crane", "slate", "apple", "allee", "ghost"})
    monkeypatch.setattr(wordle, "SECRET_WORD", "crane")
    monkeypatch.setattr(wordle, "game_over", False)
    monkeypatch.setattr(wordle, "display_guess",
                        lambda g, c: shown.append((g, list(c))))

    return Harness(entry, root, feedback, mb, tk, shown)


# ---------- 1-5, 8: score_guess / is_valid_guess (pure) ----------

def test_01_exact_match_all_green():
    colors, pos = wordle.score_guess("crane", "crane")
    assert colors == ["green"] * 5
    assert pos == ["C", "R", "A", "N", "E"]


def test_02_all_miss_all_gray():
    colors, pos = wordle.score_guess("ghost", "crane")  # no shared letters
    assert colors == ["gray"] * 5
    assert pos == ["_"] * 5


def test_03_mixed_green_yellow_gray_in_order():
    # secret "crane": c=green, r at idx1 matches, 'x' absent, 'e' present but misplaced
    colors, pos = wordle.score_guess("crsea", "crane")
    assert colors == ["green", "green", "gray", "yellow", "yellow"]
    assert pos == ["C", "R", "_", "_", "_"]


def test_04_duplicate_letters_only_match_remaining_copies():
    colors, _ = wordle.score_guess("allee", "apple")
    assert colors == ["green", "yellow", "gray", "gray", "green"]


def test_duplicate_guess_letters_use_remaining_secret_count():
    colors, _ = wordle.score_guess("babbb", "abbey")
    assert colors == ["yellow", "yellow", "green", "gray", "gray"]


def test_05_uppercase_input_is_accepted(game):
    game.entry.text = "CRANE"
    wordle.check_guess()
    assert game.messagebox.errors == []
    assert game.shown == [("crane", ["green"] * 5)]


@pytest.mark.parametrize("guess", ["cat", "crates", ""])
def test_08_wrong_length_is_invalid(guess):
    assert wordle.is_valid_guess(guess, ["crane"]) is False


def test_08b_valid_guess_requires_membership():
    assert wordle.is_valid_guess("crane", ["crane"]) is True
    assert wordle.is_valid_guess("zzzzz", ["crane"]) is False


# ---------- 6, 7, 11: rejection paths ----------

@pytest.mark.parametrize("guess", ["cat", "crates"])
def test_06_wrong_length_rejected_without_side_effects(game, guess):
    game.entry.text = guess
    wordle.check_guess()
    assert game.messagebox.errors == [
        ("Invalid Guess", "Enter a valid 5-letter word.")
    ]
    assert wordle.attempts == 0
    assert game.shown == []


def test_07_unknown_word_rejected(game):
    game.entry.text = "zzzzz"
    wordle.check_guess()
    assert len(game.messagebox.errors) == 1
    assert wordle.attempts == 0
    assert game.shown == []


def test_09_empty_input_rejected(game):
    game.entry.text = ""
    wordle.check_guess()
    assert len(game.messagebox.errors) == 1
    assert wordle.attempts == 0


def test_11_entry_cleared_only_on_accepted_guess(game):
    game.entry.text = "slate"
    wordle.check_guess()
    assert game.entry.delete_calls == [(0, "end")]

    game.entry.text = "cat"
    wordle.check_guess()
    assert game.entry.delete_calls == [(0, "end")]  # unchanged


# ---------- 9, 10: win / loss ----------

def test_09_win_path(game):
    game.entry.text = "crane"
    wordle.check_guess()
    assert game.messagebox.infos == [
        ("Congratulations!", "You guessed the word!")
    ]
    assert game.root.quit_calls == 1


def test_10_loss_at_max_attempts(game, monkeypatch):
    monkeypatch.setattr(wordle, "attempts", wordle.MAX_ATTEMPTS - 1)
    game.entry.text = "slate"
    wordle.check_guess()
    assert wordle.attempts == wordle.MAX_ATTEMPTS
    assert game.messagebox.infos == [("Game Over", "The word was crane")]
    assert game.root.quit_calls == 1


def test_10b_no_game_over_one_attempt_early(game, monkeypatch):
    monkeypatch.setattr(wordle, "attempts", wordle.MAX_ATTEMPTS - 2)
    game.entry.text = "slate"
    wordle.check_guess()
    assert game.messagebox.infos == []
    assert game.root.quit_calls == 0


# ---------- 12: feedback text ----------

def test_12_feedback_label_text(game):
    # "slate" vs secret "crane": only 'a' (idx 2) and 'e' (idx 4) are green.
    game.entry.text = "slate"
    wordle.check_guess()
    assert game.feedback.config_calls[-1] == {
        "text": "Correct positions: _ _ A _ E"
    }


# ---------- 13-16: load_word_list ----------

def test_13_loads_valid_words(tmp_path):
    f = tmp_path / "w.txt"
    f.write_text("crane\nslate\n")
    assert wordle.load_word_list(str(f)) == ["crane", "slate"]


def test_14_filters_non_five_letter_and_strips(tmp_path):
    f = tmp_path / "w.txt"
    f.write_text("crane\ncat\n  slate  \nelephant\n\n")
    assert wordle.load_word_list(str(f)) == ["crane", "slate"]


def test_15_empty_list_exits(tmp_path, monkeypatch):
    mb = FakeMessagebox()
    monkeypatch.setattr(wordle, "messagebox", mb)
    f = tmp_path / "w.txt"
    f.write_text("cat\ndog\n")
    with pytest.raises(SystemExit):
        wordle.load_word_list(str(f))
    assert mb.errors and "empty" in mb.errors[0][1]


def test_16_missing_file_exits(tmp_path, monkeypatch):
    mb = FakeMessagebox()
    monkeypatch.setattr(wordle, "messagebox", mb)
    with pytest.raises(SystemExit):
        wordle.load_word_list(str(tmp_path / "nope.txt"))
    assert mb.errors  # FileNotFoundError swallowed into showerror


# ---------- 17, 18: display_guess ----------

@pytest.fixture
def gui(monkeypatch):
    """Like `game`, but leaves the REAL display_guess in place.

    The `game` fixture stubs display_guess, which would make these two tests
    vacuous (no labels ever created).
    """
    tk = FakeTk()
    monkeypatch.setattr(wordle, "tk", tk)
    monkeypatch.setattr(wordle, "root", FakeRoot())
    monkeypatch.setattr(wordle, "attempts", 0)
    return tk


def test_17_row_is_attempts_plus_four(gui, monkeypatch):
    monkeypatch.setattr(wordle, "attempts", 2)
    wordle.display_guess("crane", ["green"] * 5)
    assert {lbl.grid_calls[0]["row"] for lbl in gui.labels} == {6}

    gui.labels.clear()
    monkeypatch.setattr(wordle, "attempts", 3)
    wordle.display_guess("slate", ["gray"] * 5)
    assert {lbl.grid_calls[0]["row"] for lbl in gui.labels} == {7}


def test_18_label_colors_and_columns_match_index(gui):
    colors = ["green", "yellow", "gray", "yellow", "green"]
    wordle.display_guess("crane", colors)
    assert len(gui.labels) == 5
    for i, lbl in enumerate(gui.labels):
        assert lbl.kwargs["bg"] == colors[i]
        assert lbl.kwargs["text"] == "CRANE"[i]
        assert lbl.grid_calls[0]["column"] == i


# ---------- 19-26: give_up ----------

def test_19_give_up_reveals_secret_and_quits(game):
    wordle.give_up()
    assert game.messagebox.infos == [("Gave Up", "The word was crane")]
    assert game.root.quit_calls == 1


@pytest.mark.parametrize("secret", ["slate", "apple", "ghost"])
def test_20_give_up_reports_current_secret(game, monkeypatch, secret):
    monkeypatch.setattr(wordle, "SECRET_WORD", secret)
    wordle.give_up()
    assert game.messagebox.infos == [("Gave Up", f"The word was {secret}")]


def test_21_give_up_accepts_event_argument(game):
    """Signature must tolerate a Tk event so it can also be key-bound."""
    wordle.give_up(object())
    assert game.root.quit_calls == 1


def test_22_give_up_does_not_consume_an_attempt(game):
    wordle.give_up()
    assert wordle.attempts == 0
    assert game.shown == []
    assert game.entry.delete_calls == []
    assert game.feedback.config_calls == []


def test_23_give_up_works_mid_game(game, monkeypatch):
    """Giving up after some guesses still reveals the word, not a Game Over."""
    monkeypatch.setattr(wordle, "attempts", 3)
    wordle.give_up()
    assert game.messagebox.infos == [("Gave Up", "The word was crane")]
    assert wordle.attempts == 3


def test_24_give_up_title_differs_from_loss_title(game, monkeypatch):
    """Give Up and Game Over share the body text but must be distinguishable."""
    monkeypatch.setattr(wordle, "attempts", wordle.MAX_ATTEMPTS - 1)
    game.entry.text = "slate"
    wordle.check_guess()
    loss_title = game.messagebox.infos[-1][0]

    monkeypatch.setattr(wordle, "attempts", 0)
    monkeypatch.setattr(wordle, "game_over", False)
    wordle.give_up()
    assert game.messagebox.infos[-1][0] == "Gave Up"
    assert game.messagebox.infos[-1][0] != loss_title


def test_25_give_up_never_reports_a_win(game):
    wordle.give_up()
    titles = [t for t, _ in game.messagebox.infos]
    assert "Congratulations!" not in titles
    assert game.messagebox.errors == []


def test_26_give_up_is_idempotent_per_click(game):
    wordle.give_up()
    wordle.give_up()
    assert len(game.messagebox.infos) == 1
    assert game.root.quit_calls == 1


# ---------- 27-29: main() wiring for the Give Up button ----------

class FakeButton:
    def __init__(self, *a, **kw):
        self.kwargs = kw
        self.grid_calls = []

    def grid(self, **kw):
        self.grid_calls.append(kw)


class FakeWidgetRoot(FakeRoot):
    """FakeRoot plus the geometry/config surface main() touches."""

    def __init__(self):
        super().__init__()
        self.mainloop_calls = 0
        self.row_configurations = {}

    def title(self, *a):
        pass

    def geometry(self, *a):
        pass

    def grid_rowconfigure(self, *a, **kw):
        self.row_configurations[a[0]] = kw

    def grid_columnconfigure(self, *a, **kw):
        pass

    def mainloop(self):
        self.mainloop_calls += 1


class FakeEntryWidget(FakeEntry):
    def __init__(self, *a, **kw):
        super().__init__()
        self.bindings = {}
        self.grid_calls = []

    def grid(self, **kw):
        self.grid_calls.append(kw)

    def bind(self, seq, fn):
        self.bindings[seq] = fn


class FakeTkFull(FakeTk):
    """FakeTk extended with the widgets main() constructs."""

    def __init__(self):
        super().__init__()
        self.buttons = []
        self.entries = []
        self.the_root = FakeWidgetRoot()

    def Tk(self):
        return self.the_root

    def Button(self, *a, **kw):
        btn = FakeButton(*a, **kw)
        self.buttons.append(btn)
        return btn

    def Entry(self, *a, **kw):
        ent = FakeEntryWidget(*a, **kw)
        self.entries.append(ent)
        return ent


@pytest.fixture
def built(monkeypatch):
    """Run main() against fake widgets and hand back the fake tk module.

    main() *assigns* the module globals rather than having them monkeypatched,
    so monkeypatch cannot undo it -- we snapshot and restore them by hand to
    stop the fake widgets leaking into later tests.
    """
    saved = {name: getattr(wordle, name) for name in
             ("WORDS", "WORD_SET", "SECRET_WORD", "root", "entry", "feedback_label", "attempts", "game_over")}
    tk = FakeTkFull()
    monkeypatch.setattr(wordle, "tk", tk)
    monkeypatch.setattr(wordle, "messagebox", FakeMessagebox())
    monkeypatch.setattr(wordle, "load_word_list", lambda f: ["crane", "slate"])
    monkeypatch.setattr(wordle.random, "choice", lambda seq: seq[0])
    wordle.main()
    try:
        yield tk
    finally:
        for name, value in saved.items():
            setattr(wordle, name, value)


def test_27_main_creates_give_up_button_bound_to_give_up(built):
    labels = {b.kwargs["text"]: b for b in built.buttons}
    assert set(labels) == {"Submit", "Give Up"}
    assert labels["Give Up"].kwargs["command"] is wordle.give_up
    assert labels["Submit"].kwargs["command"] is wordle.check_guess


def test_28_buttons_share_row_two_without_overlapping(built):
    labels = {b.kwargs["text"]: b.grid_calls[0] for b in built.buttons}
    submit, giveup = labels["Submit"], labels["Give Up"]

    assert submit["row"] == giveup["row"] == 2
    submit_cols = range(submit["column"], submit["column"] + submit["columnspan"])
    giveup_cols = range(giveup["column"], giveup["column"] + giveup["columnspan"])
    assert set(submit_cols).isdisjoint(giveup_cols)
    assert set(submit_cols) | set(giveup_cols) == set(range(5))


def test_29_give_up_after_main_uses_the_real_secret(built):
    """main() set SECRET_WORD; give_up must report that exact word."""
    assert wordle.SECRET_WORD == "crane"
    wordle.give_up()
    assert wordle.messagebox.infos == [("Gave Up", "The word was crane")]
    assert built.the_root.quit_calls == 1


# ---------- 30-36: gaps left by line coverage ----------

def test_30_main_binds_return_key_to_check_guess(built):
    """The <Return> binding is the keyboard path into check_guess."""
    assert len(built.entries) == 1
    assert built.entries[0].bindings["<Return>"] is wordle.check_guess


def test_31_main_publishes_globals_and_starts_mainloop(built):
    """check_guess/give_up read these globals; main() must wire them all."""
    assert wordle.WORDS == ["crane", "slate"]
    assert wordle.SECRET_WORD in wordle.WORDS
    assert wordle.root is built.the_root
    assert wordle.entry is built.entries[0]
    assert wordle.feedback_label is not None
    assert built.the_root.mainloop_calls == 1


def test_32_check_guess_works_against_widgets_built_by_main(built):
    """End-to-end: drive the real check_guess through main()'s own widgets."""
    wordle.attempts = 0
    wordle.entry.text = "slate"
    wordle.check_guess()
    assert wordle.attempts == 1
    assert wordle.messagebox.errors == []
    # five letter tiles rendered by the real display_guess
    assert len(built.labels) >= 5


def test_33_all_six_guess_rows_are_weighted(built):
    needed = {a + 4 for a in range(wordle.MAX_ATTEMPTS)}
    assert needed <= set(built.the_root.row_configurations)
    assert all(built.the_root.row_configurations[row]["weight"] == 1 for row in needed)


def test_34_score_guess_requires_five_chars(gui):
    """score_guess has no length guard; is_valid_guess is the only shield."""
    with pytest.raises(IndexError):
        wordle.score_guess("cat", "crane")


def test_35_uppercase_word_list_is_normalized(tmp_path):
    f = tmp_path / "w.txt"
    f.write_text("CRANE\n12345\nslate\n")
    assert wordle.load_word_list(str(f)) == ["crane", "slate"]


def test_36_guessing_is_ignored_after_game_over(game, monkeypatch):
    monkeypatch.setattr(wordle, "game_over", True)
    game.entry.text = "slate"
    wordle.check_guess()
    assert wordle.attempts == 0
    assert game.shown == []
    assert game.root.quit_calls == 0
