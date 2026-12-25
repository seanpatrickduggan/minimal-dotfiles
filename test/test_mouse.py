"""The mouse: scrolling, dragging and clicking, in tmux and in nvim."""
import re
import time

import pytest


def test_wheel_scrolls_less(tmux):
    tmux.run("less f.txt")
    tmux.wheel(-3)
    assert tmux.lines[1].startswith("line 0010")
    tmux.wheel(1)
    assert tmux.lines[1].startswith("line 0007")
    assert tmux.tmux("#{pane_in_mode}") == "0"


def test_wheel_scrolls_git_log(tmux):
    tmux.sh('git init -q r && cd r && git config user.email a@b && git config user.name n && '
            'for i in $(seq 60); do git commit -q --allow-empty -m "commit $i"; done')
    tmux.run("cd r; git log --oneline")
    assert tmux.lines[1].endswith("commit 60")
    tmux.wheel(-3)
    assert tmux.lines[1].endswith("commit 51")
    tmux.wheel(1)
    assert tmux.tmux("#{pane_in_mode}") == "0"


def test_wheel_scrolls_nvim(vim):
    vim.wheel(-4)
    assert vim.vim("line('w0')") == "13"


def test_wheel_scrolls_history_and_comes_back(tmux):
    tmux.run("cat f.txt")
    tmux.wheel(1)
    assert tmux.tmux("#{scroll_position}") == "3"
    tmux.wheel(2)
    assert tmux.tmux("#{scroll_position}") == "9"
    tmux.wheel(-4)
    assert tmux.tmux("#{pane_in_mode}") == "0"


def test_drag_copies_and_stays_scrolled_back(tmux):
    tmux.run("cat f.txt")
    tmux.wheel(5)
    row = tmux.lines[9]
    tmux.drag(1, 10, 9, 10)
    assert tmux.copied() == [row[:9]]
    assert tmux.lines[9] == row


def test_drag_at_the_prompt_returns_to_typing(tmux):
    tmux.run("cat f.txt")
    row = tmux.lines[19]
    tmux.drag(1, 20, 9, 20)
    assert tmux.copied() == [row[:9]]
    tmux.send("typed")
    assert tmux.text.endswith("$ typed")


def test_drag_released_over_another_pane_copies(tmux):
    tmux.send("\x01v")
    tmux.send("\x01h")
    tmux.run("cat f.txt")
    tmux.press(1, 20)
    tmux.move(20, 20)
    tmux.move(58, 20)
    tmux.release(90, 20)
    assert tmux.copied()


@pytest.mark.parametrize("notches", [0, 4], ids=["at the prompt", "scrolled back"])
@pytest.mark.parametrize("times", [2, 3], ids=["double", "triple"])
def test_click_copies_a_word_or_a_line(tmux, times, notches):
    tmux.run("cat f.txt")
    if notches:
        tmux.wheel(notches)
    row, position = tmux.lines[9], tmux.tmux("#{scroll_position}")
    tmux.click(13, 10, times)
    assert tmux.copied()[-1].strip() == ("the" if times == 2 else row)
    assert tmux.tmux("#{scroll_position}") == position


def test_mouse_event_split_by_the_network_is_not_typed(tmux):
    for _ in range(4):
        tmux.send("\x1b", settle=False)
        time.sleep(0.004)
        tmux.send("[<64;20;10M", settle=False)
        tmux.read(0.05)
    tmux.settle()
    assert ";20;10M" not in tmux.text


def test_click_in_nvim_does_not_shift_the_text(vim):
    vim.send("100Gzt")
    before = [line[-28:] for line in vim.lines[2:30]]  # leaves out the line numbers
    for y, times in ((5, 1), (35, 1), (5, 2)):
        vim.click(20, y, times)
        assert [line[-28:] for line in vim.lines[2:30]] == before
    vim.send("\x1bj")
    assert vim.vim("&scrolloff") == "15"


def test_drag_in_nvim_selects_what_you_dragged(vim):
    vim.send("100Gzt")
    rows = [re.search(r"line (\d+)", line)[1] for line in vim.lines[2:5]]
    vim.drag(12, 3, 16, 5)
    vim.send("y")
    text = vim.copied()[-1]
    assert text.count("\n") == 2 and re.findall(r"line (\d+)", text) == rows[1:]
