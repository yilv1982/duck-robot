"""Run mjlab play/viser with replica tasks registered without installation."""

from __future__ import annotations

import mjlab_microduck.tasks  # noqa: F401  (registers replica tasks)
import mjlab.scripts.play as _play
from mjlab.tasks.registry import load_env_cfg as _load_env_cfg
from mjlab_microduck.tasks.mdp import VelocityCommandCommandOnly


def _viewer_env_cfg(task_id: str, play: bool = False):
    """Keep zero command ranges usable by viser sliders.

    The forward task pins lateral/yaw and head/body commands to exactly zero.
    mjlab 1.3.0 still builds GUI sliders for those axes, so the zero-width
    ranges need a negligible widening in the viewer only. Training loads the
    unchanged task config.
    """

    cfg = _load_env_cfg(task_id, play=play)
    twist = cfg.commands.get("twist")
    if twist is not None:
        for name in ("lin_vel_y", "ang_vel_z"):
            lo, hi = getattr(twist.ranges, name)
            if lo == 0.0 and hi == 0.0:
                setattr(twist.ranges, name, (-1e-3, 1e-3))
    for name in ("head_pose", "body_pose"):
        term = cfg.commands.get(name)
        if term is None:
            continue
        term.ranges = tuple(
            (-1e-3, 1e-3) if lo == 0.0 and hi == 0.0 else (lo, hi)
            for lo, hi in term.ranges
        )
    return cfg


_play.load_env_cfg = _viewer_env_cfg

_orig_create_gui = VelocityCommandCommandOnly.create_gui


def _safe_create_gui(self, *args, **kwargs):
    """Temporarily lift sub-0.1 axis limits for the viser max-speed sliders."""

    saved = {}
    for name in ("lin_vel_x", "lin_vel_y", "ang_vel_z"):
        lo, hi = getattr(self.cfg.ranges, name)
        saved[name] = (lo, hi)
        if hi < 0.1:
            setattr(self.cfg.ranges, name, (lo, 0.1))
    try:
        return _orig_create_gui(self, *args, **kwargs)
    finally:
        for name, value in saved.items():
            setattr(self.cfg.ranges, name, value)


VelocityCommandCommandOnly.create_gui = _safe_create_gui

from mjlab.scripts.play import main  # noqa: E402


if __name__ == "__main__":
    main()
