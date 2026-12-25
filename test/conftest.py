import os
import pathlib
import shutil

import pytest
from terminal import Terminal


def pytest_addoption(parser):
    repo = pathlib.Path(__file__).resolve().parent.parent
    parser.addoption("--configs", default=repo, type=lambda p: pathlib.Path(p).resolve(),
                     help="test a different copy of the dotfiles")
    parser.addoption("--host-tools", action="store_true",
                     help="use this machine's nvim and tmux, not the server's versions (NixOS only)")


@pytest.fixture
def shell(request):
    """A zsh prompt, with a 200-line f.txt in the home directory."""
    tools = None
    if request.config.getoption("--host-tools"):
        tools = ":".join(os.path.dirname(os.path.realpath(shutil.which(tool))) for tool in ("nvim", "tmux"))
    with Terminal(request.config.getoption("--configs"), tools) as terminal:
        terminal.sh("seq -f 'line %04g the quick brown fox' 1 200 > f.txt")
        yield terminal


@pytest.fixture
def tmux(shell):
    shell.run("tmux new -s w")
    return shell


@pytest.fixture
def vim(tmux):
    """nvim inside tmux, with f.txt open."""
    tmux.edit("f.txt")
    return tmux


@pytest.fixture(params=["in tmux", "without tmux"])
def anywhere(request, shell):
    if request.param == "in tmux":
        shell.run("tmux new -s w")
    return shell
