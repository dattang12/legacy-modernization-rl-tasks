"""Runs the submitted port in a restricted interpreter.

Invoked as:  python3 -I -S launcher.py <script.py> <args ...>

-I and -S switch off site-packages and PYTHONPATH, so only the standard library
and the port's own .py files can be imported. An audit hook, which Python code
cannot remove once installed, refuses anything that would start another
program, load a native library, open SQLite or use the network.
"""
import os
import runpy
import sys

BANNED_MODULES = {
    "subprocess", "_posixsubprocess", "ctypes", "_ctypes", "sqlite3", "_sqlite3",
    "pty", "multiprocessing", "_multiprocessing", "cffi",
}
BANNED_EVENTS = {
    "os.system", "os.exec", "os.posix_spawn", "os.spawn", "os.fork", "os.forkpty",
    "subprocess.Popen", "pty.spawn", "ctypes.dlopen", "ctypes.dlsym",
    "ctypes.cdata", "sqlite3.connect",
    "socket.__new__", "socket.connect", "socket.bind", "socket.getaddrinfo",
    "socket.gethostbyname", "socket.sendto", "socket.sendmsg",
}


def _hook(event, args):
    if event in BANNED_EVENTS:
        raise RuntimeError("blocked by verifier: %s" % event)
    if event == "import" and args and isinstance(args[0], str):
        if args[0].split(".")[0] in BANNED_MODULES:
            raise ImportError("blocked by verifier: import %s" % args[0])


def main():
    script = os.path.abspath(sys.argv[1])
    for name in list(sys.modules):
        if name.split(".")[0] in BANNED_MODULES:
            del sys.modules[name]
    sys.addaudithook(_hook)
    sys.argv = [script] + sys.argv[2:]
    sys.path.insert(0, os.path.dirname(script))
    runpy.run_path(script, run_name="__main__")


if __name__ == "__main__":
    main()
