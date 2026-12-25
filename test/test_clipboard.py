"""Copying and pasting between nvim, tmux, zsh and the Windows clipboard."""
import base64
import os

FIRST = "line 0001 the quick brown fox\n"


def first_lines(terminal):
    return [line[:9] for line in terminal.sh("head -3 f.txt").splitlines()]


def random_text(kilobytes):
    text = base64.b64encode(os.urandom(kilobytes * 768)).decode()
    return "".join(text[i:i + 99] + "\n" for i in range(0, len(text), 99))


def test_yyp_duplicates_a_line(anywhere):
    anywhere.edit("f.txt")
    anywhere.send("yyp")
    anywhere.send(":w\r")
    assert first_lines(anywhere) == ["line 0001", "line 0001", "line 0002"]


def test_ddp_swaps_two_lines(anywhere):
    anywhere.edit("f.txt")
    anywhere.send("ddp")
    anywhere.send(":w\r")
    assert first_lines(anywhere) == ["line 0002", "line 0001", "line 0003"]


def test_yank_reaches_the_clipboard(anywhere):
    anywhere.edit("f.txt")
    anywhere.send("yy")
    assert anywhere.copied() == [FIRST]


def test_big_yank_arrives_whole_and_nothing_freezes(anywhere):
    text = random_text(200)
    anywhere.write("big.txt", text)
    anywhere.edit("big.txt")
    anywhere.send("yG", settle=False)
    anywhere.settle(quiet=0.5, limit=8)
    assert anywhere.copied() == [text]
    anywhere.send("Ostill typing")
    assert "still typing" in anywhere.text


def test_huge_yank_warns_instead(tmux):
    tmux.write("huge.txt", random_text(2000))
    tmux.edit("huge.txt")
    tmux.send("yG", settle=False)
    assert tmux.wait_for("Too big for the clipboard")
    assert tmux.copied() == []
    tmux.send("Ostill typing")
    assert "still typing" in tmux.text


def test_multibyte_text_arrives_intact(tmux):
    tmux.write("u.txt", "naïve → 🚀 ok\n")
    tmux.edit("u.txt")
    tmux.send("yy")
    assert tmux.copied() == ["naïve → 🚀 ok\n"]


def test_deleting_leaves_the_clipboard_alone(vim):
    for keys in ("x", "dd", "cwfoo\x1b"):
        vim.send(keys)
    assert vim.copied() == []


def test_named_register_stays_private(vim):
    vim.send('"ayy')
    assert vim.copied() == []


def test_leader_y_copies_once(vim):
    vim.send(" yy")
    assert vim.copied() == [FIRST]


def test_plus_p_pastes_text_dragged_in_another_pane(tmux):
    tmux.send("\x01v")
    tmux.run("clear; echo dragged_text")
    row = next(i for i, line in enumerate(tmux.lines) if line.endswith("dragged_text") and "echo" not in line)
    x = tmux.lines[row].index("dragged_text") + 1
    tmux.drag(x, row + 1, x + 11, row + 1)
    tmux.send("\x01h")
    tmux.edit("new.txt")
    tmux.send('"+p')
    tmux.send(":w\r")
    assert tmux.sh("cat new.txt") == "dragged_text"


def test_plus_p_pastes_from_another_nvim(vim):
    vim.send("2yy")
    vim.send("\x01v")
    vim.edit("new.txt")
    vim.send('"+p')
    vim.send(":w\r")
    assert vim.sh("grep -c line new.txt") == "2"


def test_block_yank_through_the_plus_register(anywhere):
    anywhere.edit("f.txt")
    anywhere.send("\x16jjlll")
    anywhere.send('"+y')
    anywhere.send('$"+p')
    anywhere.send(":w\r")
    assert [line[-7:] for line in anywhere.sh("head -3 f.txt").splitlines()] == ["foxline"] * 3


def test_big_selection_in_copy_mode(tmux):
    tmux.write("big.txt", random_text(20))
    tmux.run("cat big.txt")
    for keys in ("\x01[", "gg", "v", "G$", "y"):
        tmux.send(keys)
    tmux.settle(quiet=0.5)
    size = int(tmux.sh("tmux save-buffer - | wc -c"))
    assert size > 20000 and [len(text) for text in tmux.copied()] == [size]


def test_windows_line_endings_pasted_into_nvim(tmux):
    tmux.edit("new.txt")
    tmux.send("i")
    tmux.paste("one\r\ntwo\r\n\r\nthree")
    tmux.send("\x1b")
    tmux.send(":w\r")
    assert tmux.sh("cat -A new.txt").splitlines() == ["one$", "two$", "$", "three$"]


def test_windows_line_endings_pasted_into_zsh(tmux):
    tmux.paste("echo a \\\r\n  b\r\necho c")
    tmux.send("\r")
    assert "\na b\nc\n" in tmux.text


def test_blank_lines_pasted_into_zsh_survive(tmux):
    tmux.paste("cat <<E\na\n\nb\nE\n")
    tmux.send("\r")
    assert tmux.text.count("\na\n\nb\n") == 2  # as typed, and as printed
