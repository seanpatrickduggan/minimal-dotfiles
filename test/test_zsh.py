"""The shell: prompt, keys, suggestions, helpers and deploy.sh."""


def test_home_and_end_keys(tmux):
    tmux.send("true hi")
    tmux.send("\x1b[H")
    tmux.send("A")
    tmux.send("\x1b[F")
    tmux.send("Z")
    assert tmux.text.endswith("$ Atrue hiZ")


def test_branch_name_cannot_run_a_command(shell):
    shell.run("git init -q r && cd r && git config user.email a@b && git config user.name n && git commit -q --allow-empty -m x")
    shell.run("git checkout -q -b '$(touch${IFS}ran)'")
    shell.run("true")
    assert "($(touch${IFS}ran)) $" in shell.text
    assert "ran" not in shell.sh("ls r")


def test_dumb_terminals_stay_dumb(shell):
    assert shell.sh("TERM=dumb zsh -ic 'echo $TERM' 2>/dev/null").splitlines()[-1] == "dumb"


def test_less_highlights_search_matches(tmux):
    tmux.run("less +/fox f.txt")
    row = next(i for i, line in enumerate(tmux.lines) if "fox" in line)
    assert tmux.screen.buffer[row][tmux.lines[row].index("fox")].reverse


def test_short_git_log_stays_on_screen(tmux):
    tmux.run("git init -q r && cd r && git config user.email a@b && git config user.name n && git commit -q --allow-empty -m shortlog && clear")
    tmux.run("git log --oneline")
    assert "shortlog" in tmux.text and tmux.text.endswith("$")


def test_nrf_opens_the_file_at_the_match(tmux):
    tmux.run("mkdir new; cp f.txt new; cd new; nrf")
    assert tmux.wait_for("f.txt:")
    tmux.send("0123")
    tmux.settle(quiet=0.4)
    tmux.send("\r")
    assert tmux.wait_for(r"123,1 ")


def test_nf_cancelled_does_nothing(tmux):
    tmux.run("mkdir new; cp f.txt new; cd new; nf")
    assert tmux.wait_for("f.txt")
    tmux.send("\x1b")
    tmux.settle(quiet=0.8, first=1.5)
    assert tmux.tmux("#{pane_current_command}") == "zsh"


def test_deploying_again_keeps_the_first_backup(shell):
    shell.sh("rm .zshrc; echo first > .zshrc.bak; echo second > .zshrc; bash configs/deploy.sh")
    assert shell.sh("cat .zshrc.bak; cat .zshrc.bak.*").split() == ["first", "second"]


def test_long_paste_is_quick(tmux):
    tmux.send("\x1b[200~" + "\n".join(f"echo line {i} 'quoted' | cat" for i in range(1000)) + "\x1b[201~", settle=False)
    assert tmux.wait_for("echo line 999", 4)
    tmux.send(" # typed", settle=False)
    assert tmux.wait_for("# typed", 4)
