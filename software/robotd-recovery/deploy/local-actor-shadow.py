"""Evaluate local locomotion actors on limp robot.state or a saved capture."""
import argparse
import json
import math
import socket
import subprocess
from pathlib import Path


HOME = [0, -.0873, -.4579, -.0049, .4530, .3491, .3491, 0, 0,
        0, .0873, .4579, .0049, -.4530]
HIP_ROLL = (1, 10)
RIGHT_HIP = 11  # Actor order skips the mouth.
WALK = "fa4bfa-model_250.onnx"
HIGH = "0749de-model_199.onnx"
LOW = "be21f4-model_199.onnx"
SIT = "02578f-model_7199.onnx"
RECOVERY = "df945d-model_574.onnx"


class FallTrigger:
    """Evaluate a single recovery request per settled fall; stopping cancels it."""
    def __init__(self):
        self.settled_since = None
        self.started = None
        self.latched = False

    def update(self, frame, enabled, home_ready=False):
        now = frame["t_ns"] * 1e-9
        if not enabled or frame["safety"]["limp"]:
            self.settled_since = self.started = None
            self.latched = False
            return "disabled"
        if self.started is not None:
            if home_ready or now - self.started >= 8:
                self.started = None
                return "home" if home_ready else "timeout"
            return "recovering"
        if not frame["safety"]["fallen"]:
            self.settled_since = None
            if home_ready:
                self.latched = False
            return "armed"
        if self.latched:
            return "held"
        if math.hypot(*frame["imu"]["gyro"]) > .20:
            self.settled_since = None
            return "settling"
        if self.settled_since is None:
            self.settled_since = now
        if now - self.settled_since < .30:
            return "settling"
        self.started = now
        self.latched = True
        return "start"


def without_mouth(values):
    if len(values) != 15:
        raise ValueError("expected all 15 joint values from robotd")
    return values[:9] + values[10:]


def advance(current, target, limit):
    return current + max(-limit, min(limit, target - current))


class WalkInputs:
    def __init__(self, first):
        self.time = first["t_ns"]
        self.position = first["odom"]["position"][:2]
        self.origin = self.position.copy()
        self.heading = first["odom"]["yaw"]
        self.velocity = without_mouth(first["velocities"])
        self.speed = self.steer = 0.0
        self.start_time = self.time
        self.start_xy = self.position.copy()

    def observation(self, state, previous, speed_target, steer_target, model=WALK):
        ts = state["t_ns"]
        dt = (ts - self.time) * 1e-9
        if dt < 0 or dt > 0.1:
            raise ValueError("discontinuous robot timestamps")
        x, y = state["odom"]["position"][:2]
        vx = (x - self.position[0]) / dt if dt else 0
        vy = (y - self.position[1]) / dt if dt else 0
        half = 0.5 * self.steer * dt / (1 + (self.speed / .9) ** 2)
        distance = self.speed * dt * (math.sin(half) / half if half else 1)
        self.origin[0] += distance * math.cos(self.heading + half)
        self.origin[1] += distance * math.sin(self.heading + half)
        self.heading += 2 * half
        c, s = math.cos(self.heading), math.sin(self.heading)
        dx, dy = x - self.origin[0], y - self.origin[1]
        if self.steer:
            along = c * dx + s * dy
            self.origin[0] += c * along
            self.origin[1] += s * along
        error = state["odom"]["yaw"] - self.heading
        path = [math.sin(error), math.cos(error), (-s * dx + c * dy) / .1,
                (-s * vx + c * vy) / .2, (c * vx + s * vy) / .2]
        self.speed = advance(self.speed, speed_target, .4 * dt)
        self.steer = advance(self.steer, steer_target if speed_target else 0, dt)
        if self.speed == 0:
            self.steer = 0
        q = without_mouth(state["joints"])
        relative = [a - b for a, b in zip(q, HOME)]
        obs = state["imu"]["gyro"] + state["safety"]["gravity"] + relative + self.velocity + previous
        if model == WALK:
            obs += [self.speed, 0, self.steer] + [0] * 10 + path
        elif model == HIGH:
            elapsed = (ts - self.start_time) * 1e-9
            neck, rate = neck_reference(elapsed)
            head_cmd = [math.radians(65), neck + math.radians(86), 0, rate]
            yaw = state["odom"]["yaw"]
            c, s = math.cos(yaw), math.sin(yaw)
            dx, dy = x - self.start_xy[0], y - self.start_xy[1]
            obs += ([0] * 3 + [v * .01 for v in head_cmd] + [0] * 6 +
                    [(c*dx+s*dy)*60, (-s*dx+c*dy)*60, (c*vx+s*vy)/.2, (-s*vx+c*vy)/.2])
        else:
            obs += [0] * 13
        self.velocity = without_mouth(state["velocities"])
        self.position, self.time = [x, y], ts
        if len(obs) != {WALK: 66, HIGH: 65, LOW: 61, SIT: 61, RECOVERY: 61}[model] or not all(map(math.isfinite, obs)):
            raise ValueError("invalid actor observation")
        return obs, q


def smootherstep(phase):
    t = max(0, min(1, phase))
    return t**3 * (10 - 15*t + 6*t*t)


def neck_reference(elapsed):
    phase = min(1, elapsed / 2)
    change = math.radians(-36) - HOME[5]
    return (HOME[5] + change*smootherstep(phase),
            change*15*phase**2*(1-phase)**2)


def leg_pose(hip, knee, ankle, flat_roll):
    pose = HOME.copy()
    for start, sign in ((0, 1), (9, -1)):
        pose[start+2:start+5] = [hip*sign, knee*sign, ankle*sign]
        if flat_roll:
            pose[start+1] = 0
    return pose


class SitStand:
    def __init__(self):
        self.sit = leg_pose(-.3, 1.5, 1.55, True)
        self.crouch = leg_pose(-.4, 1.2, 1.5, True)
        self.transfer = leg_pose(-.4, 1.5, 1.55, False)
        self.goal = False
        self.phase = 1.
        self.pitch_zero = None
        self.pitch_start = 0.
        self.change_time = None
        self.last = self.start = HOME.copy()

    def targets(self, action, goal, now, obs):
        pitch = math.atan2(obs[3], -obs[5])
        if self.pitch_zero is None:
            self.pitch_zero = pitch
        pitch -= self.pitch_zero
        if goal != self.goal:
            self.goal = goal
            self.start = self.last.copy()
            self.change_time = now
            self.pitch_start = pitch
        age = 5 + now if self.change_time is None else now - self.change_time
        if goal:
            u = smootherstep((age-1)/2)
            v = smootherstep(age-3)
            fade = 1 - smootherstep(age/.5)
            ref = [h + u*(c-h) + v*(s-c) + fade*(p-h)
                   for h,c,s,p in zip(HOME,self.crouch,self.sit,self.start)]
            pitch_feedback = max(-1,min(1,2*(pitch+.1)+.2*obs[1])) * v
            self.phase = smootherstep((age-1)/3.5)
            scales = [self.phase*(.015 if j in (4,13) else .05) for j in range(14)]
        else:
            u = smootherstep((age-.5)/1.5)
            v = smootherstep((age-2)/3)
            ref = [p + u*(t-p) + v*(h-t) for p,t,h in zip(self.start,self.transfer,HOME)]
            desired = self.pitch_start*(1-u) + .26*u*(1-v)
            pitch_feedback = max(-.6,min(.6,3*(pitch-desired)+.4*obs[1]))
            if self.change_time is None:
                pitch_feedback = max(-.12,min(.12,pitch+.1*obs[1])) * smootherstep(now-1)
            self.phase = .5*(u+v)
            gain = u*(1-.65*smootherstep(age-4))*smootherstep(now/.5)
            scales = [.1*gain]*14
        ref[2] += pitch_feedback
        ref[11] -= pitch_feedback
        self.last = [r + s*max(-1,min(1,a)) for r,s,a in zip(ref,scales,action)]
        return self.last


def process_action(model, action, q, gravity, elapsed):
    target = [a + b for a, b in zip(action, HOME)]
    if model == WALK:
        for j in HIP_ROLL:
            target[j] = max(-.383972, min(.383972, target[j]))
    if model == HIGH:
        # head_camera site +X in the trunk frame from the training model's
        # four hinge frames. The last (roll) joint rotates about the sightline.
        pitch, yaw = q[5] - q[6], q[7]
        direction = [math.cos(pitch)*math.cos(yaw), math.sin(yaw), math.sin(pitch)*math.cos(yaw)]
        up = -sum(a*b for a, b in zip(direction, gravity)) / math.sqrt(sum(v*v for v in gravity))
        elevation = math.asin(max(-1, min(1, up)))
        blend = smootherstep(elapsed / .5)
        target = [b + a*blend for a, b in zip(action, HOME)]
        target[5] = neck_reference(elapsed)[0]
        target[6] = max(-math.radians(80), min(math.radians(80), q[6] + 4*elevation))
        target[7] = 0
        # The march observations contain the corrected action (relative to HOME).
        return target, [a-b for a, b in zip(target, HOME)]
    return target, action


def frames(count):
    with socket.socket(socket.AF_UNIX) as sock:
        sock.settimeout(3)
        sock.connect("/run/robotd.sock")
        sock.sendall(b'{"jsonrpc":"2.0","id":1,"method":"robot.subscribe","params":{"hz":50}}\n')
        with sock.makefile() as stream:
            if not json.loads(stream.readline())["result"]["accepted"]:
                raise RuntimeError("robotd rejected subscription")
            last = None
            for _ in range(count):
                msg = json.loads(stream.readline())
                frame = msg["params"]
                if msg["method"] != "robot.state" or frame["safety"]["limp"] is not True:
                    raise RuntimeError("expected limp robot.state")
                if last is not None and frame["t_ns"] <= last:
                    raise RuntimeError("non-increasing robot time")
                last = frame["t_ns"]
                yield frame


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("--frames", type=int, default=100)
    parser.add_argument("--speed", type=float, default=0)
    parser.add_argument("--steer", type=float, default=0)
    parser.add_argument("--replay", type=Path, help="recorded limp robot.state params, JSON lines")
    parser.add_argument("--sit-at", type=float, default=1.0, help="seconds into the sit/stand rehearsal")
    parser.add_argument("--stand-at", type=float, default=10.5)
    args = parser.parse_args()
    model = args.model.name
    if model not in (HIGH, LOW, WALK, SIT, RECOVERY):
        parser.error("unsupported actor")
    if model != WALK and (args.speed or args.steer):
        parser.error("march actors have no driving command")
    if args.frames < 1 or not -.4 <= args.speed <= 1.2 or not -2 <= args.steer <= 2:
        parser.error("invalid sample count or simulated command")
    if model == SIT and not 0 <= args.sit_at < args.stand_at:
        parser.error("expected 0 <= sit-at < stand-at")
    runner = Path(__file__).resolve().with_name("actor-stream")
    with subprocess.Popen([str(runner), str(args.model)], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, text=True) as actor:
        previous = [0] * 14
        inputs = None
        sit = SitStand() if model == SIT else None
        support = None
        trigger = FallTrigger()
        if model == RECOVERY:
            from support_geometry import FlatGround, StepEstimate
            support = StepEstimate(FlatGround(args.model.with_name("duck-support-geometry.json")))
        replay = args.replay.open() if args.replay else None
        try:
            source = map(json.loads, replay) if replay else frames(args.frames)
            for index, state in enumerate(source):
                if index >= args.frames:
                    break
                if state["safety"]["limp"] is not True:
                    raise RuntimeError("expected a limp capture")
                if inputs is None:
                    inputs = WalkInputs(state)
                dt = (state["t_ns"] - inputs.time) * 1e-9
                obs, q = inputs.observation(state, previous, args.speed, args.steer, model)
                elapsed = (state["t_ns"] - inputs.start_time) * 1e-9
                if sit is not None:
                    goal = args.sit_at <= elapsed < args.stand_at
                    obs.extend([int(goal), sit.phase])
                if support is not None:
                    if elapsed >= 8:
                        break
                    height, steps = support.observation(state, q, dt)
                    obs.extend([max(-2,min(2,(height-.10)/.10)),elapsed/8,*steps])
                actor.stdin.write(json.dumps(obs, allow_nan=False) + "\n")
                actor.stdin.flush()
                action = json.loads(actor.stdout.readline())
                if sit is not None:
                    target = sit.targets(action, goal, elapsed, obs)
                    previous = action
                elif support is not None:
                    previous = [max(-3,min(3,a)) for a in action]
                    target = [h+a for h,a in zip(HOME,previous)]
                else:
                    target, previous = process_action(model, action, q, obs[3:6], elapsed)
                print(json.dumps(dict(t_ns=state["t_ns"], fallen=state["safety"]["fallen"],
                                      recovery_gate=trigger.update(state, enabled=False),
                                      limp=True, q=q, obs=obs, action=action, target=target,
                                      hip_delta=target[RIGHT_HIP] - q[RIGHT_HIP])))
        finally:
            actor.stdin.close()
            if replay:
                replay.close()
        if actor.wait():
            raise RuntimeError("actor exited with failure")


if __name__ == "__main__":
    main()
