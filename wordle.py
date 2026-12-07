"""A single-round Wordle clone built on Tkinter.

The player gets ``MAX_ATTEMPTS`` tries to guess a secret five-letter word drawn
at random from ``wordlist.txt``. Each submitted guess is scored letter by letter
and rendered as a row of coloured tiles:

====== ==========================================================
Colour Meaning
====== ==========================================================
green  right letter, right position
yellow letter occurs somewhere in the secret word
gray   letter does not occur in the secret word
====== ==========================================================

Layout
------
The code separates pure logic from Tkinter so the former can be tested without
a display:

* Pure helpers -- :func:`is_valid_guess` and :func:`score_guess` take all their
  input as arguments and return plain values.
* GUI callbacks -- :func:`check_guess`, :func:`give_up` and
  :func:`display_guess` read module-level state populated by :func:`main`.
  Tests substitute fakes rather than opening a real window.

Run the game with ``python wordle.py``; see ``test_wordle.py`` for the suite.

The word list is normalized to lowercase, guesses are checked with a set for
fast membership tests, and the round is latched after a win, loss, or give-up.
"""

import tkinter as tk
import random
from pathlib import Path
from tkinter import messagebox

# Function to load the word list from a file
def load_word_list(filename):
    """Read ``filename`` and return its five-letter words.

    Every line is stripped of surrounding whitespace, converted to lowercase,
    and kept only if it contains exactly five alphabetic characters. Duplicate
    entries are preserved, so they affect the odds in :func:`random.choice`.

    Any failure -- a missing or unreadable file, or a file yielding no usable
    words -- is reported through a ``messagebox`` error dialog and then
    terminates the process via ``exit()``; nothing propagates to the caller.

    Args:
        filename: Path to a newline-delimited word file.

    Returns:
        list[str]: The five-letter words, in file order.

    Raises:
        SystemExit: Always, when the file cannot be read or holds no
            five-letter word. ``exit()`` is reached from the ``except`` branch
            after the dialog is shown.
    """
    try:
        with open(filename, "r") as file:
            words = [
                word.strip().lower()
                for word in file
                if len(word.strip()) == 5 and word.strip().isalpha()
            ]
        if not words:
            raise ValueError("The word list is empty or contains no valid 5-letter words.")
        return words
    except Exception as e:
        messagebox.showerror("Error", f"Failed to load word list: {e}")
        exit()

#: Number of guesses allowed before the game reveals the answer.
MAX_ATTEMPTS = 6

# Populated by main(); kept module-level so check_guess/display_guess still see them.
#: Every acceptable guess, as loaded from the word file.
WORDS = []
WORD_SET = set()
#: The word the player has to find, chosen at random from :data:`WORDS`.
SECRET_WORD = ""


def is_valid_guess(guess, words):
    """Return whether ``guess`` may be submitted.

    A guess is acceptable only when it is exactly five characters long *and*
    appears in ``words``. This is the sole length guard protecting
    :func:`score_guess`, which indexes positions 0-4 unconditionally.

    The comparison is case-insensitive. For repeated lookups, pass a set for
    ``words`` to avoid scanning the full word list.

    Args:
        guess: Candidate word, normally lower-cased by the caller.
        words: Container of permitted words; any ``in``-testable sequence.

    Returns:
        bool: ``True`` if the guess is five characters and known.
    """
    return len(guess) == 5 and guess.lower() in words


def score_guess(guess, secret):
    """Score ``guess`` against ``secret``, letter by letter.

    First marks exact-position matches, then marks misplaced letters only while
    unmatched copies remain in ``secret``.

    Both arguments must be at least five characters long; there is no guard,
    so a shorter string raises ``IndexError``. Callers reach this function via
    :func:`is_valid_guess`.

    Args:
        guess: The player's five-letter guess.
        secret: The five-letter word being sought.

    Returns:
        tuple[list[str], list[str]]: ``(colors, correct_positions)``, both of
        length five. ``colors`` holds the Tk colour name per position;
        ``correct_positions`` holds the upper-cased letter where the guess was
        green and ``"_"`` everywhere else, ready to be joined into the hint
        line.

    Raises:
        IndexError: If either argument is shorter than five characters.
    """
    colors = ["gray"] * 5
    correct_positions = ["_"] * 5
    remaining = {}

    for letter in secret:
        remaining[letter] = remaining.get(letter, 0) + 1

    for i in range(5):
        if guess[i] == secret[i]:
            colors[i] = "green"
            correct_positions[i] = guess[i].upper()
            remaining[guess[i]] -= 1

    for i in range(5):
        if colors[i] == "green":
            continue
        if remaining.get(guess[i], 0) > 0:
            colors[i] = "yellow"
            remaining[guess[i]] -= 1

    return colors, correct_positions

def check_guess(event=None):
    """Validate, score and render the guess currently in the entry box.

    Bound both to the Submit button and to ``<Return>`` on the entry widget.
    Reads ``entry``, lower-cases the text and checks it with
    :func:`is_valid_guess`; a rejected guess raises an error dialog and returns
    without consuming an attempt or clearing the box.

    An accepted guess is scored by :func:`score_guess`, drawn by
    :func:`display_guess`, increments ``attempts``, clears the entry and
    refreshes ``feedback_label``. The game then ends -- dialog plus
    ``root.quit()`` -- on either an exact match or ``attempts`` reaching
    :data:`MAX_ATTEMPTS`.

    Once the player wins or uses all attempts, further submissions are ignored
    by the ``game_over`` guard.

    Args:
        event: Unused Tk event, present so the function can serve as a key
            binding as well as a button command.

    Returns:
        None
    """
    global attempts, game_over
    if game_over:
        return

    guess = entry.get().lower()
    
    if not is_valid_guess(guess, WORD_SET):
        messagebox.showerror("Invalid Guess", "Enter a valid 5-letter word.")
        return
    
    colors, correct_positions = score_guess(guess, SECRET_WORD)
    
    display_guess(guess, colors)
    attempts += 1
    entry.delete(0, tk.END)
    
    feedback_label.config(text=f"Correct positions: {' '.join(correct_positions)}")
    
    if guess == SECRET_WORD:
        game_over = True
        messagebox.showinfo("Congratulations!", "You guessed the word!")
        root.quit()
    elif attempts >= MAX_ATTEMPTS:
        game_over = True
        messagebox.showinfo("Game Over", f"The word was {SECRET_WORD}")
        root.quit()

def give_up(event=None):
    """Reveal the secret word and end the game.

    Backs the Give Up button. Shows ``SECRET_WORD`` in a dialog titled
    ``"Gave Up"`` -- the title is what distinguishes it from the ``"Game Over"``
    dialog in :func:`check_guess`, since the body text is identical -- then
    leaves the event loop with ``root.quit()``.

    Consumes no attempt and leaves the board, entry box and feedback label
    untouched.

    Args:
        event: Unused Tk event, allowing use as a key binding.

    Returns:
        None
    """
    global game_over
    if game_over:
        return

    game_over = True
    messagebox.showinfo("Gave Up", f"The word was {SECRET_WORD}")
    root.quit()

def display_guess(guess, colors):
    """Draw ``guess`` as a row of five coloured tiles.

    Each letter becomes an upper-cased ``tk.Label`` whose background is the
    matching entry of ``colors``, gridded into column ``i`` of row
    ``attempts + 4`` so rows stack beneath the input controls. :func:`main`
    configures each guess row to expand evenly.

    Args:
        guess: Five-letter word to render.
        colors: Five Tk colour names, positionally aligned with ``guess``, as
            returned by :func:`score_guess`.

    Returns:
        None
    """
    row = attempts + 4  # Starting row for guesses after input box
    for i, letter in enumerate(guess):
        label = tk.Label(root, text=letter.upper(), font=("Arial", 20, "bold"), width=6, height=3, bg=colors[i])
        label.grid(row=row, column=i, padx=10, pady=10, sticky="nsew")

#: Guesses submitted so far; also fixes the board row used by display_guess.
attempts = 0
game_over = False
#: The Tk root window, created by :func:`main`.
root = None
#: Entry widget holding the guess being typed, created by :func:`main`.
entry = None
#: Label showing the green letters of the latest guess, created by :func:`main`.
feedback_label = None


def main():
    """Build the window, pick the secret word and run the event loop.

    Loads ``wordlist.txt`` from alongside this module, picks ``SECRET_WORD``
    with :func:`random.choice`, then assigns the globals used by callbacks.

    The grid holds the title on row 0, the entry on row 1, the Submit and Give
    Up buttons side by side on row 2 (columns 0-2 and 3-4), the feedback label
    on row 3 and guess tiles from row 4 downwards. Submit and ``<Return>`` both
    invoke :func:`check_guess`; Give Up invokes :func:`give_up`.

    Blocks in ``root.mainloop()`` until a callback calls ``root.quit()``.

    Returns:
        None
    """
    global WORDS, WORD_SET, SECRET_WORD, root, entry, feedback_label, attempts, game_over

    WORDS = load_word_list(Path(__file__).with_name("wordlist.txt"))
    WORD_SET = set(WORDS)
    SECRET_WORD = random.choice(WORDS)
    attempts = 0
    game_over = False

    # GUI Setup
    root = tk.Tk()
    root.title("Wordle Clone")
    root.geometry("800x800")  # Adjusting the window size to be much larger

    # Set the window to expand and center
    root.grid_rowconfigure(0, weight=1)
    for row in range(1, MAX_ATTEMPTS + 4):
        root.grid_rowconfigure(row, weight=1 if row >= 4 else 0)

    # Set equal weight for all columns to make sure guess boxes are the same width
    for i in range(5):
        root.grid_columnconfigure(i, weight=1)

    # Title Label (Centered)
    title_label = tk.Label(root, text="Wordle", font=("Arial", 50, "bold"))
    title_label.grid(row=0, columnspan=5, pady=40, sticky="nsew")

    # Entry box (Centered)
    entry = tk.Entry(root, font=("Arial", 30), width=20)
    entry.grid(row=1, columnspan=5, pady=30, sticky="nsew")

    # Bind the "Enter" key to submit the guess
    entry.bind("<Return>", check_guess)

    # Submit button (left) and Give Up button (right), sharing row 2
    submit_btn = tk.Button(root, text="Submit", font=("Arial", 22), command=check_guess)
    submit_btn.grid(row=2, column=0, columnspan=3, padx=10, pady=30, sticky="nsew")

    give_up_btn = tk.Button(root, text="Give Up", font=("Arial", 22), command=give_up)
    give_up_btn.grid(row=2, column=3, columnspan=2, padx=10, pady=30, sticky="nsew")

    # Feedback label (Centered)
    feedback_label = tk.Label(root, text="", font=("Arial", 22))
    feedback_label.grid(row=3, columnspan=5, pady=30, sticky="nsew")

    root.mainloop()


if __name__ == "__main__":
    main()  # pragma: no cover

