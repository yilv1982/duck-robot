"""Receive native control frames from robotd. Only robotd has motor I/O."""
import contextlib
import importlib.util
import json
import math
from pathlib import Path
import subprocess
import sys

from support_geometry import FlatGround, StepEstimate

directory = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("actor_math", directory / "local-actor-shadow.py")
a = importlib.util.module_from_spec(spec)
spec.loader.exec_module(a)


class Motion:
    def __init__(self, runners, geometry):
        self.runners = runners
        self.geometry = geometry
        self.reset()

    def reset(self):
        self.fall = a.FallTrigger()
        self.model = None
        self.dance_until = 0
        self.holding = False
        self.last_ns = None

    def step(self, frame):
        ts = frame["t_ns"]
        if frame["reset"]:
            self.reset()
        if self.last_ns is not None and not 0 < ts - self.last_ns <= 100_000_000:
            raise ValueError("discontinuous feedback")
        self.last_ns = ts
        q = a.without_mouth(frame["joints"])
        if frame["safety"]["limp"]:
            raise ValueError("unpowered")
        gate = self.fall.update(frame, True, frame["home_ready"])
        if gate == "timeout":
            raise ValueError("recovery timed out")
        if gate == "home":
            self.holding = True
        if gate in ("held", "settling", "home") or self.holding:
            self.model = None
            self.dance_until = 0
            return (a.HOME if self.holding else q), "hold"
        if gate in ("start", "recovering"):
            mode = a.RECOVERY
            self.dance_until = 0
        elif frame["dance"] in (1, 2):
            mode = (a.HIGH, a.LOW)[frame["dance"]-1]
            self.dance_until = ts + 7_600_000_000
        elif ts < self.dance_until and self.model in (a.HIGH, a.LOW):
            mode = self.model
        else:
            mode = a.WALK
        if self.model != mode:
            self.model = mode
            self.inputs = a.WalkInputs(frame)
            self.previous = [0.] * 14
            self.anchor = q
            self.support = StepEstimate(self.geometry) if mode == a.RECOVERY else None
        speed, steer = frame["drive"] if mode == a.WALK else (0., 0.)
        dt = (ts - self.inputs.time) * 1e-9
        obs, q = self.inputs.observation(frame, self.previous, max(-.4,min(1.2,speed)),
                                         max(-2.,min(2.,steer)), mode)
        elapsed = (ts - self.inputs.start_time) * 1e-9
        if self.support:
            height, steps = self.support.observation(frame, q, dt)
            obs.extend([max(-2.,min(2.,(height-.10)/.10)), min(1.,elapsed/8.), *steps])
        pipe = self.runners[mode]
        pipe.stdin.write(json.dumps(obs, allow_nan=False) + "\n")
        pipe.stdin.flush()
        action = json.loads(pipe.stdout.readline())
        if len(action) != 14 or not all(map(math.isfinite, action)):
            raise ValueError("invalid model output")
        if self.support:
            self.previous = [max(-3.,min(3.,v)) for v in action]
            target = [h+v for h,v in zip(a.HOME,self.previous)]
        else:
            target,self.previous = a.process_action(mode, action, q, obs[3:6], elapsed)
        blend = a.smootherstep(elapsed/.5)
        return [p+(v-p)*blend for p,v in zip(self.anchor,target)], mode


def main():
    geometry = FlatGround(directory / "duck-support-geometry.json")
    with contextlib.ExitStack() as stack:
        runners = {}
        for model, width in ((a.WALK,66),(a.HIGH,65),(a.LOW,61),(a.SIT,63),(a.RECOVERY,73)):
            pipe = subprocess.Popen([directory/"actor-stream", directory/model],
                                    stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
            stack.callback(pipe.wait)
            stack.callback(pipe.stdin.close)
            pipe.stdin.write(json.dumps([0.] * width) + "\n")
            pipe.stdin.flush()
            values = json.loads(pipe.stdout.readline())
            if len(values) != 14 or not all(map(math.isfinite, values)):
                raise RuntimeError(model)
            runners[model] = pipe
        motion = Motion(runners, geometry)
        print("ready", flush=True)
        for line in sys.stdin:
            frame = json.loads(line)
            try:
                target, label = motion.step(frame)
                result = dict(t_ns=frame["t_ns"], target=target, label=label)
            except (ValueError, RuntimeError, OSError) as error:
                motion.reset()
                result = dict(t_ns=frame["t_ns"], error=str(error))
            print(json.dumps(result, allow_nan=False), flush=True)


if __name__ == "__main__":
    main()
