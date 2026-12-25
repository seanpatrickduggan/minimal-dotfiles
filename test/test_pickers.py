"""The fzf pickers in nvim."""
import pytest

FILES = {
    "src/main.c": "#include <stdio.h>\nint main() {\n    foo bar();\n}\n",
    "src/util.c": "int util;\n" * 50 + "void foo bar() {}\n" + "int more;\n" * 50,
    "docs/notes.md": "some notes\n",
    ".config/hidden.toml": "hidden\n",
    ".git/ignored": "foo bar\n",
}


@pytest.fixture
def project(tmux):
    """nvim with src/main.c open. docs/notes.md is the newest file."""
    for i, (file, text) in enumerate(FILES.items()):
        tmux.write(f"project/{file}", text)
        tmux.sh(f"touch -d '2026-01-0{i + 1}' 'project/{file}'")
    tmux.sh("touch project/docs/notes.md")
    tmux.run("cd project")
    tmux.edit("src/main.c")
    return tmux


def open_picker(terminal, keys, name, query=""):
    terminal.send(keys, settle=False)
    assert terminal.wait_for(f"{name}> "), terminal.text
    terminal.settle(quiet=0.4)
    if query:
        terminal.send(query)
        terminal.settle(quiet=0.5)


def choose(terminal, key="\r"):
    terminal.send(key)
    terminal.settle(quiet=0.4)


def place(terminal):
    """File, line and column, or "" if nvim isn't in normal mode."""
    return terminal.vim("mode() ==# 'n' ? expand('%:.') .. ':' .. line('.') .. ':' .. col('.') : ''")


def test_files_match_fuzzily(project):
    open_picker(project, " sf", "Files", "utlc")
    choose(project)
    assert place(project) == "src/util.c:1:1"


def test_files_are_newest_first_with_hidden_ones(project):
    open_picker(project, " sf", "Files")
    assert "hidden.toml" in project.text and "ignored" not in project.text
    assert "some notes" in project.text  # the preview
    choose(project)
    assert place(project) == "docs/notes.md:1:1"


def test_files_with_awkward_names(project):
    name = "we ird 'q' \"d\" %#$HOME:3:4:x.txt"
    project.vim(f"writefile(['here'], '{name.replace(chr(39), chr(39) * 2)}')")
    open_picker(project, " sf", "Files", "weird")
    assert "here" in project.text
    choose(project)
    assert project.vim("expand('%:t')") == name and project.vim("getline(1)") == "here"


def test_grep_as_you_type(project):
    open_picker(project, " sg", "Grep")
    assert "main.c:" not in project.text  # nothing typed, nothing listed
    project.send("void foo b")
    project.settle(quiet=0.5)
    assert "src/util.c:51:1:void foo bar() {}" in project.text
    assert " 48 int util;" in project.text  # the preview is around the match
    choose(project)
    assert place(project) == "src/util.c:51:1"
    project.send("\x0f")
    assert place(project) == "src/main.c:1:1"


def test_grep_into_the_file_being_edited(project):
    project.send("Oadded\x1b")
    open_picker(project, " sg", "Grep", "foo bar..;")
    choose(project)
    assert place(project) == "src/main.c:3:5"
    assert project.vim("getline(1)") == "added"


def test_grep_word_under_the_cursor(project):
    project.send("3Gw")
    open_picker(project, " sw", "Grep")
    assert "Grep> foo" in project.text and "src/util.c:51:6:" in project.text


def test_grep_without_matches(project):
    open_picker(project, " sg", "Grep", "no such text")
    choose(project)
    assert place(project) == "src/main.c:1:1"


@pytest.mark.parametrize("key, layout", [("\x18", "col 1"), ("\x16", "row 1"), ("\x14", "leaf 2")],
                         ids=["Ctrl-X split", "Ctrl-V vertical", "Ctrl-T tab"])
def test_open_elsewhere(project, key, layout):
    open_picker(project, " sf", "Files", "utlc")
    choose(project, key)
    assert place(project) == "src/util.c:1:1"
    assert project.vim("winlayout()[0] .. ' ' .. tabpagenr()") == layout


def test_marking_several_fills_the_quickfix_list(project):
    open_picker(project, " sg", "Grep", "foo bar")
    project.send("\t")
    project.send("\t")
    choose(project)
    assert project.vim("&buftype .. len(getqflist())") == "quickfix2"
    project.send("\r")
    assert place(project) in ("src/main.c:3:5", "src/util.c:51:6")


def test_ctrl_q_lists_everything(project):
    open_picker(project, " sg", "Grep", "int util")
    choose(project, "\x11")
    assert project.vim("&buftype .. len(getqflist())") == "quickfix50"


def test_buffers_go_back_to_the_previous_file(project):
    project.send(":edit src/util.c | 40 | edit docs/notes.md\r")
    for expected in ("src/util.c:40:1", "docs/notes.md:1:1", "src/util.c:40:1"):
        open_picker(project, "  ", "Buffers")
        choose(project)
        assert place(project) == expected


def test_buffers_show_unsaved_and_unnamed(project):
    project.send("Oadded\x1b")
    project.send(":enew\r")
    project.send("iscratch\x1b")
    project.send(":edit docs/notes.md\r")
    open_picker(project, "  ", "Buffers", "no name")
    choose(project)
    assert project.vim("getline(1)") == "scratch"
    open_picker(project, "  ", "Buffers")
    assert any("src/main.c" in line and "[+]" in line for line in project.lines)


def test_recent_files_survive_a_restart(project):
    project.send(":edit src/util.c\r")
    project.send(":qa\r")
    project.run("nvim")
    open_picker(project, " s.", "Recent", "util")
    choose(project)
    assert place(project) == "src/util.c:1:1"


def test_reopen_the_last_picker(project):
    open_picker(project, " sg", "Grep", "foo bar")
    choose(project)
    open_picker(project, " sr", "Grep")
    assert "Grep> foo bar" in project.text and "src/util.c:51:6:" in project.text


def test_file_picked_in_the_explorer_opens_beside_it(project):
    project.send("\x10")
    open_picker(project, " sf", "Files", "utlc")
    choose(project)
    assert place(project) == "src/util.c:1:1" and project.vim("winnr() .. &columns / winwidth(0)") == "21"


def test_fzf_errors_stay_on_screen(tmux):
    tmux.run("export FZF_DEFAULT_OPTS=--no-such-option; nvim f.txt")
    tmux.send(" sf")
    assert tmux.wait_for("unknown option: --no-such-option")
    tmux.send("q")
    assert tmux.vim("len(nvim_list_wins())") == "1"


def test_escape_leaves_everything_as_it_was(project):
    before = project.lines[1:-1]
    open_picker(project, " sf", "Files", "util")
    choose(project, "\x1b")
    assert project.lines[1:-1] == before
    assert place(project) == "src/main.c:1:1"


def test_clicking_outside_closes_the_picker(project):
    open_picker(project, " sf", "Files")
    project.click(2, 3)
    project.settle(quiet=0.4)
    assert "Files>" not in project.text
    assert place(project).startswith("src/main.c")
    assert "fzf" not in project.sh("cat /proc/[0-9]*/comm")


def test_ctrl_jk_move_in_the_list_not_between_panes(project):
    project.send("\x01v")
    project.send("\x01s")
    project.send("\x01h")
    open_picker(project, " sf", "Files")
    project.send("\x0b")
    project.send("\x0b")
    project.send("\x0a")
    choose(project)
    assert place(project) == ".config/hidden.toml:1:1"  # the second newest


def test_plain_keys_without_fzf(tmux):
    tmux.sh("mv /usr/bin/fzf /usr/bin/fzf.off", user="root")
    tmux.edit("f.txt")
    for keys, command in ((" sf", ":find"), (" sg", ":Grep")):
        tmux.send(keys)
        assert tmux.lines[-1] == command
        tmux.send("\x03")
