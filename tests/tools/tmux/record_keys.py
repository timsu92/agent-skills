"""Run inside a tmux pane: put the terminal in raw mode and append every byte
read from it, as hex, to the file named by argv[1]. The tmux tests use it to
see exactly what `send-keys` delivers to a program."""
import os
import select
import sys
import termios
import time
import tty

out = sys.argv[1]
fd = sys.stdin.fileno()
old = termios.tcgetattr(fd)
tty.setraw(fd)
try:
    open(out, "w").close()
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        ready, _, _ = select.select([fd], [], [], 0.2)
        if ready:
            data = os.read(fd, 1024)
            with open(out, "a") as f:
                f.write(data.hex())
finally:
    termios.tcsetattr(fd, termios.TCSADRAIN, old)
