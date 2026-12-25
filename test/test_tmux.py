"""tmux keys and the status bar."""


def test_config_reloads_without_errors(tmux):
    tmux.sh("tmux source-file ~/.tmux.conf")
    assert tmux.sh("tmux show-messages | grep -iE 'unknown|invalid|usage|error'") == ""


def test_ctrl_hl_moves_between_shell_panes(tmux):
    tmux.send("\x01v")
    tmux.send("\x08")
    assert tmux.tmux("#{pane_index}") == "1"
    tmux.send("\x0c")
    assert tmux.tmux("#{pane_index}") == "2"


def test_ctrl_hl_moves_through_nvim_splits_and_on_to_panes(tmux):
    tmux.send("\x01v")
    tmux.send("\x01h")
    tmux.edit("f.txt")
    tmux.send(":vsplit\r")
    tmux.send("\x0c")
    assert (tmux.vim("winnr()"), tmux.tmux("#{pane_index}")) == ("2", "1")
    tmux.send("\x0c")
    assert tmux.tmux("#{pane_index}") == "2"
    tmux.send("\x08")
    tmux.send("\x08")
    assert (tmux.vim("winnr()"), tmux.tmux("#{pane_index}")) == ("1", "1")


def test_pane_keys_work_while_scrolled_back(tmux):
    tmux.send("\x01v")
    tmux.run("cat f.txt")
    tmux.wheel(3, x=100)
    assert tmux.tmux("#{pane_index} #{pane_in_mode}") == "2 1"
    tmux.send("\x08")
    assert tmux.tmux("#{pane_index}") == "1"


def test_ctrl_l_and_ctrl_k_reach_the_shell(tmux):
    tmux.run("echo marker")
    tmux.send("\x0c")
    assert "marker" not in tmux.text
    tmux.send("echo keepXkill")
    tmux.send("\x1b[D" * 5)
    tmux.send("\x0b")
    assert tmux.text.endswith("$ echo keep")


def test_prefix_a_sends_ctrl_a(tmux):
    tmux.send("true hi")
    tmux.send("\x01a")
    tmux.send("X")
    assert tmux.text.endswith("$ Xtrue hi")


def test_window_names_can_have_spaces(tmux):
    tmux.send("\x01r")
    tmux.send("\x15my window\r")
    assert tmux.tmux("#W") == "my window"


def test_prefix_slash_searches_history(tmux):
    tmux.run("cat f.txt")
    tmux.send("\x01/")
    tmux.send("line 0042\r")
    assert "line 0042" in tmux.text


def test_prefix_k_clears_a_split(tmux):
    tmux.send("\x01v")
    tmux.run("seq 30")
    tmux.send("\x01K")
    assert tmux.sh("tmux capture-pane -p | grep -c .") == "1"


def test_prefix_k_keeps_a_half_typed_command(tmux):
    tmux.run("echo old output")
    tmux.send("touch ran")
    tmux.send("\x01K")
    assert "old output" not in tmux.text and tmux.text.endswith("$ touch ran")
    assert "ran" not in tmux.sh("ls")


def test_prefix_k_leaves_an_open_file_alone(vim):
    vim.send("\x01K")
    vim.send("\x1b")
    vim.send(":w! copy.txt\r")
    assert vim.sh("md5sum < copy.txt") == vim.sh("md5sum < f.txt")


def test_status_bar_shows_sync_and_zoom(tmux):
    tmux.send("\x01v")
    plain = tmux.lines[0]
    tmux.send("\x01*")
    assert " SYNC" in tmux.lines[0]
    tmux.send("\x01*")
    tmux.send("\x01z")
    assert " ZOOM" in tmux.lines[0] and "SYNC" not in tmux.lines[0]
    tmux.send("\x01z")
    assert tmux.lines[0] == plain
