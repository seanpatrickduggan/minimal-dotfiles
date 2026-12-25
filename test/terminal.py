"""A terminal without a window. It runs the dotfiles in the RHEL 8 container, sends keys, mouse
events and pastes, and keeps track of the screen and of what reaches the clipboard."""
import base64
import fcntl
import os
import pty
import re
import select
import struct
import subprocess
import termios
import time
import uuid

import pyte

IMAGE = "minimal-dotfiles-test"


class Screen(pyte.Screen):
    """Adds what newer tmux and nvim send and pyte doesn't know."""

    def report_device_status(self, *_, **__):
        pass  # a question to the terminal, and this one never answers

    # Scroll up/down N lines
    def scroll_up(self, count=1, **_):
        self._scroll(count, self.index, bottom=True)

    def scroll_down(self, count=1, **_):
        self._scroll(count, self.reverse_index, bottom=False)

    def _scroll(self, count, step, bottom):
        row = self.cursor.y
        margins = self.margins or (0, self.lines - 1)
        self.cursor.y = margins[1 if bottom else 0]
        for _ in range(count or 1):
            step()
        self.cursor.y = row


pyte.Stream.csi = {**pyte.Stream.csi, "S": "scroll_up", "T": "scroll_down"}
pyte.Stream.events = pyte.Stream.events | {"scroll_up", "scroll_down"}


class Terminal:
    rows, cols = 40, 120

    def __init__(self, configs, tools_path=None):
        self.raw = self.unparsed = b""
        self.clipboard_seen = 0
        self.screen = Screen(self.cols, self.rows)
        self.stream = pyte.ByteStream(self.screen)
        self.name = f"dotfiles-test-{uuid.uuid4().hex[:8]}"
        self.path = ["-e", f"PATH={tools_path}:/usr/local/bin:/usr/bin:/bin"] if tools_path else []
        nix_store = ["-v", "/nix/store:/nix/store:ro"] if tools_path else []
        command = ["docker", "run", "-it", "--rm", "--network=none", f"--name={self.name}",
                   "-e", "TERM=xterm-256color", "-v", f"{configs}:/home/devuser/configs:ro",
                   *nix_store, *self.path, IMAGE]
        self.fd, inner = pty.openpty()
        fcntl.ioctl(inner, termios.TIOCSWINSZ, struct.pack("HHHH", self.rows, self.cols, 0, 0))
        self.docker = subprocess.Popen(command, stdin=inner, stdout=inner, stderr=inner, start_new_session=True)
        os.close(inner)
        assert self.wait_for(r"\$$", 30), f"no prompt: {self.text}"

    def __enter__(self):
        return self

    def __exit__(self, *_):
        subprocess.run(["docker", "rm", "-f", self.name], capture_output=True)
        self.docker.wait()
        os.close(self.fd)

    # -- typing -----------------------------------------------------------------
    def send(self, keys, settle=True):
        os.write(self.fd, keys.encode())
        if settle:
            self.settle()

    def run(self, command):
        """Type a command and wait until its output stops."""
        self.send(command + "\r", settle=False)
        self.settle(quiet=0.3, first=1.0, limit=20)

    def edit(self, file):
        self.run(f"nvim {file}")
        assert self.wait_for(r"\d+,\d+(-\d+)? +(All|Top|Bot|\d+%)"), f"nvim didn't open: {self.text}"

    def paste(self, text):
        self.send(f"\x1b[200~{text}\x1b[201~")

    # -- mouse (columns and rows start at 1) ------------------------------------
    def press(self, x, y):
        self.send(f"\x1b[<0;{x};{y}M")

    def move(self, x, y):
        self.send(f"\x1b[<32;{x};{y}M")

    def release(self, x, y):
        self.send(f"\x1b[<0;{x};{y}m")

    def drag(self, x1, y1, x2, y2):
        self.press(x1, y1)
        self.move((x1 + x2) // 2, (y1 + y2) // 2)
        self.move(x2, y2)
        self.release(x2, y2)

    def click(self, x, y, times=1):
        for _ in range(times):
            for end in "Mm":
                self.send(f"\x1b[<0;{x};{y}{end}", settle=False)
                self.read(0.02)
        self.settle(quiet=0.5 if times > 1 else 0.1, first=0.8 if times > 1 else 0.4)

    def wheel(self, notches, x=20, y=10):
        """Up is positive, down is negative."""
        for _ in range(abs(notches)):
            self.send(f"\x1b[<{64 if notches > 0 else 65};{x};{y}M", settle=False)
            self.read(0.03)
        self.settle()

    # -- reading ----------------------------------------------------------------
    def read(self, seconds):
        end = time.time() + seconds
        while select.select([self.fd], [], [], max(0, end - time.time()))[0]:
            try:
                data = os.read(self.fd, 65536)
            except OSError:
                return
            self.raw += data
            self._draw(data)
            if time.time() >= end:
                return

    def _draw(self, data):
        """Keep clipboard and title sequences away from pyte. Like Alacritty, treat an escape
        that isn't a terminator as the end of a broken one."""
        self.unparsed += data
        visible = b""
        while start := re.search(rb"\x1b[\]P]", self.unparsed):
            end = re.compile(rb"\x07|\x1b\\|\x1b(?=[^\\])").search(self.unparsed, start.end())
            visible += self.unparsed[:start.start()]
            if not end:
                self.unparsed = self.unparsed[start.start():]
                break
            self.unparsed = self.unparsed[end.start() if end[0] == b"\x1b" else end.end():]
        else:
            keep = self.unparsed.endswith(b"\x1b")
            visible += self.unparsed[:-1] if keep else self.unparsed
            self.unparsed = b"\x1b" if keep else b""
        self.stream.feed(visible)

    def settle(self, quiet=0.1, first=0.4, limit=6):
        """Wait up to `first` for a reaction, then until nothing has come for `quiet`."""
        end = time.time() + limit
        if select.select([self.fd], [], [], first)[0]:
            self.read(0.01)
        size = -1
        while len(self.raw) != size and time.time() < end:
            size = len(self.raw)
            self.read(quiet)

    def wait_for(self, pattern, seconds=10):
        end = time.time() + seconds
        while time.time() < end:
            self.read(0.1)
            if re.search(pattern, self.text, re.M):
                return True
        return False

    @property
    def lines(self):
        return [line.rstrip() for line in self.screen.display]

    @property
    def text(self):
        return "\n".join(self.lines).rstrip()

    def colour(self, text):
        """The colour a piece of text has on screen."""
        row = next(i for i, line in enumerate(self.lines) if text in line)
        return self.screen.buffer[row][self.lines[row].rindex(text)].fg

    def copied(self):
        """What reached the clipboard since the last time you asked."""
        new = self.raw[self.clipboard_seen:]
        self.clipboard_seen = len(self.raw)
        found = re.findall(rb"\x1b\]52;[^;]*;([^\x07\x1b]*)(?:\x07|\x1b\\)", new)
        return [base64.b64decode(text).decode() for text in found]

    # -- behind the scenes --------------------------------------------------------
    def sh(self, command, user="devuser", stdin=None):
        """Run a command in the container without going through the terminal."""
        run = ["docker", "exec", "-i", "-u", user, "-e", "HOME=/home/devuser", *self.path, self.name]
        out = subprocess.run([*run, "bash", "-c", command], input=stdin, capture_output=True, text=True, timeout=60)
        return (out.stdout + out.stderr).rstrip("\n")

    def write(self, file, text):
        self.sh(f"mkdir -p \"$(dirname '{file}')\" && cat > '{file}'", stdin=text)

    def tmux(self, format):
        return self.sh(f"tmux display -p '{format}'")

    def vim(self, expression):
        """Evaluate a Vim expression. Gives "" if nvim isn't waiting for a command."""
        self.send(f":call writefile([{expression}],'/tmp/vim')\r")
        return self.sh("cat /tmp/vim 2>/dev/null; rm -f /tmp/vim")
