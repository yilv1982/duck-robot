#!/usr/bin/env python3
"""Entry point used by Blender's ``--python`` flag.

Examples::

    blender.exe --python boot.py                 # GUI + bridge on 9876
    blender.exe -b --python boot.py -- --port 9877   # headless + bridge

Everything after ``--`` is parsed by this script, not by Blender.
"""

from __future__ import annotations

import os
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import bridge  # noqa: E402


def _script_args():
    if "--" in sys.argv:
        return sys.argv[sys.argv.index("--") + 1:]
    return []


def _parse(argv):
    port = bridge.DEFAULT_PORT
    token = os.environ.get("BLENDER_BRIDGE_TOKEN") or None
    cycles_gpu = False
    index = 0
    while index < len(argv):
        item = argv[index]
        if item == "--port" and index + 1 < len(argv):
            port = int(argv[index + 1])
            index += 2
            continue
        if item == "--token" and index + 1 < len(argv):
            token = argv[index + 1]
            index += 2
            continue
        if item == "--cycles-gpu":
            cycles_gpu = True
        index += 1
    return port, token, cycles_gpu


def main():
    port, token, cycles_gpu = _parse(_script_args())
    if cycles_gpu:
        try:
            bridge.configure_cycles_gpu()
        except Exception:
            bridge.log("cycles GPU setup crashed:\n" + traceback.format_exc())
    headless = "-b" in sys.argv or "--background" in sys.argv
    if headless:
        bridge.serve_forever(port, token)
    else:
        bridge.start_gui(port, token)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        bridge.log("boot failed:\n" + traceback.format_exc())
        print("[blender-bridge] failed to start, see " + bridge.log_path())
        if "-b" in sys.argv or "--background" in sys.argv:
            raise
