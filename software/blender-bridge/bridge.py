#!/usr/bin/env python3
"""Blender control bridge (localhost only).

Runs inside Blender and exposes a JSON-lines command channel on TCP
127.0.0.1 so an external process can drive Blender through Python.

Two hosts are supported:

* GUI mode      -- jobs are executed on Blender's main thread by a
                   ``bpy.app.timers`` callback (``start_gui``).
* headless mode -- jobs are executed by a blocking loop
                   (``serve_forever``, used with ``blender -b``).

Protocol: one JSON object per line.

    request  {"id": "...", "op": "exec", "args": {...}, "token": "..."}
    response {"id": "...", "ok": true, "result": ..., "stdout": "...",
              "stderr": "...", "duration_ms": 1.2}

Requests are serialized: one job at a time, executed in the main thread,
so ``bpy`` operators behave exactly like they would in the Python console.

Security: socket binds to 127.0.0.1 only. If a token is configured, every
request must carry it. Treat this as arbitrary code execution on localhost.
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import queue
import socket
import tempfile
import threading
import time
import traceback

HOST = "127.0.0.1"
DEFAULT_PORT = 9876
MAX_STDOUT = 20000
MAX_STDERR = 8000

STATE = {
    "running": False,
    "port": None,
    "mode": None,
    "server": None,
    "token": None,
    "namespace": {},
    "jobs": queue.Queue(),
}


# --------------------------------------------------------------------------
# logging
# --------------------------------------------------------------------------
def log_path():
    return os.path.join(tempfile.gettempdir(), "blender-bridge.log")


def log(message):
    line = time.strftime("[%Y-%m-%d %H:%M:%S] ") + str(message)
    try:
        with open(log_path(), "a", encoding="utf-8") as handle:
            handle.write(line + "\n")
    except OSError:
        pass


# --------------------------------------------------------------------------
# JSON helpers
# --------------------------------------------------------------------------
def _jsonify(value, depth=0):
    """Return a JSON-safe representation; fall back to repr()."""
    if depth > 5:
        return repr(value)
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, (list, tuple, set)):
        return [_jsonify(item, depth + 1) for item in list(value)[:200]]
    if isinstance(value, dict):
        return {
            str(key): _jsonify(item, depth + 1)
            for key, item in list(value.items())[:100]
        }
    return repr(value)


# --------------------------------------------------------------------------
# job execution (main thread only)
# --------------------------------------------------------------------------
def _dispatch(op, args, bpy, namespace):
    if op == "ping":
        return {
            "version": bpy.app.version_string,
            "file": bpy.data.filepath,
            "pid": os.getpid(),
            "mode": STATE["mode"],
            "port": STATE["port"],
            "objects": len(bpy.data.objects),
        }

    if op == "exec":
        code = args.get("code") or ""
        exec(compile(code, "<bridge-exec>", "exec"), namespace)
        return namespace.get(args.get("result_var") or "result")

    if op == "eval":
        return eval(compile(args["code"], "<bridge-eval>", "eval"), namespace)

    if op == "exec_file":
        path = args["path"]
        with open(path, encoding="utf-8") as handle:
            code = handle.read()
        namespace["__file__"] = path
        exec(compile(code, path, "exec"), namespace)
        return namespace.get(args.get("result_var") or "result")

    if op == "info":
        scene = bpy.context.scene
        engines = [
            item.identifier
            for item in bpy.types.RenderSettings.bl_rna.properties[
                "engine"
            ].enum_items
        ]
        return {
            "version": bpy.app.version_string,
            "file": bpy.data.filepath,
            "scene": scene.name,
            "engine": scene.render.engine,
            "engines": engines,
            "resolution": [scene.render.resolution_x, scene.render.resolution_y],
            "frame": scene.frame_current,
            "frame_range": [scene.frame_start, scene.frame_end],
            "objects": len(bpy.data.objects),
            "cameras": [it.name for it in bpy.data.objects if it.type == "CAMERA"],
            "mode": STATE["mode"],
        }

    if op == "render":
        scene = bpy.context.scene
        resolution = args.get("resolution")
        if resolution:
            scene.render.resolution_x = int(resolution[0])
            scene.render.resolution_y = int(resolution[1])
        percentage = args.get("percentage")
        if percentage:
            scene.render.resolution_percentage = int(percentage)
        if args.get("engine"):
            scene.render.engine = args["engine"]
        if args.get("samples") and hasattr(scene, "cycles"):
            scene.cycles.samples = int(args["samples"])
        if args.get("camera"):
            scene.camera = bpy.data.objects[args["camera"]]
        if args.get("frame") is not None:
            scene.frame_set(int(args["frame"]))
        target = bpy.path.abspath(args["filepath"])
        os.makedirs(os.path.dirname(target) or ".", exist_ok=True)
        scene.render.filepath = target
        scene.render.image_settings.file_format = args.get("format", "PNG")
        started = time.perf_counter()
        bpy.ops.render.render(write_still=True)
        return {
            "filepath": target,
            "exists": os.path.exists(target),
            "bytes": os.path.getsize(target) if os.path.exists(target) else 0,
            "seconds": round(time.perf_counter() - started, 2),
            "engine": scene.render.engine,
            "resolution": [scene.render.resolution_x, scene.render.resolution_y],
        }

    if op == "open":
        path = bpy.path.abspath(args["path"])
        bpy.ops.wm.open_mainfile(filepath=path)
        return {"file": bpy.data.filepath, "objects": len(bpy.data.objects)}

    if op == "save":
        path = bpy.path.abspath(args["path"])
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        if args.get("copy"):
            bpy.ops.wm.save_as_mainfile(filepath=path, copy=True,
                                        check_existing=False)
        else:
            bpy.ops.wm.save_as_mainfile(filepath=path, check_existing=False)
        return {"file": bpy.data.filepath, "saved": True}

    if op == "quit":
        _schedule_shutdown(float(args.get("delay", 0.4)), bool(args.get("force", True)))
        return {"bye": True}

    raise ValueError("unknown op: %r" % (op,))


def _run_job(request):
    started = time.perf_counter()
    op = request.get("op") or ""
    args = request.get("args") or {}
    response = {"id": request.get("id"), "op": op, "ok": True}

    out, err = io.StringIO(), io.StringIO()
    try:
        import bpy  # noqa: PLC0415 - only available inside Blender

        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            value = _dispatch(op, args, bpy, STATE["namespace"])
        response["result"] = _jsonify(value)
    except Exception:
        response["ok"] = False
        response["result"] = None
        response["error"] = traceback.format_exc(limit=10)

    response["stdout"] = out.getvalue()[-MAX_STDOUT:]
    response["stderr"] = err.getvalue()[-MAX_STDERR:]
    response["duration_ms"] = round((time.perf_counter() - started) * 1000, 1)
    return response


def drain_jobs():
    """Execute every queued job; called from the main thread."""
    while True:
        try:
            request, future = STATE["jobs"].get_nowait()
        except queue.Empty:
            return
        if future.set_running_or_notify_cancel():
            future.set_result(_run_job(request))


# --------------------------------------------------------------------------
# shutdown
# --------------------------------------------------------------------------
def _schedule_shutdown(delay, force=True):
    """Stop the bridge and quit Blender.

    ``force`` (default) terminates the GUI process directly, because
    ``wm.quit_blender()`` opens a modal "save changes?" dialog when the file
    is dirty and would leave an automated session stuck.
    """

    def _later():
        STATE["running"] = False
        _close_server()
        log("shutdown requested (mode=%s, force=%s)" % (STATE["mode"], force))
        if STATE["mode"] != "gui":
            return
        if force:
            os._exit(0)
        try:
            import bpy  # noqa: PLC0415

            bpy.app.timers.register(
                lambda: bpy.ops.wm.quit_blender(), first_interval=0.1
            )
        except Exception:
            log("graceful shutdown failed:\n" + traceback.format_exc())
            os._exit(0)

    threading.Timer(max(delay, 0.05), _later).start()


def _close_server():
    server = STATE.get("server")
    if server is None:
        return
    try:
        server.close()
    except OSError:
        pass
    STATE["server"] = None


# --------------------------------------------------------------------------
# socket server
# --------------------------------------------------------------------------
def _handle_client(conn, token):
    with conn:
        conn.settimeout(3600)
        stream = conn.makefile("rb")
        try:
            for raw in stream:
                raw = raw.strip()
                if not raw:
                    continue
                try:
                    request = json.loads(raw.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                    reply = {"ok": False, "error": "bad request: %s" % exc}
                else:
                    if token and request.get("token") != token:
                        reply = {"ok": False, "error": "unauthorized"}
                    else:
                        reply = _submit(request)
                conn.sendall(json.dumps(reply).encode("utf-8") + b"\n")
        except (ConnectionError, OSError):
            pass


def _submit(request):
    from concurrent.futures import Future  # noqa: PLC0415

    future = Future()
    STATE["jobs"].put((request, future))
    timeout = float(request.get("timeout") or 1800)
    try:
        return future.result(timeout=timeout)
    except Exception:
        return {
            "id": request.get("id"),
            "ok": False,
            "error": "job timed out or failed to run:\n" + traceback.format_exc(),
        }


def _accept_loop(server, token):
    while STATE["running"]:
        try:
            conn, _addr = server.accept()
        except socket.timeout:
            continue
        except OSError:
            break
        threading.Thread(
            target=_handle_client, args=(conn, token), daemon=True
        ).start()


def _start_server(port, token):
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind((HOST, port))
    server.listen(8)
    server.settimeout(0.5)
    STATE.update(server=server, port=port, token=token, running=True)
    threading.Thread(
        target=_accept_loop, args=(server, token), daemon=True, name="blender-bridge"
    ).start()
    log("server listening on %s:%s (%s)" % (HOST, port, STATE["mode"]))
    return server


# --------------------------------------------------------------------------
# optional setup helpers
# --------------------------------------------------------------------------
def configure_cycles_gpu():
    """Enable Cycles on the fastest available GPU (OptiX, then CUDA).

    Called from boot when ``--cycles-gpu`` is passed. Best effort: falls back
    to CPU rendering with a logged reason instead of failing startup.
    """
    import bpy  # noqa: PLC0415

    addon = bpy.context.preferences.addons.get("cycles")
    if addon is None:
        log("cycles addon not enabled; leaving render device alone")
        return {"ok": False, "reason": "cycles addon not enabled"}

    prefs = addon.preferences
    errors = []
    for device_type in ("OPTIX", "CUDA", "HIP", "ONEAPI"):
        try:
            prefs.compute_device_type = device_type
            prefs.get_devices()
            gpus = [d for d in prefs.devices if d.type != "CPU"]
            if not gpus:
                continue
            for device in prefs.devices:
                device.use = device.type != "CPU"
            bpy.context.scene.cycles.device = "GPU"
            info = {
                "ok": True,
                "device_type": device_type,
                "gpus": [d.name for d in gpus],
            }
            log("cycles GPU enabled: %s" % info)
            return info
        except Exception as exc:  # noqa: BLE001
            errors.append("%s: %s" % (device_type, exc))

    log("cycles GPU setup failed, staying on CPU: %s" % "; ".join(errors))
    return {"ok": False, "reason": "; ".join(errors)}


# --------------------------------------------------------------------------
# public entry points
# --------------------------------------------------------------------------
def start_gui(port=DEFAULT_PORT, token=None):
    """Start the bridge inside a GUI Blender session."""
    import bpy  # noqa: PLC0415

    STATE["mode"] = "gui"
    _start_server(port, token)

    def _tick():
        drain_jobs()
        return 0.05

    bpy.app.timers.register(_tick, first_interval=0.1, persistent=True)
    log("GUI bridge ready on port %s" % port)
    return port


def serve_forever(port=DEFAULT_PORT, token=None):
    """Start the bridge and block; use with ``blender -b``."""
    STATE["mode"] = "headless"
    _start_server(port, token)
    try:
        while STATE["running"]:
            try:
                request, future = STATE["jobs"].get(timeout=0.2)
            except queue.Empty:
                continue
            if future.set_running_or_notify_cancel():
                future.set_result(_run_job(request))
    finally:
        STATE["running"] = False
        _close_server()
        log("headless bridge stopped")
