#!/usr/bin/env python3
"""Command-line client for the Blender bridge (see bridge.py).

Examples::

    python blender-cli.py ping
    python blender-cli.py info
    python blender-cli.py exec "import bpy; print(bpy.app.version_string)"
    python blender-cli.py run scene_setup.py
    python blender-cli.py render out.png --res 960x540 --samples 32
    python blender-cli.py open model.blend
    python blender-cli.py save model.blend
    python blender-cli.py quit

Exit codes: 0 ok, 2 command failed in Blender, 3 cannot reach Blender.
"""

from __future__ import annotations

import argparse
import json
import socket
import sys

DEFAULT_PORT = 9876


def send(port, payload, timeout):
    with socket.create_connection(("127.0.0.1", port), timeout=5) as sock:
        sock.settimeout(timeout)
        sock.sendall((json.dumps(payload) + "\n").encode("utf-8"))
        buffer = b""
        while not buffer.endswith(b"\n"):
            chunk = sock.recv(65536)
            if not chunk:
                break
            buffer += chunk
    if not buffer.strip():
        raise RuntimeError("empty reply from Blender")
    return json.loads(buffer.decode("utf-8"))


def build_payload(args):
    if args.command == "ping":
        return {"op": "ping", "args": {}}
    if args.command == "info":
        return {"op": "info", "args": {}}
    if args.command == "exec":
        return {"op": "exec", "args": {"code": args.code, "result_var": args.result_var}}
    if args.command == "eval":
        return {"op": "eval", "args": {"code": args.code}}
    if args.command == "run":
        return {"op": "exec_file", "args": {"path": args.path, "result_var": args.result_var}}
    if args.command == "render":
        resolution = None
        if args.res:
            width, height = args.res.lower().split("x")
            resolution = [int(width), int(height)]
        return {
            "op": "render",
            "args": {
                "filepath": args.out,
                "resolution": resolution,
                "percentage": args.percentage,
                "engine": args.engine,
                "samples": args.samples,
                "camera": args.camera,
                "frame": args.frame,
                "format": args.format,
            },
        }
    if args.command == "open":
        return {"op": "open", "args": {"path": args.path}}
    if args.command == "save":
        return {"op": "save", "args": {"path": args.path, "copy": args.copy}}
    if args.command == "quit":
        return {"op": "quit", "args": {}}
    raise SystemExit("unknown command")


def print_reply(reply, raw=False):
    if raw:
        print(json.dumps(reply, ensure_ascii=False, indent=2))
        return
    stdout = (reply.get("stdout") or "").rstrip()
    stderr = (reply.get("stderr") or "").rstrip()
    if stdout:
        print(stdout)
    if stderr:
        print(stderr, file=sys.stderr)
    if not reply.get("ok"):
        print(reply.get("error") or "unknown error", file=sys.stderr)
        return
    result = reply.get("result")
    if result is not None:
        if isinstance(result, (dict, list)):
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            print(result)


def main():
    parser = argparse.ArgumentParser(
        description="Drive a running Blender through the local bridge."
    )
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--token", default=None)
    parser.add_argument(
        "--timeout", type=float, default=1800, help="seconds to wait for the job"
    )
    parser.add_argument("--json", action="store_true", help="print the raw reply")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("ping")
    sub.add_parser("info")

    for name in ("exec", "eval"):
        node = sub.add_parser(name)
        node.add_argument("code")
        node.add_argument(
            "--result-var", default="result", help="variable to return (exec only)"
        )

    node = sub.add_parser("run")
    node.add_argument("path")
    node.add_argument("--result-var", default="result")

    node = sub.add_parser("render")
    node.add_argument("out")
    node.add_argument("--res", default=None, help="e.g. 960x540")
    node.add_argument("--percentage", type=int, default=None)
    node.add_argument("--engine", default=None)
    node.add_argument("--samples", type=int, default=None)
    node.add_argument("--camera", default=None)
    node.add_argument("--frame", type=int, default=None)
    node.add_argument("--format", default="PNG")

    node = sub.add_parser("open")
    node.add_argument("path")

    node = sub.add_parser("save")
    node.add_argument("path")
    node.add_argument("--copy", action="store_true")

    sub.add_parser("quit")

    args = parser.parse_args()
    payload = build_payload(args)
    payload["id"] = "%s-%d" % (args.command, id(payload) % 100000)
    payload["timeout"] = args.timeout
    if args.token:
        payload["token"] = args.token

    try:
        reply = send(args.port, payload, args.timeout + 15)
    except (ConnectionRefusedError, TimeoutError, OSError) as exc:
        print(
            "cannot reach Blender bridge on 127.0.0.1:%d (%s)\n"
            "start Blender with the bridge: launch-gui.cmd, or run "
            "serve-headless.cmd" % (args.port, exc),
            file=sys.stderr,
        )
        raise SystemExit(3)

    print_reply(reply, raw=args.json)
    raise SystemExit(0 if reply.get("ok") else 2)


if __name__ == "__main__":
    main()
