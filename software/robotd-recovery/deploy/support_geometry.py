"""Flat-ground support estimates for unloaded recovery rehearsals."""
import json
import math

import numpy as np


def rotation(quat):
    w, x, y, z = np.asarray(quat) / np.linalg.norm(quat)
    return np.array([[1-2*(y*y+z*z), 2*(x*y-w*z), 2*(x*z+w*y)],
                     [2*(x*y+w*z), 1-2*(x*x+z*z), 2*(y*z-w*x)],
                     [2*(x*z-w*y), 2*(y*z+w*x), 1-2*(x*x+y*y)]])


class FlatGround:
    def __init__(self, path):
        with open(path) as stream:
            self.bodies = json.load(stream)
        for body in self.bodies:
            for k in ("offset", "rotation", "axis", "points", "site"):
                if k in body:
                    body[k] = np.asarray(body[k])
        self.joints = [b["joint"] for b in self.bodies[1:]]
        expected = ("left_hip_yaw left_hip_roll left_hip_pitch left_knee left_ankle "
                    "neck_pitch head_pitch head_yaw head_roll right_hip_yaw right_hip_roll "
                    "right_hip_pitch right_knee right_ankle").split()
        if self.joints != expected:
            raise ValueError("unexpected geometry joint order")

    def solve(self, pose, attitude, xy):
        rotations = [np.eye(3)]
        positions = [np.zeros(3)]
        lowest = math.inf
        feet = {}
        for i,b in enumerate(self.bodies):
            if i == 0:
                pos, rot = np.array([*xy, 0.]), rotation(attitude)
            else:
                pid = b["parent"]
                pos = positions[pid] + rotations[pid] @ b["offset"]
                angle = pose[i-1]
                joint = rotation([math.cos(angle/2), *(math.sin(angle/2)*b["axis"])])
                rot = rotations[pid] @ b["rotation"] @ joint
            positions.append(pos)
            rotations.append(rot)
            if len(b["points"]):
                heights = b["points"] @ rot[2] + pos[2]
                lowest = min(lowest, float(heights.min()))
                if "foot" in b:
                    vertex = b["points"][np.argmin(heights)]
                    feet[b["foot"]] = (pos + rot @ b["site"], float(heights.min()),
                                       pos, rot, vertex)
        return -lowest, feet


class StepEstimate:
    def __init__(self, geometry):
        self.geometry = geometry
        self.active = False
        self.lateral = np.zeros(2)
        self.anchors = np.zeros(2)
        self.slip = np.zeros(2)
        self.air = np.zeros(2)
        self.peak = np.zeros(2)
        self.support_slip = np.zeros(2)
        self.swing = np.zeros(2, dtype=bool)
        self.prior = None
        self.contact = np.zeros(2, dtype=bool)
        self.best = self.initial = self.credit = 0.

    def observation(self, frame, q, dt):
        height, feet = self.geometry.solve(q, frame["imu"]["quat"], frame["odom"]["position"][:2])
        entries = [feet[k] for k in ("left_foot","right_foot")]
        sites = np.asarray([r[0] for r in entries])
        sites[:,2] += height
        # Near-ground distance is observable only under the flat-floor support assumption.
        contact = np.asarray([r[1]+height <= .002 for r in entries])
        both = bool(contact.all())
        upright = -frame["safety"]["gravity"][2]
        start = not self.active and both and height >= .080 and upright >= .707107
        if start:
            axis = rotation(frame["imu"]["quat"])[:2,1]
            self.lateral = axis / np.linalg.norm(axis)
        relative = sites[0,:2] - sites[1,:2] - .08364*self.lateral
        error = float(np.linalg.norm(relative))
        if start:
            self.initial = self.best = error
            self.active = True
        slide = np.zeros(2)
        if self.prior is not None and self.active:
            for i, (_, _, pos, rot, vertex) in enumerate(entries):
                old_pos, old_rot = self.prior[i]
                travel = pos + rot @ vertex - (old_pos + old_rot @ vertex)
                if contact[i]:
                    slide[i] = np.linalg.norm(travel[:2])
        self.prior = [(r[2],r[3]) for r in entries]
        self.slip += slide
        single = ~contact & contact[::-1]
        lift_off = single & self.contact.all() & self.active
        self.swing |= lift_off
        self.support_slip = np.where(lift_off,0,self.support_slip) + slide[::-1]
        self.swing &= contact[::-1] & (upright >= .707107) & (height >= .080)
        self.air += dt * (single & self.swing)
        self.peak = np.maximum(self.peak,sites[:,2]-self.anchors)
        landed = (self.swing & both & (upright >= .906308) & (self.peak >= .008)
                  & (self.air >= .06-1e-6) & (self.support_slip <= .005))
        gain = self.best - error - self.support_slip
        self.credit += np.where(landed & (gain >= .006),gain,0).sum()
        if both and self.active:
            self.best = min(self.best,error)
        lift = np.clip((sites[:,2]-self.anchors)/.008,0,1) * ~contact
        tangent = np.array([self.lateral[1],-self.lateral[0]])
        state = [float(self.active),*contact.astype(float),*lift,
                 relative @ tangent/.08364,relative @ self.lateral/.08364,
                 *np.clip(self.slip/.020,0,2),min(1,self.credit/max(.006,.5*self.initial))]
        if both:
            self.anchors = sites[:,2].copy()
            self.air.fill(0)
            self.peak.fill(0)
        self.swing &= single
        self.contact = contact
        return height,state
