"""nvim: the file explorer, files that change on disk, and :Grep."""
import time


def test_explorer_opens_small_and_lets_you_out(vim):
    vim.send("\x10")
    assert vim.vim("&filetype .. winwidth(0)") == "netrw30"
    vim.send("\x0c")
    assert vim.vim("expand('%:t')") == "f.txt"
    vim.send("\x08")
    assert vim.vim("&filetype") == "netrw"
    vim.sh("touch brand-new.txt")
    vim.send("\x10")
    vim.send("\x10")
    assert "brand-new.txt" in vim.text


def change_from_another_pane(tmux, edit_first=""):
    """Leaves you back in nvim on the left after f.txt was replaced from the right."""
    tmux.sh("sed '1s/.*/NEW TEXT/' f.txt > g.txt")
    tmux.send("\x01v")
    tmux.send("\x01h")
    tmux.edit("f.txt")
    tmux.send(edit_first)
    tmux.send("\x0c")
    tmux.run("cp g.txt f.txt")
    time.sleep(2.5)  # nvim looks at most once every two seconds
    tmux.send("\x08")
    tmux.settle(quiet=0.6)


def test_file_changed_elsewhere_is_reloaded(tmux):
    change_from_another_pane(tmux)
    assert tmux.vim("getline(1)") == "NEW TEXT"


def test_unsaved_edits_survive_a_change_elsewhere(tmux):
    change_from_another_pane(tmux, edit_first="cwMINE\x1b")
    assert "has changed" in tmux.text
    tmux.send("\r")
    assert tmux.vim("getline(1)").startswith("MINE 0001")


def test_grep_takes_the_text_as_typed(tmux):
    tmux.write("src/a.c", "#include <stdio.h>\nfoo bar 100% done\nit's \"quoted\" a|b\n$HOME `id` !bang -x flag\n")
    tmux.run("cd src")
    tmux.edit("a.c")
    for pattern, matches in (("#include <std", 1), ("foo bar", 1), ("100% done", 1), ("stdio|flag", 2), ("it's \"q", 1),
                             (r"\$HOME `id`", 1), ("!bang", 1), ("-x f", 1), (r"a\|b", 1), (r"\bbar\b", 1)):
        tmux.send(f":Grep {pattern}\r")
        tmux.settle(quiet=0.3)
        assert (pattern, tmux.vim("len(getqflist())")) == (pattern, str(matches))
        tmux.send(":cclose | call setqflist([])\r")


def test_grep_results_open_and_close(tmux):
    tmux.write("src/a.c", "stdio\n")
    tmux.write("src/a.py", "stdio\n")
    tmux.run("cd src")
    tmux.edit("a.c")
    for command, windows in ((":Grep stdio", "2"), (":Grep nothing", "1"), (":silent grep! -t py stdio", "2"),
                             (":cclose", "1"), (":Grep stdio", "2")):
        tmux.send(command + "\r")
        tmux.settle(quiet=0.3)
        assert ("No matches" in tmux.text) == (command == ":Grep nothing")
        assert (command, tmux.vim("winnr('$')")) == (command, windows)
