"""Export the trained flat-floor model's joint frames and collision hulls."""
import json
import sys

import mujoco
import numpy as np
from scipy.spatial import ConvexHull
from scipy.spatial.transform import Rotation


def rotation(quat):
    return Rotation.from_quat(quat, scalar_first=True).as_matrix()


def export(xml):
    model = mujoco.MjModel.from_xml_path(xml)
    rows = []
    for i in range(1, model.nbody):
        jid = model.body_jntadr[i]
        if model.body_jntnum[i] != 1:
            raise ValueError(f"unexpected joint layout on {model.body(i).name}")
        row = dict(parent=int(model.body_parentid[i]), joint=model.joint(jid).name,
                   offset=model.body_pos[i].tolist(), rotation=rotation(model.body_quat[i]).tolist(),
                   axis=model.jnt_axis[jid].tolist(), points=[])
        if i > 1 and (np.any(model.jnt_pos[jid]) or model.jnt_type[jid] != mujoco.mjtJoint.mjJNT_HINGE):
            raise ValueError("expected an origin-centred hinge")
        for g in np.where(model.geom_bodyid == i)[0]:
            if not ((model.geom_contype[g] | model.geom_conaffinity[g]) & 1):
                continue
            if model.geom_type[g] != mujoco.mjtGeom.mjGEOM_MESH:
                raise ValueError("expected only meshes in the collision model")
            mid = model.geom_dataid[g]
            first = model.mesh_vertadr[mid]
            vertices = model.mesh_vert[first:first + model.mesh_vertnum[mid]]
            hull = vertices[ConvexHull(vertices).vertices]
            row["points"].extend((hull @ rotation(model.geom_quat[g]).T + model.geom_pos[g]).tolist())
        for site in ("left_foot", "right_foot"):
            sid = model.site(site).id
            if model.site_bodyid[sid] == i:
                row.update(foot=site, site=model.site_pos[sid].tolist())
        rows.append(row)
    return rows


if __name__ == "__main__":
    json.dump(export(sys.argv[1]), sys.stdout, separators=(",", ":"))
