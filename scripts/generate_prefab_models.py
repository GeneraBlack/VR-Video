#!/usr/bin/env python3
"""
Deterministic Blender 5.3 Headless 3D Hardware Model Generator for VR-Video v2.5.0.

Generates 23 Quest-safe, beveled, watertight, UV-mapped .fbx hardware models
(15 core display/rig models + 8 pro club lightshow fixtures) under
packages/com.vrvideo.player/Runtime/Prefabs/Models/ using exact Unity
coordinate conventions (+X Right, +Y Up, -Z Front toward viewer, +Z Rear).

Usage:
  blender --background --python scripts/generate_prefab_models.py -- \
      --out packages/com.vrvideo.player/Runtime/Prefabs/Models \
      [--manifest path/to/manifest.json] \
      [--render-sheet path/to/v230_blender_models_sheet.png]

Coordinate Math Proof (Blender 5.3 -> FBX -> Unity):
  Blender space: Right-Handed (+X right, +Y back/north, +Z up).
  FBX export: axis_forward='-Z', axis_up='Y', bake_space_transform=True,
              apply_unit_scale=True, apply_scale_options='FBX_SCALE_ALL'.
  1. Blender axis_conversion(to_forward='-Z', to_up='Y') = Rx_RH(-90 deg):
       (x_fbx, y_fbx, z_fbx) = (+bx, +bz, -by), GlobalSettings = MayaYUp (+X,+Y,+Z),
       Lcl Rotation = (0, 0, 0), UnitScaleFactor = 100.0 (1 FBX unit = 1m).
  2. Unity FBX Importer converts MayaYUp RH -> Unity LH by negating X:
       (ux, uy, uz) = (-x_fbx, +y_fbx, +z_fbx) = (-bx, +bz, -by).
  3. Exact inverse used by UnityMeshBuilder (Unity -> Blender):
       u2b(ux, uy, uz) = (-ux, -uz, +uy).
     So in Unity at Quaternion.identity (zero -90 X node rotation):
       - Front of every model faces Unity -Z (normal = (0, 0, -1))
       - Rear of every model faces Unity +Z
       - Up is Unity +Y (floor-standing models have min_y == 0.000)
       - Wall-mount models have rear wall contact cleanly at max_z == 0.000
       - Unity Euler(+rx, 0, 0) tilts a -Z face upward toward +Y with normal
         (0, +sin(rx), -cos(rx)) — exact match for VRVideoSetupWindow.cs!
"""

import argparse
import json
import math
import os
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector


# ==============================================================================
# 9 Standardized Material Slots (exact 1:1 names for Unity PBR .mat mapping)
# ==============================================================================
MATERIAL_SPECS = {
    "VRV_Mat_AnodizedDark": {
        "base_color": (0.048, 0.056, 0.074, 1.0),
        "metallic": 0.78,
        "roughness": 0.30,
        "emission": None,
        "emission_strength": 0.0,
    },
    "VRV_Mat_BrushedTitanium": {
        "base_color": (0.46, 0.50, 0.56, 1.0),
        "metallic": 0.90,
        "roughness": 0.24,
        "emission": None,
        "emission_strength": 0.0,
    },
    "VRV_Mat_MatteChassis": {
        "base_color": (0.085, 0.095, 0.120, 1.0),
        "metallic": 0.14,
        "roughness": 0.58,
        "emission": None,
        "emission_strength": 0.0,
    },
    "VRV_Mat_AcousticGrille": {
        "base_color": (0.028, 0.032, 0.040, 1.0),
        "metallic": 0.28,
        "roughness": 0.78,
        "emission": None,
        "emission_strength": 0.0,
    },
    "VRV_Mat_WalnutWood": {
        "base_color": (0.24, 0.115, 0.055, 1.0),
        "metallic": 0.0,
        "roughness": 0.44,
        "emission": None,
        "emission_strength": 0.0,
    },
    "VRV_Mat_SatinBrass": {
        "base_color": (0.68, 0.50, 0.20, 1.0),
        "metallic": 0.90,
        "roughness": 0.28,
        "emission": None,
        "emission_strength": 0.0,
    },
    "VRV_Mat_DarkGlass": {
        "base_color": (0.018, 0.025, 0.040, 1.0),
        "metallic": 0.18,
        "roughness": 0.06,
        "emission": None,
        "emission_strength": 0.0,
    },
    "VRV_Mat_EmissiveCyan": {
        "base_color": (0.08, 0.84, 1.0, 1.0),
        "metallic": 0.0,
        "roughness": 0.15,
        "emission": (0.08, 0.86, 1.0, 1.0),
        "emission_strength": 4.2,
    },
    "VRV_Mat_EmissiveMagenta": {
        "base_color": (0.96, 0.12, 0.66, 1.0),
        "metallic": 0.0,
        "roughness": 0.15,
        "emission": (0.98, 0.14, 0.68, 1.0),
        "emission_strength": 4.2,
    },
}


# ==============================================================================
# Unity Left-Handed <-> Blender Right-Handed Coordinate Helpers
# ==============================================================================
def u2b(ux: float, uy: float, uz: float) -> Vector:
    """Convert Unity (ux, uy, uz) to Blender (bx, by, bz) for bake_space_transform FBX."""
    return Vector((-ux, -uz, uy))


def b2u(v: Vector) -> Vector:
    """Convert Blender world (bx, by, bz) back to Unity (ux, uy, uz)."""
    return Vector((-v.x, v.z, -v.y))


def unity_rotate_point(pt: tuple, rot_deg: tuple) -> tuple:
    """Apply Unity left-handed Euler rotation (rx, ry, rz) in degrees (order Z, X, Y)."""
    x, y, z = pt
    rx, ry, rz = (math.radians(a) for a in rot_deg)
    if rz != 0.0:
        cz, sz = math.cos(rz), math.sin(rz)
        x, y = x * cz - y * sz, x * sz + y * cz
    if rx != 0.0:
        cx, sx = math.cos(rx), math.sin(rx)
        y, z = y * cx - z * sx, y * sx + z * cx
    if ry != 0.0:
        cy, sy = math.cos(ry), math.sin(ry)
        x, z = x * cy + z * sy, -x * sy + z * cy
    return (x, y, z)


def unity_xform(local_pt: tuple, center: tuple, rot_deg: tuple = (0.0, 0.0, 0.0)) -> Vector:
    """Transform a local Unity point by (rot_deg, center) and convert to Blender Vector."""
    rx, ry, rz = unity_rotate_point(local_pt, rot_deg)
    return u2b(rx + center[0], ry + center[1], rz + center[2])


def rounded_rect_2d(w: float, h: float, r: float, corner_segs: int = 5) -> list:
    """Return CCW 2D polygon points [(x, y), ...] for a rounded rectangle centered at (0, 0)."""
    r = min(r, w * 0.48, h * 0.48)
    hx = w * 0.5 - r
    hy = h * 0.5 - r
    pts = []
    corners = [
        (hx, hy, 0.0, math.pi * 0.5),
        (-hx, hy, math.pi * 0.5, math.pi),
        (-hx, -hy, math.pi, math.pi * 1.5),
        (hx, -hy, math.pi * 1.5, math.pi * 2.0),
    ]
    for cx, cy, a0, a1 in corners:
        for i in range(corner_segs + 1):
            t = i / corner_segs
            a = a0 + (a1 - a0) * t
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    # Remove consecutive duplicates if hx or hy == 0
    cleaned = []
    for p in pts:
        if not cleaned or (abs(p[0] - cleaned[-1][0]) > 1e-6 or abs(p[1] - cleaned[-1][1]) > 1e-6):
            cleaned.append(p)
    if len(cleaned) > 1 and abs(cleaned[0][0] - cleaned[-1][0]) < 1e-6 and abs(cleaned[0][1] - cleaned[-1][1]) < 1e-6:
        cleaned.pop()
    return cleaned


def chamfer_rect_2d(w: float, h: float, c: float) -> list:
    """Return CCW 2D octagon points for a chamfered rectangle centered at (0, 0)."""
    c = min(c, w * 0.45, h * 0.45)
    hw, hh = w * 0.5, h * 0.5
    return [
        (hw - c, -hh),
        (hw, -hh + c),
        (hw, hh - c),
        (hw - c, hh),
        (-hw + c, hh),
        (-hw, hh - c),
        (-hw, -hh + c),
        (-hw + c, -hh),
    ]


# ==============================================================================
# Reusable Watertight Architectural BMesh Builder (Unity Space)
# ==============================================================================
class UnityMeshBuilder:
    """Builds 100% manifold, beveled, UV-mapped, material-assigned meshes in Unity space."""

    def __init__(self, name: str):
        self.name = name
        self.bm = bmesh.new()
        self.material_names = []
        self._mat_map = {}
        self.use_weighted_normals = True

    def mat_idx(self, mat_name: str) -> int:
        if mat_name not in MATERIAL_SPECS:
            raise ValueError(f"Unknown material slot name: {mat_name}")
        if mat_name not in self._mat_map:
            self._mat_map[mat_name] = len(self.material_names)
            self.material_names.append(mat_name)
        return self._mat_map[mat_name]

    def _merge_sub(
        self,
        sub: bmesh.types.BMesh,
        mat_name: str,
        smooth: bool = True,
        sharp_deg: float = 40.0,
        preserve_uvs: bool = False,
        explicit_edge_smooth: dict = None,
    ):
        """Fix winding on closed sub-mesh, mark sharp edges, assign material, merge into self.bm."""
        bmesh.ops.recalc_face_normals(sub, faces=list(sub.faces))
        # Triangulate any >4-gon so final mesh has strictly 0 ngons
        ngons = [f for f in sub.faces if len(f.verts) > 4]
        if ngons:
            bmesh.ops.triangulate(sub, faces=ngons, quad_method="BEAUTY", ngon_method="BEAUTY")
            bmesh.ops.recalc_face_normals(sub, faces=list(sub.faces))

        mi = self.mat_idx(mat_name)
        sharp_rad = math.radians(sharp_deg)
        for f in sub.faces:
            f.material_index = mi
            f.smooth = smooth
        sub.verts.index_update()
        for e in sub.edges:
            ek = (min(e.verts[0].index, e.verts[1].index), max(e.verts[0].index, e.verts[1].index))
            if explicit_edge_smooth is not None and ek in explicit_edge_smooth:
                e.smooth = explicit_edge_smooth[ek]
            elif len(e.link_faces) == 2:
                ang = e.link_faces[0].normal.angle(e.link_faces[1].normal)
                e.smooth = smooth and (ang < sharp_rad)
            else:
                e.smooth = False

        # Copy sub vertices and faces into self.bm
        vmap = {}
        for v in sub.verts:
            vmap[v.index] = self.bm.verts.new(v.co)
        self.bm.verts.ensure_lookup_table()

        edge_smooth_map = {}
        for e in sub.edges:
            k = (min(e.verts[0].index, e.verts[1].index), max(e.verts[0].index, e.verts[1].index))
            edge_smooth_map[k] = e.smooth

        sub_uv = sub.loops.layers.uv.active if preserve_uvs else None
        dst_uv = self.bm.loops.layers.uv.verify() if preserve_uvs and sub_uv is not None else None
        custom_uv_layer = None
        if preserve_uvs and sub_uv is not None:
            custom_uv_layer = self.bm.faces.layers.int.get("vrv_custom_uv")
            if custom_uv_layer is None:
                custom_uv_layer = self.bm.faces.layers.int.new("vrv_custom_uv")

        for f in sub.faces:
            src_loops = list(f.loops)
            nf = self.bm.faces.new([vmap[l.vert.index] for l in src_loops])
            nf.material_index = f.material_index
            nf.smooth = f.smooth
            if dst_uv is not None:
                for sl, dl in zip(src_loops, nf.loops):
                    dl[dst_uv].uv = sl[sub_uv].uv
                nf[custom_uv_layer] = 1

        self.bm.edges.ensure_lookup_table()
        # Apply sharp edge flags on newly added faces
        sub.verts.ensure_lookup_table()
        inv_map = {nv: idx for idx, nv in vmap.items()}
        for e in self.bm.edges:
            a = inv_map.get(e.verts[0])
            b = inv_map.get(e.verts[1])
            if a is not None and b is not None:
                k = (min(a, b), max(a, b))
                if k in edge_smooth_map:
                    e.smooth = edge_smooth_map[k]

        sub.free()

    def add_beveled_box(
        self,
        center: tuple,
        size: tuple,
        mat: str,
        bevel: float = 0.008,
        segments: int = 2,
        rot: tuple = (0.0, 0.0, 0.0),
        taper_top: tuple = (1.0, 1.0),
        taper_bot: tuple = (1.0, 1.0),
        rake_top_z: float = 0.0,
        sharp_deg: float = 42.0,
    ):
        """Add a closed beveled box (optionally tapered/raked) in Unity coordinates."""
        sx, sy, sz = size
        hx, hy, hz = sx * 0.5, sy * 0.5, sz * 0.5
        tx, tz = taper_top
        bx, bz = taper_bot

        sub = bmesh.new()
        local_pts = [
            (-hx * bx, -hy, -hz * bz),
            (hx * bx, -hy, -hz * bz),
            (hx * bx, -hy, hz * bz),
            (-hx * bx, -hy, hz * bz),
            (-hx * tx, hy, -hz * tz + rake_top_z),
            (hx * tx, hy, -hz * tz + rake_top_z),
            (hx * tx, hy, hz * tz + rake_top_z),
            (-hx * tx, hy, hz * tz + rake_top_z),
        ]
        verts = [sub.verts.new(unity_xform(p, center, rot)) for p in local_pts]
        faces_idx = [
            (0, 1, 2, 3),  # bottom
            (7, 6, 5, 4),  # top
            (0, 4, 5, 1),  # front (-Z)
            (2, 6, 7, 3),  # rear (+Z)
            (1, 5, 6, 2),  # right (+X)
            (3, 7, 4, 0),  # left (-X)
        ]
        for fi in faces_idx:
            sub.faces.new([verts[i] for i in fi])
        bmesh.ops.recalc_face_normals(sub, faces=list(sub.faces))

        if bevel > 1e-5 and segments >= 1:
            max_bev = min(sx * min(tx, bx), sy, sz * min(tz, bz)) * 0.42
            actual_bev = min(bevel, max_bev)
            if actual_bev > 1e-5:
                bmesh.ops.bevel(
                    sub,
                    geom=list(sub.edges),
                    offset=actual_bev,
                    segments=segments,
                    affect="EDGES",
                    profile=0.5,
                    clamp_overlap=True,
                )

        self._merge_sub(sub, mat, smooth=True, sharp_deg=sharp_deg)

    def add_prism_extrude(
        self,
        profile_2d: list,
        depth: float,
        center: tuple,
        mat: str,
        axis: str = "Z",
        bevel: float = 0.0,
        segments: int = 2,
        bevel_cap_only: bool = False,
        rot: tuple = (0.0, 0.0, 0.0),
        sharp_deg: float = 38.0,
    ):
        """
        Extrude a 2D polygon along Unity axis ('X', 'Y', or 'Z').
        Profile axes mapping in local Unity space:
          axis='Z': profile (u, v) -> local (u, v, ±depth/2)
          axis='X': profile (u, v) -> local (±depth/2, v, u)  [u=Z, v=Y]
          axis='Y': profile (u, v) -> local (u, ±depth/2, v)  [u=X, v=Z]
        """
        n = len(profile_2d)
        assert n >= 3
        hd = depth * 0.5

        def to_local(u, v, d):
            if axis == "Z":
                return (u, v, d)
            elif axis == "X":
                return (d, v, u)
            elif axis == "Y":
                return (u, d, v)
            raise ValueError(f"Invalid axis: {axis}")

        sub = bmesh.new()
        v_neg = [sub.verts.new(unity_xform(to_local(u, v, -hd), center, rot)) for u, v in profile_2d]
        v_pos = [sub.verts.new(unity_xform(to_local(u, v, +hd), center, rot)) for u, v in profile_2d]

        f_neg = sub.faces.new(list(reversed(v_neg)))
        f_pos = sub.faces.new(v_pos)
        for i in range(n):
            j = (i + 1) % n
            sub.faces.new((v_neg[i], v_neg[j], v_pos[j], v_pos[i]))

        bmesh.ops.recalc_face_normals(sub, faces=list(sub.faces))

        if bevel > 1e-5 and segments >= 1:
            if bevel_cap_only:
                cap_edges = list(set(list(f_neg.edges) + list(f_pos.edges)))
                geom = cap_edges
            else:
                geom = list(sub.edges)
            bmesh.ops.bevel(
                sub,
                geom=geom,
                offset=min(bevel, depth * 0.42),
                segments=segments,
                affect="EDGES",
                profile=0.5,
                clamp_overlap=True,
            )

        self._merge_sub(sub, mat, smooth=True, sharp_deg=sharp_deg)

    def add_hollow_frame(
        self,
        inner_w: float,
        inner_h: float,
        border_w: float,
        border_h: float,
        depth: float,
        center: tuple,
        mat: str,
        bevel: float = 0.008,
        segments: int = 2,
        rot: tuple = (0.0, 0.0, 0.0),
        front_inset_w: float = 0.0,
        front_inset_h: float = 0.0,
        rear_expand_w: float = 0.0,
        rear_expand_h: float = 0.0,
        sharp_deg: float = 42.0,
    ):
        """
        Build a single watertight mitered rectangular frame (genus-1 solid, 0 internal seams)
        centered at `center` in Unity space, opening along Z.
        front (-Z) inner opening can be shifted via front_inset_w/h (stepped proscenium slope!).
        """
        iw_b = inner_w * 0.5
        ih_b = inner_h * 0.5
        iw_f = iw_b + front_inset_w
        ih_f = ih_b + front_inset_h
        ow_f = iw_b + border_w
        oh_f = ih_b + border_h
        ow_b = ow_f + rear_expand_w
        oh_b = oh_f + rear_expand_h
        hd = depth * 0.5

        sub = bmesh.new()
        # 4 corners CCW in XY: (-,-), (+,-), (+,+), (-,+)
        signs = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
        o_f = [sub.verts.new(unity_xform((sx * ow_f, sy * oh_f, -hd), center, rot)) for sx, sy in signs]
        i_f = [sub.verts.new(unity_xform((sx * iw_f, sy * ih_f, -hd), center, rot)) for sx, sy in signs]
        o_b = [sub.verts.new(unity_xform((sx * ow_b, sy * oh_b, +hd), center, rot)) for sx, sy in signs]
        i_b = [sub.verts.new(unity_xform((sx * iw_b, sy * ih_b, +hd), center, rot)) for sx, sy in signs]

        for k in range(4):
            kn = (k + 1) % 4
            # Front bezel strip (-Z)
            sub.faces.new((o_f[k], o_f[kn], i_f[kn], i_f[k]))
            # Back strip (+Z)
            sub.faces.new((i_b[k], i_b[kn], o_b[kn], o_b[k]))
            # Outer perimeter side
            sub.faces.new((o_b[k], o_b[kn], o_f[kn], o_f[k]))
            # Inner aperture wall
            sub.faces.new((i_f[k], i_f[kn], i_b[kn], i_b[k]))

        bmesh.ops.recalc_face_normals(sub, faces=list(sub.faces))

        if bevel > 1e-5 and segments >= 1:
            # Bevel perimeter and front/rear edges (skip diagonal miter edges inside flat faces)
            target_edges = []
            for e in sub.edges:
                if len(e.link_faces) == 2:
                    if e.link_faces[0].normal.angle(e.link_faces[1].normal) > math.radians(15.0):
                        target_edges.append(e)
            if target_edges:
                bmesh.ops.bevel(
                    sub,
                    geom=target_edges,
                    offset=min(bevel, border_w * 0.35, border_h * 0.35, depth * 0.42),
                    segments=segments,
                    affect="EDGES",
                    profile=0.5,
                    clamp_overlap=True,
                )

        self._merge_sub(sub, mat, smooth=True, sharp_deg=sharp_deg)

    def add_lathe(
        self,
        profile_ra: list,
        center: tuple,
        mat: str,
        segs: int = 24,
        axis: str = "Y",
        rot: tuple = (0.0, 0.0, 0.0),
        close_loop: bool = False,
        sharp_deg: float = 42.0,
    ):
        """
        Revolve a 2D (radius, axis_coord) profile around Unity axis ('X', 'Y', or 'Z').
        If profile starts/ends at radius == 0, pole vertex is welded cleanly (watertight).
        If profile starts/ends at radius > 0 and close_loop=False, adds a clean cap polygon.
        If close_loop=True, connects last ring back to first ring (torus/ring solid).
        """
        sub = bmesh.new()
        rings = []
        pole_flags = []

        def pt_on_ring(r, a, theta):
            c, s = math.cos(theta), math.sin(theta)
            if axis == "Y":
                loc = (r * c, a, r * s)
            elif axis == "Z":
                loc = (r * c, r * s, a)
            elif axis == "X":
                loc = (a, r * c, r * s)
            else:
                raise ValueError(axis)
            return unity_xform(loc, center, rot)

        for r, a in profile_ra:
            if r <= 1e-6 and not close_loop:
                v = sub.verts.new(pt_on_ring(0.0, a, 0.0))
                rings.append([v])
                pole_flags.append(True)
            else:
                ring = []
                for i in range(segs):
                    theta = (2.0 * math.pi * i) / segs
                    ring.append(sub.verts.new(pt_on_ring(max(r, 1e-5), a, theta)))
                rings.append(ring)
                pole_flags.append(False)

        m = len(rings)
        ring_pairs = [(i, i + 1) for i in range(m - 1)]
        if close_loop:
            ring_pairs.append((m - 1, 0))

        for i0, i1 in ring_pairs:
            p0, p1 = pole_flags[i0], pole_flags[i1]
            r0, r1 = rings[i0], rings[i1]
            if p0 and p1:
                continue
            elif p0 and not p1:
                pole = r0[0]
                for k in range(segs):
                    kn = (k + 1) % segs
                    sub.faces.new((pole, r1[k], r1[kn]))
            elif not p0 and p1:
                pole = r1[0]
                for k in range(segs):
                    kn = (k + 1) % segs
                    sub.faces.new((r0[k], r0[kn], pole))
            else:
                for k in range(segs):
                    kn = (k + 1) % segs
                    sub.faces.new((r0[k], r0[kn], r1[kn], r1[k]))

        if not close_loop:
            if not pole_flags[0]:
                sub.faces.new(list(reversed(rings[0])))
            if not pole_flags[-1]:
                sub.faces.new(rings[-1])

        self._merge_sub(sub, mat, smooth=True, sharp_deg=sharp_deg)

    def add_tube(
        self,
        p0: tuple,
        p1: tuple,
        radius: float,
        mat: str,
        segs: int = 6,
        cap: bool = True,
        sharp_deg: float = 45.0,
    ):
        """Connect two Unity 3D points p0 -> p1 with a closed cylindrical tube."""
        v0 = u2b(*p0)
        v1 = u2b(*p1)
        delta = v1 - v0
        length = delta.length
        if length < 1e-6:
            return
        d = delta.normalized()
        up = Vector((0.0, 0.0, 1.0)) if abs(d.z) < 0.9 else Vector((1.0, 0.0, 0.0))
        u_ax = d.cross(up).normalized()
        v_ax = d.cross(u_ax).normalized()

        sub = bmesh.new()
        r0 = []
        r1 = []
        for i in range(segs):
            th = (2.0 * math.pi * i) / segs
            off = (u_ax * math.cos(th) + v_ax * math.sin(th)) * radius
            r0.append(sub.verts.new(v0 + off))
            r1.append(sub.verts.new(v1 + off))

        for i in range(segs):
            j = (i + 1) % segs
            sub.faces.new((r0[i], r0[j], r1[j], r1[i]))
        if cap:
            sub.faces.new(list(reversed(r0)))
            sub.faces.new(r1)

        self._merge_sub(sub, mat, smooth=True, sharp_deg=sharp_deg)

    def add_horizontal_frame(
        self,
        inner_w: float,
        inner_d: float,
        outer_w_bot: float,
        outer_d_bot: float,
        outer_w_top: float,
        outer_d_top: float,
        y_bot: float,
        y_top: float,
        center_xz: tuple,
        mat: str,
        bevel: float = 0.004,
        segments: int = 2,
        sharp_deg: float = 42.0,
    ):
        """
        Build a single watertight mitered horizontal rectangular frame (genus-1 solid in XZ,
        extending vertically from y_bot to y_top) with optional chamfered outer ramp slope.
        """
        cx, cz = center_xz
        iw, id_ = inner_w * 0.5, inner_d * 0.5
        owb, odb = outer_w_bot * 0.5, outer_d_bot * 0.5
        owt, odt = outer_w_top * 0.5, outer_d_top * 0.5

        sub = bmesh.new()
        signs = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
        o_b = [sub.verts.new(u2b(cx + sx * owb, y_bot, cz + sz * odb)) for sx, sz in signs]
        i_b = [sub.verts.new(u2b(cx + sx * iw, y_bot, cz + sz * id_)) for sx, sz in signs]
        o_t = [sub.verts.new(u2b(cx + sx * owt, y_top, cz + sz * odt)) for sx, sz in signs]
        i_t = [sub.verts.new(u2b(cx + sx * iw, y_top, cz + sz * id_)) for sx, sz in signs]

        for k in range(4):
            kn = (k + 1) % 4
            sub.faces.new((o_t[k], o_t[kn], i_t[kn], i_t[k]))  # top lip
            sub.faces.new((i_b[k], i_b[kn], o_b[kn], o_b[k]))  # bottom face
            sub.faces.new((o_b[k], o_b[kn], o_t[kn], o_t[k]))  # outer ramp perimeter
            sub.faces.new((i_t[k], i_t[kn], i_b[kn], i_b[k]))  # inner wall

        bmesh.ops.recalc_face_normals(sub, faces=list(sub.faces))

        if bevel > 1e-5 and segments >= 1:
            # Only bevel upper & inner edges (keep bottom outer skirt crisp at exact outer_w_bot x outer_d_bot!)
            target_edges = []
            for e in sub.edges:
                if len(e.link_faces) == 2:
                    if e.link_faces[0].normal.angle(e.link_faces[1].normal) > math.radians(15.0):
                        v0_y = b2u(e.verts[0].co).y
                        v1_y = b2u(e.verts[1].co).y
                        if not (abs(v0_y - y_bot) < 1e-4 and abs(v1_y - y_bot) < 1e-4):
                            target_edges.append(e)
            if target_edges:
                min_rim = min(
                    (outer_w_top - inner_w) * 0.5,
                    (outer_d_top - inner_d) * 0.5,
                    (y_top - y_bot),
                )
                bmesh.ops.bevel(
                    sub,
                    geom=target_edges,
                    offset=min(bevel, max(0.001, min_rim * 0.32)),
                    segments=segments,
                    affect="EDGES",
                    profile=0.5,
                    clamp_overlap=True,
                )

        self._merge_sub(sub, mat, smooth=True, sharp_deg=sharp_deg)

    def add_planar_uv_slab(
        self,
        center: tuple,
        size: tuple,
        mat: str,
        uv_face: str = "-Z",
        sub_u: int = 1,
        sub_v: int = 1,
        sharp_deg: float = 45.0,
    ):
        """
        Build a watertight subdivided slab with exact 0..1 planar UVs on its primary emitter face:
          uv_face == '-Z': front face in XY, u = (x - min_x) / sx (0..1), v = (y - min_y) / sy (0..1)
          uv_face == '+Y': top face in XZ, u = (x - min_x) / sx (0..1), v = (z - min_z) / sz (0..1)
        """
        cx, cy, cz = center
        sx, sy, sz = size
        hx, hy, hz = sx * 0.5, sy * 0.5, sz * 0.5
        sub = bmesh.new()
        uv_layer = sub.loops.layers.uv.verify()

        def pt_from_grid(iu: int, iv: int, front_side: bool):
            tu = iu / sub_u
            tv = iv / sub_v
            if uv_face == "-Z":
                ux = cx - hx + tu * sx
                uy = cy - hy + tv * sy
                uz = cz - hz if front_side else cz + hz
                return u2b(ux, uy, uz), (tu, tv)
            elif uv_face == "+Y":
                ux = cx - hx + tu * sx
                uz = cz - hz + tv * sz
                uy = cy + hy if front_side else cy - hy
                return u2b(ux, uy, uz), (tu, tv)
            raise ValueError(f"Unsupported uv_face: {uv_face}")

        front_grid = [[None] * (sub_v + 1) for _ in range(sub_u + 1)]
        back_grid = [[None] * (sub_v + 1) for _ in range(sub_u + 1)]
        uv_lookup = {}

        for iu in range(sub_u + 1):
            for iv in range(sub_v + 1):
                co_f, uv_val = pt_from_grid(iu, iv, True)
                co_b, _ = pt_from_grid(iu, iv, False)
                vf = sub.verts.new(co_f)
                vb = sub.verts.new(co_b)
                front_grid[iu][iv] = vf
                back_grid[iu][iv] = vb
                uv_lookup[vf] = uv_val
                uv_lookup[vb] = uv_val

        # Front & back subdivided faces
        for iu in range(sub_u):
            for iv in range(sub_v):
                sub.faces.new((
                    front_grid[iu][iv],
                    front_grid[iu + 1][iv],
                    front_grid[iu + 1][iv + 1],
                    front_grid[iu][iv + 1],
                ))
                sub.faces.new((
                    back_grid[iu][iv + 1],
                    back_grid[iu + 1][iv + 1],
                    back_grid[iu + 1][iv],
                    back_grid[iu][iv],
                ))

        # 4 perimeter side walls stitched cleanly to every border vertex (0 non-manifold edges!)
        for iu in range(sub_u):
            sub.faces.new((front_grid[iu][0], back_grid[iu][0], back_grid[iu + 1][0], front_grid[iu + 1][0]))
            sub.faces.new((front_grid[iu + 1][sub_v], back_grid[iu + 1][sub_v], back_grid[iu][sub_v], front_grid[iu][sub_v]))
        for iv in range(sub_v):
            sub.faces.new((front_grid[0][iv + 1], back_grid[0][iv + 1], back_grid[0][iv], front_grid[0][iv]))
            sub.faces.new((front_grid[sub_u][iv], back_grid[sub_u][iv], back_grid[sub_u][iv + 1], front_grid[sub_u][iv + 1]))

        bmesh.ops.recalc_face_normals(sub, faces=list(sub.faces))
        for f in sub.faces:
            for l in f.loops:
                l[uv_layer].uv = uv_lookup[l.vert]

        self._merge_sub(sub, mat, smooth=False, sharp_deg=sharp_deg, preserve_uvs=True)

    def add_planar_uv_disk(
        self,
        center: tuple,
        radius: float,
        depth: float,
        mat: str,
        segs: int = 24,
        rot: tuple = (0.0, 0.0, 0.0),
        sharp_deg: float = 42.0,
    ):
        """
        Build a watertight circular disk along local Z with exact 0..1 planar UVs
        on its -Z front face: u = 0.5 + x/(2r) (0..1), v = 0.5 + y/(2r) (0..1).
        """
        hz = depth * 0.5
        sub = bmesh.new()
        uv_layer = sub.loops.layers.uv.verify()
        uv_lookup = {}

        vc_f = sub.verts.new(unity_xform((0.0, 0.0, -hz), center, rot))
        vc_b = sub.verts.new(unity_xform((0.0, 0.0, +hz), center, rot))
        uv_lookup[vc_f] = (0.5, 0.5)
        uv_lookup[vc_b] = (0.5, 0.5)

        ring_f = []
        ring_b = []
        for i in range(segs):
            th = (2.0 * math.pi * i) / segs
            lx = radius * math.cos(th)
            ly = radius * math.sin(th)
            vf = sub.verts.new(unity_xform((lx, ly, -hz), center, rot))
            vb = sub.verts.new(unity_xform((lx, ly, +hz), center, rot))
            ring_f.append(vf)
            ring_b.append(vb)
            uv_val = (0.5 + 0.5 * math.cos(th), 0.5 + 0.5 * math.sin(th))
            uv_lookup[vf] = uv_val
            uv_lookup[vb] = uv_val

        for i in range(segs):
            j = (i + 1) % segs
            sub.faces.new((vc_f, ring_f[i], ring_f[j]))
            sub.faces.new((vc_b, ring_b[j], ring_b[i]))
            sub.faces.new((ring_f[i], ring_b[i], ring_b[j], ring_f[j]))

        bmesh.ops.recalc_face_normals(sub, faces=list(sub.faces))
        for f in sub.faces:
            for l in f.loops:
                l[uv_layer].uv = uv_lookup[l.vert]

        self._merge_sub(sub, mat, smooth=True, sharp_deg=sharp_deg, preserve_uvs=True)

    def add_volumetric_dual_cone(
        self,
        length: float = 14.0,
        r_outer_near: float = 0.055,
        r_outer_far: float = 1.35,
        r_inner_near: float = 0.032,
        r_inner_far: float = 0.64,
        segs: int = 32,
        mat: str = "VRV_Mat_EmissiveCyan",
    ):
        """
        Build a watertight 32-segment dual-shell volumetric cone extending along Unity -Z
        from apex (0,0,0) to (0,0,-length), with exact normalized per-loop UVs
        (u = radial 0..1, v = axial 0 at apex to 1 at far tip) and smooth conical normals.
        Total: (7 outer + 1 far rim + 6 inner + 1 apex rim) * 32 quads = 960 tris!
        """
        # Ordered closed profile loop: (radius, axial_v_0_to_1)
        outer_ts = [0.0, 0.04, 0.12, 0.25, 0.42, 0.62, 0.82, 1.0]
        inner_ts = [1.0, 0.80, 0.58, 0.36, 0.18, 0.06, 0.0]

        profile = []
        for t in outer_ts:
            r = r_outer_near + (r_outer_far - r_outer_near) * t
            profile.append((r, t))
        for t in inner_ts:
            r = r_inner_near + (r_inner_far - r_inner_near) * t
            profile.append((r, t))

        # Indices of the 4 transition rims where side walls meet the end annuli (keep sharp!)
        sharp_ring_indices = {0, len(outer_ts) - 1, len(outer_ts), len(profile) - 1}

        sub = bmesh.new()
        uv_layer = sub.loops.layers.uv.verify()

        rings = []
        for r, t in profile:
            uz = -t * length
            ring = []
            for k in range(segs):
                theta = (2.0 * math.pi * k) / segs
                ux = r * math.cos(theta)
                uy = r * math.sin(theta)
                ring.append(sub.verts.new(u2b(ux, uy, uz)))
            rings.append(ring)

        sub.verts.index_update()
        explicit_edge_smooth = {}
        for r_idx, ring in enumerate(rings):
            is_sharp_ring = r_idx in sharp_ring_indices
            for k in range(segs):
                kn = (k + 1) % segs
                ek = (min(ring[k].index, ring[kn].index), max(ring[k].index, ring[kn].index))
                explicit_edge_smooth[ek] = not is_sharp_ring

        m = len(rings)
        for i0 in range(m):
            i1 = (i0 + 1) % m
            v0 = profile[i0][1]
            v1 = profile[i1][1]
            r0, r1 = rings[i0], rings[i1]
            for k in range(segs):
                kn = (k + 1) % segs
                u0 = k / segs
                u1 = (k + 1) / segs
                f = sub.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
                # Assign exact per-loop (u, v) right on each corner (zero radial seam!)
                uvs_by_v = {
                    r0[k]: (u0, v0),
                    r0[kn]: (u1, v0),
                    r1[kn]: (u1, v1),
                    r1[k]: (u0, v1),
                }
                for l in f.loops:
                    l[uv_layer].uv = uvs_by_v[l.vert]

        # Longitudinal edges along outer/inner walls are smooth; edges across rim transitions follow ring sharpness
        for i0 in range(m):
            i1 = (i0 + 1) % m
            r0, r1 = rings[i0], rings[i1]
            is_cap_bridge = (i0 == len(outer_ts) - 1) or (i0 == m - 1)
            for k in range(segs):
                ek = (min(r0[k].index, r1[k].index), max(r0[k].index, r1[k].index))
                explicit_edge_smooth[ek] = not is_cap_bridge

        self._merge_sub(
            sub,
            mat,
            smooth=True,
            sharp_deg=60.0,
            preserve_uvs=True,
            explicit_edge_smooth=explicit_edge_smooth,
        )

    def apply_box_uvs(self, scale: float = 1.0):
        """Apply deterministic real-world-scale cubic/box UV projection to faces without custom UVs."""
        uv_layer = self.bm.loops.layers.uv.verify()
        custom_uv_layer = self.bm.faces.layers.int.get("vrv_custom_uv")
        self.bm.normal_update()
        for f in self.bm.faces:
            if custom_uv_layer is not None and f[custom_uv_layer] == 1:
                continue
            n = f.normal
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            if az >= ax and az >= ay:
                for l in f.loops:
                    co = l.vert.co
                    l[uv_layer].uv = (co.x * scale, co.y * scale)
            elif ay >= ax and ay >= az:
                for l in f.loops:
                    co = l.vert.co
                    l[uv_layer].uv = (co.x * scale, co.z * scale)
            else:
                for l in f.loops:
                    co = l.vert.co
                    l[uv_layer].uv = (co.y * scale, co.z * scale)

    def build_object(self, materials_cache: dict, uv_scale: float = 1.0):
        """Finalize BMesh, verify 0 ngons & 0 non-manifold edges, create Blender Object."""
        # Final ngon guard
        ngons = [f for f in self.bm.faces if len(f.verts) > 4]
        if ngons:
            bmesh.ops.triangulate(self.bm, faces=ngons, quad_method="BEAUTY", ngon_method="BEAUTY")

        self.bm.normal_update()
        self.apply_box_uvs(scale=uv_scale)

        non_manifold = sum(1 for e in self.bm.edges if not e.is_manifold)
        ngon_count = sum(1 for f in self.bm.faces if len(f.verts) > 4)
        tri_count = sum(len(f.verts) - 2 for f in self.bm.faces)

        if non_manifold != 0:
            raise RuntimeError(f"[{self.name}] Manifold audit FAILED: {non_manifold} non-manifold edges!")
        if ngon_count != 0:
            raise RuntimeError(f"[{self.name}] Ngon audit FAILED: {ngon_count} ngons!")

        mesh = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(mesh)
        self.bm.free()

        for mname in self.material_names:
            mesh.materials.append(materials_cache[mname])

        mesh.update()
        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.collection.objects.link(obj)

        # Face-area Weighted Normals preserve crisp flat faces & silky beveled speculars
        # while staying 100% manifold (zero split vertices!)
        if self.use_weighted_normals:
            wn = obj.modifiers.new("WeightedNormal", "WEIGHTED_NORMAL")
            wn.keep_sharp = True
            wn.weight = 100
            wn.mode = "FACE_AREA"

        return obj, {
            "pre_export_tris": tri_count,
            "pre_export_non_manifold": non_manifold,
            "pre_export_ngons": ngon_count,
            "materials": list(self.material_names),
        }


# ==============================================================================
# 15 SCULPTED HARDWARE MODELS (ALL IN EXACT UNITY METERS)
# ==============================================================================

def build_modern_glass_frame():
    """
    1. VRV_ModernGlass_Frame.fbx
    Ultra-slim beveled 16:9 OLED frame: 3.20m x 1.80m inner opening centered at (0,0,0),
    MainScreen sits flush at Z=0 facing -Z. Outer bezel ~3.36m x 1.96m, rear VESA spine + Ambilight tray.
    """
    b = UnityMeshBuilder("VRV_ModernGlass_Frame")

    # Outer smoked-glass architectural surround (3.36m x 1.96m, border 0.08m around 3.20m x 1.80m)
    b.add_hollow_frame(
        inner_w=3.20, inner_h=1.80, border_w=0.08, border_h=0.08, depth=0.046,
        center=(0.0, 0.0, 0.014), mat="VRV_Mat_DarkGlass",
        bevel=0.008, segments=2, front_inset_w=0.006, front_inset_h=0.006,
    )

    # Precision brushed-titanium outer edge band wrapping the bezel perimeter
    b.add_hollow_frame(
        inner_w=3.344, inner_h=1.944, border_w=0.012, border_h=0.012, depth=0.042,
        center=(0.0, 0.0, 0.016), mat="VRV_Mat_BrushedTitanium",
        bevel=0.003, segments=2,
    )

    # Inner stepped chamfered titanium lip framing the 3.20m x 1.80m OLED opening
    b.add_hollow_frame(
        inner_w=3.200, inner_h=1.800, border_w=0.016, border_h=0.016, depth=0.024,
        center=(0.0, 0.0, 0.004), mat="VRV_Mat_BrushedTitanium",
        bevel=0.003, segments=2,
    )

    # Solid dark anodized screen backing plate behind Z=0 (front surface at Z=+0.010 -> zero Z-fighting!)
    b.add_beveled_box(
        center=(0.0, 0.0, 0.026), size=(3.24, 1.84, 0.032),
        mat="VRV_Mat_AnodizedDark", bevel=0.005, segments=2,
    )

    # Tapered sculpted rear electronics housing (+Z side)
    b.add_beveled_box(
        center=(0.0, -0.02, 0.068), size=(2.68, 1.36, 0.056),
        mat="VRV_Mat_MatteChassis", bevel=0.014, segments=2,
        taper_top=(0.98, 1.0),
    )

    # Rear Ambilight perimeter diffuser channel ring (+Z)
    b.add_hollow_frame(
        inner_w=2.92, inner_h=1.54, border_w=0.09, border_h=0.09, depth=0.026,
        center=(0.0, 0.0, 0.052), mat="VRV_Mat_AnodizedDark",
        bevel=0.005, segments=2,
    )

    # Sculpted rear vertical VESA spine & mounting block (+Z)
    b.add_beveled_box(
        center=(0.0, 0.0, 0.106), size=(0.56, 0.64, 0.032),
        mat="VRV_Mat_AnodizedDark", bevel=0.006, segments=2,
    )
    b.add_beveled_box(
        center=(0.0, -0.22, 0.118), size=(0.14, 0.56, 0.022),
        mat="VRV_Mat_BrushedTitanium", bevel=0.004, segments=2,
    )
    # 4 machined VESA mounting bosses
    for sx in (-0.20, 0.20):
        for sy in (-0.20, 0.20):
            b.add_tube((sx, sy, 0.118), (sx, sy, 0.132), 0.014, "VRV_Mat_BrushedTitanium", segs=8)

    # Subtle lower chin titanium accent strip & centered cyan OLED status LED blade
    b.add_beveled_box(
        center=(0.0, -0.968, -0.004), size=(0.86, 0.014, 0.012),
        mat="VRV_Mat_BrushedTitanium", bevel=0.002, segments=2,
    )
    b.add_beveled_box(
        center=(0.0, -0.968, -0.010), size=(0.42, 0.007, 0.006),
        mat="VRV_Mat_EmissiveCyan", bevel=0.001, segments=1,
    )
    # Subtle side cyan vertical micro-accent bars
    for sx in (-1.676, 1.676):
        b.add_beveled_box(
            center=(sx, 0.0, 0.012), size=(0.008, 0.90, 0.008),
            mat="VRV_Mat_EmissiveCyan", bevel=0.001, segments=1,
        )

    mount = {
        "pivot": "Screen opening center (0, 0, 0); MainScreen sits flush at Z = 0 facing -Z",
        "screen_quad": {"localPosition": [0.0, 0.0, 0.0], "localRotation": [0.0, 0.0, 0.0], "localScale": [3.20, 1.80, 1.0]},
        "ambilight_rim": {"localPosition": [0.0, 0.0, 0.072], "localRotation": [0.0, 0.0, 0.0], "localScale": [3.48, 2.08, 1.0]},
    }
    return b, mount


def build_modern_glass_soundbar():
    """
    2. VRV_ModernGlass_Soundbar.fbx
    Sculpted rounded-end architectural soundbar: 2.40m x 0.14m x 0.18m,
    bottom resting cleanly at Y = 0.0, centered at X = 0, Z = 0.
    """
    b = UnityMeshBuilder("VRV_ModernGlass_Soundbar")

    # Main capsule/stadium-section anodized body (Y = 0.012 .. 0.140 -> height 0.128m, center Y = 0.076)
    # Cross-section in (X, Y) extruded along Z with true rounded ends!
    body_w, body_h, body_d = 2.16, 0.128, 0.172
    body_prof = rounded_rect_2d(body_w, body_h, r=0.056, corner_segs=6)
    b.add_prism_extrude(
        body_prof, depth=body_d, center=(0.0, 0.076, 0.004),
        mat="VRV_Mat_AnodizedDark", axis="Z", bevel=0.010, segments=2, bevel_cap_only=True,
    )

    # Brushed-titanium sculpted rounded end caps extending total width to exact 2.40m
    cap_prof = rounded_rect_2d(0.16, 0.126, r=0.056, corner_segs=6)
    for sx in (-1.0, 1.0):
        b.add_prism_extrude(
            cap_prof, depth=0.166, center=(sx * 1.12, 0.076, 0.004),
            mat="VRV_Mat_BrushedTitanium", axis="Z", bevel=0.012, segments=2, bevel_cap_only=True,
        )
        # Precision separation collar ring
        collar_prof = rounded_rect_2d(0.016, 0.130, r=0.007, corner_segs=3)
        b.add_prism_extrude(
            collar_prof, depth=0.176, center=(sx * 1.045, 0.076, 0.004),
            mat="VRV_Mat_MatteChassis", axis="Z", bevel=0.002, segments=1,
        )

    # Recessed front acoustic grille bay (-Z front face around Z = -0.085)
    grille_prof = rounded_rect_2d(1.96, 0.088, r=0.032, corner_segs=4)
    b.add_prism_extrude(
        grille_prof, depth=0.018, center=(0.0, 0.078, -0.078),
        mat="VRV_Mat_AcousticGrille", axis="Z", bevel=0.003, segments=1,
    )
    # 3-zone vertical titanium acoustic divider ribs across the front grille
    for rx in (-0.64, -0.32, 0.32, 0.64):
        b.add_beveled_box(
            center=(rx, 0.078, -0.086), size=(0.010, 0.082, 0.008),
            mat="VRV_Mat_BrushedTitanium", bevel=0.002, segments=1,
        )

    # Top smoked-glass capacitive touch control inlay
    glass_prof = rounded_rect_2d(0.62, 0.082, r=0.022, corner_segs=4)
    b.add_prism_extrude(
        glass_prof, depth=0.008, center=(0.0, 0.138, 0.0),
        mat="VRV_Mat_DarkGlass", axis="Y", bevel=0.002, segments=1,
    )

    # Subtle cyan front status LED bar along lower lip
    b.add_beveled_box(
        center=(0.0, 0.025, -0.086), size=(0.38, 0.007, 0.008),
        mat="VRV_Mat_EmissiveCyan", bevel=0.001, segments=1,
    )

    # 4 low-profile isolation feet touching Y = 0.000 cleanly
    for fx in (-0.92, -0.36, 0.36, 0.92):
        b.add_beveled_box(
            center=(fx, 0.007, 0.004), size=(0.14, 0.014, 0.115),
            mat="VRV_Mat_MatteChassis", bevel=0.003, segments=1,
        )

    mount = {
        "pivot": "Floor/shelf-grounded at bottom center (X=0, Y=0, Z=0); front grille faces -Z",
        "recommended_under_modern_frame_offset": [0.0, -1.16, 0.02],
    }
    return b, mount


def build_modern_glass_pedestal():
    """
    3. VRV_ModernGlass_Pedestal.fbx
    Sculpted brushed-titanium & smoked-glass floor pedestal (Y=0 base to Y=1.15m cradle center),
    angled top cradle (14 deg tilt facing -Z -> Unity Euler(14, 0, 0)).
    """
    b = UnityMeshBuilder("VRV_ModernGlass_Pedestal")

    # Weighted chamfered elliptical-rounded floor plinth (Y = 0.0 to 0.050)
    plinth_outer = rounded_rect_2d(0.92, 0.56, r=0.16, corner_segs=5)
    b.add_prism_extrude(
        plinth_outer, depth=0.036, center=(0.0, 0.018, 0.0),
        mat="VRV_Mat_AnodizedDark", axis="Y", bevel=0.007, segments=2, bevel_cap_only=True,
    )
    plinth_top = rounded_rect_2d(0.82, 0.48, r=0.13, corner_segs=5)
    b.add_prism_extrude(
        plinth_top, depth=0.022, center=(0.0, 0.044, 0.0),
        mat="VRV_Mat_BrushedTitanium", axis="Y", bevel=0.005, segments=2, bevel_cap_only=True,
    )
    # Recessed front plinth cyan accent strip
    b.add_beveled_box(
        center=(0.0, 0.036, -0.252), size=(0.46, 0.007, 0.008),
        mat="VRV_Mat_EmissiveCyan", bevel=0.001, segments=1,
    )

    # Tapered dual-spine brushed-titanium architectural columns (raked back slightly for balance)
    for sx in (-0.145, 0.145):
        b.add_beveled_box(
            center=(sx, 0.56, 0.02), size=(0.072, 1.02, 0.15),
            mat="VRV_Mat_BrushedTitanium", bevel=0.010, segments=2,
            taper_top=(0.76, 0.72), rake_top_z=0.035,
        )

    # Central smoked-glass front architectural inlay panel between the dual spines
    b.add_beveled_box(
        center=(0.0, 0.55, -0.025), size=(0.21, 0.96, 0.024),
        mat="VRV_Mat_DarkGlass", bevel=0.004, segments=2,
        taper_top=(0.86, 1.0), rake_top_z=0.035,
    )
    # Vertical subtle cyan glow channels flanking the smoked-glass core
    for sx in (-0.106, 0.106):
        b.add_beveled_box(
            center=(sx, 0.55, -0.028), size=(0.007, 0.88, 0.008),
            mat="VRV_Mat_EmissiveCyan", bevel=0.001, segments=1,
            rake_top_z=0.035,
        )

    # Rear anodized-dark cable management spine (+Z)
    b.add_beveled_box(
        center=(0.0, 0.54, 0.072), size=(0.14, 0.98, 0.068),
        mat="VRV_Mat_AnodizedDark", bevel=0.008, segments=2,
        taper_top=(0.82, 0.85), rake_top_z=0.035,
    )

    # Machined neck collar & pivot yoke at Y = 1.07
    b.add_beveled_box(
        center=(0.0, 1.075, 0.045), size=(0.42, 0.065, 0.12),
        mat="VRV_Mat_AnodizedDark", bevel=0.008, segments=2,
    )

    # Angled Top Cradle (14 deg tilt facing -Z -> Unity Euler(14, 0, 0))
    # Cradle mount center in Unity space: (0.0, 1.15, -0.02)
    tilt = 14.0
    rad = math.radians(tilt)
    normal = (0.0, math.sin(rad), -math.cos(rad))
    cradle_pos = (0.0, 1.15, 0.00)

    # Brushed-titanium horizontal crossbar + VESA backplate
    b.add_beveled_box(
        center=cradle_pos, size=(1.18, 0.44, 0.028),
        mat="VRV_Mat_AnodizedDark", bevel=0.006, segments=2, rot=(tilt, 0.0, 0.0),
    )
    # Smoked-glass front cradle backing plate
    glass_off = tuple(cradle_pos[i] + normal[i] * 0.015 for i in range(3))
    b.add_beveled_box(
        center=glass_off, size=(1.24, 0.48, 0.010),
        mat="VRV_Mat_DarkGlass", bevel=0.003, segments=2, rot=(tilt, 0.0, 0.0),
    )
    # Sculpted brushed-titanium lower retaining lip (bottom edge of cradle)
    lip_local = (0.0, -0.255, -0.024)
    lip_rot = unity_rotate_point(lip_local, (tilt, 0.0, 0.0))
    lip_pos = tuple(cradle_pos[i] + lip_rot[i] for i in range(3))
    b.add_beveled_box(
        center=lip_pos, size=(1.26, 0.028, 0.036),
        mat="VRV_Mat_BrushedTitanium", bevel=0.004, segments=2, rot=(tilt, 0.0, 0.0),
    )
    # Subtle cyan edge strip on lower cradle lip
    led_local = (0.0, -0.255, -0.043)
    led_rot = unity_rotate_point(led_local, (tilt, 0.0, 0.0))
    led_pos = tuple(cradle_pos[i] + led_rot[i] for i in range(3))
    b.add_beveled_box(
        center=led_pos, size=(0.56, 0.007, 0.006),
        mat="VRV_Mat_EmissiveCyan", bevel=0.001, segments=1, rot=(tilt, 0.0, 0.0),
    )

    # Control deck canvas sits flush +0.026m in front of cradle_pos along normal
    canvas_pos = [round(cradle_pos[i] + normal[i] * 0.028, 4) for i in range(3)]
    mount = {
        "pivot": "Floor-grounded at bottom center (X=0, Y=0, Z=0)",
        "control_deck_mount": {
            "localPosition": canvas_pos,
            "localRotation": [14.0, 0.0, 0.0],
            "normal": [round(c, 4) for c in normal],
            "note": "Place ControlPanelCanvas (e.g. scale 0.00135 -> 1.728m x 0.864m) centered at localPosition or slightly higher along cradle up-axis",
        },
    }
    return b, mount


def build_cinema_frame_21x9():
    """
    4. VRV_Cinema_Frame21x9.fbx
    Grand architectural 21:9 cinema proscenium frame: 5.60m x 2.40m inner opening centered at (0,0,0),
    screen sits flush at Z=0 facing -Z. Mitered walnut surround, satin-brass inner lip, acoustic valance.
    """
    b = UnityMeshBuilder("VRV_Cinema_Frame21x9")

    # Grand mitered American walnut outer proscenium surround (outer ~6.12m x 2.92m, deep 0.18m stepped slope!)
    b.add_hollow_frame(
        inner_w=5.64, inner_h=2.44, border_w=0.25, border_h=0.25, depth=0.16,
        center=(0.0, 0.0, -0.015), mat="VRV_Mat_WalnutWood",
        bevel=0.016, segments=2,
        front_inset_w=0.045, front_inset_h=0.045,
        rear_expand_w=0.02, rear_expand_h=0.02,
    )

    # Stepped chamfered satin-brass inner proscenium trim lip framing the exact 5.60m x 2.40m screen
    b.add_hollow_frame(
        inner_w=5.60, inner_h=2.40, border_w=0.038, border_h=0.038, depth=0.056,
        center=(0.0, 0.0, 0.006), mat="VRV_Mat_SatinBrass",
        bevel=0.006, segments=2, front_inset_w=0.008, front_inset_h=0.008,
    )

    # Outer architectural brass pinstripe reveal around walnut surround
    b.add_hollow_frame(
        inner_w=6.12, inner_h=2.92, border_w=0.018, border_h=0.018, depth=0.11,
        center=(0.0, 0.0, 0.010), mat="VRV_Mat_SatinBrass",
        bevel=0.003, segments=1,
    )

    # Dark acoustic shadow-box backing behind screen (front at Z=+0.020 -> zero Z-fighting with Z=0 quad)
    b.add_beveled_box(
        center=(0.0, 0.0, 0.048), size=(5.72, 2.52, 0.056),
        mat="VRV_Mat_AnodizedDark", bevel=0.008, segments=1,
    )

    # Recessed Top & Bottom Acoustic Valances (with louvered acoustic cloth & dark anodized housing)
    for sy in (-1.0, 1.0):
        # Valance frame bar
        b.add_beveled_box(
            center=(0.0, sy * 1.48, -0.045), size=(5.76, 0.095, 0.14),
            mat="VRV_Mat_AnodizedDark", bevel=0.009, segments=2,
        )
        # Acoustic grille valance bay
        b.add_beveled_box(
            center=(0.0, sy * 1.48, -0.114), size=(5.36, 0.058, 0.016),
            mat="VRV_Mat_AcousticGrille", bevel=0.002, segments=1,
        )
        # Thin brass valance reveal bar
        b.add_beveled_box(
            center=(0.0, sy * 1.53, -0.098), size=(5.58, 0.012, 0.014),
            mat="VRV_Mat_SatinBrass", bevel=0.002, segments=1,
        )

    # Rear Ambilight wall-wash surround frame (+Z)
    b.add_hollow_frame(
        inner_w=5.32, inner_h=2.14, border_w=0.22, border_h=0.22, depth=0.075,
        center=(0.0, 0.0, 0.105), mat="VRV_Mat_MatteChassis",
        bevel=0.010, segments=2,
    )

    mount = {
        "pivot": "Screen opening center (0, 0, 0); 21:9 MainScreen sits flush at Z = 0 facing -Z",
        "screen_quad": {"localPosition": [0.0, 0.0, 0.0], "localRotation": [0.0, 0.0, 0.0], "localScale": [5.60, 2.40, 1.0]},
        "ambilight_rim": {"localPosition": [0.0, 0.0, 0.155], "localRotation": [0.0, 0.0, 0.0], "localScale": [6.30, 3.10, 1.0]},
    }
    return b, mount


def build_cinema_podium():
    """
    5. VRV_Cinema_Podium.fbx
    Architectural Cinema Control Podium: Y=0 base, 1.18m front deck lip height, 1.45m wide,
    sloped walnut side cheeks, matte-slate sloped top desk (16 deg tilt facing -Z),
    satin-brass inlay trim, front vertical acoustic louver slats, subtle cyan floor-wash LED.
    """
    b = UnityMeshBuilder("VRV_Cinema_Podium")

    # Recessed weighted floor plinth (Y = 0.0 to 0.075)
    b.add_beveled_box(
        center=(0.0, 0.0375, 0.02), size=(1.34, 0.075, 0.58),
        mat="VRV_Mat_AnodizedDark", bevel=0.008, segments=2,
    )
    # Subtle cyan floor-wash LED strip tucked under front overhang
    b.add_beveled_box(
        center=(0.0, 0.042, -0.275), size=(1.16, 0.012, 0.012),
        mat="VRV_Mat_EmissiveCyan", bevel=0.002, segments=1,
    )

    # Sloped American Walnut side cheeks (exact 16 deg sloped top edge!)
    # Profile in (u=Z, v=Y) extruded along X: front bottom at Z=-0.30, front top at (Z=-0.34, Y=1.12),
    # rear top at (Z=+0.34, Y=1.12 + 0.68*tan(16 deg)=1.315), rear bottom at (Z=+0.32, Y=0.075)
    tilt = 16.0
    rad = math.radians(tilt)
    z_f = -0.34
    z_b = 0.34
    y_f = 1.125
    y_b = y_f + (z_b - z_f) * math.tan(rad)  # ~1.320m
    cheek_profile = [
        (-0.29, 0.072),
        (0.32, 0.072),
        (z_b, y_b),
        (z_f, y_f),
        (-0.34, 0.84),
    ]
    for sx in (-1.0, 1.0):
        b.add_prism_extrude(
            cheek_profile, depth=0.082, center=(sx * 0.684, 0.0, 0.0),
            mat="VRV_Mat_WalnutWood", axis="X", bevel=0.010, segments=2,
        )
        # Satin-brass vertical inlay strips accenting outer & inner side cheek edges
        b.add_beveled_box(
            center=(sx * 0.728, 0.62, -0.255), size=(0.012, 0.96, 0.018),
            mat="VRV_Mat_SatinBrass", bevel=0.002, segments=1,
        )
        b.add_beveled_box(
            center=(sx * 0.635, 0.60, -0.315), size=(0.016, 1.00, 0.016),
            mat="VRV_Mat_SatinBrass", bevel=0.002, segments=1,
        )

    # Central matte-dark acoustic structural body between walnut cheeks
    core_profile = [
        (-0.26, 0.072),
        (0.30, 0.072),
        (0.30, y_b - 0.03),
        (-0.28, y_f - 0.03),
    ]
    b.add_prism_extrude(
        core_profile, depth=1.285, center=(0.0, 0.0, 0.0),
        mat="VRV_Mat_MatteChassis", axis="X", bevel=0.008, segments=1,
    )

    # Front recessed acoustic cloth backing panel (-Z)
    b.add_beveled_box(
        center=(0.0, 0.59, -0.280), size=(1.22, 0.96, 0.020),
        mat="VRV_Mat_AcousticGrille", bevel=0.003, segments=1,
    )

    # 11 sculpted vertical walnut acoustic louver slats across front apron
    num_slats = 11
    for i in range(num_slats):
        t = (i / (num_slats - 1)) - 0.5
        sx = t * 1.12
        b.add_beveled_box(
            center=(sx, 0.59, -0.305), size=(0.034, 0.94, 0.034),
            mat="VRV_Mat_WalnutWood", bevel=0.004, segments=1,
        )

    # Horizontal satin-brass apron inlay trim bars (top & bottom of louver bay)
    b.add_beveled_box(
        center=(0.0, 1.085, -0.318), size=(1.26, 0.018, 0.024),
        mat="VRV_Mat_SatinBrass", bevel=0.003, segments=1,
    )
    b.add_beveled_box(
        center=(0.0, 0.095, -0.302), size=(1.26, 0.018, 0.024),
        mat="VRV_Mat_SatinBrass", bevel=0.003, segments=1,
    )

    # Sloped Matte-Slate Top Desk Surface tilted exactly 16 deg facing -Z
    # Desk center along sloped top: Z = 0.0, Y = 0.5*(y_f + y_b) = 1.2225m
    # Front lip sits cleanly around Y = 1.18m on the desk surface!
    deck_center = (0.0, 0.5 * (y_f + y_b) + 0.008, 0.0)
    deck_len = (z_b - z_f) / math.cos(rad)  # ~0.707m
    # Note: a slab lying flat on top of a 16 deg slope has its top normal = (0, cos(16), -sin(16))?
    # WAIT: check! In Unity, ControlPanelCanvas with Euler(16, 0, 0) has front normal = (0, +sin(16), -cos(16)),
    # which is 16 deg BACK from VERTICAL (steep lectern/control console facing viewer)!
    # Whereas the podium top desk slopes gently at 16 deg from HORIZONTAL (normal = (0, +cos(16), -sin(16))),
    # AND has an upper tilted 16-deg bezel/cradle riser supporting the Control Deck at Euler(16, 0, 0)!
    # Let's check BOTH! Wait: if desk top is tilted -74 deg around X (i.e. +16 deg up from horizontal toward +Z):
    # Check rotation of horizontal plate (top normal (0, 1, 0)) under Unity Euler(-16, 0, 0):
    # y' = y*cos(-16) - z*sin(-16) = cos(16), z' = y*sin(-16) + z*cos(-16) = -sin(16) -> normal = (0, +cos 16, -sin 16)!
    # Check point (0, 0, +0.34) under Euler(-16, 0, 0): y' = +0.34*sin(16) > 0 (HIGHER at rear +Z)! YES!!
    b.add_beveled_box(
        center=deck_center, size=(1.32, 0.038, deck_len + 0.02),
        mat="VRV_Mat_MatteChassis", bevel=0.007, segments=2, rot=(-tilt, 0.0, 0.0),
    )
    # Satin-brass wrist-rest lip along front edge of desk (Y ~ 1.15m)
    b.add_beveled_box(
        center=(0.0, y_f + 0.015, z_f - 0.005), size=(1.34, 0.026, 0.032),
        mat="VRV_Mat_SatinBrass", bevel=0.004, segments=2, rot=(-tilt, 0.0, 0.0),
    )

    # Sculpted rear console riser spine holding the 16-deg Control Deck (Unity Euler(+16, 0, 0))
    # so VRVideoSetupWindow's ControlPanelCanvas (Euler(16, 0, 0), center ~ Y=1.58m) rests on solid hardware!
    b.add_beveled_box(
        center=(0.0, 1.38, 0.14), size=(0.98, 0.24, 0.065),
        mat="VRV_Mat_AnodizedDark", bevel=0.008, segments=2, rot=(tilt, 0.0, 0.0),
    )
    b.add_beveled_box(
        center=(0.0, 1.48, 0.115), size=(1.28, 0.34, 0.024),
        mat="VRV_Mat_DarkGlass", bevel=0.005, segments=2, rot=(tilt, 0.0, 0.0),
    )
    # Brass upper cradle trim bar
    b.add_beveled_box(
        center=(0.0, 1.30, 0.058), size=(1.28, 0.020, 0.026),
        mat="VRV_Mat_SatinBrass", bevel=0.003, segments=1, rot=(tilt, 0.0, 0.0),
    )

    normal_16 = (0.0, math.sin(rad), -math.cos(rad))
    mount_center = [round(0.0 + normal_16[0] * 0.025, 4), round(1.54 + normal_16[1] * 0.025, 4), round(0.10 + normal_16[2] * 0.025, 4)]
    mount = {
        "pivot": "Floor-grounded at bottom center (X=0, Y=0, Z=0)",
        "front_desk_lip_y": round(y_f + 0.028, 4),
        "control_deck_mount": {
            "localPosition": mount_center,
            "localRotation": [16.0, 0.0, 0.0],
            "normal": [round(c, 4) for c in normal_16],
        },
    }
    return b, mount


def build_studio_speaker_tower():
    """
    6. VRV_StudioSpeakerTower.fbx
    Floor-Standing Studio Reference Speaker Tower (Y=0 base, 1.95m tall, 0.48m wide, 0.44m deep):
    - Beveled outrigger plinth + 4 machined titanium isolation cone feet touching Y=0
    - Walnut & matte-dark chamfered tapered cabinet
    - Dual 10" concave woofer cones + rubber surrounds + machined titanium rings + brass phase plugs
    - Upper flared waveguide horn tweeter with satin-brass trim ring
    - Lower slotted bass-reflex port
    - Twin vertical cyan emissive light blades along the side chamfers
    - Rear binding-post terminal plate
    """
    b = UnityMeshBuilder("VRV_StudioSpeakerTower")

    # 4 machined brushed-titanium isolation cone feet (tip at Y = 0.000 -> base at Y = 0.044)
    cone_prof = [
        (0.0, 0.0),
        (0.022, 0.006),
        (0.012, 0.012),
        (0.028, 0.044),
        (0.0, 0.044),
    ]
    for sx in (-0.215, 0.215):
        for sz in (-0.185, 0.185):
            b.add_lathe(cone_prof, center=(sx, 0.0, sz), mat="VRV_Mat_BrushedTitanium", segs=12, axis="Y")

    # Wide beveled outrigger plinth (Y = 0.042 to 0.098)
    plinth_prof = chamfer_rect_2d(0.52, 0.46, c=0.045)
    b.add_prism_extrude(
        plinth_prof, depth=0.056, center=(0.0, 0.070, 0.0),
        mat="VRV_Mat_AnodizedDark", axis="Y", bevel=0.008, segments=2, bevel_cap_only=True,
    )

    # Main Matte-Dark Core Acoustic Tower Cabinet (Y = 0.098 to 1.930, 0.44m x 0.43m chamfered)
    cab_prof = chamfer_rect_2d(0.44, 0.42, c=0.052)
    b.add_prism_extrude(
        cab_prof, depth=1.820, center=(0.0, 1.008, 0.006),
        mat="VRV_Mat_MatteChassis", axis="Y", bevel=0.010, segments=2, bevel_cap_only=True,
    )

    # Sculpted Warm American Walnut Acoustic Side Cheeks (total width = 0.48m!)
    for sx in (-1.0, 1.0):
        b.add_beveled_box(
            center=(sx * 0.222, 1.010, 0.020), size=(0.036, 1.76, 0.34),
            mat="VRV_Mat_WalnutWood", bevel=0.010, segments=2,
            taper_top=(1.0, 0.94),
        )

    # Anodized-dark sculpted top cap reaching exact Y = 1.950m
    top_prof = chamfer_rect_2d(0.45, 0.42, c=0.052)
    b.add_prism_extrude(
        top_prof, depth=0.032, center=(0.0, 1.934, 0.006),
        mat="VRV_Mat_AnodizedDark", axis="Y", bevel=0.007, segments=2, bevel_cap_only=True,
    )
    # Satin-brass crown trim inlay right below top cap
    b.add_beveled_box(
        center=(0.0, 1.912, -0.204), size=(0.34, 0.012, 0.012),
        mat="VRV_Mat_SatinBrass", bevel=0.002, segments=1,
    )

    # Recessed front acoustic baffle plate (-Z face at Z = -0.204)
    b.add_beveled_box(
        center=(0.0, 1.03, -0.202), size=(0.355, 1.66, 0.018),
        mat="VRV_Mat_AnodizedDark", bevel=0.006, segments=2,
    )

    # --- DUAL 10" (0.254m dia) CONCAVE WOOFER DRIVERS at Y = 0.66m and Y = 1.05m ---
    # Profile revolved around Unity Z axis (front faces -Z! So negative axis_coord protrudes forward toward -Z)
    # 1. Brushed-titanium machined outer bezel ring (r = 0.118..0.136)
    woofer_ring_prof = [
        (0.116, -0.006),
        (0.136, -0.006),
        (0.138, -0.016),
        (0.124, -0.020),
        (0.114, -0.012),
    ]
    # 2. Half-torus rubber excursion surround (r = 0.096..0.116)
    surround_prof = [
        (0.096, -0.006),
        (0.100, -0.018),
        (0.108, -0.021),
        (0.115, -0.016),
        (0.116, -0.006),
    ]
    # 3. True recessed CONCAVE woofer cone diaphragm (recedes into +Z from -0.008 back to +0.032!)
    cone_woofer_prof = [
        (0.022, 0.032),
        (0.055, 0.018),
        (0.097, -0.007),
        (0.097, 0.002),
        (0.022, 0.040),
        (0.0, 0.040),
        (0.0, 0.032),
    ]
    # 4. Machined satin-brass bullet phase plug protruding cleanly from cone center
    plug_prof = [
        (0.0, -0.014),
        (0.011, -0.008),
        (0.020, 0.008),
        (0.022, 0.034),
        (0.0, 0.034),
    ]

    for wy in (0.66, 1.05):
        wc = (0.0, wy, -0.205)
        b.add_lathe(woofer_ring_prof, center=wc, mat="VRV_Mat_BrushedTitanium", segs=22, axis="Z", close_loop=True)
        b.add_lathe(surround_prof, center=wc, mat="VRV_Mat_AcousticGrille", segs=22, axis="Z", close_loop=True)
        b.add_lathe(cone_woofer_prof, center=wc, mat="VRV_Mat_MatteChassis", segs=20, axis="Z", close_loop=False)
        b.add_lathe(plug_prof, center=wc, mat="VRV_Mat_SatinBrass", segs=14, axis="Z", close_loop=False)

    # --- UPPER WAVEGUIDE HORN TWEETER at Y = 1.50m ---
    tc = (0.0, 1.50, -0.205)
    # Satin-brass sculpted outer horn trim ring
    brass_ring_prof = [
        (0.092, -0.006),
        (0.112, -0.006),
        (0.114, -0.018),
        (0.100, -0.022),
        (0.090, -0.014),
    ]
    b.add_lathe(brass_ring_prof, center=tc, mat="VRV_Mat_SatinBrass", segs=22, axis="Z", close_loop=True)
    # Deep flared acoustic waveguide horn throat
    horn_prof = [
        (0.024, 0.034),
        (0.038, 0.024),
        (0.062, 0.008),
        (0.092, -0.014),
        (0.092, -0.002),
        (0.024, 0.042),
        (0.0, 0.042),
        (0.0, 0.034),
    ]
    b.add_lathe(horn_prof, center=tc, mat="VRV_Mat_AnodizedDark", segs=20, axis="Z", close_loop=False)
    # Silk-dome tweeter diaphragm + brass center cap
    dome_prof = [
        (0.0, 0.016),
        (0.014, 0.020),
        (0.024, 0.034),
        (0.0, 0.034),
    ]
    b.add_lathe(dome_prof, center=tc, mat="VRV_Mat_BrushedTitanium", segs=14, axis="Z", close_loop=False)

    # --- LOWER SLOTTED BASS-REFLEX PORT at Y = 0.27m ---
    b.add_hollow_frame(
        inner_w=0.25, inner_h=0.058, border_w=0.022, border_h=0.016, depth=0.028,
        center=(0.0, 0.27, -0.212), mat="VRV_Mat_BrushedTitanium",
        bevel=0.004, segments=2, front_inset_w=0.008, front_inset_h=0.005,
    )
    b.add_beveled_box(
        center=(0.0, 0.27, -0.194), size=(0.255, 0.062, 0.016),
        mat="VRV_Mat_AcousticGrille", bevel=0.002, segments=1,
    )

    # --- TWIN VERTICAL CYAN EMISSIVE LIGHT BLADES along left/right 45-deg front chamfers ---
    for sx in (-1.0, 1.0):
        b.add_beveled_box(
            center=(sx * 0.198, 1.02, -0.184), size=(0.012, 1.62, 0.012),
            mat="VRV_Mat_EmissiveCyan", bevel=0.002, segments=1, rot=(0.0, sx * 45.0, 0.0),
        )

    # Rear brushed-titanium binding-post terminal plate (+Z)
    b.add_beveled_box(
        center=(0.0, 0.34, 0.218), size=(0.14, 0.18, 0.014),
        mat="VRV_Mat_AnodizedDark", bevel=0.003, segments=1,
    )
    for bx in (-0.032, 0.032):
        for by in (0.30, 0.38):
            b.add_tube((bx, by, 0.222), (bx, by, 0.242), 0.008, "VRV_Mat_SatinBrass", segs=8)

    mount = {
        "pivot": "Floor-grounded at isolation cone tips (X=0, Y=0, Z=0); front drivers face -Z",
        "audio_source_position": [0.0, 1.15, -0.22],
    }
    return b, mount


def build_club_truss_stage():
    """
    7. VRV_Club_TrussStage.fbx
    Authentic Aluminum Box-Truss Stage Gantry (Y=0 base, ~6.88m wide, 4.55m tall):
    - Frames 4.00m x 2.25m center screen opening centered at (0, 2.95, 0)
    - Frames flanking left/right Visualizer Tower openings (0.85m x 3.20m at X=+-2.75, Y=2.45, Z=0)
    - True 4-chord box-truss columns + diagonal lacing struts + corner junction blocks
    - Top lighting truss with 4 angled sculpted stage wash cans
    - Glowing cyan + magenta neon edge tubes
    Strictly Quest-safe <= 4,000 tris!
    """
    b = UnityMeshBuilder("VRV_Club_TrussStage")

    # Truss layout in Unity space:
    # Center screen aperture: X in [-2.00, +2.00], Y in [1.825, 4.075], Z = 0
    # Visualizer wings: X in [-3.175, -2.325] & [+2.325, +3.175], Y in [0.85, 4.05], Z = 0
    # So vertical columns sit cleanly at Z = +0.16 (front chord face at Z = +0.05 -> zero clip with Z=0 quads!):
    #   Inner columns: X = ±2.1625 (width 0.22m -> X in [2.0525, 2.2725], clean 5cm gap from both screen & wing!)
    #   Outer columns: X = ±3.335  (width 0.22m -> X in [3.225, 3.445], total width 6.89m!)
    z_truss = 0.16
    half_c = 0.105  # 0.21m square box truss cross-section
    r_chord = 0.017
    r_lace = 0.0095

    def add_vertical_box_truss(cx, y0, y1, cz, bays=7):
        # Weighted steel baseplate at floor if y0 == 0
        if y0 <= 0.05:
            b.add_beveled_box(
                center=(cx, 0.022, cz), size=(0.34, 0.044, 0.34),
                mat="VRV_Mat_AnodizedDark", bevel=0.005, segments=1,
            )
        # 4 main vertical aluminum chords (6-sided smooth tubes)
        corners = [(-half_c, -half_c), (half_c, -half_c), (half_c, half_c), (-half_c, half_c)]
        for dx, dz in corners:
            b.add_tube((cx + dx, y0 + 0.04, cz + dz), (cx + dx, y1, cz + dz), r_chord, "VRV_Mat_BrushedTitanium", segs=6)
        # Zigzag diagonal lacing struts on front (-Z) & left/right sides for authentic 3D box-truss silhouette
        step = (y1 - (y0 + 0.08)) / bays
        for k in range(bays):
            ya = y0 + 0.08 + k * step
            yb = ya + step
            if k % 2 == 0:
                b.add_tube((cx - half_c, ya, cz - half_c), (cx + half_c, yb, cz - half_c), r_lace, "VRV_Mat_BrushedTitanium", segs=4)
                b.add_tube((cx - half_c, ya, cz - half_c), (cx - half_c, yb, cz + half_c), r_lace, "VRV_Mat_BrushedTitanium", segs=4)
                b.add_tube((cx + half_c, ya, cz + half_c), (cx + half_c, yb, cz - half_c), r_lace, "VRV_Mat_BrushedTitanium", segs=4)
            else:
                b.add_tube((cx + half_c, ya, cz - half_c), (cx - half_c, yb, cz - half_c), r_lace, "VRV_Mat_BrushedTitanium", segs=4)
                b.add_tube((cx - half_c, ya, cz + half_c), (cx - half_c, yb, cz - half_c), r_lace, "VRV_Mat_BrushedTitanium", segs=4)
                b.add_tube((cx + half_c, ya, cz - half_c), (cx + half_c, yb, cz + half_c), r_lace, "VRV_Mat_BrushedTitanium", segs=4)

    def add_horizontal_box_truss(x0, x1, cy, cz, bays=6):
        corners = [(-half_c, -half_c), (half_c, -half_c), (half_c, half_c), (-half_c, half_c)]
        for dy, dz in corners:
            b.add_tube((x0, cy + dy, cz + dz), (x1, cy + dy, cz + dz), r_chord, "VRV_Mat_BrushedTitanium", segs=6)
        step = (x1 - x0) / bays
        for k in range(bays):
            xa = x0 + k * step
            xb = xa + step
            if k % 2 == 0:
                b.add_tube((xa, cy - half_c, cz - half_c), (xb, cy + half_c, cz - half_c), r_lace, "VRV_Mat_BrushedTitanium", segs=4)
                b.add_tube((xa, cy + half_c, cz - half_c), (xb, cy + half_c, cz + half_c), r_lace, "VRV_Mat_BrushedTitanium", segs=4)
            else:
                b.add_tube((xa, cy + half_c, cz - half_c), (xb, cy - half_c, cz - half_c), r_lace, "VRV_Mat_BrushedTitanium", segs=4)
                b.add_tube((xa, cy + half_c, cz + half_c), (xb, cy + half_c, cz - half_c), r_lace, "VRV_Mat_BrushedTitanium", segs=4)

    # 4 vertical main box-truss towers (Y = 0 to 4.24)
    col_xs = (-3.335, -2.1625, 2.1625, 3.335)
    for cx in col_xs:
        add_vertical_box_truss(cx, 0.0, 4.24, z_truss, bays=6)
        # Machined corner junction cube block at top header intersection (Y = 4.345)
        b.add_beveled_box(
            center=(cx, 4.345, z_truss), size=(0.26, 0.26, 0.26),
            mat="VRV_Mat_AnodizedDark", bevel=0.012, segments=1,
        )

    # Top horizontal main header truss spanning all 4 columns (Y = 4.345)
    add_horizontal_box_truss(-3.21, -2.29, 4.345, z_truss, bays=2)
    add_horizontal_box_truss(-2.04, 2.04, 4.345, z_truss, bays=5)
    add_horizontal_box_truss(2.29, 3.21, 4.345, z_truss, bays=2)

    # Center screen lower cross-truss rail (Y = 1.66) + wing base cross-bars (Y = 0.72)
    add_horizontal_box_truss(-2.04, 2.04, 1.66, z_truss, bays=4)
    for cx in (-2.1625, 2.1625):
        b.add_beveled_box(
            center=(cx, 1.66, z_truss), size=(0.25, 0.25, 0.25),
            mat="VRV_Mat_AnodizedDark", bevel=0.010, segments=1,
        )
    for x_mid in (-2.75, 2.75):
        b.add_beveled_box(
            center=(x_mid, 0.72, z_truss), size=(0.94, 0.11, 0.16),
            mat="VRV_Mat_AnodizedDark", bevel=0.008, segments=1,
        )

    # Subtle dark mounting frame rail behind center screen (Z = +0.03)
    b.add_hollow_frame(
        inner_w=4.00, inner_h=2.25, border_w=0.045, border_h=0.045, depth=0.045,
        center=(0.0, 2.95, 0.032), mat="VRV_Mat_AnodizedDark", bevel=0.005, segments=1,
    )

    # 4 Sculpted Angled Stage Wash Light Cans mounted on top header truss (angled 28 deg downward toward -Z!)
    can_body_prof = [
        (0.0, 0.14),
        (0.085, 0.135),
        (0.095, 0.08),
        (0.105, -0.08),
        (0.115, -0.14),
        (0.092, -0.14),
        (0.085, -0.09),
        (0.0, -0.09),
    ]
    lens_prof = [
        (0.0, -0.095),
        (0.082, -0.095),
        (0.082, -0.080),
        (0.0, -0.080),
    ]
    wash_xs = (-2.75, -1.08, 1.08, 2.75)
    for idx, wx in enumerate(wash_xs):
        # Yoke mount bracket rising from top header
        b.add_beveled_box(
            center=(wx, 4.50, z_truss - 0.02), size=(0.24, 0.03, 0.05),
            mat="VRV_Mat_AnodizedDark", bevel=0.003, segments=1,
        )
        for sx in (-0.115, 0.115):
            b.add_beveled_box(
                center=(wx + sx, 4.58, z_truss - 0.02), size=(0.022, 0.16, 0.04),
                mat="VRV_Mat_AnodizedDark", bevel=0.002, segments=1,
            )
        # Angled wash can body (Unity Euler(-26, 0, 0) pitches -Z front DOWNWARD toward crowd!)
        # Verify: Unity Euler(-26, 0, 0) on (0, 0, -1): y' = -(-1)*sin(-26) = -sin(26) (DOWN!), z' = -cos(26) (-Z)!
        can_pos = (wx, 4.63, z_truss - 0.04)
        b.add_lathe(can_body_prof, center=can_pos, mat="VRV_Mat_AnodizedDark", segs=12, axis="Z", rot=(-26.0, 0.0, 0.0))
        lens_mat = "VRV_Mat_EmissiveCyan" if idx in (0, 3) else "VRV_Mat_EmissiveMagenta"
        b.add_lathe(lens_prof, center=can_pos, mat=lens_mat, segs=10, axis="Z", rot=(-26.0, 0.0, 0.0))

    # Glowing Cyan + Magenta Neon Edge Tubes framing the truss gantry!
    # Outer vertical cyan neon edge tubes
    for sx in (-3.455, 3.455):
        b.add_tube((sx, 0.25, z_truss - half_c), (sx, 4.20, z_truss - half_c), 0.014, "VRV_Mat_EmissiveCyan", segs=6)
    # Inner vertical magenta neon edge tubes framing center screen & visualizer wings
    for sx in (-2.045, 2.045):
        b.add_tube((sx, 1.82, z_truss - half_c), (sx, 4.10, z_truss - half_c), 0.013, "VRV_Mat_EmissiveMagenta", segs=6)
    # Top header horizontal neon tube (magenta) + screen lower bar neon tube (cyan)
    b.add_tube((-3.20, 4.46, z_truss - half_c), (3.20, 4.46, z_truss - half_c), 0.015, "VRV_Mat_EmissiveMagenta", segs=6)
    b.add_tube((-1.98, 1.54, z_truss - half_c), (1.98, 1.54, z_truss - half_c), 0.014, "VRV_Mat_EmissiveCyan", segs=6)

    mount = {
        "pivot": "Floor-grounded at baseplates (X=0, Y=0, Z=0); truss stands at Z=+0.16 behind Z=0 screen plane",
        "center_screen_quad": {"localPosition": [0.0, 2.95, 0.0], "localRotation": [0.0, 0.0, 0.0], "localScale": [4.00, 2.25, 1.0]},
        "visualizer_pillar_left": {"localPosition": [-2.75, 2.45, 0.0], "localRotation": [0.0, 0.0, 0.0], "localScale": [0.85, 3.20, 1.0]},
        "visualizer_pillar_right": {"localPosition": [2.75, 2.45, 0.0], "localRotation": [0.0, 0.0, 0.0], "localScale": [0.85, 3.20, 1.0]},
    }
    return b, mount


def build_club_dj_booth():
    """
    8. VRV_Club_DJBooth.fbx
    Sculpted Pro Club DJ Booth (Y=0 base, 2.20m wide, 1.08m deck height, 0.78m deep):
    - Matte-dark chamfered front fascia with glowing cyan & magenta chevron LED bars
    - Top DJ console: dual circular recessed turntable jog-wheels w/ brushed titanium platters + glowing ring,
      pitch fader rails, central 4-channel club mixer w/ raised rotary EQ knobs & channel faders
    - Integrated angled upper bracket (22 deg tilt facing -Z) for VR-Video Control Deck
    Strictly Quest-safe <= 4,000 tris!
    """
    b = UnityMeshBuilder("VRV_Club_DJBooth")

    # Weighted steel kickplate base (Y = 0.0 to 0.065)
    b.add_beveled_box(
        center=(0.0, 0.0325, 0.015), size=(2.06, 0.065, 0.68),
        mat="VRV_Mat_AnodizedDark", bevel=0.008, segments=2,
    )

    # Main sculptural chamfered DJ booth chassis (Y = 0.065 to 1.040, 2.20m wide x 0.76m deep)
    # Tapered slightly wider at top for aggressive club DJ console silhouette!
    b.add_beveled_box(
        center=(0.0, 0.552, 0.0), size=(2.14, 0.975, 0.74),
        mat="VRV_Mat_MatteChassis", bevel=0.022, segments=2,
        taper_bot=(0.94, 0.92),
    )

    # Sculpted brushed-titanium angled side armor cheeks (X = ±1.085)
    for sx in (-1.0, 1.0):
        b.add_beveled_box(
            center=(sx * 1.075, 0.56, 0.0), size=(0.050, 0.96, 0.66),
            mat="VRV_Mat_BrushedTitanium", bevel=0.010, segments=2,
            taper_bot=(1.0, 0.90),
        )

    # Top deck console trim bezel (Y = 1.040 to 1.080 -> exact 1.08m top deck!)
    b.add_beveled_box(
        center=(0.0, 1.060, 0.0), size=(2.20, 0.042, 0.78),
        mat="VRV_Mat_AnodizedDark", bevel=0.009, segments=2,
    )

    # Front Sculpted Faceted Fascia Plate (-Z at Z = -0.372)
    b.add_beveled_box(
        center=(0.0, 0.56, -0.365), size=(1.88, 0.84, 0.032),
        mat="VRV_Mat_AnodizedDark", bevel=0.012, segments=2,
    )

    # --- GLOWING CYAN & MAGENTA CHEVRON LED BARS on front fascia (-Z) ---
    # 3 nested geometric downward-pointing chevron V bars!
    def add_chevron(cy, half_w, drop_h, thick, mat_name):
        # Left arm & right arm of V chevron
        b.add_tube((-half_w, cy + drop_h, -0.386), (0.0, cy, -0.386), thick, mat_name, segs=6)
        b.add_tube((0.0, cy, -0.386), (half_w, cy + drop_h, -0.386), thick, mat_name, segs=6)

    add_chevron(0.24, 0.78, 0.24, 0.014, "VRV_Mat_EmissiveCyan")
    add_chevron(0.44, 0.66, 0.21, 0.014, "VRV_Mat_EmissiveMagenta")
    add_chevron(0.64, 0.54, 0.18, 0.014, "VRV_Mat_EmissiveCyan")
    # Flanking vertical neon side accents on front facade
    for sx in (-0.96, 0.96):
        b.add_beveled_box(
            center=(sx, 0.56, -0.376), size=(0.014, 0.80, 0.012),
            mat="VRV_Mat_EmissiveMagenta", bevel=0.002, segments=1,
        )

    # --- TOP DJ CONSOLE (Y = 1.080m): Dual CDJ Turntable Decks + Central 4-Channel Mixer ---
    deck_y = 1.081

    # Dual CDJ Deck Chassis (Left X = -0.66, Right X = +0.66)
    jog_platter_prof = [
        (0.0, 0.022),
        (0.115, 0.022),
        (0.125, 0.016),
        (0.128, 0.002),
        (0.0, 0.002),
    ]
    jog_ring_prof = [
        (0.128, 0.004),
        (0.138, 0.004),
        (0.138, 0.013),
        (0.128, 0.013),
    ]
    jog_center_prof = [
        (0.0, 0.026),
        (0.052, 0.026),
        (0.056, 0.022),
        (0.0, 0.022),
    ]

    for idx, sx in enumerate((-0.66, 0.66)):
        # Deck chassis plate
        b.add_beveled_box(
            center=(sx, deck_y + 0.010, -0.04), size=(0.44, 0.022, 0.48),
            mat="VRV_Mat_MatteChassis", bevel=0.005, segments=1,
        )
        # Dark glass upper waveform display on each CDJ deck
        b.add_beveled_box(
            center=(sx, deck_y + 0.023, 0.125), size=(0.24, 0.008, 0.085),
            mat="VRV_Mat_DarkGlass", bevel=0.002, segments=1,
        )
        # Circular turntable jog-wheel platter + glowing LED ring + dark-glass center display
        jc = (sx - 0.025, deck_y + 0.019, -0.055)
        b.add_lathe(jog_platter_prof, center=jc, mat="VRV_Mat_BrushedTitanium", segs=18, axis="Y")
        ring_mat = "VRV_Mat_EmissiveCyan" if idx == 0 else "VRV_Mat_EmissiveMagenta"
        b.add_lathe(jog_ring_prof, center=jc, mat=ring_mat, segs=18, axis="Y", close_loop=True)
        b.add_lathe(jog_center_prof, center=jc, mat="VRV_Mat_DarkGlass", segs=14, axis="Y")

        # Tempo pitch fader rail + slider cap on right side of each deck
        px = sx + 0.165
        b.add_beveled_box(
            center=(px, deck_y + 0.022, -0.055), size=(0.018, 0.008, 0.19),
            mat="VRV_Mat_AnodizedDark", bevel=0.001, segments=1,
        )
        b.add_beveled_box(
            center=(px, deck_y + 0.032, -0.035), size=(0.028, 0.016, 0.026),
            mat="VRV_Mat_BrushedTitanium", bevel=0.003, segments=1,
        )

        # Backlit Play & Cue buttons (front-left corner of each CDJ)
        b.add_beveled_box(
            center=(sx - 0.165, deck_y + 0.025, -0.205), size=(0.044, 0.010, 0.044),
            mat="VRV_Mat_EmissiveCyan", bevel=0.002, segments=1,
        )
        b.add_beveled_box(
            center=(sx - 0.105, deck_y + 0.025, -0.205), size=(0.044, 0.010, 0.044),
            mat="VRV_Mat_EmissiveMagenta", bevel=0.002, segments=1,
        )

    # --- CENTRAL 4-CHANNEL CLUB MIXER (X = 0, Z = -0.04) ---
    b.add_beveled_box(
        center=(0.0, deck_y + 0.012, -0.04), size=(0.56, 0.026, 0.48),
        mat="VRV_Mat_AnodizedDark", bevel=0.006, segments=1,
    )
    # 4 channels: rotary EQ knobs (3 rows x 4 cols = 12 knobs) + 4 vertical channel faders!
    knob_prof = [
        (0.0, 0.020),
        (0.012, 0.020),
        (0.014, 0.016),
        (0.014, 0.000),
        (0.0, 0.000),
    ]
    ch_xs = (-0.165, -0.055, 0.055, 0.165)
    for cx in ch_xs:
        # 3 raised rotary EQ knobs (Hi / Mid / Low)
        for kz in (0.145, 0.085, 0.025):
            b.add_lathe(knob_prof, center=(cx, deck_y + 0.024, kz), mat="VRV_Mat_BrushedTitanium", segs=8, axis="Y")
        # Channel fader slot + raised fader cap
        b.add_beveled_box(
            center=(cx, deck_y + 0.026, -0.085), size=(0.012, 0.006, 0.135),
            mat="VRV_Mat_MatteChassis", bevel=0.001, segments=1,
        )
        fader_z = -0.065 if abs(cx) < 0.1 else -0.105
        b.add_beveled_box(
            center=(cx, deck_y + 0.036, fader_z), size=(0.026, 0.018, 0.022),
            mat="VRV_Mat_BrushedTitanium", bevel=0.003, segments=1,
        )

    # Crossfader rail + cap along front edge of mixer
    b.add_beveled_box(
        center=(0.0, deck_y + 0.026, -0.205), size=(0.24, 0.006, 0.014),
        mat="VRV_Mat_MatteChassis", bevel=0.001, segments=1,
    )
    b.add_beveled_box(
        center=(0.0, deck_y + 0.036, -0.205), size=(0.022, 0.018, 0.030),
        mat="VRV_Mat_EmissiveCyan", bevel=0.003, segments=1,
    )
    # Twin glowing VU meter strips beside mixer center
    for vx, vmat in ((-0.235, "VRV_Mat_EmissiveCyan"), (0.235, "VRV_Mat_EmissiveMagenta")):
        b.add_beveled_box(
            center=(vx, deck_y + 0.027, 0.02), size=(0.014, 0.006, 0.24),
            mat=vmat, bevel=0.001, segments=1,
        )

    # --- INTEGRATED ANGLED UPPER CONTROL DECK BRACKET (22 deg tilt facing -Z) ---
    tilt = 22.0
    rad = math.radians(tilt)
    normal_22 = (0.0, math.sin(rad), -math.cos(rad))

    # Twin sculpted brushed-titanium riser stanchions anchored near rear edge (Z = +0.28)
    for sx in (-0.48, 0.48):
        b.add_beveled_box(
            center=(sx, 1.28, 0.27), size=(0.058, 0.42, 0.082),
            mat="VRV_Mat_BrushedTitanium", bevel=0.007, segments=2,
            rake_top_z=-0.04,
        )
    # Crossbar & tilted VESA mount plate at (0, 1.50, +0.21), tilted 22 deg facing -Z
    bracket_pos = (0.0, 1.50, 0.21)
    b.add_beveled_box(
        center=bracket_pos, size=(1.18, 0.34, 0.028),
        mat="VRV_Mat_AnodizedDark", bevel=0.006, segments=2, rot=(tilt, 0.0, 0.0),
    )
    # Subtle magenta accent bar along lower edge of upper bracket
    bar_off = unity_rotate_point((0.0, -0.175, -0.018), (tilt, 0.0, 0.0))
    b.add_beveled_box(
        center=tuple(bracket_pos[i] + bar_off[i] for i in range(3)),
        size=(0.86, 0.014, 0.012),
        mat="VRV_Mat_EmissiveMagenta", bevel=0.002, segments=1, rot=(tilt, 0.0, 0.0),
    )

    canvas_pos = [round(bracket_pos[i] + normal_22[i] * 0.024, 4) for i in range(3)]
    mount = {
        "pivot": "Floor-grounded at bottom center (X=0, Y=0, Z=0); front chevron fascia faces -Z",
        "deck_surface_y": 1.08,
        "control_deck_mount": {
            "localPosition": canvas_pos,
            "localRotation": [22.0, 0.0, 0.0],
            "normal": [round(c, 4) for c in normal_22],
        },
    }
    return b, mount


def build_club_sub_stack():
    """
    9. VRV_Club_SubStack.fbx
    Dual-chamber Club Subwoofer Stack (Y=0 base, 1.65m tall, 0.85m wide, 0.75m deep):
    - Lower folded-horn bass port cabinet + upper ribbed steel grille sub cabinet
    - Horizontal steel grille ribs, side recessed carry handles, 8 corner bumper guards
    - Magenta & cyan LED status strips
    """
    b = UnityMeshBuilder("VRV_Club_SubStack")

    # 4 heavy-duty rubber isolation feet touching Y = 0.000
    for fx in (-0.33, 0.33):
        for fz in (-0.28, 0.28):
            b.add_beveled_box(
                center=(fx, 0.020, fz), size=(0.11, 0.040, 0.11),
                mat="VRV_Mat_AnodizedDark", bevel=0.006, segments=1,
            )

    # --- LOWER CABINET (Y = 0.040 to 0.820): Sculpted Folded-Horn Bass Port ---
    # Rear + side + top/bottom structural box
    b.add_beveled_box(
        center=(0.0, 0.430, 0.065), size=(0.83, 0.78, 0.60),
        mat="VRV_Mat_MatteChassis", bevel=0.014, segments=2,
    )
    # Deep folded-horn front mouth surround frame (Z = -0.375 to -0.195)
    b.add_hollow_frame(
        inner_w=0.66, inner_h=0.58, border_w=0.085, border_h=0.10, depth=0.18,
        center=(0.0, 0.430, -0.280), mat="VRV_Mat_AnodizedDark",
        bevel=0.012, segments=2, front_inset_w=0.055, front_inset_h=0.055,
    )
    # Dark acoustic throat backplate + angled inner folded-horn divider vane
    b.add_beveled_box(
        center=(0.0, 0.430, -0.205), size=(0.68, 0.60, 0.024),
        mat="VRV_Mat_AcousticGrille", bevel=0.003, segments=1,
    )
    b.add_beveled_box(
        center=(0.0, 0.430, -0.285), size=(0.036, 0.58, 0.14),
        mat="VRV_Mat_AnodizedDark", bevel=0.005, segments=1,
    )
    # Inner angled upper/lower horn flare baffles
    for sy in (-1.0, 1.0):
        b.add_beveled_box(
            center=(0.0, 0.430 + sy * 0.21, -0.280), size=(0.64, 0.028, 0.15),
            mat="VRV_Mat_MatteChassis", bevel=0.004, segments=1, rot=(sy * 18.0, 0.0, 0.0),
        )

    # Stacking isolation channel between lower and upper sub cabinets (Y = 0.820 to 0.855)
    b.add_beveled_box(
        center=(0.0, 0.8375, 0.0), size=(0.78, 0.035, 0.68),
        mat="VRV_Mat_AnodizedDark", bevel=0.005, segments=1,
    )

    # --- UPPER CABINET (Y = 0.855 to 1.650): Dual-Ported Grille Sub ---
    b.add_beveled_box(
        center=(0.0, 1.2525, 0.045), size=(0.83, 0.795, 0.64),
        mat="VRV_Mat_MatteChassis", bevel=0.014, segments=2,
    )
    # Front recessed grille surround frame
    b.add_hollow_frame(
        inner_w=0.68, inner_h=0.62, border_w=0.075, border_h=0.0875, depth=0.11,
        center=(0.0, 1.2525, -0.315), mat="VRV_Mat_AnodizedDark",
        bevel=0.010, segments=2, front_inset_w=0.02, front_inset_h=0.02,
    )
    # Acoustic dark grille cloth inside bay
    b.add_beveled_box(
        center=(0.0, 1.2525, -0.280), size=(0.69, 0.63, 0.020),
        mat="VRV_Mat_AcousticGrille", bevel=0.002, segments=1,
    )
    # 7 sculpted horizontal brushed-titanium steel protective grille ribs across upper cab!
    for i in range(7):
        t = (i / 6.0) - 0.5
        ry = 1.2525 + t * 0.52
        b.add_beveled_box(
            center=(0.0, ry, -0.348), size=(0.68, 0.018, 0.022),
            mat="VRV_Mat_BrushedTitanium", bevel=0.003, segments=1,
        )

    # --- 8 CORNER BUMPER GUARDS (4 bottom/top on lower cab, 4 top on upper cab) ---
    for sx in (-0.405, 0.405):
        for sz in (-0.345, 0.345):
            for cy in (0.075, 0.785, 0.890, 1.615):
                b.add_beveled_box(
                    center=(sx, cy, sz), size=(0.068, 0.072, 0.068),
                    mat="VRV_Mat_BrushedTitanium", bevel=0.008, segments=1,
                )

    # --- RECESSED SIDE CARRY HANDLES on both ±X sides (both cabinets) ---
    for sx in (-1.0, 1.0):
        for cy in (0.43, 1.25):
            # Recessed handle dish frame
            b.add_beveled_box(
                center=(sx * 0.418, cy, 0.02), size=(0.018, 0.16, 0.22),
                mat="VRV_Mat_AnodizedDark", bevel=0.004, segments=1,
            )
            # Tubular steel grab bar
            b.add_tube((sx * 0.428, cy, -0.065), (sx * 0.428, cy, 0.105), 0.012, "VRV_Mat_BrushedTitanium", segs=6)

    # --- MAGENTA & CYAN LED STATUS STRIPS along front side bevels ---
    for sx in (-0.398, 0.398):
        b.add_beveled_box(
            center=(sx, 0.43, -0.370), size=(0.014, 0.54, 0.012),
            mat="VRV_Mat_EmissiveMagenta", bevel=0.002, segments=1,
        )
        b.add_beveled_box(
            center=(sx, 1.25, -0.370), size=(0.014, 0.56, 0.012),
            mat="VRV_Mat_EmissiveCyan", bevel=0.002, segments=1,
        )

    mount = {
        "pivot": "Floor-grounded at rubber feet (X=0, Y=0, Z=0); horn & grille face -Z",
        "audio_source_position": [0.0, 0.85, -0.38],
    }
    return b, mount


def build_wall_tv_frame():
    """
    10. VRV_WallTV_Frame.fbx
    Frameless Wall-Mount OLED Display (2.40m x 1.35m inner opening):
    - Back wall contact plate cleanly at Unity Z = 0.000 (extending into -Z toward room!)
    - Screen plane cleanly at Unity Z = -0.090m facing -Z
    - Beveled anodized-dark OLED bezel, sleek lower chin cyan status strip
    - Articulated dual-arm VESA wall-mount bracket from Z = 0.0 to TV rear!
    """
    b = UnityMeshBuilder("VRV_WallTV_Frame")

    # Ultra-slim anodized-dark OLED outer bezel (2.46m x 1.41m around exact 2.40m x 1.35m opening)
    # Screen quad sits at Z = -0.090 -> bezel spans Z = -0.098 to -0.062
    b.add_hollow_frame(
        inner_w=2.40, inner_h=1.35, border_w=0.032, border_h=0.032, depth=0.036,
        center=(0.0, 0.0, -0.080), mat="VRV_Mat_AnodizedDark",
        bevel=0.005, segments=2,
    )
    # Micro brushed-titanium outer wrap trim around OLED edge
    b.add_hollow_frame(
        inner_w=2.456, inner_h=1.406, border_w=0.009, border_h=0.009, depth=0.030,
        center=(0.0, 0.0, -0.078), mat="VRV_Mat_BrushedTitanium",
        bevel=0.002, segments=1,
    )
    # Screen backing plate behind Z = -0.090 (front surface at Z = -0.083 -> zero Z-fighting!)
    b.add_beveled_box(
        center=(0.0, 0.0, -0.070), size=(2.42, 1.37, 0.026),
        mat="VRV_Mat_DarkGlass", bevel=0.004, segments=1,
    )

    # Sleek lower brushed-titanium chin bar + centered cyan status LED strip
    b.add_beveled_box(
        center=(0.0, -0.716, -0.082), size=(0.76, 0.020, 0.024),
        mat="VRV_Mat_BrushedTitanium", bevel=0.003, segments=2,
    )
    b.add_beveled_box(
        center=(0.0, -0.716, -0.096), size=(0.28, 0.007, 0.006),
        mat="VRV_Mat_EmissiveCyan", bevel=0.001, segments=1,
    )

    # Tapered rear electronics box on TV back (Z = -0.062 to -0.040)
    b.add_beveled_box(
        center=(0.0, -0.04, -0.052), size=(1.92, 0.96, 0.024),
        mat="VRV_Mat_MatteChassis", bevel=0.007, segments=2,
    )

    # --- ARTICULATED DUAL-ARM VESA WALL-MOUNT BRACKET (Z = 0.000 wall contact to Z = -0.044 TV rear!) ---
    # 1. Heavy-duty chamfered wall anchor plate flush at Unity Z = 0.000 (Z in [-0.012, 0.000])
    b.add_beveled_box(
        center=(0.0, 0.0, -0.006), size=(0.68, 0.34, 0.012),
        mat="VRV_Mat_AnodizedDark", bevel=0.003, segments=1,
    )
    # 6 machined hex mounting bolt heads on wall plate
    for bx in (-0.28, 0.0, 0.28):
        for by in (-0.12, 0.12):
            b.add_tube((bx, by, -0.012), (bx, by, -0.020), 0.010, "VRV_Mat_BrushedTitanium", segs=6)

    # 2. VESA TV mounting plate on rear electronics housing (Z = -0.044 to -0.034)
    b.add_beveled_box(
        center=(0.0, 0.0, -0.039), size=(0.44, 0.44, 0.010),
        mat="VRV_Mat_AnodizedDark", bevel=0.003, segments=1,
    )

    # 3. Dual articulated steel cantilever arms with central machined pivot knuckles
    for sy in (-0.10, 0.10):
        # Left & right scissor linkages from wall plate (Z=-0.013, cleanly inside Z<=0) -> mid knuckle (Z=-0.025) -> TV plate (Z=-0.038)
        for sx in (-1.0, 1.0):
            b.add_tube((sx * 0.24, sy, -0.014), (sx * 0.15, sy, -0.025), 0.011, "VRV_Mat_BrushedTitanium", segs=6)
            b.add_tube((sx * 0.15, sy, -0.025), (sx * 0.17, sy, -0.038), 0.011, "VRV_Mat_BrushedTitanium", segs=6)
            # Pivot knuckle pin
            b.add_tube((sx * 0.15, sy - 0.022, -0.025), (sx * 0.15, sy + 0.022, -0.025), 0.012, "VRV_Mat_AnodizedDark", segs=8)

    mount = {
        "pivot": "Wall-mounted: rear anchor plate flush at Unity Z = 0.000, extending into -Z toward room",
        "screen_quad": {"localPosition": [0.0, 0.0, -0.090], "localRotation": [0.0, 0.0, 0.0], "localScale": [2.40, 1.35, 1.0]},
        "ambilight_rim": {"localPosition": [0.0, 0.0, -0.025], "localRotation": [0.0, 0.0, 0.0], "localScale": [2.66, 1.60, 1.0]},
    }
    return b, mount


def build_wall_control_dock():
    """
    11. VRV_WallControlDock.fbx
    Low-profile beveled brushed-titanium wall control dock:
    - Wall back cleanly at Unity Z = 0.000
    - Recessed mount face (1.42m x 0.84m) cleanly at Unity Z = -0.045m facing -Z
    - Thin glowing cyan perimeter rim
    """
    b = UnityMeshBuilder("VRV_WallControlDock")

    # Rear wall shadow-gap anchor plinth flush at Unity Z = 0.000 (Z in [-0.022, 0.000])
    b.add_beveled_box(
        center=(0.0, 0.0, -0.011), size=(1.44, 0.86, 0.022),
        mat="VRV_Mat_AnodizedDark", bevel=0.005, segments=2,
    )

    # Thin continuous glowing cyan rim peeking cleanly around the wall shadow-gap perimeter (Z = -0.020 to -0.030)
    b.add_hollow_frame(
        inner_w=1.42, inner_h=0.84, border_w=0.064, border_h=0.064, depth=0.010,
        center=(0.0, 0.0, -0.025), mat="VRV_Mat_EmissiveCyan",
        bevel=0.002, segments=1,
    )

    # Outer sculpted brushed-titanium chamfered bezel framing the 1.42m x 0.84m recessed panel bay
    # Spans Z = -0.060 to -0.022 (3-segment silky chamfer)
    b.add_hollow_frame(
        inner_w=1.42, inner_h=0.84, border_w=0.056, border_h=0.056, depth=0.038,
        center=(0.0, 0.0, -0.041), mat="VRV_Mat_BrushedTitanium",
        bevel=0.009, segments=3, front_inset_w=0.008, front_inset_h=0.008,
    )

    # Recessed dark-glass mounting plate with front surface cleanly at Unity Z = -0.045m!
    # Box Z center = -0.034, thickness = 0.022 -> front face at Z = -0.045m exact!
    b.add_beveled_box(
        center=(0.0, 0.0, -0.034), size=(1.43, 0.85, 0.022),
        mat="VRV_Mat_DarkGlass", bevel=0.003, segments=1,
    )

    # 4 recessed architectural corner hex fasteners on outer titanium bezel corners
    for sx in (-0.738, 0.738):
        for sy in (-0.448, 0.448):
            b.add_tube((sx, sy, -0.054), (sx, sy, -0.062), 0.007, "VRV_Mat_AnodizedDark", segs=6)

    # Sleek centered lower status bar & recessed dark sensor pill on bottom bezel chin
    b.add_beveled_box(
        center=(0.0, -0.448, -0.059), size=(0.24, 0.012, 0.006),
        mat="VRV_Mat_AnodizedDark", bevel=0.002, segments=1,
    )
    b.add_beveled_box(
        center=(0.0, -0.448, -0.062), size=(0.11, 0.005, 0.004),
        mat="VRV_Mat_EmissiveCyan", bevel=0.001, segments=1,
    )

    mount = {
        "pivot": "Wall-mounted: rear anchor flush at Unity Z = 0.000, extending into -Z toward room",
        "control_deck_mount": {
            "localPosition": [0.0, 0.0, -0.048],
            "localRotation": [0.0, 0.0, 0.0],
            "clear_aperture": [1.42, 0.84],
            "recommended_canvas_scale": 0.00108,
        },
    }
    return b, mount


def build_portable_tablet_body():
    """
    12. VRV_PortableTablet_Body.fbx
    True rounded-corner unibody machined-aluminum handheld tablet:
    - 0.38m x 0.25m x 0.016m centered at (0, 0, 0)
    - Front glass screen plane at Unity Z = -0.0085m facing -Z (rear at +0.0075m)
    - Multi-segment rounded corners, chamfered brushed-titanium edge band,
      contoured matte-dark grip back, side power/volume buttons, thin cyan accent rim
    """
    b = UnityMeshBuilder("VRV_PortableTablet_Body")

    # Main brushed-titanium rounded-corner unibody frame (0.380m x 0.250m, corner radius 0.018m)
    # Z from -0.0082 to +0.0058 (thickness 0.014m, centered Z = -0.0012)
    outer_prof = rounded_rect_2d(0.380, 0.250, r=0.018, corner_segs=6)
    b.add_prism_extrude(
        outer_prof, depth=0.0140, center=(0.0, 0.0, -0.0012),
        mat="VRV_Mat_BrushedTitanium", axis="Z", bevel=0.0028, segments=2, bevel_cap_only=True,
    )

    # Gently contoured matte-dark grip back shell (Z from +0.0025 to +0.0075 -> max_z = +0.0075!)
    back_prof = rounded_rect_2d(0.358, 0.228, r=0.015, corner_segs=5)
    b.add_prism_extrude(
        back_prof, depth=0.0050, center=(0.0, 0.0, 0.0050),
        mat="VRV_Mat_MatteChassis", axis="Z", bevel=0.0018, segments=2, bevel_cap_only=True,
    )

    # Edge-to-edge front dark-glass screen panel: front surface at EXACT Unity Z = -0.0085m!
    # Z center = -0.0070, thickness = 0.0030 -> front = -0.0085m exact!
    glass_prof = rounded_rect_2d(0.368, 0.238, r=0.014, corner_segs=5)
    b.add_prism_extrude(
        glass_prof, depth=0.0030, center=(0.0, 0.0, -0.0070),
        mat="VRV_Mat_DarkGlass", axis="Z", bevel=0.0006, segments=1, bevel_cap_only=True,
    )

    # Thin cyan accent rim tucked cleanly along top & bottom chamfers
    for sy in (-0.1245, 0.1245):
        b.add_beveled_box(
            center=(0.0, sy, -0.0035), size=(0.16, 0.0020, 0.0020),
            mat="VRV_Mat_EmissiveCyan", bevel=0.0004, segments=1,
        )

    # Side hardware buttons (machined brushed titanium):
    # Power button on top-right edge (+Y, +X)
    b.add_beveled_box(
        center=(0.135, 0.1262, -0.0010), size=(0.024, 0.0030, 0.0048),
        mat="VRV_Mat_BrushedTitanium", bevel=0.0008, segments=1,
    )
    # Volume rocker buttons on right edge (+X)
    for vy in (0.056, 0.022):
        b.add_beveled_box(
            center=(0.1912, vy, -0.0010), size=(0.0030, 0.026, 0.0048),
            mat="VRV_Mat_BrushedTitanium", bevel=0.0008, segments=1,
        )

    # Rear discreet camera/sensor pill & 3 satin-brass magnetic dock contact pads along bottom back!
    cam_prof = rounded_rect_2d(0.036, 0.016, r=0.007, corner_segs=3)
    b.add_prism_extrude(
        cam_prof, depth=0.0022, center=(-0.135, 0.082, 0.0076),
        mat="VRV_Mat_AnodizedDark", axis="Z", bevel=0.0005, segments=1,
    )
    for px in (-0.024, 0.0, 0.024):
        b.add_tube((px, -0.095, 0.0068), (px, -0.095, 0.0080), 0.0042, "VRV_Mat_SatinBrass", segs=8)

    mount = {
        "pivot": "Tablet body center (0, 0, 0) for VRCPickup; front glass plane at Z = -0.0085m facing -Z",
        "canvas_mount": {
            "localPosition": [0.0, 0.0, -0.0092],
            "localRotation": [0.0, 0.0, 0.0],
            "clear_glass_size": [0.358, 0.228],
            "recommended_scale_for_680x420": 0.00052,
        },
        "pickup_collider_size": [0.385, 0.255, 0.020],
    }
    return b, mount


def build_portable_tablet_dock():
    """
    13. VRV_PortableTablet_Dock.fbx
    Weighted angled magnetic tabletop charging dock (Y=0 desk base, 0.26m wide, 0.15m deep):
    - Chamfered anodized-dark prism body
    - Recessed rubberized charging cradle tilted 18 deg facing -Z (matching Unity Euler(18, 0, 0))
    - Brushed-titanium side cheeks + 3 satin-brass pogo contact pins + subtle cyan front charging LED
    """
    b = UnityMeshBuilder("VRV_PortableTablet_Dock")

    tilt = 18.0
    rad = math.radians(tilt)
    up_dir = (0.0, math.cos(rad), math.sin(rad))       # along tablet height
    front_n = (0.0, math.sin(rad), -math.cos(rad))     # tablet screen normal

    # Compute exact docked tablet homeTransform pose (tablet half_h=0.125, back at +0.008m from tablet center)
    # Slot floor contact center at (0, 0.026, -0.036)
    slot_base = (0.0, 0.026, -0.036)
    tablet_home = tuple(
        slot_base[i] + up_dir[i] * 0.126 + front_n[i] * 0.009
        for i in range(3)
    )

    # Low-profile non-slip rubber base pad + 4 corner isolation feet touching Y = 0.000 cleanly
    b.add_beveled_box(
        center=(0.0, 0.006, 0.0), size=(0.244, 0.006, 0.136),
        mat="VRV_Mat_MatteChassis", bevel=0.0015, segments=1,
    )
    for fx in (-0.104, 0.104):
        for fz in (-0.054, 0.054):
            b.add_beveled_box(
                center=(fx, 0.002, fz), size=(0.028, 0.004, 0.024),
                mat="VRV_Mat_AcousticGrille", bevel=0.001, segments=1,
            )

    # Sculpted chamfered anodized-dark weighted prism body (profile in (Z, Y) extruded along X = 0.246m)
    # Forms a solid front nose lip at Z=-0.075, recessed 18-deg charging pocket around slot_base,
    # and an angled magnetic backrest rising smoothly behind the tablet to Y=0.122m!
    # Backrest plane is just behind tablet rear (tablet rear = slot_base + up*t - front_n*0.001)
    def slot_pt(u_along, n_off):
        return (
            slot_base[2] + up_dir[2] * u_along + front_n[2] * n_off,
            slot_base[1] + up_dir[1] * u_along + front_n[1] * n_off,
        )

    p_lip_in = slot_pt(0.016, 0.019)    # inside top of front retaining lip (clear of tablet front!)
    p_lip_bot = slot_pt(0.0, 0.019)     # front corner of recessed cradle floor
    p_back_bot = slot_pt(0.0, -0.001)   # rear corner of cradle floor
    p_back_top = slot_pt(0.105, -0.001) # top of angled magnetic backrest

    dock_prof_zy = [
        (-0.074, 0.007),                # front bottom
        (0.074, 0.007),                 # rear bottom
        (0.064, 0.056),                 # rear chamfer heel
        (p_back_top[0] + 0.024, p_back_top[1]),  # top rear crest
        p_back_top,                     # top of backrest face
        p_back_bot,                     # bottom of backrest face
        p_lip_bot,                      # bottom front of cradle slot
        p_lip_in,                       # inner lip top
        (-0.064, p_lip_in[1] - 0.003),  # front beveled nose crest
        (-0.075, 0.024),                # front angled nose face
    ]
    b.add_prism_extrude(
        dock_prof_zy, depth=0.244, center=(0.0, 0.0, 0.0),
        mat="VRV_Mat_AnodizedDark", axis="X", bevel=0.004, segments=2, bevel_cap_only=True,
    )

    # Brushed-titanium machined side accent cheeks bringing exact width to 0.260m
    cheek_zy = [
        (-0.070, 0.010),
        (0.070, 0.010),
        (0.060, 0.054),
        (p_back_top[0] + 0.020, p_back_top[1] - 0.006),
        (p_back_top[0] - 0.004, p_back_top[1] - 0.008),
        (-0.060, 0.036),
        (-0.072, 0.022),
    ]
    for sx in (-1.0, 1.0):
        b.add_prism_extrude(
            cheek_zy, depth=0.010, center=(sx * 0.125, 0.0, 0.0),
            mat="VRV_Mat_BrushedTitanium", axis="X", bevel=0.0025, segments=2, bevel_cap_only=True,
        )

    # Rear recessed USB-C power port bezel & cable relief collar (+Z back)
    b.add_beveled_box(
        center=(0.0, 0.024, 0.072), size=(0.032, 0.016, 0.008),
        mat="VRV_Mat_BrushedTitanium", bevel=0.002, segments=2,
    )
    b.add_beveled_box(
        center=(0.0, 0.024, 0.075), size=(0.018, 0.007, 0.006),
        mat="VRV_Mat_AnodizedDark", bevel=0.001, segments=1,
    )

    # Recessed rubberized matte-dark magnetic backrest pad (18 deg)
    pad_center = tuple(slot_base[i] + up_dir[i] * 0.054 + front_n[i] * (-0.003) for i in range(3))
    b.add_beveled_box(
        center=pad_center, size=(0.210, 0.092, 0.006),
        mat="VRV_Mat_MatteChassis", bevel=0.0015, segments=1, rot=(tilt, 0.0, 0.0),
    )

    # 3 Satin-Brass pogo charging contact pins on backrest pad matching tablet back contacts!
    for px in (-0.024, 0.0, 0.024):
        p0 = (
            slot_base[0] + px + up_dir[0] * 0.030 - front_n[0] * 0.002,
            slot_base[1] + up_dir[1] * 0.030 - front_n[1] * 0.002,
            slot_base[2] + up_dir[2] * 0.030 - front_n[2] * 0.002,
        )
        p1 = tuple(p0[i] + front_n[i] * 0.005 for i in range(3))
        b.add_tube(p0, p1, 0.0036, "VRV_Mat_SatinBrass", segs=8)

    # Subtle cyan front charging LED bar recessed in front nose (-Z)
    b.add_beveled_box(
        center=(0.0, 0.022, -0.074), size=(0.082, 0.005, 0.005),
        mat="VRV_Mat_EmissiveCyan", bevel=0.001, segments=1,
    )

    mount = {
        "pivot": "Desk-grounded at bottom center (X=0, Y=0, Z=0); cradle tilts 18 deg facing -Z",
        "tablet_home_transform": {
            "localPosition": [round(c, 4) for c in tablet_home],
            "localRotation": [18.0, 0.0, 0.0],
            "normal": [round(c, 4) for c in front_n],
        },
    }
    return b, mount


def build_secondary_monitor():
    """
    14. VRV_SecondaryMonitor.fbx
    Sleek Bar / Lounge / DJ Secondary Monitor:
    - 1.60m x 0.90m inner opening centered at (0, 0.62, -0.03) facing -Z
    - Desk/mount base cleanly at Y = 0.000
    - Chamfered brushed-titanium bezel, weighted swivel stand + yoke, rear cooling vents & Ambilight recess
    """
    b = UnityMeshBuilder("VRV_SecondaryMonitor")

    # Weighted swept beveled swivel desk base touching Y = 0.000 (0.58m x 0.28m)
    base_prof = rounded_rect_2d(0.58, 0.28, r=0.045, corner_segs=5)
    b.add_prism_extrude(
        base_prof, depth=0.022, center=(0.0, 0.011, 0.045),
        mat="VRV_Mat_AnodizedDark", axis="Y", bevel=0.005, segments=2, bevel_cap_only=True,
    )
    swivel_prof = rounded_rect_2d(0.42, 0.19, r=0.032, corner_segs=4)
    b.add_prism_extrude(
        swivel_prof, depth=0.014, center=(0.0, 0.026, 0.055),
        mat="VRV_Mat_BrushedTitanium", axis="Y", bevel=0.003, segments=1, bevel_cap_only=True,
    )

    # Sculpted angled brushed-titanium riser column (Y = 0.030 to 0.620, Z ~ +0.075)
    b.add_beveled_box(
        center=(0.0, 0.33, 0.088), size=(0.115, 0.60, 0.048),
        mat="VRV_Mat_BrushedTitanium", bevel=0.008, segments=2,
        taper_top=(0.82, 0.85), rake_top_z=-0.025,
    )
    # Rear dark cable channel inlay on stand column
    b.add_beveled_box(
        center=(0.0, 0.31, 0.106), size=(0.044, 0.50, 0.020),
        mat="VRV_Mat_AnodizedDark", bevel=0.003, segments=1, rake_top_z=-0.022,
    )

    # Machined swivel/tilt yoke hinge connecting column to rear monitor housing (Y = 0.62)
    b.add_beveled_box(
        center=(0.0, 0.62, 0.052), size=(0.24, 0.16, 0.054),
        mat="VRV_Mat_AnodizedDark", bevel=0.007, segments=2,
    )
    b.add_tube((-0.11, 0.62, 0.062), (0.11, 0.62, 0.062), 0.018, "VRV_Mat_BrushedTitanium", segs=10)

    # --- MONITOR DISPLAY CHASSIS (1.60m x 0.90m opening centered at (0, 0.62, -0.03)) ---
    cy = 0.62
    # Chamfered brushed-titanium outer bezel (1.676m x 0.976m, Z = -0.040 to -0.006)
    b.add_hollow_frame(
        inner_w=1.60, inner_h=0.90, border_w=0.038, border_h=0.038, depth=0.034,
        center=(0.0, cy, -0.023), mat="VRV_Mat_BrushedTitanium",
        bevel=0.006, segments=2,
    )
    # Inner dark anodized lip framing exact 1.60m x 0.90m screen
    b.add_hollow_frame(
        inner_w=1.60, inner_h=0.90, border_w=0.012, border_h=0.012, depth=0.018,
        center=(0.0, cy, -0.028), mat="VRV_Mat_AnodizedDark",
        bevel=0.002, segments=1,
    )
    # Screen backing plate behind Z = -0.030 (front surface at Z = -0.022 -> zero Z-fighting!)
    b.add_beveled_box(
        center=(0.0, cy, -0.012), size=(1.62, 0.92, 0.020),
        mat="VRV_Mat_DarkGlass", bevel=0.003, segments=1,
    )
    # Sleek lower chin status LED bar
    b.add_beveled_box(
        center=(0.0, cy - 0.472, -0.040), size=(0.18, 0.007, 0.005),
        mat="VRV_Mat_EmissiveCyan", bevel=0.001, segments=1,
    )

    # Sculpted rear electronics housing + cooling vent louvers + Ambilight diffuser recess (+Z)
    b.add_beveled_box(
        center=(0.0, cy, 0.014), size=(1.32, 0.68, 0.034),
        mat="VRV_Mat_MatteChassis", bevel=0.012, segments=2,
    )
    # Rear Ambilight perimeter recess collar
    b.add_hollow_frame(
        inner_w=1.36, inner_h=0.70, border_w=0.055, border_h=0.055, depth=0.016,
        center=(0.0, cy, 0.004), mat="VRV_Mat_AnodizedDark",
        bevel=0.004, segments=1,
    )
    # 5 horizontal cooling vent louver ribs across upper rear shell
    for i in range(5):
        vy = cy + 0.17 + i * 0.028
        b.add_beveled_box(
            center=(0.0, vy, 0.032), size=(0.76, 0.010, 0.008),
            mat="VRV_Mat_AnodizedDark", bevel=0.001, segments=1,
        )

    mount = {
        "pivot": "Desk/counter-grounded at bottom center (X=0, Y=0, Z=0); screen faces -Z",
        "screen_quad": {"localPosition": [0.0, 0.62, -0.030], "localRotation": [0.0, 0.0, 0.0], "localScale": [1.60, 0.90, 1.0]},
        "ambilight_strip": {"localPosition": [0.0, 0.62, 0.042], "localRotation": [0.0, 0.0, 0.0], "localScale": [1.72, 1.02, 1.0]},
    }
    return b, mount


def build_tabletop_qr_stand():
    """
    15. VRV_TabletopQrStand.fbx
    Sculpted Club Tabletop QR Code Stand (Y=0 base, 0.26m wide, 0.34m tall):
    - Weighted beveled anodized-aluminum prism foot
    - Sleek 15-deg angled dark-glass & brushed-titanium display plate facing -Z
    - Glowing cyan side edge accent blades + subtle front foot accent
    """
    b = UnityMeshBuilder("VRV_TabletopQrStand")

    tilt = 15.0
    rad = math.radians(tilt)
    up_dir = (0.0, math.cos(rad), math.sin(rad))
    front_n = (0.0, math.sin(rad), -math.cos(rad))

    # Weighted beveled anodized-aluminum prism foot (Y = 0.000 to 0.048, 0.260m wide x 0.120m deep)
    foot_prof_zy = [
        (-0.060, 0.000),
        (0.060, 0.000),
        (0.056, 0.034),
        (0.034, 0.048),
        (-0.038, 0.048),
        (-0.058, 0.022),
    ]
    b.add_prism_extrude(
        foot_prof_zy, depth=0.260, center=(0.0, 0.0, 0.0),
        mat="VRV_Mat_AnodizedDark", axis="X", bevel=0.005, segments=2, bevel_cap_only=True,
    )
    # Brushed-titanium upper cradle jaw clamping the display slab
    b.add_beveled_box(
        center=(0.0, 0.050, -0.008), size=(0.246, 0.018, 0.044),
        mat="VRV_Mat_BrushedTitanium", bevel=0.004, segments=2,
    )
    # Subtle cyan front foot accent line
    b.add_beveled_box(
        center=(0.0, 0.018, -0.058), size=(0.14, 0.005, 0.005),
        mat="VRV_Mat_EmissiveCyan", bevel=0.001, segments=1,
    )

    # --- SLEEK 15-DEG ANGLED DISPLAY PLATE (reaches exact Y = 0.340m top!) ---
    # Plate center along 15-deg axis: bottom inserted into foot at Y = 0.042, plate length = 0.305m
    # Top Y = 0.042 + 0.305 * cos(15) = 0.3366m (+ half thickness 0.004 -> ~0.340m!)
    plate_base = (0.0, 0.042, -0.028)
    plate_h = 0.305
    plate_w = 0.246
    plate_center = tuple(plate_base[i] + up_dir[i] * (plate_h * 0.5) for i in range(3))

    # Brushed-titanium rounded-top outer display perimeter frame
    plate_prof = rounded_rect_2d(plate_w, plate_h, r=0.014, corner_segs=5)
    b.add_prism_extrude(
        plate_prof, depth=0.014, center=plate_center,
        mat="VRV_Mat_BrushedTitanium", axis="Z", bevel=0.003, segments=2,
        bevel_cap_only=True, rot=(tilt, 0.0, 0.0),
    )

    # Dark smoked-glass front display slab (front face at plate_center + front_n * 0.0085)
    glass_center = tuple(plate_center[i] + front_n[i] * 0.0065 for i in range(3))
    glass_prof = rounded_rect_2d(0.228, 0.286, r=0.010, corner_segs=4)
    b.add_prism_extrude(
        glass_prof, depth=0.004, center=glass_center,
        mat="VRV_Mat_DarkGlass", axis="Z", bevel=0.0008, segments=1,
        bevel_cap_only=True, rot=(tilt, 0.0, 0.0),
    )

    # Sculpted matte-dark rear cover shell
    rear_center = tuple(plate_center[i] - front_n[i] * 0.0065 for i in range(3))
    rear_prof = rounded_rect_2d(0.224, 0.280, r=0.010, corner_segs=4)
    b.add_prism_extrude(
        rear_prof, depth=0.005, center=rear_center,
        mat="VRV_Mat_MatteChassis", axis="Z", bevel=0.0012, segments=1,
        bevel_cap_only=True, rot=(tilt, 0.0, 0.0),
    )

    # Twin glowing cyan side edge light blades running up left & right chamfers
    for sx in (-1.0, 1.0):
        off = unity_rotate_point((sx * (plate_w * 0.5 + 0.001), 0.0, -0.001), (tilt, 0.0, 0.0))
        c_pos = tuple(plate_center[i] + off[i] for i in range(3))
        b.add_beveled_box(
            center=c_pos, size=(0.0045, 0.246, 0.0065),
            mat="VRV_Mat_EmissiveCyan", bevel=0.001, segments=1, rot=(tilt, 0.0, 0.0),
        )

    # Exact QR Canvas mount coordinate: 1.5mm in front of dark-glass front face (plate_center + front_n * 0.010)
    canvas_pos = [round(plate_center[i] + front_n[i] * 0.010, 4) for i in range(3)]
    mount = {
        "pivot": "Tabletop-grounded at bottom center (X=0, Y=0, Z=0); display plate tilts 15 deg facing -Z",
        "qr_canvas_mount": {
            "localPosition": canvas_pos,
            "localRotation": [15.0, 0.0, 0.0],
            "normal": [round(c, 4) for c in front_n],
            "clear_glass_size": [0.224, 0.280],
            "recommended_canvas_size_px_at_0_0005": [440, 540],
        },
    }
    return b, mount


# ==============================================================================
# 8 SCULPTED CLUB LIGHTSHOW HARDWARE MODELS (v2.5.0, ALL IN EXACT UNITY METERS)
# ==============================================================================

def _add_truss_c_clamp(b: UnityMeshBuilder, cx: float, y_saddle: float = 0.0, cz: float = 0.0):
    """
    Add a tour-grade machined aluminum C-clamp coupler with curved truss-chord jaw,
    threaded steel stud, satin-brass friction washer, and ergonomic T-wing locking bolt.
    Inner saddle contacts the bottom of a 48mm OD truss chord at Y = y_saddle.
    """
    # Extruded single-piece forged C-hook profile in (Z, Y) along X (saves tris & looks genuinely machined!)
    c_hook_zy = [
        (cz + 0.036, y_saddle - 0.015),
        (cz + 0.036, y_saddle + 0.028),
        (cz + 0.022, y_saddle + 0.028),
        (cz + 0.022, y_saddle + 0.000),
        (cz - 0.022, y_saddle + 0.000),
        (cz - 0.024, y_saddle + 0.046),
        (cz + 0.016, y_saddle + 0.046),
        (cz + 0.018, y_saddle + 0.036),
        (cz + 0.029, y_saddle + 0.038),
        (cz + 0.026, y_saddle + 0.056),
        (cz - 0.034, y_saddle + 0.056),
        (cz - 0.036, y_saddle - 0.015),
    ]
    b.add_prism_extrude(
        c_hook_zy, depth=0.032, center=(cx, 0.0, 0.0),
        mat="VRV_Mat_BrushedTitanium", axis="X", bevel=0.002, segments=1, bevel_cap_only=True,
    )
    # Threaded steel clamping bolt shaft pressing inward against truss tube
    b.add_tube((cx, y_saddle + 0.020, cz + 0.020), (cx, y_saddle + 0.020, cz + 0.064), 0.0055, "VRV_Mat_AnodizedDark", segs=6)
    # Satin-brass thrust washer collar behind rear boss
    b.add_tube((cx, y_saddle + 0.020, cz + 0.036), (cx, y_saddle + 0.020, cz + 0.043), 0.0095, "VRV_Mat_SatinBrass", segs=6)
    # Ergonomic T-bar locking wing-bolt paddles
    b.add_beveled_box(
        center=(cx, y_saddle + 0.020, cz + 0.064), size=(0.046, 0.014, 0.011),
        mat="VRV_Mat_BrushedTitanium", bevel=0.002, segments=1,
    )


def build_light_moving_head_base():
    """
    16. VRV_Light_MovingHead_Base.fbx (~1,400-1,800 tris)
    Pro-grade tour Moving Head Base Chassis:
    - Top truss clamp mount at Y = 0.000 (dual machined C-clamps + locking wing-bolts + safety eyebolt)
    - Chamfered cast-aluminum chassis (VRV_Mat_AnodizedDark)
    - Recessed side cooling louvres (VRV_Mat_AcousticGrille + angled blades)
    - Recessed front DMX OLED screen (VRV_Mat_DarkGlass + VRV_Mat_EmissiveCyan bezel + 4 menu buttons)
    - Rear XLR-5 DMX & PowerCON True1 connector plate
    - Precision rotary pan bearing collar mating cleanly at (0, -0.170, 0)
    """
    b = UnityMeshBuilder("VRV_Light_MovingHead_Base")

    # --- DUAL MACHINED C-CLAMP COUPLERS + OMEGA QUICK-LOCK BRACKET (Y = 0.000 pivot) ---
    for sx in (-0.112, 0.112):
        _add_truss_c_clamp(b, cx=sx, y_saddle=0.0, cz=0.0)

    # Omega quick-lock spreader bar bolting both clamps cleanly to base top (Y = -0.017)
    b.add_beveled_box(
        center=(0.0, -0.018, 0.002), size=(0.285, 0.012, 0.058),
        mat="VRV_Mat_BrushedTitanium", bevel=0.0025, segments=1,
    )
    # Twin Satin-Brass quarter-turn Camloc fastener locks on Omega bar
    for sx in (-0.072, 0.072):
        b.add_tube((sx, -0.024, 0.002), (sx, -0.007, 0.002), 0.009, "VRV_Mat_SatinBrass", segs=8)

    # Forged safety-cable eyebolt ring centered on rear top flange (0, -0.002, +0.078)
    b.add_tube((0.0, -0.028, 0.078), (0.0, -0.012, 0.078), 0.010, "VRV_Mat_BrushedTitanium", segs=8)
    eyebolt_ring = [
        (0.013, -0.0035),
        (0.019, -0.0035),
        (0.019, +0.0035),
        (0.013, +0.0035),
    ]
    b.add_lathe(eyebolt_ring, center=(0.0, +0.004, 0.078), mat="VRV_Mat_BrushedTitanium", segs=10, axis="Z", close_loop=True)

    # --- CHAMFERED CAST-ALUMINUM CHASSIS (Y = -0.024 down to -0.148) ---
    chassis_prof = chamfer_rect_2d(0.328, 0.238, 0.036)
    b.add_prism_extrude(
        chassis_prof, depth=0.118, center=(0.0, -0.085, 0.0),
        mat="VRV_Mat_AnodizedDark", axis="Y", bevel=0.007, segments=2, bevel_cap_only=True,
    )
    # Upper cast-aluminum mounting plinth step (Y = -0.022..-0.034)
    upper_prof = chamfer_rect_2d(0.286, 0.204, 0.028)
    b.add_prism_extrude(
        upper_prof, depth=0.014, center=(0.0, -0.026, 0.0),
        mat="VRV_Mat_MatteChassis", axis="Y", bevel=0.002, segments=1, bevel_cap_only=True,
    )
    # Lower stepped transition collar tapering toward pan bearing (Y = -0.144..-0.154)
    lower_prof = chamfer_rect_2d(0.242, 0.194, 0.034)
    b.add_prism_extrude(
        lower_prof, depth=0.014, center=(0.0, -0.148, 0.0),
        mat="VRV_Mat_AnodizedDark", axis="Y", bevel=0.0025, segments=1, bevel_cap_only=True,
    )

    # 4 vertical brushed-titanium corner armor chamfers on the octagonal corners
    for sx in (-1.0, 1.0):
        for sz in (-1.0, 1.0):
            b.add_beveled_box(
                center=(sx * 0.148, -0.085, sz * 0.103), size=(0.014, 0.098, 0.034),
                mat="VRV_Mat_BrushedTitanium", bevel=0.0, segments=0, rot=(0.0, sx * sz * 45.0, 0.0),
            )

    # --- RECESSED SIDE COOLING LOUVRES (X = +-0.164) ---
    for sx in (-1.0, 1.0):
        # Dark recessed acoustic vent backing bay
        b.add_beveled_box(
            center=(sx * 0.161, -0.085, 0.0), size=(0.010, 0.068, 0.128),
            mat="VRV_Mat_AcousticGrille", bevel=0.0, segments=0,
        )
        # Top & bottom machined titanium vent trim rails
        for vy in (-0.049, -0.121):
            b.add_beveled_box(
                center=(sx * 0.165, vy, 0.0), size=(0.007, 0.007, 0.132),
                mat="VRV_Mat_BrushedTitanium", bevel=0.0, segments=0,
            )
        # 4 angled cast-aluminum cooling louvre fins per side
        for i in range(4):
            ly = -0.061 - i * 0.016
            b.add_beveled_box(
                center=(sx * 0.166, ly, 0.0), size=(0.009, 0.005, 0.124),
                mat="VRV_Mat_AnodizedDark", bevel=0.0, segments=0, rot=(0.0, 0.0, sx * 26.0),
            )

    # --- RECESSED FRONT DMX OLED SCREEN (Z = -0.119, facing -Z) ---
    # Machined titanium outer display bezel frame
    b.add_hollow_frame(
        inner_w=0.100, inner_h=0.052, border_w=0.010, border_h=0.009, depth=0.012,
        center=(0.0, -0.076, -0.118), mat="VRV_Mat_BrushedTitanium",
        bevel=0.0018, segments=1,
    )
    # Recessed glowing cyan OLED bezel frame border
    b.add_hollow_frame(
        inner_w=0.090, inner_h=0.042, border_w=0.005, border_h=0.005, depth=0.006,
        center=(0.0, -0.076, -0.121), mat="VRV_Mat_EmissiveCyan",
        bevel=0.0, segments=0,
    )
    # Glossy dark-glass DMX OLED screen face recessed inside bezel
    b.add_beveled_box(
        center=(0.0, -0.076, -0.117), size=(0.092, 0.044, 0.006),
        mat="VRV_Mat_DarkGlass", bevel=0.0, segments=0,
    )
    # 4 machined tactile DMX menu control buttons (Mode / Up / Down / Enter) below OLED
    for bx in (-0.042, -0.014, 0.014, 0.042):
        b.add_beveled_box(
            center=(bx, -0.120, -0.121), size=(0.018, 0.011, 0.007),
            mat="VRV_Mat_BrushedTitanium", bevel=0.0, segments=0,
        )

    # --- REAR XLR-5 DMX & POWERCON CONNECTOR PLATE (Z = +0.119, facing +Z) ---
    b.add_beveled_box(
        center=(0.0, -0.085, 0.118), size=(0.188, 0.064, 0.009),
        mat="VRV_Mat_BrushedTitanium", bevel=0.0018, segments=1,
    )
    # Left pair: XLR-5 DMX In & Out recessed barrels + satin-brass lock latch tabs
    for dx in (-0.068, -0.026):
        b.add_tube((dx, -0.085, 0.118), (dx, -0.085, 0.129), 0.0145, "VRV_Mat_AnodizedDark", segs=10)
        b.add_tube((dx, -0.085, 0.125), (dx, -0.085, 0.130), 0.0095, "VRV_Mat_AcousticGrille", segs=8)
        b.add_beveled_box(
            center=(dx, -0.069, 0.126), size=(0.008, 0.006, 0.006),
            mat="VRV_Mat_SatinBrass", bevel=0.0, segments=0,
        )
    # Right pair: PowerCON True1 In (cyan power ring) & Out (titanium ring)
    for idx, px in enumerate((0.026, 0.068)):
        b.add_tube((px, -0.085, 0.118), (px, -0.085, 0.129), 0.0155, "VRV_Mat_AnodizedDark", segs=10)
        ring_m = "VRV_Mat_EmissiveCyan" if idx == 0 else "VRV_Mat_BrushedTitanium"
        b.add_tube((px, -0.085, 0.126), (px, -0.085, 0.1305), 0.0115, ring_m, segs=8)

    # --- PRECISION ROTARY PAN BEARING COLLAR AT (0, -0.170, 0) ---
    pan_collar_prof = [
        (0.0, -0.148),
        (0.086, -0.148),
        (0.086, -0.157),
        (0.076, -0.161),
        (0.076, -0.169),
        (0.068, -0.170),
        (0.0, -0.170),
    ]
    b.add_lathe(pan_collar_prof, center=(0.0, 0.0, 0.0), mat="VRV_Mat_AnodizedDark", segs=16, axis="Y")
    # Precision machined titanium slip-ring bearing race band
    race_prof = [
        (0.0755, -0.1605),
        (0.0815, -0.1605),
        (0.0815, -0.1685),
        (0.0755, -0.1685),
    ]
    b.add_lathe(race_prof, center=(0.0, 0.0, 0.0), mat="VRV_Mat_BrushedTitanium", segs=16, axis="Y", close_loop=True)

    mount = {
        "pivot": "Top truss C-clamp inner saddle at (0, 0, 0); hangs downward from truss chord",
        "yoke_pan_mount": {"localPosition": [0.0, -0.170, 0.0], "localRotation": [0.0, 0.0, 0.0]},
        "clamp_spacing_x": [-0.112, 0.112],
    }
    return b, mount


def build_light_moving_head_yoke():
    """
    17. VRV_Light_MovingHead_Yoke.fbx (~1,200-1,600 tris)
    Sculpted Tour Moving Head Pan Yoke:
    - Exact Pan pivot at (0, 0, 0) mating flush against MovingHead_Base bearing collar
    - Tapered sculpted U-arm yoke (VRV_Mat_AnodizedDark) with VRV_Mat_BrushedTitanium grip inlays
    - Ergonomic outer grab handles on both arms
    - Circular tilt-motor gear housings with radial cooling ribs
    - Tilt axle sockets centered cleanly at (0, -0.260, 0) with 264mm inner span & 212mm throat clearance
      (zero clipping across -75..+75 deg tilt!)
    """
    b = UnityMeshBuilder("VRV_Light_MovingHead_Yoke")

    # --- TOP ROTARY PAN HUB & SCULPTED U-BRIDGE (Y = 0.000 down to -0.048) ---
    pan_hub_prof = [
        (0.0, 0.000),
        (0.074, 0.000),
        (0.078, -0.008),
        (0.078, -0.016),
        (0.0, -0.016),
    ]
    b.add_lathe(pan_hub_prof, center=(0.0, 0.0, 0.0), mat="VRV_Mat_BrushedTitanium", segs=16, axis="Y")

    # Tapered sculpted top crossbar bridge (underside cleanly at Y = -0.048 -> 212mm clearance to tilt axle!)
    b.add_beveled_box(
        center=(0.0, -0.030, 0.0), size=(0.356, 0.036, 0.128),
        mat="VRV_Mat_AnodizedDark", bevel=0.007, segments=1, taper_bot=(0.94, 0.88),
    )
    # Brushed-titanium upper saddle accent plate on bridge
    b.add_beveled_box(
        center=(0.0, -0.012, 0.0), size=(0.240, 0.008, 0.088),
        mat="VRV_Mat_BrushedTitanium", bevel=0.0, segments=0,
    )

    # --- TAPERED SCULPTED U-ARMS (inner face X = +-0.132 -> 264mm clear span!) ---
    # Swept aerodynamic side profile in (Z, Y) extruded along X (thickness 0.052m centered at X = +-0.158)
    arm_profile_zy = [
        (-0.060, -0.022),
        (0.060, -0.022),
        (0.068, -0.068),
        (0.062, -0.165),
        (0.054, -0.245),
        (0.036, -0.296),
        (0.000, -0.312),
        (-0.036, -0.296),
        (-0.054, -0.245),
        (-0.062, -0.165),
        (-0.068, -0.068),
    ]
    inlay_profile_zy = [
        (-0.034, -0.068),
        (0.034, -0.068),
        (0.030, -0.188),
        (-0.030, -0.188),
    ]

    for sx in (-1.0, 1.0):
        # Main sculpted cast-aluminum arm
        b.add_prism_extrude(
            arm_profile_zy, depth=0.052, center=(sx * 0.158, 0.0, 0.0),
            mat="VRV_Mat_AnodizedDark", axis="X", bevel=0.007, segments=1, bevel_cap_only=True,
        )
        # Machined brushed-titanium contoured outer grip inlay
        b.add_prism_extrude(
            inlay_profile_zy, depth=0.008, center=(sx * 0.185, 0.0, 0.0),
            mat="VRV_Mat_BrushedTitanium", axis="X", bevel=0.002, segments=1, bevel_cap_only=True,
        )
        # Sleek front edge cyan DMX position accent blade on upper shoulder
        b.add_beveled_box(
            center=(sx * 0.158, -0.115, -0.064), size=(0.010, 0.072, 0.006),
            mat="VRV_Mat_EmissiveCyan", bevel=0.0, segments=0,
        )

        # --- ERGONOMIC OUTER GRAB HANDLES (X = +-0.184 to +-0.214, Y = -0.088 to -0.184) ---
        for hy in (-0.092, -0.182):
            b.add_tube((sx * 0.182, hy, 0.0), (sx * 0.210, hy, 0.0), 0.009, "VRV_Mat_BrushedTitanium", segs=6)
        # Ergonomic vertical cylindrical grab bar
        b.add_tube((sx * 0.210, -0.086, 0.0), (sx * 0.210, -0.188, 0.0), 0.011, "VRV_Mat_AnodizedDark", segs=8)
        # Titanium end collars on grab handle
        for hy in (-0.092, -0.182):
            b.add_tube((sx * 0.210, hy - 0.008, 0.0), (sx * 0.210, hy + 0.008, 0.0), 0.0125, "VRV_Mat_BrushedTitanium", segs=6)

        # --- CIRCULAR TILT-MOTOR GEAR HOUSING WITH RADIAL COOLING RIBS (centered at Y = -0.260) ---
        # Outer stepped cylindrical gear pod
        pod_prof = [
            (0.0, 0.000),
            (0.062, 0.000),
            (0.062, 0.018),
            (0.056, 0.025),
            (0.044, 0.026),
            (0.0, 0.026),
        ]
        # Mirror profile along +X (right arm) vs -X (left arm)
        pod_signed = [(r, sx * a) for r, a in pod_prof]
        b.add_lathe(pod_signed, center=(sx * 0.180, -0.260, 0.0), mat="VRV_Mat_AnodizedDark", segs=16, axis="X")

        # Stepped brushed-titanium gear bezel ring
        bezel_ring = [
            (0.046, sx * 0.016),
            (0.060, sx * 0.016),
            (0.058, sx * 0.023),
            (0.046, sx * 0.023),
        ]
        b.add_lathe(bezel_ring, center=(sx * 0.180, -0.260, 0.0), mat="VRV_Mat_BrushedTitanium", segs=16, axis="X", close_loop=True)

        # 6 Radial cooling ribs on the circular tilt-motor end cap
        for k in range(6):
            ang_deg = k * 30.0
            b.add_beveled_box(
                center=(sx * 0.207, -0.260, 0.0), size=(0.006, 0.006, 0.084),
                mat="VRV_Mat_AnodizedDark", bevel=0.0, segments=0, rot=(ang_deg, 0.0, 0.0),
            )
        # Central satin-brass stepper encoder center cap
        b.add_tube((sx * 0.204, -0.260, 0.0), (sx * 0.213, -0.260, 0.0), 0.015, "VRV_Mat_SatinBrass", segs=8)

        # Inner circular tilt-axle bearing socket centered cleanly at (sx * 0.132, -0.260, 0.0)
        sock_prof = [
            (0.027, sx * 0.000),
            (0.044, sx * 0.000),
            (0.044, -sx * 0.009),
            (0.027, -sx * 0.009),
        ]
        b.add_lathe(sock_prof, center=(sx * 0.133, -0.260, 0.0), mat="VRV_Mat_BrushedTitanium", segs=12, axis="X", close_loop=True)

    mount = {
        "pivot": "Exact Pan pivot at (0, 0, 0); mount on MovingHead_Base at localPosition (0, -0.170, 0)",
        "head_tilt_mount": {"localPosition": [0.0, -0.260, 0.0], "localRotation": [0.0, 0.0, 0.0]},
        "inner_arm_clear_span_x": 0.264,
        "throat_clearance_y": 0.212,
        "safe_tilt_range_deg": [-75.0, 75.0],
    }
    return b, mount


def build_light_moving_head_head():
    """
    18. VRV_Light_MovingHead_Head.fbx (~1,800-2,400 tris)
    Sharpy / MegaPointe-inspired Aerodynamic Optical Head:
    - Exact Tilt pivot at (0, 0, 0), facing -Z (matches VolumetricCone along -Z!)
    - Fits cleanly inside Yoke inner span (264mm) with zero clipping across -75..+75 deg tilt
    - Ribbed aluminum heatsink barrel (VRV_Mat_AnodizedDark)
    - Rear circular fan intake grille (VRV_Mat_AcousticGrille + titanium wire guard rings)
    - Dual recessed side cyan status bars (VRV_Mat_EmissiveCyan)
    - Stepped VRV_Mat_BrushedTitanium front lens collar (lip at Z = -0.184)
    - Deeply recessed convex Fresnel front lens (VRV_Mat_DarkGlass EXCLUSIVE slot, apex at Z = -0.175)
    """
    b = UnityMeshBuilder("VRV_Light_MovingHead_Head")

    # --- AERODYNAMIC MULTI-SECTION OPTICAL BARREL CORE (Z = +0.144 to -0.146) ---
    barrel_prof = [
        (0.0, 0.144),
        (0.068, 0.144),
        (0.076, 0.132),
        (0.084, 0.095),
        (0.090, 0.020),
        (0.090, -0.050),
        (0.083, -0.118),
        (0.076, -0.146),
        (0.0, -0.146),
    ]
    b.add_lathe(barrel_prof, center=(0.0, 0.0, 0.0), mat="VRV_Mat_AnodizedDark", segs=16, axis="Z")

    # --- SCULPTED AERODYNAMIC TOP & BOTTOM COWLING FAIRINGS ---
    for sy in (-1.0, 1.0):
        b.add_beveled_box(
            center=(0.0, sy * 0.072, -0.012), size=(0.148, 0.048, 0.242),
            mat="VRV_Mat_MatteChassis", bevel=0.010, segments=1,
            taper_top=(0.82, 0.88) if sy > 0 else (1.0, 1.0),
            taper_bot=(1.0, 1.0) if sy > 0 else (0.82, 0.88),
        )
        # Forward aerodynamic intake scoop louver on upper/lower cowling
        b.add_beveled_box(
            center=(0.0, sy * 0.096, -0.036), size=(0.088, 0.012, 0.118),
            mat="VRV_Mat_AnodizedDark", bevel=0.0, segments=0,
        )
        # Brushed-titanium dorsal racing stripe spine
        b.add_beveled_box(
            center=(0.0, sy * 0.101, -0.028), size=(0.022, 0.006, 0.156),
            mat="VRV_Mat_BrushedTitanium", bevel=0.0, segments=0,
        )

    # --- RIBBED ALUMINUM HEATSINK BARREL (Z = +0.032 to +0.128) ---
    # 3 stepped circumferential thermal fin collars
    for fz in (0.046, 0.074, 0.102):
        fin_ring = [
            (0.076, fz - 0.006),
            (0.094, fz - 0.004),
            (0.094, fz + 0.004),
            (0.076, fz + 0.006),
        ]
        b.add_lathe(fin_ring, center=(0.0, 0.0, 0.0), mat="VRV_Mat_AnodizedDark", segs=16, axis="Z", close_loop=True)

    # 12 longitudinal radial heatsink blades wrapping the rear thermal bay
    for k in range(12):
        ang = (2.0 * math.pi * k) / 12.0
        fx = math.cos(ang) * 0.086
        fy = math.sin(ang) * 0.086
        b.add_beveled_box(
            center=(fx, fy, 0.076), size=(0.014, 0.0055, 0.088),
            mat="VRV_Mat_AnodizedDark", bevel=0.0, segments=0, rot=(0.0, 0.0, math.degrees(ang)),
        )

    # --- REAR CIRCULAR FAN INTAKE GRILLE (Z = +0.145, facing +Z) ---
    # Stepped rear fan shroud ring
    shroud_prof = [
        (0.060, 0.138),
        (0.074, 0.138),
        (0.071, 0.152),
        (0.060, 0.152),
    ]
    b.add_lathe(shroud_prof, center=(0.0, 0.0, 0.0), mat="VRV_Mat_AnodizedDark", segs=14, axis="Z", close_loop=True)
    # Recessed dark acoustic mesh backing disc
    b.add_tube((0.0, 0.0, 0.140), (0.0, 0.0, 0.147), 0.061, "VRV_Mat_AcousticGrille", segs=14)
    # Concentric titanium fan-guard wire rings + crossbars + central fan hub
    for rg in (0.028, 0.048):
        wire_prof = [
            (rg - 0.0022, 0.147),
            (rg + 0.0022, 0.147),
            (rg + 0.0022, 0.1515),
            (rg - 0.0022, 0.1515),
        ]
        b.add_lathe(wire_prof, center=(0.0, 0.0, 0.0), mat="VRV_Mat_BrushedTitanium", segs=12, axis="Z", close_loop=True)
    for ang_deg in (0.0, 90.0):
        b.add_beveled_box(
            center=(0.0, 0.0, 0.1495), size=(0.118, 0.0045, 0.0045),
            mat="VRV_Mat_BrushedTitanium", bevel=0.0, segments=0, rot=(0.0, 0.0, ang_deg),
        )
    b.add_tube((0.0, 0.0, 0.145), (0.0, 0.0, 0.152), 0.015, "VRV_Mat_BrushedTitanium", segs=8)

    # --- LEFT & RIGHT MACHINED TILT AXLE TRUNNIONS & RECESSED SIDE CYAN STATUS BARS ---
    for sx in (-1.0, 1.0):
        # Sculpted titanium side cheek plate flanking the barrel
        b.add_beveled_box(
            center=(sx * 0.094, 0.0, -0.022), size=(0.014, 0.072, 0.172),
            mat="VRV_Mat_BrushedTitanium", bevel=0.0025, segments=1,
        )
        # Dual recessed side cyan DMX status bars (top & bottom blades framing the tilt axle cheek!)
        for sy in (-0.028, 0.028):
            b.add_beveled_box(
                center=(sx * 0.102, sy, -0.044), size=(0.005, 0.009, 0.110),
                mat="VRV_Mat_EmissiveCyan", bevel=0.0, segments=0,
            )
        # Cylindrical tilt axle trunnion engaging cleanly into Yoke socket at X = +-0.132
        trun_prof = [
            (0.0, sx * 0.092),
            (0.036, sx * 0.092),
            (0.036, sx * 0.106),
            (0.026, sx * 0.108),
            (0.026, sx * 0.131),
            (0.0, sx * 0.131),
        ]
        b.add_lathe(trun_prof, center=(0.0, 0.0, 0.0), mat="VRV_Mat_BrushedTitanium", segs=10, axis="X")
        # Satin-brass tilt-bearing seal collar
        b.add_tube((sx * 0.106, 0.0, 0.0), (sx * 0.112, 0.0, 0.0), 0.0295, "VRV_Mat_SatinBrass", segs=10)

    # --- STEPPED BRUSHED-TITANIUM FRONT LENS COLLAR (Z = -0.140 to -0.184) ---
    # Deep stepped anti-glare optical snoot collar framing the recessed convex Fresnel lens
    collar_prof = [
        (0.061, -0.142),
        (0.082, -0.142),
        (0.082, -0.154),
        (0.078, -0.158),
        (0.078, -0.174),
        (0.074, -0.184),
        (0.067, -0.184),
        (0.065, -0.172),
        (0.061, -0.156),
    ]
    b.add_lathe(collar_prof, center=(0.0, 0.0, 0.0), mat="VRV_Mat_BrushedTitanium", segs=18, axis="Z", close_loop=True)

    # Precision recessed satin-brass optical focus index ring inside the snoot
    brass_ring = [
        (0.0655, -0.171),
        (0.0695, -0.171),
        (0.0695, -0.178),
        (0.0655, -0.178),
    ]
    b.add_lathe(brass_ring, center=(0.0, 0.0, 0.0), mat="VRV_Mat_SatinBrass", segs=16, axis="Z", close_loop=True)

    # --- DEEPLY RECESSED CONVEX FRESNEL FRONT LENS (VRV_Mat_DarkGlass — EXCLUSIVE SLOT!) ---
    # Convex optical Fresnel dome recessed inside collar: rim at Z = -0.156, smooth apex at Z = -0.175
    lens_prof = [
        (0.0, -0.146),
        (0.062, -0.146),
        (0.062, -0.156),
        (0.048, -0.163),
        (0.032, -0.170),
        (0.016, -0.174),
        (0.0, -0.1755),
    ]
    b.add_lathe(lens_prof, center=(0.0, 0.0, 0.0), mat="VRV_Mat_DarkGlass", segs=18, axis="Z")

    mount = {
        "pivot": "Exact Tilt pivot at (0, 0, 0); mount on MovingHead_Yoke at localPosition (0, -0.260, 0); faces -Z",
        "volumetric_cone_mount": {"localPosition": [0.0, 0.0, -0.172], "localRotation": [0.0, 0.0, 0.0]},
        "front_lens_apex_z": -0.1755,
        "front_collar_lip_z": -0.184,
        "lens_material_slot": "VRV_Mat_DarkGlass (exclusive to recessed Fresnel lens)",
    }
    return b, mount


def build_light_volumetric_cone():
    """
    19. VRV_Light_VolumetricCone.fbx (960 tris exact)
    Smooth 32-segment dual-shell volumetric light beam cone:
    - Apex at (0, 0, 0) extending 14.0m along -Z
    - Outer soft atmospheric halo: r = 0.055m at Z = 0 -> r = 1.35m at Z = -14.0m
    - Inner intense beam core: r = 0.032m at Z = 0 -> r = 0.64m at Z = -14.0m
    - Normalized UVs: u = radial 0..1, v = axial 0 (apex) to 1 (far tip)
    - Smooth radial conical normals, 0 non-manifold edges, 0 ngons
    - Single material slot: VRV_Mat_EmissiveCyan (Unity replaces with VRVideo/ClubLightBeam)
    """
    b = UnityMeshBuilder("VRV_Light_VolumetricCone")
    b.use_weighted_normals = False
    b.add_volumetric_dual_cone(
        length=14.0,
        r_outer_near=0.055,
        r_outer_far=1.35,
        r_inner_near=0.032,
        r_inner_far=0.64,
        segs=32,
        mat="VRV_Mat_EmissiveCyan",
    )
    mount = {
        "pivot": "Apex at (0, 0, 0) extending 14.0m along -Z; parent directly to MovingHead_Head at (0, 0, -0.172)",
        "uv_mapping": "u = radial 0..1 around circumference, v = axial 0.0 (apex Z=0) to 1.0 (far tip Z=-14.0)",
        "beam_material_slot": "VRV_Mat_EmissiveCyan (replace with VRVideo/ClubLightBeam in Unity)",
    }
    return b, mount


def build_light_laser_array_bar():
    """
    20. VRV_Light_LaserArray_Bar.fbx (~2,000-2,600 tris)
    1.80m Wide 6-Aperture Pro Club Laser Array Bar:
    - Y = 0.000 overhead truss C-clamp pivot (dual machined C-clamps + safety loop)
    - Beveled extruded aluminum housing (VRV_Mat_AnodizedDark) + brushed-titanium end caps to exact 1.80m
    - Angled front anti-glare visor hood framing 6 deeply recessed optical emitter barrels facing -Z
    - Each barrel has VRV_Mat_SatinBrass focus collar & recessed VRV_Mat_DarkGlass optic lens
    - Rear vertical heatsink fins + ILDA/DMX safety key-switch interlock bay
    - Dual VRV_Mat_EmissiveCyan / VRV_Mat_EmissiveMagenta status LEDs
    """
    b = UnityMeshBuilder("VRV_Light_LaserArray_Bar")

    # --- DUAL MACHINED C-CLAMPS + TOP RIGGING RAIL + SAFETY LOOP (Y = 0.000 pivot) ---
    for sx in (-0.56, 0.56):
        _add_truss_c_clamp(b, cx=sx, y_saddle=0.0, cz=0.0)

    # Full-length top machined aluminum rigging rail (Y = -0.018)
    b.add_beveled_box(
        center=(0.0, -0.018, 0.002), size=(1.38, 0.012, 0.052),
        mat="VRV_Mat_BrushedTitanium", bevel=0.002, segments=1,
    )
    # Central forged safety-cable eye ring at (0, +0.002, +0.068)
    b.add_tube((0.0, -0.032, 0.068), (0.0, -0.012, 0.068), 0.010, "VRV_Mat_BrushedTitanium", segs=8)
    safety_ring = [
        (0.013, -0.0035),
        (0.019, -0.0035),
        (0.019, +0.0035),
        (0.013, +0.0035),
    ]
    b.add_lathe(safety_ring, center=(0.0, +0.004, 0.068), mat="VRV_Mat_BrushedTitanium", segs=10, axis="Z", close_loop=True)

    # --- BEVELED EXTRUDED ALUMINUM CHASSIS (exact 1.800m wide, Y = -0.024..-0.172) ---
    # Octagonal chamfered extrusion along X (Z in [-0.092, +0.092], Y in [-0.172, -0.024])
    housing_prof_zy = [
        (-0.074, -0.172),
        (0.074, -0.172),
        (0.092, -0.154),
        (0.092, -0.042),
        (0.074, -0.024),
        (-0.074, -0.024),
        (-0.092, -0.042),
        (-0.092, -0.154),
    ]
    b.add_prism_extrude(
        housing_prof_zy, depth=1.744, center=(0.0, 0.0, 0.0),
        mat="VRV_Mat_AnodizedDark", axis="X", bevel=0.005, segments=1, bevel_cap_only=True,
    )
    # Machined brushed-titanium sculpted end caps extending total width to exact 1.800m (X = +-0.900)
    endcap_prof_zy = [
        (-0.076, -0.175),
        (0.076, -0.175),
        (0.095, -0.155),
        (0.095, -0.041),
        (0.076, -0.021),
        (-0.076, -0.021),
        (-0.095, -0.041),
        (-0.095, -0.155),
    ]
    for sx in (-1.0, 1.0):
        b.add_prism_extrude(
            endcap_prof_zy, depth=0.028, center=(sx * 0.886, 0.0, 0.0),
            mat="VRV_Mat_BrushedTitanium", axis="X", bevel=0.004, segments=1, bevel_cap_only=True,
        )

    # --- ANGLED FRONT ANTI-GLARE HOOD (extending forward to Z = -0.150, facing -Z) ---
    # Upper angled brow visor (tilted -14 deg downward over the 6 laser apertures)
    b.add_beveled_box(
        center=(0.0, -0.044, -0.118), size=(1.768, 0.012, 0.068),
        mat="VRV_Mat_AnodizedDark", bevel=0.0025, segments=1, rot=(-14.0, 0.0, 0.0),
    )
    # Brushed-titanium front leading edge trim along upper visor
    b.add_beveled_box(
        center=(0.0, -0.052, -0.150), size=(1.748, 0.006, 0.006),
        mat="VRV_Mat_BrushedTitanium", bevel=0.0, segments=0,
    )
    # Lower angled anti-glare chin lip
    b.add_beveled_box(
        center=(0.0, -0.158, -0.110), size=(1.768, 0.011, 0.052),
        mat="VRV_Mat_AnodizedDark", bevel=0.002, segments=1, rot=(10.0, 0.0, 0.0),
    )
    # Left & right angled hood cheek shields
    for sx in (-1.0, 1.0):
        b.add_beveled_box(
            center=(sx * 0.878, -0.102, -0.112), size=(0.014, 0.116, 0.058),
            mat="VRV_Mat_AnodizedDark", bevel=0.0025, segments=1,
        )

    # Recessed matte front optical faceplate behind the 6 emitter turrets
    b.add_beveled_box(
        center=(0.0, -0.102, -0.092), size=(1.71, 0.102, 0.008),
        mat="VRV_Mat_MatteChassis", bevel=0.0, segments=0,
    )

    # --- 6 DEEPLY RECESSED CYLINDRICAL OPTICAL EMITTER BARRELS FACING -Z ---
    aperture_xs = (-0.675, -0.405, -0.135, 0.135, 0.405, 0.675)
    barrel_shroud = [
        (0.029, -0.092),
        (0.046, -0.092),
        (0.042, -0.120),
        (0.030, -0.120),
    ]
    brass_collar = [
        (0.0345, -0.112),
        (0.0445, -0.114),
        (0.0365, -0.1235),
    ]
    optic_lens = [
        (0.0, -0.096),
        (0.0295, -0.096),
        (0.0295, -0.102),
        (0.0, -0.107),
    ]
    for ex in aperture_xs:
        ec = (ex, -0.104, 0.0)
        b.add_lathe(barrel_shroud, center=ec, mat="VRV_Mat_AnodizedDark", segs=14, axis="Z", close_loop=True)
        b.add_lathe(brass_collar, center=ec, mat="VRV_Mat_SatinBrass", segs=14, axis="Z", close_loop=True)
        b.add_lathe(optic_lens, center=ec, mat="VRV_Mat_DarkGlass", segs=8, axis="Z")

    # --- REAR HEATSINK FINS + CENTRAL ILDA/DMX INTERLOCK BAY (Z = +0.092..+0.118) ---
    for fx in (-0.78, -0.66, -0.54, -0.42, -0.30, 0.30, 0.42, 0.54, 0.66, 0.78):
        b.add_beveled_box(
            center=(fx, -0.098, 0.105), size=(0.010, 0.108, 0.026),
            mat="VRV_Mat_AnodizedDark", bevel=0.0, segments=0,
        )
    # Central rear brushed-titanium ILDA / DMX / Key-Switch connector plate
    b.add_beveled_box(
        center=(0.0, -0.098, 0.095), size=(0.38, 0.088, 0.010),
        mat="VRV_Mat_BrushedTitanium", bevel=0.002, segments=1,
    )
    # Laser interlock key-switch cylinder (Satin Brass) + twin XLR-5 / PowerCON sockets
    b.add_tube((0.0, -0.098, 0.096), (0.0, -0.098, 0.112), 0.013, "VRV_Mat_SatinBrass", segs=10)
    for sx in (-0.11, 0.11):
        b.add_tube((sx, -0.098, 0.096), (sx, -0.098, 0.108), 0.015, "VRV_Mat_AnodizedDark", segs=8)

    # --- DUAL CYAN / MAGENTA LASER STATUS LEDS ---
    # Outer left/right cyan DMX-armed vertical indicators on front bezel
    for sx in (-0.822, 0.822):
        b.add_beveled_box(
            center=(sx, -0.104, -0.097), size=(0.010, 0.056, 0.007),
            mat="VRV_Mat_EmissiveCyan", bevel=0.0, segments=0,
        )
    # Twin central magenta laser-emission active status bars above & below center
    for sx in (-0.270, 0.0, 0.270):
        b.add_beveled_box(
            center=(sx, -0.062, -0.097), size=(0.036, 0.007, 0.006),
            mat="VRV_Mat_EmissiveMagenta", bevel=0.0, segments=0,
        )

    mount = {
        "pivot": "Overhead truss C-clamp inner saddle at (0, 0, 0); hangs downward from truss chord; emitters face -Z",
        "width_m": 1.800,
        "aperture_centers_local": [[ex, -0.104, -0.120] for ex in aperture_xs],
        "laser_fan_origin": {"localPosition": [0.0, -0.104, -0.120], "localRotation": [0.0, 0.0, 0.0]},
        "lens_material_slot": "VRV_Mat_DarkGlass (exclusive to 6 recessed optical collimator lenses)",
    }
    return b, mount


def build_light_led_strobe_bar():
    """
    21. VRV_Light_LedStrobeBar.fbx (~1,600-2,000 tris)
    2.20m Wide Tour-Grade 16-Segment RGB Pixel Strobe Bar:
    - Rear mount plane cleanly at Z = 0.000, emitter face pointing -Z
    - Ribbed rear heatsink extrusion (VRV_Mat_AnodizedDark)
    - Articulated VRV_Mat_BrushedTitanium end-cap mounting yokes with lathe-turned locking knobs
    - 16 physically framed individual beveled LED cell dividers aligned 1:1 with exact planar
      UV (u = 0..1 across 16 cells, v = 0..1 vertically) on VRV_Mat_EmissiveCyan EXCLUSIVE slot!
    """
    b = UnityMeshBuilder("VRV_Light_LedStrobeBar")

    # --- MAIN EXTRUDED ANODIZED ALUMINUM CHASSIS (2.012m wide, Z = -0.110 to -0.014) ---
    b.add_beveled_box(
        center=(0.0, 0.0, -0.062), size=(2.012, 0.140, 0.096),
        mat="VRV_Mat_AnodizedDark", bevel=0.008, segments=2,
    )

    # --- CONTINUOUS 16-CELL EMITTER WINDOW (VRV_Mat_EmissiveCyan — EXCLUSIVE SLOT!) ---
    # Exact 1.920m W x 0.096m H -> 16 exact 0.120m x 0.096m cells, u = 0..1 left-to-right, v = 0..1 bottom-to-top
    b.add_planar_uv_slab(
        center=(0.0, 0.0, -0.106), size=(1.920, 0.096, 0.012),
        mat="VRV_Mat_EmissiveCyan", uv_face="-Z", sub_u=16, sub_v=1,
    )

    # --- 16 PHYSICALLY FRAMED INDIVIDUAL BEVELED LED CELL DIVIDERS ---
    # Outer stepped proscenium bezel framing exact 1.920m x 0.096m window
    b.add_hollow_frame(
        inner_w=1.920, inner_h=0.096, border_w=0.046, border_h=0.022, depth=0.024,
        center=(0.0, 0.0, -0.118), mat="VRV_Mat_AnodizedDark",
        bevel=0.003, segments=1, front_inset_w=0.008, front_inset_h=0.005,
    )
    # 15 interior beveled cell divider ribs at exact k/16 UV cell boundaries (X = -0.960 + k * 0.120)
    for k in range(1, 16):
        dx = -0.960 + k * 0.120
        b.add_beveled_box(
            center=(dx, 0.0, -0.118), size=(0.0085, 0.098, 0.018),
            mat="VRV_Mat_AnodizedDark", bevel=0.0018, segments=1,
        )
    # Crisp upper & lower brushed-titanium front trim rails framing the 16-cell array
    for sy in (-0.068, 0.068):
        b.add_beveled_box(
            center=(0.0, sy, -0.124), size=(1.996, 0.008, 0.010),
            mat="VRV_Mat_BrushedTitanium", bevel=0.0015, segments=1,
        )

    # --- RIBBED REAR HEATSINK EXTRUSION (flush to max_z = 0.000!) ---
    # 6 full-span horizontal extruded aluminum heatsink fins along rear face
    for i in range(6):
        fy = -0.050 + i * 0.020
        b.add_beveled_box(
            center=(0.0, fy, -0.008), size=(1.944, 0.008, 0.016),
            mat="VRV_Mat_AnodizedDark", bevel=0.0, segments=0,
        )
    # Rear centered DMX / PowerCON link boss + subtle magenta DMX-ready status indicator
    b.add_beveled_box(
        center=(0.0, 0.0, -0.010), size=(0.240, 0.056, 0.016),
        mat="VRV_Mat_BrushedTitanium", bevel=0.002, segments=1,
    )
    for px in (-0.065, 0.065):
        b.add_tube((px, 0.0, -0.014), (px, 0.0, -0.001), 0.013, "VRV_Mat_AnodizedDark", segs=8)
    b.add_beveled_box(
        center=(0.0, 0.012, -0.0015), size=(0.022, 0.006, 0.003),
        mat="VRV_Mat_EmissiveMagenta", bevel=0.0, segments=0,
    )

    # --- ARTICULATED BRUSHED-TITANIUM END-CAP MOUNTING YOKES + LOCKING KNOBS (X = +-1.100) ---
    for sx in (-1.0, 1.0):
        # Heavy anodized end-plate cap
        b.add_beveled_box(
            center=(sx * 1.016, 0.0, -0.066), size=(0.022, 0.144, 0.118),
            mat="VRV_Mat_AnodizedDark", bevel=0.004, segments=1,
        )
        # Articulated brushed-titanium swivel yoke side arm curving back to Z = 0.000 mount plane
        b.add_beveled_box(
            center=(sx * 1.044, 0.016, -0.036), size=(0.018, 0.056, 0.072),
            mat="VRV_Mat_BrushedTitanium", bevel=0.003, segments=1,
        )
        # Rear/top truss-mounting foot plate flush at Z = 0.000 (ready for truss face or clamp!)
        b.add_beveled_box(
            center=(sx * 1.018, 0.056, -0.008), size=(0.072, 0.076, 0.016),
            mat="VRV_Mat_BrushedTitanium", bevel=0.0025, segments=1,
        )
        # Lathe-turned knurled tension locking knob protruding cleanly to exact X = +-1.100!
        knob_prof = [
            (0.0, sx * 1.052),
            (0.016, sx * 1.052),
            (0.016, sx * 1.064),
            (0.028, sx * 1.067),
            (0.028, sx * 1.092),
            (0.023, sx * 1.098),
            (0.0, sx * 1.098),
        ]
        b.add_lathe(knob_prof, center=(0.0, 0.0, -0.054), mat="VRV_Mat_BrushedTitanium", segs=12, axis="X")
        # Satin-brass center hex tension nut reaching exact X = +-1.100
        b.add_tube((sx * 1.094, 0.0, -0.054), (sx * 1.100, 0.0, -0.054), 0.010, "VRV_Mat_SatinBrass", segs=6)

    mount = {
        "pivot": "Rear truss/wall contact plane cleanly at Z = 0.000, centered X=0, Y=0; 16-cell emitter faces -Z",
        "width_m": 2.200,
        "emitter_window_size_m": [1.920, 0.096],
        "cell_count": 16,
        "uv_mapping": "Exact planar u = 0..1 across 16 physically framed cells, v = 0..1 vertically",
        "pixel_bar_material_slot": "VRV_Mat_EmissiveCyan (EXCLUSIVE to 16-cell emitter window; replace with VRVideo/ClubLedPixelBar in Unity)",
    }
    return b, mount


def build_light_dancefloor_tile():
    """
    22. VRV_Light_Dancefloor_Tile.fbx (~1,200-1,600 tris)
    Exact 4.0m x 4.0m Tileable Modular Club LED Dancefloor Deck:
    - Floor-grounded min_y == 0.000, top surface exact Y = 0.075m
    - Chamfered VRV_Mat_BrushedTitanium perimeter ramp trim (exact 4.000m x 4.000m outer footprint)
    - Recessed corner interlock bolts + mid-edge modular cam-lock latches
    - VRV_Mat_AnodizedDark inner frame cradle & structural sub-floor chassis
    - Subtle VRV_Mat_EmissiveCyan corner accent strips
    - Flush recessed 3.82m x 3.82m tempered glass matrix bed (VRV_Mat_DarkGlass EXCLUSIVE slot!)
      with exact planar UV 0..1 across the 3.82m x 3.82m deck for VRVideo/ClubDancefloor
    """
    b = UnityMeshBuilder("VRV_Light_Dancefloor_Tile")

    # --- CHAMFERED BRUSHED-TITANIUM PERIMETER RAMP TRIM (exact 4.000m x 4.000m, Y = 0.000..0.075) ---
    b.add_horizontal_frame(
        inner_w=3.872, inner_d=3.872,
        outer_w_bot=4.000, outer_d_bot=4.000,
        outer_w_top=3.944, outer_d_top=3.944,
        y_bot=0.000, y_top=0.075,
        center_xz=(0.0, 0.0),
        mat="VRV_Mat_BrushedTitanium",
        bevel=0.004, segments=2,
    )

    # --- DARK ANODIZED INNER FRAME CRADLE & STRUCTURAL SUB-CHASSIS ---
    b.add_horizontal_frame(
        inner_w=3.820, inner_d=3.820,
        outer_w_bot=3.876, outer_d_bot=3.876,
        outer_w_top=3.876, outer_d_top=3.876,
        y_bot=0.000, y_top=0.0746,
        center_xz=(0.0, 0.0),
        mat="VRV_Mat_AnodizedDark",
        bevel=0.002, segments=1,
    )
    # Solid under-floor structural deck chassis (Y = 0.000..0.056)
    b.add_beveled_box(
        center=(0.0, 0.028, 0.0), size=(3.840, 0.056, 3.840),
        mat="VRV_Mat_AnodizedDark", bevel=0.0, segments=0,
    )

    # --- FLUSH RECESSED 3.82m x 3.82m TEMPERED GLASS MATRIX BED (VRV_Mat_DarkGlass EXCLUSIVE!) ---
    # Exact top surface at Y = 0.0742 (0.8mm crisp machined recess inside 0.075m rim)
    # Exact planar UV: u = 0..1 across X in [-1.91, +1.91], v = 0..1 across Z in [-1.91, +1.91]
    b.add_planar_uv_slab(
        center=(0.0, 0.0651, 0.0), size=(3.820, 0.0182, 3.820),
        mat="VRV_Mat_DarkGlass", uv_face="+Y", sub_u=8, sub_v=8,
    )

    # --- RECESSED CORNER INTERLOCK BOLTS (4 CORNERS) ---
    for sx in (-1.0, 1.0):
        for sz in (-1.0, 1.0):
            # Dark anodized recessed corner lock housing pocket
            b.add_beveled_box(
                center=(sx * 1.946, 0.0708, sz * 1.946), size=(0.052, 0.008, 0.052),
                mat="VRV_Mat_AnodizedDark", bevel=0.002, segments=1,
            )
            # Machined brushed-titanium hex interlock socket bolt
            b.add_tube((sx * 1.946, 0.070, sz * 1.946), (sx * 1.946, 0.0746, sz * 1.946), 0.014, "VRV_Mat_BrushedTitanium", segs=6)
            # Satin-brass inner alignment pin boss
            b.add_tube((sx * 1.946, 0.0735, sz * 1.946), (sx * 1.946, 0.0749, sz * 1.946), 0.006, "VRV_Mat_SatinBrass", segs=6)

            # Subtle glowing cyan L-corner accent strips hugging the recessed perimeter lip
            b.add_beveled_box(
                center=(sx * 1.760, 0.0738, sz * 1.926), size=(0.280, 0.003, 0.009),
                mat="VRV_Mat_EmissiveCyan", bevel=0.0, segments=0,
            )
            b.add_beveled_box(
                center=(sx * 1.926, 0.0738, sz * 1.760), size=(0.009, 0.003, 0.280),
                mat="VRV_Mat_EmissiveCyan", bevel=0.0, segments=0,
            )

    # --- 8 MODULAR SIDE-EDGE CAM-LOCK INTERLOCK PLATES (2 per side) ---
    for pos in (-0.92, 0.92):
        for sz in (-1.0, 1.0):
            b.add_beveled_box(
                center=(pos, 0.0725, sz * 1.954), size=(0.092, 0.005, 0.024),
                mat="VRV_Mat_AnodizedDark", bevel=0.0015, segments=1,
            )
            b.add_tube((pos, 0.072, sz * 1.954), (pos, 0.0750, sz * 1.954), 0.007, "VRV_Mat_SatinBrass", segs=6)
        for sx in (-1.0, 1.0):
            b.add_beveled_box(
                center=(sx * 1.954, 0.0725, pos), size=(0.024, 0.005, 0.092),
                mat="VRV_Mat_AnodizedDark", bevel=0.0015, segments=1,
            )
            b.add_tube((sx * 1.954, 0.072, pos), (sx * 1.954, 0.0750, pos), 0.007, "VRV_Mat_SatinBrass", segs=6)

    mount = {
        "pivot": "Floor-grounded tile center (X=0, Y=0, Z=0); exact 4.000m x 4.000m footprint, top surface Y = 0.075m",
        "glass_deck_size_m": [3.820, 3.820],
        "glass_top_y": 0.0742,
        "uv_mapping": "Exact planar u = 0..1 across X [-1.91..+1.91], v = 0..1 across Z [-1.91..+1.91]",
        "dancefloor_material_slot": "VRV_Mat_DarkGlass (EXCLUSIVE to 3.82m x 3.82m tempered glass matrix bed; replace with VRVideo/ClubDancefloor in Unity)",
    }
    return b, mount


def build_light_truss_bridge_6m():
    """
    23. VRV_Light_TrussBridge_6m.fbx (~2,400-2,800 tris)
    Overhead 6.0m x 0.36m x 0.36m Pro Aluminum 4-Chord Box-Truss Span:
    - Exact Y = 0.000 top hoist shackle pivot, truss body extending downward to Y = -0.360m
    - Centered X in [-3.000, +3.000], Z in [-0.180, +0.180]
    - 4 main longitudinal chords (VRV_Mat_BrushedTitanium, 48mm OD)
    - Tubular diagonal zig-zag bracing on ALL 4 SIDES (12 bays) + internal section cross-frames
    - Conical section-joint coupler sleeves at 2m intervals + reinforced end-coupler junction plates
    - Top twin forged hoist eye-shackles (at X = +-2.25m, flush to Y = 0.000)
    - Integrated dark DMX/power cable raceway with retainer clips & power splitter boxes along top inner chord
    """
    b = UnityMeshBuilder("VRV_Light_TrussBridge_6m")

    # Exact F34 box-truss chord centers so outer chord & coupler sleeve tangents span exact Y [-0.360, 0.000] & Z [-0.180, +0.180]!
    r_chord = 0.022
    r_coupler = 0.026
    r_lace = 0.011
    y_top = -r_coupler          # -0.026 -> coupler top outer surface at exact 0.000
    y_bot = -0.360 + r_coupler  # -0.334 -> coupler bottom outer surface at exact -0.360
    z_front = -0.180 + r_coupler  # -0.154 -> coupler front outer surface at exact -0.180
    z_rear = 0.180 - r_coupler    # +0.154 -> coupler rear outer surface at exact +0.180
    x_span = 2.952              # Clear tube span between end coupler junction plates

    # --- 4 MAIN LONGITUDINAL ALUMINUM CHORDS (VRV_Mat_BrushedTitanium) ---
    chord_yz = [(y_top, z_front), (y_top, z_rear), (y_bot, z_front), (y_bot, z_rear)]
    for cy, cz in chord_yz:
        b.add_tube((-x_span, cy, cz), (x_span, cy, cz), r_chord, "VRV_Mat_BrushedTitanium", segs=10)

    # --- 12 BAYS OF TUBULAR DIAGONAL ZIG-ZAG BRACING ON ALL 4 SIDES ---
    n_bays = 12
    x0_lace = -2.928
    x1_lace = 2.928
    bay_dx = (x1_lace - x0_lace) / n_bays
    for k in range(n_bays):
        xa = x0_lace + k * bay_dx
        xb = xa + bay_dx
        if k % 2 == 0:
            # Front (-Z) zig-zag
            b.add_tube((xa, y_bot, z_front), (xb, y_top, z_front), r_lace, "VRV_Mat_BrushedTitanium", segs=6)
            # Rear (+Z) zig-zag
            b.add_tube((xa, y_top, z_rear), (xb, y_bot, z_rear), r_lace, "VRV_Mat_BrushedTitanium", segs=6)
            # Top (+Y) zig-zag
            b.add_tube((xa, y_top, z_front), (xb, y_top, z_rear), r_lace, "VRV_Mat_BrushedTitanium", segs=6)
            # Bottom (-Y) zig-zag
            b.add_tube((xa, y_bot, z_rear), (xb, y_bot, z_front), r_lace, "VRV_Mat_BrushedTitanium", segs=6)
        else:
            b.add_tube((xa, y_top, z_front), (xb, y_bot, z_front), r_lace, "VRV_Mat_BrushedTitanium", segs=6)
            b.add_tube((xa, y_bot, z_rear), (xb, y_top, z_rear), r_lace, "VRV_Mat_BrushedTitanium", segs=6)
            b.add_tube((xa, y_top, z_rear), (xb, y_top, z_front), r_lace, "VRV_Mat_BrushedTitanium", segs=6)
            b.add_tube((xa, y_bot, z_front), (xb, y_bot, z_rear), r_lace, "VRV_Mat_BrushedTitanium", segs=6)

    # --- INTERNAL SQUARE CROSS-BRACE FRAMES AT 2M SECTION JOINTS & ENDS ---
    for jx in (-2.928, -0.976, 0.976, 2.928):
        b.add_tube((jx, y_bot, z_front), (jx, y_top, z_front), r_lace, "VRV_Mat_BrushedTitanium", segs=5)
        b.add_tube((jx, y_bot, z_rear), (jx, y_top, z_rear), r_lace, "VRV_Mat_BrushedTitanium", segs=5)
        b.add_tube((jx, y_top, z_front), (jx, y_top, z_rear), r_lace, "VRV_Mat_BrushedTitanium", segs=5)
        b.add_tube((jx, y_bot, z_front), (jx, y_bot, z_rear), r_lace, "VRV_Mat_BrushedTitanium", segs=5)

    # --- CONICAL SECTION-JOINT SPIGOT COUPLER SLEEVES AT 2M JOINTS (X = +-0.976) ---
    for jx in (-0.976, 0.976):
        for cy, cz in chord_yz:
            b.add_tube((jx - 0.048, cy, cz), (jx + 0.048, cy, cz), r_coupler, "VRV_Mat_AnodizedDark", segs=6)
        # Satin-brass R-clip locking pins on front visible chords (flush inside Z = -0.180)
        for cy in (y_top, y_bot):
            b.add_tube((jx, cy, z_front - 0.025), (jx, cy, z_front + 0.025), 0.005, "VRV_Mat_SatinBrass", segs=6)

    # --- REINFORCED END-COUPLER JUNCTION PLATES (exact X = +-3.000m!) ---
    for sx in (-1.0, 1.0):
        # Heavy anodized outer end junction frame (0.360m x 0.360m square)
        b.add_hollow_frame(
            inner_w=0.256, inner_h=0.256, border_w=0.052, border_h=0.052, depth=0.036,
            center=(sx * 2.974, -0.180, 0.0), mat="VRV_Mat_AnodizedDark",
            bevel=0.004, segments=1, rot=(0.0, 90.0, 0.0),
        )
        # 4 machined conical end-spigot coupler bosses reaching exact X = +-3.000
        for cy, cz in chord_yz:
            b.add_tube((sx * 2.956, cy, cz), (sx * 3.000, cy, cz), 0.021, "VRV_Mat_BrushedTitanium", segs=6)

    # --- TOP TWIN HOIST EYE-SHACKLES (X = +-2.25m, top crown flush at Y = 0.000!) ---
    for hx in (-2.25, 2.25):
        # Heavy anodized spreader clamp bar locked across both top chords
        b.add_beveled_box(
            center=(hx, -0.048, 0.0), size=(0.068, 0.026, 0.348),
            mat="VRV_Mat_AnodizedDark", bevel=0.003, segments=1,
        )
        # Twin clamp U-straps hugging the top chords (flush to Y = 0.000 & Z = +-0.180)
        for cz in (z_front, z_rear):
            b.add_beveled_box(
                center=(hx, -0.026, cz), size=(0.054, 0.052, 0.052),
                mat="VRV_Mat_AnodizedDark", bevel=0.002, segments=1,
            )
        # Forged brushed-titanium hoist shackle eye ring (center at Y = -0.024, top crown flush at exact Y = 0.000!)
        shackle_ring = [
            (0.017, -0.0055),
            (0.024, -0.0055),
            (0.024, +0.0055),
            (0.017, +0.0055),
        ]
        b.add_lathe(shackle_ring, center=(hx, -0.024, 0.0), mat="VRV_Mat_BrushedTitanium", segs=12, axis="Z", close_loop=True)
        # Satin-brass forged shackle load pin
        b.add_tube((hx, -0.046, -0.022), (hx, -0.046, 0.022), 0.007, "VRV_Mat_SatinBrass", segs=6)

    # --- INTEGRATED DARK DMX/POWER CABLE RACEWAY ALONG TOP INNER CHORD ---
    # Dark anodized aluminum cable tray tucked cleanly along Y = -0.072, Z = +0.106
    b.add_beveled_box(
        center=(0.0, -0.074, 0.106), size=(5.72, 0.022, 0.054),
        mat="VRV_Mat_AnodizedDark", bevel=0.002, segments=1,
    )
    # Twin trunk PowerCON & DMX signal conduit cables laid cleanly inside tray
    b.add_tube((-2.84, -0.058, 0.095), (2.84, -0.058, 0.095), 0.008, "VRV_Mat_MatteChassis", segs=6)
    b.add_tube((-2.84, -0.058, 0.116), (2.84, -0.058, 0.116), 0.007, "VRV_Mat_MatteChassis", segs=6)
    # 7 brushed-titanium cable retainer tie-straps spaced evenly along the span
    for tx in (-2.40, -1.60, -0.80, 0.0, 0.80, 1.60, 2.40):
        b.add_beveled_box(
            center=(tx, -0.062, 0.106), size=(0.018, 0.032, 0.060),
            mat="VRV_Mat_BrushedTitanium", bevel=0.0, segments=0,
        )
    # 2 truss-mounted DMX/PowerCON distribution splitter boxes with subtle cyan power-good LEDs
    for dx in (-1.45, 1.45):
        b.add_beveled_box(
            center=(dx, -0.074, 0.076), size=(0.220, 0.056, 0.064),
            mat="VRV_Mat_AnodizedDark", bevel=0.003, segments=1,
        )
        b.add_beveled_box(
            center=(dx, -0.074, 0.043), size=(0.048, 0.007, 0.005),
            mat="VRV_Mat_EmissiveCyan", bevel=0.0, segments=0,
        )

    mount = {
        "pivot": "Top hoist shackle pivot at (0, 0, 0); exact 6.000m x 0.360m x 0.360m truss spans Y [-0.360, 0.000], X [-3.0, +3.0], Z [-0.18, +0.18]",
        "hoist_shackle_xs": [-2.25, 2.25],
        "bottom_chord_clamp_y": -0.360,
        "bottom_chord_zs": [-0.156, 0.156],
        "front_face_z": -0.180,
        "recommended_truss_rig_mounts": {
            "moving_heads": [[-2.55, -0.360, -0.156], [-1.32, -0.360, -0.156], [1.32, -0.360, -0.156], [2.55, -0.360, -0.156]],
            "laser_array_bar": [0.0, -0.360, -0.156],
            "led_strobe_bars": [[-1.72, -0.180, -0.180], [1.72, -0.180, -0.180]],
        },
    }
    return b, mount


def build_brand_wall_sign():
    """
    24. VRV_Brand_WallSign.fbx (~1,100-1,500 tris)
    Sleek wall-mounted 1:1 event poster lightframe:
    - Rear wall mount plane cleanly at Unity Z = 0.000, projecting forward into -Z
    - Exact 1.560m W x 1.840m H outer chassis (X in [-0.780, +0.780], Y in [-0.920, +0.920])
    - Chamfered VRV_Mat_AnodizedDark backbox housing + stepped VRV_Mat_BrushedTitanium inner bezel
    - Recessed lower nameplate/ticker channel (VRV_Mat_MatteChassis backing + titanium mullions)
    - Top & bottom twin VRV_Mat_EmissiveCyan (ColorA) & VRV_Mat_EmissiveMagenta (ColorB) light rails
    - Clean 1.340m x 1.340m Poster Display Face (VRV_Mat_DarkGlass EXCLUSIVE slot, planar UV 0..1 facing -Z)
    """
    b = UnityMeshBuilder("VRV_Brand_WallSign")

    # 1. Rear wall-mount shadow-gap cleat plate flush at Unity Z = 0.000 (Z in [-0.018, 0.000])
    b.add_beveled_box(
        center=(0.0, 0.0, -0.009), size=(1.320, 1.580, 0.018),
        mat="VRV_Mat_AnodizedDark", bevel=0.004, segments=1,
    )
    # Rear sculpted French-cleat horizontal hanger rail & 4 corner mounting bosses
    b.add_beveled_box(
        center=(0.0, 0.420, -0.012), size=(1.120, 0.080, 0.024),
        mat="VRV_Mat_BrushedTitanium", bevel=0.002, segments=1,
    )
    for sx in (-0.610, 0.610):
        for sy in (-0.740, 0.740):
            b.add_tube((sx, sy, -0.024), (sx, sy, 0.000), 0.014, "VRV_Mat_BrushedTitanium", segs=6)

    # 2. Chamfered main backbox housing (exact 1.560m W x 1.840m H, Z in [-0.070, -0.018])
    b.add_beveled_box(
        center=(0.0, 0.0, -0.044), size=(1.560, 1.840, 0.052),
        mat="VRV_Mat_AnodizedDark", bevel=0.014, segments=2,
    )
    # Side vertical brushed-titanium architectural accent fins (flush within +-0.780m)
    for sx in (-1.0, 1.0):
        b.add_beveled_box(
            center=(sx * 0.770, 0.0, -0.048), size=(0.014, 1.480, 0.036),
            mat="VRV_Mat_BrushedTitanium", bevel=0.003, segments=1,
        )

    # 3. Stepped VRV_Mat_BrushedTitanium inner bezel framing the 1.340m x 1.340m poster aperture (center Y = +0.140)
    b.add_hollow_frame(
        inner_w=1.340, inner_h=1.340, border_w=0.056, border_h=0.056, depth=0.028,
        center=(0.0, 0.140, -0.086), mat="VRV_Mat_BrushedTitanium",
        bevel=0.006, segments=2, front_inset_w=0.010, front_inset_h=0.010,
    )
    # Dark anodized inner shadow liner tucking behind titanium bezel
    b.add_hollow_frame(
        inner_w=1.338, inner_h=1.338, border_w=0.016, border_h=0.016, depth=0.014,
        center=(0.0, 0.140, -0.076), mat="VRV_Mat_AnodizedDark",
        bevel=0.002, segments=1,
    )
    # 4 corner bezel hex fasteners
    for sx in (-0.706, 0.706):
        for sy in (0.140 - 0.706, 0.140 + 0.706):
            b.add_tube((sx, sy, -0.092), (sx, sy, -0.102), 0.008, "VRV_Mat_AnodizedDark", segs=6)

    # 4. Recessed lower nameplate / ticker channel (Y = -0.715, below poster opening)
    b.add_hollow_frame(
        inner_w=1.340, inner_h=0.172, border_w=0.034, border_h=0.024, depth=0.024,
        center=(0.0, -0.715, -0.084), mat="VRV_Mat_BrushedTitanium",
        bevel=0.004, segments=2, front_inset_w=0.006, front_inset_h=0.004,
    )
    # Matte-chassis recessed nameplate backing (proud of -0.070 backbox, NOT DarkGlass!)
    b.add_beveled_box(
        center=(0.0, -0.715, -0.074), size=(1.344, 0.174, 0.012),
        mat="VRV_Mat_MatteChassis", bevel=0.002, segments=1,
    )
    # Sculpted nameplate divider mullions & center titanium ticker trim bar
    for mx in (-0.460, 0.460):
        b.add_beveled_box(
            center=(mx, -0.715, -0.083), size=(0.016, 0.170, 0.014),
            mat="VRV_Mat_BrushedTitanium", bevel=0.002, segments=1,
        )
    b.add_beveled_box(
        center=(0.0, -0.715, -0.083), size=(0.820, 0.032, 0.010),
        mat="VRV_Mat_BrushedTitanium", bevel=0.002, segments=1,
    )

    # 5. Clean 1.340m x 1.340m Poster Display Face (VRV_Mat_DarkGlass EXCLUSIVE slot, front at Z=-0.080!)
    b.add_planar_uv_slab(
        center=(0.0, 0.140, -0.074), size=(1.340, 1.340, 0.012),
        mat="VRV_Mat_DarkGlass", uv_face="-Z", sub_u=2, sub_v=2,
    )

    # 6. Top & bottom twin perimeter light rails (ColorA = EmissiveCyan, ColorB = EmissiveMagenta)
    # Top twin rails (primary outer Cyan + inner Magenta hairline + top wall-wash Cyan)
    b.add_beveled_box(
        center=(0.0, 0.884, -0.078), size=(1.440, 0.016, 0.016),
        mat="VRV_Mat_EmissiveCyan", bevel=0.002, segments=1,
    )
    b.add_beveled_box(
        center=(0.0, 0.858, -0.076), size=(1.360, 0.009, 0.012),
        mat="VRV_Mat_EmissiveMagenta", bevel=0.001, segments=1,
    )
    b.add_beveled_box(
        center=(0.0, 0.906, -0.018), size=(1.300, 0.010, 0.012),
        mat="VRV_Mat_EmissiveCyan", bevel=0.0, segments=0,
    )
    # Bottom twin rails (primary outer Magenta + inner Cyan hairline + bottom wall-wash Magenta)
    b.add_beveled_box(
        center=(0.0, -0.884, -0.078), size=(1.440, 0.016, 0.016),
        mat="VRV_Mat_EmissiveMagenta", bevel=0.002, segments=1,
    )
    b.add_beveled_box(
        center=(0.0, -0.858, -0.076), size=(1.360, 0.009, 0.012),
        mat="VRV_Mat_EmissiveCyan", bevel=0.001, segments=1,
    )
    b.add_beveled_box(
        center=(0.0, -0.906, -0.018), size=(1.300, 0.010, 0.012),
        mat="VRV_Mat_EmissiveMagenta", bevel=0.0, segments=0,
    )

    mount = {
        "pivot": "Wall-mounted: rear mount plane flush at Unity Z = 0.000, centered X=0, Y=0, projecting into -Z",
        "size_m": [1.560, 1.840, 0.104],
        "poster_display_face": {
            "size_m": [1.340, 1.340],
            "center_local": [0.0, 0.140, -0.078],
            "uv_mapping": "Exact planar u=0..1, v=0..1 facing -Z",
            "exclusive_slot": "VRV_Mat_DarkGlass",
        },
        "color_slots": {
            "color_a": "VRV_Mat_EmissiveCyan",
            "color_b": "VRV_Mat_EmissiveMagenta",
        },
        "material_slots": list(b.material_names),
    }
    return b, mount


def build_brand_stage_banner():
    """
    25. VRV_Brand_StageBanner.fbx (~1,300-1,700 tris)
    Overhead riggable 2:1 Stage / DJ Banner Truss Frame:
    - Exact Y = 0.000 top hoist clamp pivot, 3.600m W x 1.550m H, facing -Z
    - Chamfered VRV_Mat_AnodizedDark structural spine + tubular VRV_Mat_BrushedTitanium truss lacing
    - Dual top machined VRV_Mat_BrushedTitanium C-clamps + safety shackle loops (max_y == 0.000)
    - Dual horizontal upper/lower neon accent strips (VRV_Mat_EmissiveCyan / VRV_Mat_EmissiveMagenta)
    - Flanking 0.720m x 0.720m circular/beveled Side Logo Badges (VRV_Mat_SatinBrass rings +
      VRV_Mat_AcousticGrille EXCLUSIVE planar 0..1 UV Logo Faces)
    - Wide 2.800m x 1.240m 2:1 Center Banner Display Face (VRV_Mat_DarkGlass EXCLUSIVE, planar UV 0..1)
    """
    b = UnityMeshBuilder("VRV_Brand_StageBanner")

    # 1. Chamfered AnodizedDark structural upper & lower spine beams + vertical uprights
    b.add_beveled_box(
        center=(0.0, -0.145, 0.0), size=(3.120, 0.108, 0.156),
        mat="VRV_Mat_AnodizedDark", bevel=0.008, segments=1,
    )
    b.add_beveled_box(
        center=(0.0, -1.505, 0.0), size=(3.120, 0.090, 0.148),
        mat="VRV_Mat_AnodizedDark", bevel=0.008, segments=1,
    )
    for sx in (-1.0, 1.0):
        b.add_beveled_box(
            center=(sx * 1.480, -0.825, 0.0), size=(0.130, 1.320, 0.140),
            mat="VRV_Mat_AnodizedDark", bevel=0.008, segments=1,
        )
    # Solid rear light-tight housing plate behind center banner (+Z)
    b.add_beveled_box(
        center=(0.0, -0.840, -0.022), size=(2.880, 1.290, 0.044),
        mat="VRV_Mat_AnodizedDark", bevel=0.0, segments=0,
    )

    # 2. Stepped BrushedTitanium inner bezel framing the 2.800m x 1.240m 2:1 center banner
    b.add_hollow_frame(
        inner_w=2.800, inner_h=1.240, border_w=0.044, border_h=0.042, depth=0.028,
        center=(0.0, -0.840, -0.068), mat="VRV_Mat_BrushedTitanium",
        bevel=0.005, segments=1, front_inset_w=0.008, front_inset_h=0.008,
    )

    # Rear tubular truss spine chords & diagonal bracing along top/rear bay
    for cy in (-0.115, -0.175):
        b.add_tube((-1.540, cy, 0.092), (1.540, cy, 0.092), 0.016, "VRV_Mat_BrushedTitanium", segs=8)
    for k in range(6):
        xa = -1.44 + k * 0.48
        xb = xa + 0.48
        y0, y1 = (-0.175, -0.115) if k % 2 == 0 else (-0.115, -0.175)
        b.add_tube((xa, y0, 0.092), (xb, y1, 0.092), 0.009, "VRV_Mat_BrushedTitanium", segs=6)

    # 3. Dual top machined BrushedTitanium C-clamps + safety shackle loops (max_y == 0.000!)
    for cx in (-1.050, 1.050):
        # Anodized spreader riser connecting top truss beam (Y=-0.091) to clamp saddle (Y=-0.045)
        b.add_beveled_box(
            center=(cx, -0.072, 0.0), size=(0.088, 0.048, 0.072),
            mat="VRV_Mat_AnodizedDark", bevel=0.0, segments=0,
        )
        # Machined BrushedTitanium C-clamp block (Y=-0.052 to Y=-0.004)
        b.add_beveled_box(
            center=(cx, -0.028, 0.0), size=(0.064, 0.048, 0.064),
            mat="VRV_Mat_BrushedTitanium", bevel=0.003, segments=1,
        )
        # Lathe-turned clamp locking T-knob protruding cleanly to +Z
        knob_prof = [
            (0.0, 0.032),
            (0.012, 0.032),
            (0.012, 0.044),
            (0.022, 0.047),
            (0.022, 0.064),
            (0.0, 0.064),
        ]
        b.add_lathe(knob_prof, center=(cx, -0.028, 0.0), mat="VRV_Mat_BrushedTitanium", segs=8, axis="Z")
        # Forged BrushedTitanium safety shackle loop (center Y=-0.026, outer R=0.026 -> crown flush at exact Y=0.000!)
        shackle_prof = [
            (0.018, -0.0055),
            (0.026, -0.0055),
            (0.026, +0.0055),
            (0.018, +0.0055),
        ]
        b.add_lathe(shackle_prof, center=(cx - 0.058, -0.026, 0.0), mat="VRV_Mat_BrushedTitanium", segs=12, axis="Z", close_loop=True)
        # SatinBrass forged shackle load pin
        b.add_tube((cx - 0.058, -0.050, -0.018), (cx - 0.058, -0.050, 0.018), 0.007, "VRV_Mat_SatinBrass", segs=6)

    # 4. Wide 2.800m x 1.240m 2:1 Center Banner Display Face (VRV_Mat_DarkGlass EXCLUSIVE, planar UV 0..1!)
    b.add_planar_uv_slab(
        center=(0.0, -0.840, -0.064), size=(2.800, 1.240, 0.012),
        mat="VRV_Mat_DarkGlass", uv_face="-Z", sub_u=2, sub_v=1,
    )

    # 5. Flanking 0.720m x 0.720m Circular/Beveled Side Logo Badges (X = +-1.440 -> outer edge +-1.800m exact!)
    for sx in (-1.0, 1.0):
        bx = sx * 1.440
        by = -0.840
        # Anodized outrigger pod housing bridging truss upright to circular medallion
        b.add_beveled_box(
            center=(bx - sx * 0.04, by, -0.072), size=(0.340, 0.340, 0.048),
            mat="VRV_Mat_AnodizedDark", bevel=0.0, segments=0,
        )
        # Sculpted SatinBrass stepped outer ring (OD = 0.720m -> r_outer = 0.360m!)
        brass_ring = [
            (0.285, -0.014),
            (0.360, -0.006),
            (0.360, +0.016),
            (0.285, +0.016),
        ]
        b.add_lathe(brass_ring, center=(bx, by, -0.106), mat="VRV_Mat_SatinBrass", segs=16, axis="Z", close_loop=True)
        # 4 SatinBrass radial bezel accent pins on each medallion
        for ang_deg in (45.0, 135.0, 225.0, 315.0):
            ar = math.radians(ang_deg)
            px = bx + 0.324 * math.cos(ar)
            py = by + 0.324 * math.sin(ar)
            b.add_tube((px, py, -0.108), (px, py, -0.120), 0.011, "VRV_Mat_SatinBrass", segs=5)
        # Circular planar 0..1 UV Logo Face (VRV_Mat_AcousticGrille EXCLUSIVE slot!)
        b.add_planar_uv_disk(
            center=(bx, by, -0.106), radius=0.290, depth=0.014,
            mat="VRV_Mat_AcousticGrille", segs=16,
        )

    # 6. Dual horizontal upper & lower neon accent strips (ColorA = EmissiveCyan, ColorB = EmissiveMagenta)
    # Upper horizontal accent strip (ColorA)
    b.add_beveled_box(
        center=(0.0, -0.172, -0.092), size=(2.880, 0.018, 0.016),
        mat="VRV_Mat_EmissiveCyan", bevel=0.0, segments=0,
    )
    b.add_beveled_box(
        center=(0.0, -0.120, -0.086), size=(2.600, 0.009, 0.010),
        mat="VRV_Mat_EmissiveCyan", bevel=0.0, segments=0,
    )
    # Lower horizontal accent strip (ColorB)
    b.add_beveled_box(
        center=(0.0, -1.494, -0.086), size=(2.880, 0.018, 0.016),
        mat="VRV_Mat_EmissiveMagenta", bevel=0.002, segments=1,
    )
    b.add_beveled_box(
        center=(0.0, -1.536, -0.078), size=(2.600, 0.009, 0.010),
        mat="VRV_Mat_EmissiveMagenta", bevel=0.0, segments=0,
    )

    mount = {
        "pivot": "Top hoist clamp pivot at (0, 0, 0); max_y == 0.000, width 3.600m, height 1.550m, facing -Z",
        "size_m": [3.600, 1.550, 0.236],
        "hoist_clamp_xs": [-1.050, 1.050],
        "center_banner_face": {
            "size_m": [2.800, 1.240],
            "center_local": [0.0, -0.840, -0.070],
            "uv_mapping": "Exact planar u=0..1, v=0..1 facing -Z",
            "exclusive_slot": "VRV_Mat_DarkGlass",
        },
        "side_logo_badges": {
            "diameter_m": 0.720,
            "centers_local": [[-1.440, -0.840, -0.113], [1.440, -0.840, -0.113]],
            "uv_mapping": "Exact planar u=0..1, v=0..1 circular disk facing -Z",
            "exclusive_slot": "VRV_Mat_AcousticGrille",
        },
        "color_slots": {
            "color_a": "VRV_Mat_EmissiveCyan",
            "color_b": "VRV_Mat_EmissiveMagenta",
        },
        "material_slots": list(b.material_names),
    }
    return b, mount


def build_brand_venue_console():
    """
    26. VRV_Brand_VenueConsole.fbx (~1,100-1,500 tris)
    Compact sculpted Event Branding & Venue Theme Control Podium:
    - Floor-grounded min_y == 0.000, exact 0.940m W x 1.280m H x 0.580m D, facing -Z
    - Weighted chamfered VRV_Mat_AnodizedDark base plinth
    - VRV_Mat_WalnutWood & VRV_Mat_BrushedTitanium upright pedestal spine + VRV_Mat_SatinBrass corner inlays
    - Front 0.560m x 0.240m Logo/Ticker Trim Fascia (VRV_Mat_DarkGlass EXCLUSIVE slot, planar UV 0..1)
    - Dual neon status strips (VRV_Mat_EmissiveCyan + VRV_Mat_EmissiveMagenta)
    - Ergonomic 22-deg angled upper UI bezel (VRV_Mat_AnodizedDark + MatteChassis backing)
    """
    b = UnityMeshBuilder("VRV_Brand_VenueConsole")

    # 1. Weighted chamfered AnodizedDark base plinth (exact 0.940m W x 0.084m H x 0.580m D, min_y == 0.000!)
    b.add_beveled_box(
        center=(0.0, 0.042, 0.0), size=(0.940, 0.084, 0.580),
        mat="VRV_Mat_AnodizedDark", bevel=0.012, segments=2,
    )
    # BrushedTitanium plinth step collar
    b.add_beveled_box(
        center=(0.0, 0.092, 0.0), size=(0.820, 0.018, 0.460),
        mat="VRV_Mat_BrushedTitanium", bevel=0.004, segments=1,
    )

    # 2. Sculpted WalnutWood upright side cheeks sweeping gracefully upward & back (Y = 0.098 .. 1.020)
    cheek_profile = [
        (-0.195, 0.098),
        (0.195, 0.098),
        (0.165, 1.010),
        (-0.155, 0.985),
        (-0.205, 0.520),
    ]
    for sx in (-1.0, 1.0):
        b.add_prism_extrude(
            cheek_profile, depth=0.064, center=(sx * 0.320, 0.0, 0.0),
            mat="VRV_Mat_WalnutWood", axis="X", bevel=0.008, segments=2,
        )
        # SatinBrass vertical corner inlay strips on front & rear edges of walnut cheeks
        b.add_beveled_box(
            center=(sx * 0.354, 0.545, -0.172), size=(0.012, 0.850, 0.014),
            mat="VRV_Mat_SatinBrass", bevel=0.002, segments=1,
        )
        b.add_beveled_box(
            center=(sx * 0.354, 0.545, 0.165), size=(0.012, 0.850, 0.014),
            mat="VRV_Mat_SatinBrass", bevel=0.002, segments=1,
        )

    # 3. BrushedTitanium central upright pedestal spine (between walnut cheeks)
    b.add_beveled_box(
        center=(0.0, 0.545, 0.005), size=(0.576, 0.890, 0.310),
        mat="VRV_Mat_BrushedTitanium", bevel=0.008, segments=1,
    )
    # Rear AnodizedDark ventilated service access panel (+Z) with horizontal louver ribs
    b.add_beveled_box(
        center=(0.0, 0.520, 0.162), size=(0.440, 0.720, 0.016),
        mat="VRV_Mat_AnodizedDark", bevel=0.004, segments=1,
    )
    for ry in (0.280, 0.340, 0.400):
        b.add_beveled_box(
            center=(0.0, ry, 0.172), size=(0.320, 0.014, 0.008),
            mat="VRV_Mat_BrushedTitanium", bevel=0.0, segments=0,
        )

    # SatinBrass horizontal collar trim bar below upper angled console head
    b.add_beveled_box(
        center=(0.0, 0.992, -0.010), size=(0.740, 0.018, 0.350),
        mat="VRV_Mat_SatinBrass", bevel=0.003, segments=1,
    )

    # 4. Lower front apron recessed MatteChassis bay + 3 WalnutWood vertical acoustic slats
    b.add_beveled_box(
        center=(0.0, 0.345, -0.154), size=(0.556, 0.440, 0.016),
        mat="VRV_Mat_MatteChassis", bevel=0.002, segments=1,
    )
    for wx in (-0.160, 0.0, 0.160):
        b.add_beveled_box(
            center=(wx, 0.345, -0.166), size=(0.044, 0.410, 0.016),
            mat="VRV_Mat_WalnutWood", bevel=0.003, segments=1,
        )

    # 5. Front 0.560m x 0.240m Logo / Ticker Trim Fascia (VRV_Mat_DarkGlass EXCLUSIVE, planar UV 0..1!)
    b.add_hollow_frame(
        inner_w=0.560, inner_h=0.240, border_w=0.026, border_h=0.024, depth=0.026,
        center=(0.0, 0.740, -0.168), mat="VRV_Mat_BrushedTitanium",
        bevel=0.004, segments=1, front_inset_w=0.005, front_inset_h=0.005,
    )
    b.add_planar_uv_slab(
        center=(0.0, 0.740, -0.162), size=(0.560, 0.240, 0.012),
        mat="VRV_Mat_DarkGlass", uv_face="-Z", sub_u=2, sub_v=1,
    )

    # 6. Dual neon status strips (ColorA = EmissiveCyan, ColorB = EmissiveMagenta)
    # Left & right vertical status light blades + fascia accent bars + front plinth underglow
    for sx in (-1.0, 1.0):
        b.add_beveled_box(
            center=(sx * 0.298, 0.545, -0.172), size=(0.009, 0.760, 0.010),
            mat="VRV_Mat_EmissiveCyan", bevel=0.0, segments=0,
        )
        b.add_beveled_box(
            center=(sx * 0.282, 0.345, -0.166), size=(0.007, 0.380, 0.008),
            mat="VRV_Mat_EmissiveMagenta", bevel=0.0, segments=0,
        )
    b.add_beveled_box(
        center=(0.0, 0.876, -0.178), size=(0.560, 0.009, 0.010),
        mat="VRV_Mat_EmissiveCyan", bevel=0.0, segments=0,
    )
    b.add_beveled_box(
        center=(0.0, 0.604, -0.178), size=(0.560, 0.009, 0.010),
        mat="VRV_Mat_EmissiveMagenta", bevel=0.0, segments=0,
    )
    b.add_beveled_box(
        center=(0.0, 0.036, -0.282), size=(0.720, 0.010, 0.012),
        mat="VRV_Mat_EmissiveCyan", bevel=0.0, segments=0,
    )

    # 7. Ergonomic 22-deg angled upper UI bezel (VRV_Mat_AnodizedDark, top crest exact Y = 1.280m!)
    tilt_deg = 22.0
    tilt_rad = math.radians(tilt_deg)
    # Outer bezel height = 0.410m, depth = 0.044m -> max rotated dy = 0.205*cos(22) + 0.022*sin(22) = 0.1983m
    # With bevel=0.006 (~0.0018m corner trim), center Y = 1.0835m yields top crest exact 1.2800m!
    ui_center = (0.0, 1.0835, -0.024)
    b.add_hollow_frame(
        inner_w=0.740, inner_h=0.330, border_w=0.048, border_h=0.040, depth=0.044,
        center=ui_center, mat="VRV_Mat_AnodizedDark",
        bevel=0.006, segments=2, rot=(tilt_deg, 0.0, 0.0),
        front_inset_w=0.008, front_inset_h=0.008,
    )
    # Recessed MatteChassis UI backing plate inside 22-deg bezel (NOT DarkGlass!)
    b.add_beveled_box(
        center=(0.0, 1.0835 + 0.006 * math.sin(tilt_rad), -0.024 + 0.006 * math.cos(tilt_rad)),
        size=(0.748, 0.338, 0.022),
        mat="VRV_Mat_MatteChassis", bevel=0.003, segments=1, rot=(tilt_deg, 0.0, 0.0),
    )
    # Rear BrushedTitanium angled UI cowl shell
    b.add_beveled_box(
        center=(0.0, 1.074, 0.004), size=(0.720, 0.310, 0.036),
        mat="VRV_Mat_BrushedTitanium", bevel=0.006, segments=1, rot=(tilt_deg, 0.0, 0.0),
    )
    # SatinBrass lower stylus / wrist-rest lip along bottom edge of UI bezel
    b.add_beveled_box(
        center=(0.0, 1.0835 - 0.186 * math.cos(tilt_rad) - 0.018 * math.sin(tilt_rad),
                -0.024 - 0.186 * math.sin(tilt_rad) - 0.018 * math.cos(tilt_rad)),
        size=(0.760, 0.022, 0.026),
        mat="VRV_Mat_SatinBrass", bevel=0.003, segments=1, rot=(tilt_deg, 0.0, 0.0),
    )

    normal_22 = (0.0, math.sin(tilt_rad), -math.cos(tilt_rad))
    mount = {
        "pivot": "Floor-grounded at bottom center (X=0, Y=0, Z=0); min_y == 0.000, facing -Z",
        "size_m": [0.940, 1.280, 0.580],
        "fascia_display_face": {
            "size_m": [0.560, 0.240],
            "center_local": [0.0, 0.740, -0.168],
            "uv_mapping": "Exact planar u=0..1, v=0..1 facing -Z",
            "exclusive_slot": "VRV_Mat_DarkGlass",
        },
        "ui_canvas_mount": {
            "localPosition": [
                round(ui_center[0] + normal_22[0] * 0.016, 4),
                round(ui_center[1] + normal_22[1] * 0.016, 4),
                round(ui_center[2] + normal_22[2] * 0.016, 4),
            ],
            "localRotation": [22.0, 0.0, 0.0],
            "clear_aperture": [0.740, 0.330],
            "normal": [round(c, 4) for c in normal_22],
        },
        "color_slots": {
            "color_a": "VRV_Mat_EmissiveCyan",
            "color_b": "VRV_Mat_EmissiveMagenta",
        },
        "material_slots": list(b.material_names),
    }
    return b, mount


MODEL_REGISTRY = [
    ("VRV_ModernGlass_Frame", build_modern_glass_frame, 1.0),
    ("VRV_ModernGlass_Soundbar", build_modern_glass_soundbar, 1.0),
    ("VRV_ModernGlass_Pedestal", build_modern_glass_pedestal, 1.0),
    ("VRV_Cinema_Frame21x9", build_cinema_frame_21x9, 1.0),
    ("VRV_Cinema_Podium", build_cinema_podium, 1.0),
    ("VRV_StudioSpeakerTower", build_studio_speaker_tower, 1.0),
    ("VRV_Club_TrussStage", build_club_truss_stage, 0.5),
    ("VRV_Club_DJBooth", build_club_dj_booth, 1.0),
    ("VRV_Club_SubStack", build_club_sub_stack, 1.0),
    ("VRV_WallTV_Frame", build_wall_tv_frame, 1.0),
    ("VRV_WallControlDock", build_wall_control_dock, 1.0),
    ("VRV_PortableTablet_Body", build_portable_tablet_body, 2.0),
    ("VRV_PortableTablet_Dock", build_portable_tablet_dock, 2.0),
    ("VRV_SecondaryMonitor", build_secondary_monitor, 1.0),
    ("VRV_TabletopQrStand", build_tabletop_qr_stand, 2.0),
    # v2.5.0 Club & Disco Lightshow Hardware Models (8 new sculpted PBR fixtures)
    ("VRV_Light_MovingHead_Base", build_light_moving_head_base, 2.0),
    ("VRV_Light_MovingHead_Yoke", build_light_moving_head_yoke, 2.0),
    ("VRV_Light_MovingHead_Head", build_light_moving_head_head, 2.0),
    ("VRV_Light_VolumetricCone", build_light_volumetric_cone, 1.0),
    ("VRV_Light_LaserArray_Bar", build_light_laser_array_bar, 1.0),
    ("VRV_Light_LedStrobeBar", build_light_led_strobe_bar, 1.0),
    ("VRV_Light_Dancefloor_Tile", build_light_dancefloor_tile, 0.5),
    ("VRV_Light_TrussBridge_6m", build_light_truss_bridge_6m, 0.5),
    # v2.6.0 Live Room Branding Atlas & Venue Theme Hardware Models (3 sculpted PBR models)
    ("VRV_Brand_WallSign", build_brand_wall_sign, 1.0),
    ("VRV_Brand_StageBanner", build_brand_stage_banner, 1.0),
    ("VRV_Brand_VenueConsole", build_brand_venue_console, 1.0),
]


# ==============================================================================
# Blender Material Builder, Export, Re-Import Audit & Studio Contact Sheet
# ==============================================================================
def create_materials() -> dict:
    """Create all 9 standardized Principled BSDF materials in Blender."""
    mats = {}
    for name, spec in MATERIAL_SPECS.items():
        mat = bpy.data.materials.new(name=name)
        if bpy.app.version < (5, 0, 0):
            mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get("Principled BSDF") if mat.node_tree else None
        if bsdf is not None:
            bsdf.inputs["Base Color"].default_value = spec["base_color"]
            bsdf.inputs["Metallic"].default_value = spec["metallic"]
            bsdf.inputs["Roughness"].default_value = spec["roughness"]
            if spec["emission"] is not None:
                if "Emission Color" in bsdf.inputs:
                    bsdf.inputs["Emission Color"].default_value = spec["emission"]
                if "Emission Strength" in bsdf.inputs:
                    bsdf.inputs["Emission Strength"].default_value = spec["emission_strength"]
        mats[name] = mat
    return mats


def export_single_fbx(obj, fbx_path: Path):
    """Export one object using exact Unity-verified FBX settings."""
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path),
        use_selection=True,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Z",
        axis_up="Y",
        bake_space_transform=True,
        mesh_smooth_type="FACE",
        use_mesh_modifiers=True,
        add_leaf_bones=False,
        bake_anim=False,
    )


def audit_reimported_fbx(fbx_path: Path) -> dict:
    """Re-import exported FBX into clean scene and verify exact Unity bbox, tris, manifold, ngons, materials."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(fbx_path))

    mesh_objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    if len(mesh_objs) != 1:
        raise RuntimeError(f"[{fbx_path.name}] Expected 1 mesh object on reimport, found {len(mesh_objs)}")

    o = mesh_objs[0]
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bm.transform(o.matrix_world)

    non_manifold = sum(1 for e in bm.edges if not e.is_manifold)
    ngons = sum(1 for f in bm.faces if len(f.verts) > 4)
    tris = sum(len(f.verts) - 2 for f in bm.faces)
    uv_count = len(o.data.uv_layers)

    uxs, uys, uzs = [], [], []
    for v in bm.verts:
        u = b2u(v.co)
        uxs.append(u.x)
        uys.append(u.y)
        uzs.append(u.z)

    uv_slot_bounds = {}
    uv_layer = bm.loops.layers.uv.active
    if uv_layer is not None:
        mat_list = [m.name.split(".")[0] if m else "" for m in o.data.materials]
        for f in bm.faces:
            if 0 <= f.material_index < len(mat_list):
                mname = mat_list[f.material_index]
                us = [l[uv_layer].uv[0] for l in f.loops]
                vs = [l[uv_layer].uv[1] for l in f.loops]
                if mname not in uv_slot_bounds:
                    uv_slot_bounds[mname] = [min(us), max(us), min(vs), max(vs)]
                else:
                    b0 = uv_slot_bounds[mname]
                    b0[0] = min(b0[0], min(us))
                    b0[1] = max(b0[1], max(us))
                    b0[2] = min(b0[2], min(vs))
                    b0[3] = max(b0[3], max(vs))
        for k, v in uv_slot_bounds.items():
            uv_slot_bounds[k] = [round(x, 4) for x in v]
    bm.free()

    # Also verify raw FBX binary has zero Lcl Rotation & matches Unity (-x, y, z) bbox!
    from io_scene_fbx import parse_fbx
    root_elem, _ = parse_fbx.parse(str(fbx_path))
    raw_ux, raw_uy, raw_uz = [], [], []
    has_lcl_rot = False
    for elem in root_elem.elems:
        if elem.id == b"Objects":
            for sub in elem.elems:
                if sub.id == b"Model":
                    for p70 in sub.elems:
                        if p70.id == b"Properties70":
                            for p in p70.elems:
                                if p.props and p.props[0] == b"Lcl Rotation":
                                    if any(abs(val) > 1e-4 for val in p.props[4:]):
                                        has_lcl_rot = True
                if sub.id == b"Geometry":
                    for g in sub.elems:
                        if g.id == b"Vertices":
                            vs = list(g.props[0])
                            for i in range(0, len(vs), 3):
                                raw_ux.append(-vs[i])
                                raw_uy.append(vs[i + 1])
                                raw_uz.append(vs[i + 2])

    min_u = [round(min(uxs), 4), round(min(uys), 4), round(min(uzs), 4)]
    max_u = [round(max(uxs), 4), round(max(uys), 4), round(max(uzs), 4)]
    size_u = [round(max_u[i] - min_u[i], 4) for i in range(3)]

    raw_min = [round(min(raw_ux), 4), round(min(raw_uy), 4), round(min(raw_uz), 4)]
    raw_max = [round(max(raw_ux), 4), round(max(raw_uy), 4), round(max(raw_uz), 4)]
    if any(abs(min_u[i] - raw_min[i]) > 0.002 or abs(max_u[i] - raw_max[i]) > 0.002 for i in range(3)):
        raise RuntimeError(f"[{fbx_path.name}] Raw FBX vs reimport Unity bbox mismatch: {raw_min}..{raw_max} vs {min_u}..{max_u}")
    if has_lcl_rot:
        raise RuntimeError(f"[{fbx_path.name}] Unexpected non-zero Lcl Rotation in FBX!")

    return {
        "file_bytes": fbx_path.stat().st_size,
        "tris": tris,
        "non_manifold_edges": non_manifold,
        "ngons": ngons,
        "uv_layers": uv_count,
        "materials": [m.name for m in o.data.materials if m is not None],
        "uv_slot_bounds": uv_slot_bounds,
        "unity_bbox_min": min_u,
        "unity_bbox_max": max_u,
        "unity_size": size_u,
    }


def render_studio_contact_sheet(out_dir: Path, sheet_path: Path):
    """
    Render a high-clarity 6-panel Blender Studio Contact Sheet PNG showing all 15 sculpted
    models assembled into 6 cohesive studio showcase vignettes (Cinema, Club, ModernGlass,
    WallTV + Dock, PortableTablet + Dock, SecondaryMonitor + QRStand).
    """
    import tempfile

    panel_specs = [
        {
            "title": "ModernGlass",
            "items": [
                ("VRV_ModernGlass_Frame", (0.0, 2.35, 0.55), (0, 0, 0)),
                ("VRV_ModernGlass_Soundbar", (0.0, 1.12, 0.50), (0, 0, 0)),
                ("VRV_ModernGlass_Pedestal", (0.0, 0.0, -0.85), (0, 0, 0)),
            ],
            "cam_u": (-2.85, 2.05, -5.65),
            "target_u": (0.0, 1.68, 0.05),
            "lens": 34.0,
        },
        {
            "title": "CinemaConsole",
            "items": [
                ("VRV_Cinema_Frame21x9", (0.0, 2.55, 0.95), (0, 0, 0)),
                ("VRV_StudioSpeakerTower", (-3.55, 0.0, 0.60), (0, 10, 0)),
                ("VRV_StudioSpeakerTower", (3.55, 0.0, 0.60), (0, -10, 0)),
                ("VRV_Cinema_Podium", (0.0, 0.0, -1.25), (0, 0, 0)),
            ],
            "cam_u": (-4.10, 2.40, -7.85),
            "target_u": (0.0, 1.85, 0.25),
            "lens": 32.0,
        },
        {
            "title": "ClubDJDeck",
            "items": [
                ("VRV_Club_TrussStage", (0.0, 0.0, 1.15), (0, 0, 0)),
                ("VRV_Club_DJBooth", (0.0, 0.0, -1.10), (0, 0, 0)),
                ("VRV_Club_SubStack", (-2.65, 0.0, -0.55), (0, 14, 0)),
                ("VRV_Club_SubStack", (2.65, 0.0, -0.55), (0, -14, 0)),
            ],
            "cam_u": (-4.15, 2.65, -8.10),
            "target_u": (0.0, 2.20, 0.25),
            "lens": 32.0,
        },
        {
            "title": "WallMountTV",
            "items": [
                ("VRV_WallTV_Frame", (0.0, 1.92, 0.0), (0, 0, 0)),
                ("VRV_WallControlDock", (0.0, 0.62, 0.0), (0, 0, 0)),
            ],
            "cam_u": (-2.45, 1.48, -3.55),
            "target_u": (0.0, 1.38, -0.05),
            "lens": 34.0,
        },
        {
            "title": "PortableTablet_Dock",
            "items": [
                ("VRV_PortableTablet_Dock", (-0.19, 0.0, 0.0), (0, -16, 0)),
                (
                    "VRV_PortableTablet_Body",
                    (
                        -0.19 + (-0.0056) * math.sin(math.radians(-16)),
                        0.1486,
                        (-0.0056) * math.cos(math.radians(-16)),
                    ),
                    (18, -16, 0),
                ),
                ("VRV_PortableTablet_Body", (0.24, 0.145, 0.01), (10, 162, 0)),  # Rear grip & brass contacts view!
            ],
            "cam_u": (-0.30, 0.26, -0.88),
            "target_u": (0.02, 0.145, 0.0),
            "lens": 42.0,
        },
        {
            "title": "SecondaryMonitor_QR_SpeakerClose",
            "items": [
                ("VRV_SecondaryMonitor", (-0.56, 0.0, 0.15), (0, 12, 0)),
                ("VRV_TabletopQrStand", (0.52, 0.0, -0.35), (0, -18, 0)),
                ("VRV_StudioSpeakerTower", (1.06, 0.0, 0.25), (0, -20, 0)),
            ],
            "cam_u": (-1.20, 1.08, -3.45),
            "target_u": (0.20, 0.92, 0.05),
            "lens": 36.0,
        },
    ]

    pw, ph = 640, 400
    tmp_dir = Path(tempfile.mkdtemp(prefix="vrv_sheet_"))
    panel_files = []

    for idx, spec in enumerate(panel_specs):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene = bpy.context.scene
        scene.render.engine = "BLENDER_EEVEE"
        if hasattr(scene, "eevee") and hasattr(scene.eevee, "taa_render_samples"):
            scene.eevee.taa_render_samples = 64
        scene.render.resolution_x = pw
        scene.render.resolution_y = ph
        scene.render.resolution_percentage = 100
        scene.render.image_settings.file_format = "PNG"

        # Clean dark studio world lighting
        world = bpy.data.worlds.new("StudioWorld")
        scene.world = world
        if bpy.app.version < (5, 0, 0):
            world.use_nodes = True
        bg = world.node_tree.nodes.get("Background") if world.node_tree else None
        if bg:
            bg.inputs["Color"].default_value = (0.045, 0.055, 0.075, 1.0)
            bg.inputs["Strength"].default_value = 0.85

        mats = create_materials()

        # Subtle studio floor cyclorama plane at Unity Y = 0
        bpy.ops.mesh.primitive_plane_add(size=24.0, location=(0.0, 0.0, -0.002))
        floor = bpy.context.active_object
        floor_mat = bpy.data.materials.new("StudioFloor")
        if bpy.app.version < (5, 0, 0):
            floor_mat.use_nodes = True
        fb = floor_mat.node_tree.nodes.get("Principled BSDF") if floor_mat.node_tree else None
        if fb:
            fb.inputs["Base Color"].default_value = (0.075, 0.085, 0.105, 1.0)
            fb.inputs["Roughness"].default_value = 0.55
            fb.inputs["Metallic"].default_value = 0.1
        floor.data.materials.append(floor_mat)

        # Add a studio back wall for WallMountTV panel at Unity Z = 0.002 -> Blender Y = -0.002
        if spec["title"] == "WallMountTV":
            bpy.ops.mesh.primitive_plane_add(size=10.0, location=(0.0, -0.004, 2.0), rotation=(math.pi * 0.5, 0.0, 0.0))
            wall = bpy.context.active_object
            wall_mat = bpy.data.materials.new("StudioWall")
            if bpy.app.version < (5, 0, 0):
                wall_mat.use_nodes = True
            wb = wall_mat.node_tree.nodes.get("Principled BSDF") if wall_mat.node_tree else None
            if wb:
                wb.inputs["Base Color"].default_value = (0.14, 0.155, 0.185, 1.0)
                wb.inputs["Roughness"].default_value = 0.72
            wall.data.materials.append(wall_mat)

        # Import each FBX and place at exact Unity position/rotation!
        for model_name, pos_u, rot_u in spec["items"]:
            fbx_p = out_dir / f"{model_name}.fbx"
            before = set(bpy.context.scene.objects)
            bpy.ops.import_scene.fbx(filepath=str(fbx_p))
            added = [o for o in bpy.context.scene.objects if o not in before]
            for o in added:
                # Replace imported flat FBX materials with rich Principled BSDF studio preview materials
                for sl_idx, m in enumerate(o.data.materials):
                    if m is not None:
                        base_n = m.name.split(".")[0]
                        if base_n in mats:
                            o.data.materials[sl_idx] = mats[base_n]
                # Create a clean parent Empty at Unity pos/rot converted to Blender so imported +90X stays intact
                parent = bpy.data.objects.new(f"Holder_{model_name}", None)
                bpy.context.collection.objects.link(parent)
                parent.location = u2b(*pos_u)
                # Convert Unity Euler (rx, ry, rz) to Blender rotation (order ZXY -> yaw around Z then pitch around local X):
                # Unity +rx tilts -Z front upward toward +Y -> in Blender tilts +Y front upward toward +Z => +rx around Blender +X!
                # Unity +ry turns CW from top (+Y) -> in Blender CW from +Z => -ry around Blender +Z!
                parent.rotation_mode = "XYZ"
                parent.rotation_euler = (math.radians(rot_u[0]), 0.0, -math.radians(rot_u[1]))
                o.parent = parent

        # 3-Point Studio Lighting (Key, Fill, Rim)
        def add_area_light(name, pos_u, target_u, energy, size, color):
            ldata = bpy.data.lights.new(name=name, type="AREA")
            ldata.energy = energy
            ldata.size = size
            ldata.color = color
            lobj = bpy.data.objects.new(name=name, object_data=ldata)
            bpy.context.collection.objects.link(lobj)
            lobj.location = u2b(*pos_u)
            direction = u2b(*target_u) - lobj.location
            lobj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()

        cam_dist = (Vector(spec["cam_u"]) - Vector(spec["target_u"])).length
        e_scale = max(0.35, (cam_dist / 3.5) ** 2)
        add_area_light("KeyLight", (-cam_dist * 0.9, cam_dist * 1.1, -cam_dist * 0.8), spec["target_u"], 850 * e_scale, cam_dist * 0.65, (1.0, 0.97, 0.93))
        add_area_light("FillLight", (cam_dist * 1.1, cam_dist * 0.7, -cam_dist * 0.9), spec["target_u"], 420 * e_scale, cam_dist * 0.9, (0.78, 0.88, 1.0))
        add_area_light("RimLight", (0.0, cam_dist * 1.2, cam_dist * 0.85), spec["target_u"], 600 * e_scale, cam_dist * 0.7, (0.85, 0.95, 1.0))

        # Camera
        cdata = bpy.data.cameras.new("StudioCam")
        cdata.lens = spec["lens"]
        cdata.clip_start = 0.02
        cdata.clip_end = 100.0
        cobj = bpy.data.objects.new("StudioCam", cdata)
        bpy.context.collection.objects.link(cobj)
        cobj.location = u2b(*spec["cam_u"])
        cdir = u2b(*spec["target_u"]) - cobj.location
        cobj.rotation_euler = cdir.to_track_quat("-Z", "Y").to_euler()
        scene.camera = cobj

        panel_png = tmp_dir / f"panel_{idx}_{spec['title']}.png"
        scene.render.filepath = str(panel_png)
        bpy.ops.render.render(write_still=True)
        panel_files.append(panel_png)

    # Composite 6 panels into a crisp 3x2 studio contact sheet PNG using Blender's Image API (zero Pillow dependency!)
    cols, rows = 3, 2
    gap = 12
    total_w = cols * pw + (cols + 1) * gap
    total_h = rows * ph + (rows + 1) * gap

    sheet_img = bpy.data.images.new("ContactSheet", width=total_w, height=total_h, alpha=False)
    # Dark slate background
    bg_pixel = [0.055, 0.068, 0.090, 1.0]
    buf = bg_pixel * (total_w * total_h)

    for idx, pfile in enumerate(panel_files):
        img = bpy.data.images.load(str(pfile))
        src = list(img.pixels)
        col = idx % cols
        row = idx // cols  # 0 = top row, 1 = bottom row
        # Blender image pixels start at bottom-left (y=0 bottom)
        dest_x0 = gap + col * (pw + gap)
        dest_y0 = gap + (rows - 1 - row) * (ph + gap)
        for y in range(ph):
            src_row_start = y * pw * 4
            dst_row_start = ((dest_y0 + y) * total_w + dest_x0) * 4
            buf[dst_row_start:dst_row_start + pw * 4] = src[src_row_start:src_row_start + pw * 4]
        bpy.data.images.remove(img)

    sheet_img.pixels.foreach_set(buf)
    sheet_path.parent.mkdir(parents=True, exist_ok=True)
    sheet_img.filepath_raw = str(sheet_path)
    sheet_img.file_format = "PNG"
    sheet_img.save()

    # Clean up temp panels
    for pfile in panel_files:
        try:
            pfile.unlink()
        except OSError:
            pass
    try:
        tmp_dir.rmdir()
    except OSError:
        pass


def _make_volumetric_beam_preview_mat(name: str, rgb: tuple):
    """Create a procedural UV + Fresnel translucent volumetric beam shader for studio contact sheet."""
    mat = bpy.data.materials.new(name=name)
    if bpy.app.version < (5, 0, 0):
        mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    mix = nt.nodes.new("ShaderNodeMixShader")
    transp = nt.nodes.new("ShaderNodeBsdfTransparent")
    emit = nt.nodes.new("ShaderNodeEmission")
    emit.inputs["Color"].default_value = (rgb[0], rgb[1], rgb[2], 1.0)
    emit.inputs["Strength"].default_value = 4.5

    # UV v = 0 (apex) to 1 (far tip) axial falloff
    uv_node = nt.nodes.new("ShaderNodeUVMap")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(uv_node.outputs["UV"], sep.inputs["Vector"])

    # Soft apex ramp: smoothstep 0.0 -> 0.04
    ramp_near = nt.nodes.new("ShaderNodeMapRange")
    ramp_near.inputs["From Min"].default_value = 0.0
    ramp_near.inputs["From Max"].default_value = 0.04
    ramp_near.inputs["To Min"].default_value = 0.0
    ramp_near.inputs["To Max"].default_value = 1.0
    ramp_near.clamp = True
    nt.links.new(sep.outputs["Y"], ramp_near.inputs["Value"])

    # Soft far fade: 0.10 -> 0.85 fades cleanly to 0
    ramp_far = nt.nodes.new("ShaderNodeMapRange")
    ramp_far.inputs["From Min"].default_value = 0.08
    ramp_far.inputs["From Max"].default_value = 0.82
    ramp_far.inputs["To Min"].default_value = 1.0
    ramp_far.inputs["To Max"].default_value = 0.0
    ramp_far.clamp = True
    nt.links.new(sep.outputs["Y"], ramp_far.inputs["Value"])

    # Facing Fresnel edge softness
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.35
    inv_f = nt.nodes.new("ShaderNodeMath")
    inv_f.operation = "SUBTRACT"
    inv_f.inputs[0].default_value = 1.0
    nt.links.new(lw.outputs["Facing"], inv_f.inputs[1])

    pow_f = nt.nodes.new("ShaderNodeMath")
    pow_f.operation = "POWER"
    pow_f.inputs[1].default_value = 1.8
    nt.links.new(inv_f.outputs["Value"], pow_f.inputs[0])

    mul1 = nt.nodes.new("ShaderNodeMath")
    mul1.operation = "MULTIPLY"
    nt.links.new(ramp_near.outputs["Result"], mul1.inputs[0])
    nt.links.new(ramp_far.outputs["Result"], mul1.inputs[1])

    mul2 = nt.nodes.new("ShaderNodeMath")
    mul2.operation = "MULTIPLY"
    nt.links.new(mul1.outputs["Value"], mul2.inputs[0])
    nt.links.new(pow_f.outputs["Value"], mul2.inputs[1])

    mul_alpha = nt.nodes.new("ShaderNodeMath")
    mul_alpha.operation = "MULTIPLY"
    mul_alpha.inputs[1].default_value = 0.42
    nt.links.new(mul2.outputs["Value"], mul_alpha.inputs[0])

    nt.links.new(mul_alpha.outputs["Value"], mix.inputs["Fac"])
    nt.links.new(transp.outputs["BSDF"], mix.inputs[1])
    nt.links.new(emit.outputs["Emission"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    # Use smooth blended transparency in Blender 4.2+/5.3 EEVEE (zero dither grain!)
    if hasattr(mat, "surface_render_method"):
        mat.surface_render_method = "BLENDED"
    if hasattr(mat, "use_backface_culling"):
        mat.use_backface_culling = False
    return mat


def _make_led_pixel_bar_preview_mat():
    """Procedural 16-cell Cyan-to-Magenta UV verification material for LedStrobeBar contact sheet."""
    mat = bpy.data.materials.new(name="Preview_LedPixelBar")
    if bpy.app.version < (5, 0, 0):
        mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    uv_node = nt.nodes.new("ShaderNodeUVMap")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(uv_node.outputs["UV"], sep.inputs["Vector"])

    # Quantize u * 16 to verify exact 1:1 alignment with the 16 physical beveled dividers!
    mul16 = nt.nodes.new("ShaderNodeMath")
    mul16.operation = "MULTIPLY"
    mul16.inputs[1].default_value = 16.0
    nt.links.new(sep.outputs["X"], mul16.inputs[0])

    flr = nt.nodes.new("ShaderNodeMath")
    flr.operation = "FLOOR"
    nt.links.new(mul16.outputs["Value"], flr.inputs[0])

    div16 = nt.nodes.new("ShaderNodeMath")
    div16.operation = "DIVIDE"
    div16.inputs[1].default_value = 15.0
    nt.links.new(flr.outputs["Value"], div16.inputs[0])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.04, 0.88, 1.0, 1.0)
    e_mid = ramp.color_ramp.elements.new(0.5)
    e_mid.color = (0.45, 0.25, 1.0, 1.0)
    ramp.color_ramp.elements[2].position = 1.0
    ramp.color_ramp.elements[2].color = (1.0, 0.12, 0.68, 1.0)
    nt.links.new(div16.outputs["Value"], ramp.inputs["Fac"])

    bsdf.inputs["Roughness"].default_value = 0.12
    bsdf.inputs["Metallic"].default_value = 0.05
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    if "Emission Color" in bsdf.inputs:
        nt.links.new(ramp.outputs["Color"], bsdf.inputs["Emission Color"])
    if "Emission Strength" in bsdf.inputs:
        bsdf.inputs["Emission Strength"].default_value = 3.8
    return mat


def _make_dancefloor_preview_mat():
    """Procedural 8x8 reflective LED glass grid preview material verifying planar UV 0..1 on Dancefloor."""
    mat = bpy.data.materials.new(name="Preview_DancefloorDeck")
    if bpy.app.version < (5, 0, 0):
        mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    uv_node = nt.nodes.new("ShaderNodeUVMap")

    # 8x8 tile checker/brick grid directly in UV space [0, 1] x [0, 1]
    brick = nt.nodes.new("ShaderNodeTexBrick")
    brick.offset = 0.0
    brick.inputs["Scale"].default_value = 8.0
    brick.inputs["Brick Width"].default_value = 1.0
    brick.inputs["Row Height"].default_value = 1.0
    brick.inputs["Mortar Size"].default_value = 0.06
    brick.inputs["Mortar Smooth"].default_value = 0.04
    brick.inputs["Color1"].default_value = (0.04, 0.72, 0.92, 1.0)
    brick.inputs["Color2"].default_value = (0.88, 0.12, 0.62, 1.0)
    brick.inputs["Mortar"].default_value = (0.015, 0.018, 0.025, 1.0)
    nt.links.new(uv_node.outputs["UV"], brick.inputs["Vector"])

    # Radial distance from deck center (0.5, 0.5) for kickwave glow ring
    sub_c = nt.nodes.new("ShaderNodeVectorMath")
    sub_c.operation = "SUBTRACT"
    sub_c.inputs[1].default_value = (0.5, 0.5, 0.0)
    nt.links.new(uv_node.outputs["UV"], sub_c.inputs[0])

    vlen = nt.nodes.new("ShaderNodeVectorMath")
    vlen.operation = "LENGTH"
    nt.links.new(sub_c.outputs["Vector"], vlen.inputs[0])

    ring_ramp = nt.nodes.new("ShaderNodeValToRGB")
    ring_ramp.color_ramp.elements[0].position = 0.0
    ring_ramp.color_ramp.elements[0].color = (0.85, 0.85, 0.85, 1.0)
    e1 = ring_ramp.color_ramp.elements.new(0.28)
    e1.color = (0.28, 0.28, 0.28, 1.0)
    e2 = ring_ramp.color_ramp.elements.new(0.38)
    e2.color = (1.0, 1.0, 1.0, 1.0)
    ring_ramp.color_ramp.elements[3].position = 0.52
    ring_ramp.color_ramp.elements[3].color = (0.22, 0.22, 0.22, 1.0)
    nt.links.new(vlen.outputs["Value"], ring_ramp.inputs["Fac"])

    # Multiply tile color by radial pulse & zero out mortar emission
    inv_mortar = nt.nodes.new("ShaderNodeMath")
    inv_mortar.operation = "SUBTRACT"
    inv_mortar.inputs[0].default_value = 1.0
    nt.links.new(brick.outputs["Fac"], inv_mortar.inputs[1])

    mul_em = nt.nodes.new("ShaderNodeMath")
    mul_em.operation = "MULTIPLY"
    nt.links.new(ring_ramp.outputs["Color"], mul_em.inputs[0])
    nt.links.new(inv_mortar.outputs["Value"], mul_em.inputs[1])

    mul_str = nt.nodes.new("ShaderNodeMath")
    mul_str.operation = "MULTIPLY"
    mul_str.inputs[1].default_value = 2.6
    nt.links.new(mul_em.outputs["Value"], mul_str.inputs[0])

    bsdf.inputs["Base Color"].default_value = (0.025, 0.032, 0.048, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.15
    bsdf.inputs["Roughness"].default_value = 0.08
    if "Emission Color" in bsdf.inputs:
        nt.links.new(brick.outputs["Color"], bsdf.inputs["Emission Color"])
    if "Emission Strength" in bsdf.inputs:
        nt.links.new(mul_str.outputs["Value"], bsdf.inputs["Emission Strength"])
    return mat


def render_lightshow_contact_sheet(out_dir: Path, sheet_path: Path):
    """
    Render a crisp 2048x1152 (3x2) Blender 5.3 Studio Contact Sheet PNG showcasing all 8
    v2.5.0 club lightshow hardware models with studio 3-point lighting, exact Unity kinematic
    assemblies, and procedural UV-verification preview shaders on beam/pixel-bar/dancefloor.
    """
    import tempfile

    pw, ph = 664, 552
    tmp_dir = Path(tempfile.mkdtemp(prefix="vrv_lightsheet_"))
    panel_files = []

    def spawn_fbx(model_name, local_pos_u, local_rot_u=(0.0, 0.0, 0.0), parent_obj=None, mats=None, slot_overrides=None):
        fbx_p = out_dir / f"{model_name}.fbx"
        before = set(bpy.context.scene.objects)
        bpy.ops.import_scene.fbx(filepath=str(fbx_p))
        added = [o for o in bpy.context.scene.objects if o not in before]
        holder = bpy.data.objects.new(f"Holder_{model_name}", None)
        bpy.context.collection.objects.link(holder)
        if parent_obj is not None:
            holder.parent = parent_obj
        holder.location = u2b(*local_pos_u)
        holder.rotation_mode = "XYZ"
        holder.rotation_euler = (math.radians(local_rot_u[0]), 0.0, -math.radians(local_rot_u[1]))
        for o in added:
            if o.type == "MESH" and mats:
                for sl_idx, m in enumerate(o.data.materials):
                    if m is not None:
                        base_n = m.name.split(".")[0]
                        if slot_overrides and base_n in slot_overrides:
                            o.data.materials[sl_idx] = slot_overrides[base_n]
                        elif base_n in mats:
                            o.data.materials[sl_idx] = mats[base_n]
            o.parent = holder
        return holder

    def spawn_moving_head_rig(base_pos_u, base_yaw_deg=0.0, pan_deg=0.0, tilt_deg=-22.0, parent_obj=None, mats=None, beam_mat=None, beam_scale_z=0.22):
        base_h = spawn_fbx("VRV_Light_MovingHead_Base", base_pos_u, (0.0, base_yaw_deg, 0.0), parent_obj, mats)
        yoke_h = spawn_fbx("VRV_Light_MovingHead_Yoke", (0.0, -0.170, 0.0), (0.0, pan_deg, 0.0), base_h, mats)
        head_h = spawn_fbx("VRV_Light_MovingHead_Head", (0.0, -0.260, 0.0), (tilt_deg, 0.0, 0.0), yoke_h, mats)
        if beam_mat is not None:
            cone_h = spawn_fbx(
                "VRV_Light_VolumetricCone", (0.0, 0.0, -0.172), (0.0, 0.0, 0.0),
                head_h, mats, slot_overrides={"VRV_Mat_EmissiveCyan": beam_mat},
            )
            # In Blender space, Unity -Z is Blender +Y, so scale Y to adjust preview cone reach in closeups
            cone_h.scale = (1.0, beam_scale_z, 1.0)
        return base_h

    def setup_panel_scene(cam_u, target_u, lens, show_floor=True, floor_y=0.0):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene = bpy.context.scene
        scene.render.engine = "BLENDER_EEVEE"
        if hasattr(scene, "eevee") and hasattr(scene.eevee, "taa_render_samples"):
            scene.eevee.taa_render_samples = 64
        scene.render.resolution_x = pw
        scene.render.resolution_y = ph
        scene.render.resolution_percentage = 100
        scene.render.image_settings.file_format = "PNG"

        world = bpy.data.worlds.new("LightStudioWorld")
        scene.world = world
        if bpy.app.version < (5, 0, 0):
            world.use_nodes = True
        bg = world.node_tree.nodes.get("Background") if world.node_tree else None
        if bg:
            bg.inputs["Color"].default_value = (0.042, 0.052, 0.072, 1.0)
            bg.inputs["Strength"].default_value = 1.05

        mats = create_materials()
        if show_floor:
            bpy.ops.mesh.primitive_plane_add(size=30.0, location=(0.0, 0.0, floor_y - 0.002))
            fl = bpy.context.active_object
            fm = bpy.data.materials.new("StudioFloor")
            if bpy.app.version < (5, 0, 0):
                fm.use_nodes = True
            fb = fm.node_tree.nodes.get("Principled BSDF") if fm.node_tree else None
            if fb:
                fb.inputs["Base Color"].default_value = (0.068, 0.078, 0.098, 1.0)
                fb.inputs["Roughness"].default_value = 0.48
                fb.inputs["Metallic"].default_value = 0.14
            fl.data.materials.append(fm)

        # High-contrast 3-point + low rim studio lighting so anodized aluminum & titanium bevels pop
        def add_area(name, pos_u, energy, size, color):
            ld = bpy.data.lights.new(name=name, type="AREA")
            ld.energy = energy
            ld.size = size
            ld.color = color
            lo = bpy.data.objects.new(name=name, object_data=ld)
            bpy.context.collection.objects.link(lo)
            lo.location = u2b(*pos_u)
            lo.rotation_euler = (u2b(*target_u) - lo.location).to_track_quat("-Z", "Y").to_euler()

        cam_dist = (Vector(cam_u) - Vector(target_u)).length
        e_scale = max(0.18, (cam_dist / 3.0) ** 2)
        tx, ty, tz = target_u
        add_area("KeyLight", (tx - cam_dist * 0.85, ty + cam_dist * 0.95, tz - cam_dist * 0.85), 1050 * e_scale, cam_dist * 0.65, (1.0, 0.97, 0.93))
        add_area("FillLight", (tx + cam_dist * 1.05, ty + cam_dist * 0.55, tz - cam_dist * 0.80), 560 * e_scale, cam_dist * 0.90, (0.76, 0.88, 1.0))
        add_area("RimLight", (tx + cam_dist * 0.15, ty + cam_dist * 1.15, tz + cam_dist * 0.95), 780 * e_scale, cam_dist * 0.70, (0.84, 0.94, 1.0))
        add_area("UnderBounce", (tx, ty - cam_dist * 0.75, tz - cam_dist * 0.65), 240 * e_scale, cam_dist * 0.85, (0.70, 0.82, 0.98))

        cd = bpy.data.cameras.new("StudioCam")
        cd.lens = lens
        cd.clip_start = 0.01
        cd.clip_end = 100.0
        co = bpy.data.objects.new("StudioCam", cd)
        bpy.context.collection.objects.link(co)
        co.location = u2b(*cam_u)
        co.rotation_euler = (u2b(*target_u) - co.location).to_track_quat("-Z", "Y").to_euler()
        scene.camera = co
        return scene, mats

    # --- PANEL 1: Assembled MovingHead Hero (Front 3/4 + Smooth Volumetric Beam, and Rear 3/4 +45deg Tilt Clearance Check!) ---
    scene, mats = setup_panel_scene(cam_u=(-0.64, 0.42, -1.36), target_u=(0.01, 0.36, 0.0), lens=42.0, floor_y=-0.12)
    beam_cyan = _make_volumetric_beam_preview_mat("BeamCyan", (0.06, 0.90, 1.0))
    # Short truss pipe bar above both fixtures showing real C-clamp engagement!
    bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.022, depth=1.18, location=u2b(0.0, 0.722, 0.0), rotation=(0.0, math.pi * 0.5, 0.0))
    bar_obj = bpy.context.active_object
    bar_obj.data.materials.append(mats["VRV_Mat_BrushedTitanium"])
    spawn_moving_head_rig((-0.26, 0.70, 0.0), base_yaw_deg=12.0, pan_deg=18.0, tilt_deg=-22.0, mats=mats, beam_mat=beam_cyan, beam_scale_z=0.14)
    # Rear-3/4 inspection fixture tilted +45 deg upward (no cone) to showcase rear fan grille, XLR/PowerCON plate & zero yoke clipping!
    spawn_moving_head_rig((0.28, 0.70, 0.0), base_yaw_deg=152.0, pan_deg=-16.0, tilt_deg=45.0, mats=mats, beam_mat=None)
    p1 = tmp_dir / "p1_movinghead_assembled.png"
    scene.render.filepath = str(p1)
    bpy.ops.render.render(write_still=True)
    panel_files.append(p1)

    # --- PANEL 2: MovingHead 3-Part Macro Study (Base, Yoke, Head spaced cleanly with zero crop/overlap) ---
    scene, mats = setup_panel_scene(cam_u=(-0.30, 0.36, -1.54), target_u=(-0.02, 0.16, 0.0), lens=42.0, floor_y=-0.04)
    spawn_fbx("VRV_Light_MovingHead_Base", (-0.42, 0.20, 0.02), (0.0, -24.0, 0.0), mats=mats)
    spawn_fbx("VRV_Light_MovingHead_Yoke", (0.00, 0.33, 0.00), (0.0, -24.0, 0.0), mats=mats)
    spawn_fbx("VRV_Light_MovingHead_Head", (0.40, 0.14, -0.02), (-10.0, -38.0, 0.0), mats=mats)
    p2 = tmp_dir / "p2_movinghead_parts.png"
    scene.render.filepath = str(p2)
    bpy.ops.render.render(write_still=True)
    panel_files.append(p2)

    # --- PANEL 3: VRV_Light_LaserArray_Bar (1.80m 6-Aperture Laser Bar — Full Width Front + Rear Heatsink View) ---
    scene, mats = setup_panel_scene(cam_u=(-0.78, 0.44, -2.28), target_u=(0.0, 0.28, 0.04), lens=40.0, floor_y=-0.06)
    spawn_fbx("VRV_Light_LaserArray_Bar", (0.0, 0.21, -0.10), (0.0, -12.0, 0.0), mats=mats)
    # Second bar tilted behind showing rear cooling fins, ILDA/DMX bay & safety key-switch
    spawn_fbx("VRV_Light_LaserArray_Bar", (0.02, 0.56, 0.18), (0.0, 168.0, 0.0), mats=mats)
    p3 = tmp_dir / "p3_laser_array.png"
    scene.render.filepath = str(p3)
    bpy.ops.render.render(write_still=True)
    panel_files.append(p3)

    # --- PANEL 4: VRV_Light_LedStrobeBar (2.20m 16-Segment RGB Pixel Bar — Full Width UV Alignment + Rear Fins) ---
    scene, mats = setup_panel_scene(cam_u=(-0.92, 0.44, -2.76), target_u=(0.0, 0.24, 0.04), lens=40.0, floor_y=-0.06)
    led_prev = _make_led_pixel_bar_preview_mat()
    spawn_fbx(
        "VRV_Light_LedStrobeBar", (0.0, 0.14, -0.06), (0.0, -12.0, 0.0),
        mats=mats, slot_overrides={"VRV_Mat_EmissiveCyan": led_prev},
    )
    # Rear view bar above showing horizontal extruded heatsink fins & articulated end yokes
    spawn_fbx(
        "VRV_Light_LedStrobeBar", (0.02, 0.50, 0.18), (0.0, 168.0, 0.0),
        mats=mats, slot_overrides={"VRV_Mat_EmissiveCyan": led_prev},
    )
    p4 = tmp_dir / "p4_led_strobe_bar.png"
    scene.render.filepath = str(p4)
    bpy.ops.render.render(write_still=True)
    panel_files.append(p4)

    # --- PANEL 5: VRV_Light_Dancefloor_Tile (4m x 4m Modular Tile — All 4 Mitered Corners & Interlocks Visible) ---
    scene, mats = setup_panel_scene(cam_u=(-3.75, 3.15, -4.35), target_u=(0.0, 0.02, 0.0), lens=38.0, floor_y=0.0)
    df_prev = _make_dancefloor_preview_mat()
    spawn_fbx(
        "VRV_Light_Dancefloor_Tile", (0.0, 0.0, 0.0), (0.0, 0.0, 0.0),
        mats=mats, slot_overrides={"VRV_Mat_DarkGlass": df_prev},
    )
    p5 = tmp_dir / "p5_dancefloor_tile.png"
    scene.render.filepath = str(p5)
    bpy.ops.render.render(write_still=True)
    panel_files.append(p5)

    # --- PANEL 6: Complete 6m Overhead Truss Rig Assembly (TrussBridge_6m + 4 MovingHeads + Laser + 2 LED Bars + Dancefloor!) ---
    scene, mats = setup_panel_scene(cam_u=(-4.15, 2.55, -6.35), target_u=(0.0, 2.08, -0.08), lens=35.0, floor_y=0.0)
    beam_cyan = _make_volumetric_beam_preview_mat("RigBeamCyan", (0.06, 0.90, 1.0))
    beam_mag = _make_volumetric_beam_preview_mat("RigBeamMag", (1.0, 0.14, 0.72))
    led_prev = _make_led_pixel_bar_preview_mat()
    df_prev = _make_dancefloor_preview_mat()

    # Dancefloor centered on ground Y = 0.0
    spawn_fbx(
        "VRV_Light_Dancefloor_Tile", (0.0, 0.0, -0.40), (0.0, 0.0, 0.0),
        mats=mats, slot_overrides={"VRV_Mat_DarkGlass": df_prev},
    )
    # 6m Overhead Truss Bridge at Y = 4.15m
    truss_h = spawn_fbx("VRV_Light_TrussBridge_6m", (0.0, 4.15, 0.0), (0.0, 0.0, 0.0), mats=mats)
    # 4 Phased Moving Heads clamped directly onto bottom front chord (Y = -0.360, Z = -0.156)
    mh_specs = [
        (-2.55, 22.0, -48.0, beam_cyan),
        (-1.32, 10.0, -56.0, beam_mag),
        (1.32, -10.0, -56.0, beam_mag),
        (2.55, -22.0, -48.0, beam_cyan),
    ]
    for mx, pan_d, tilt_d, bmat in mh_specs:
        spawn_moving_head_rig(
            (mx, -0.360, -0.156), base_yaw_deg=0.0, pan_deg=pan_d, tilt_deg=tilt_d,
            parent_obj=truss_h, mats=mats, beam_mat=bmat, beam_scale_z=0.32,
        )
    # 1 Center Laser Array Bar clamped onto bottom front chord at X = 0.0
    spawn_fbx("VRV_Light_LaserArray_Bar", (0.0, -0.360, -0.156), (0.0, 0.0, 0.0), parent_obj=truss_h, mats=mats)
    # 2 Flanking LED Strobe Bars flush-mounted on truss front face (Z = -0.180, Y = -0.180)
    for lx in (-1.72, 1.72):
        spawn_fbx(
            "VRV_Light_LedStrobeBar", (lx, -0.180, -0.180), (0.0, 0.0, 0.0),
            parent_obj=truss_h, mats=mats, slot_overrides={"VRV_Mat_EmissiveCyan": led_prev},
        )
    p6 = tmp_dir / "p6_full_truss_rig.png"
    scene.render.filepath = str(p6)
    bpy.ops.render.render(write_still=True)
    panel_files.append(p6)

    # Composite exact 2048x1152 (3x2) studio contact sheet PNG
    cols, rows = 3, 2
    gap_x, gap_y = 14, 16
    total_w = cols * pw + (cols + 1) * gap_x  # 3*664 + 4*14 = 2048 exact
    total_h = rows * ph + (rows + 1) * gap_y  # 2*552 + 3*16 = 1152 exact

    sheet_img = bpy.data.images.new("LightshowContactSheet", width=total_w, height=total_h, alpha=False)
    bg_pixel = [0.045, 0.055, 0.078, 1.0]
    buf = bg_pixel * (total_w * total_h)

    for idx, pfile in enumerate(panel_files):
        img = bpy.data.images.load(str(pfile))
        src = list(img.pixels)
        col = idx % cols
        row = idx // cols
        dest_x0 = gap_x + col * (pw + gap_x)
        dest_y0 = gap_y + (rows - 1 - row) * (ph + gap_y)
        for y in range(ph):
            src_row_start = y * pw * 4
            dst_row_start = ((dest_y0 + y) * total_w + dest_x0) * 4
            buf[dst_row_start:dst_row_start + pw * 4] = src[src_row_start:src_row_start + pw * 4]
        bpy.data.images.remove(img)

    sheet_img.pixels.foreach_set(buf)
    sheet_path.parent.mkdir(parents=True, exist_ok=True)
    sheet_img.filepath_raw = str(sheet_path)
    sheet_img.file_format = "PNG"
    sheet_img.save()

    for pfile in panel_files:
        try:
            pfile.unlink()
        except OSError:
            pass
    try:
        tmp_dir.rmdir()
    except OSError:
        pass


def _make_brand_uv_preview_mat(name: str, mode: str):
    """Procedural 0..1 planar UV verification shader for Branding contact sheet (poster/banner/logo/fascia)."""
    mat = bpy.data.materials.new(name=name)
    if bpy.app.version < (5, 0, 0):
        mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    uv_node = nt.nodes.new("ShaderNodeUVMap")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(uv_node.outputs["UV"], sep.inputs["Vector"])

    # Clean studio grid inside [0, 1] UV space so stretching/clipping is immediately obvious
    brick = nt.nodes.new("ShaderNodeTexBrick")
    brick.offset = 0.0
    if mode == "banner":
        brick.inputs["Scale"].default_value = 4.0
        brick.inputs["Brick Width"].default_value = 0.5
        brick.inputs["Row Height"].default_value = 0.5
        c1 = (0.04, 0.22, 0.34, 1.0)
        c2 = (0.10, 0.06, 0.22, 1.0)
        glow_col = (0.08, 0.88, 1.0, 1.0)
    elif mode == "logo":
        brick.inputs["Scale"].default_value = 6.0
        brick.inputs["Brick Width"].default_value = 1.0
        brick.inputs["Row Height"].default_value = 1.0
        c1 = (0.14, 0.08, 0.22, 1.0)
        c2 = (0.04, 0.16, 0.28, 1.0)
        glow_col = (0.98, 0.18, 0.68, 1.0)
    elif mode == "fascia":
        brick.inputs["Scale"].default_value = 4.0
        brick.inputs["Brick Width"].default_value = 0.5
        brick.inputs["Row Height"].default_value = 1.0
        c1 = (0.05, 0.16, 0.26, 1.0)
        c2 = (0.14, 0.05, 0.18, 1.0)
        glow_col = (0.08, 0.88, 1.0, 1.0)
    else:  # poster 1:1
        brick.inputs["Scale"].default_value = 6.0
        brick.inputs["Brick Width"].default_value = 1.0
        brick.inputs["Row Height"].default_value = 1.0
        c1 = (0.05, 0.14, 0.26, 1.0)
        c2 = (0.12, 0.06, 0.24, 1.0)
        glow_col = (0.96, 0.20, 0.72, 1.0)

    brick.inputs["Mortar Size"].default_value = 0.03
    brick.inputs["Mortar Smooth"].default_value = 0.02
    brick.inputs["Color1"].default_value = c1
    brick.inputs["Color2"].default_value = c2
    brick.inputs["Mortar"].default_value = (0.16, 0.42, 0.56, 1.0)
    nt.links.new(uv_node.outputs["UV"], brick.inputs["Vector"])

    # Concentric ring centered at UV (0.5, 0.5) to prove exact 0..1 centering
    sub_c = nt.nodes.new("ShaderNodeVectorMath")
    sub_c.operation = "SUBTRACT"
    sub_c.inputs[1].default_value = (0.5, 0.5, 0.0)
    nt.links.new(uv_node.outputs["UV"], sub_c.inputs[0])

    vlen = nt.nodes.new("ShaderNodeVectorMath")
    vlen.operation = "LENGTH"
    nt.links.new(sub_c.outputs["Vector"], vlen.inputs[0])

    ring_ramp = nt.nodes.new("ShaderNodeValToRGB")
    ring_ramp.color_ramp.elements[0].position = 0.0
    ring_ramp.color_ramp.elements[0].color = (0.15, 0.15, 0.15, 1.0)
    e1 = ring_ramp.color_ramp.elements.new(0.24)
    e1.color = (1.0, 1.0, 1.0, 1.0)
    e2 = ring_ramp.color_ramp.elements.new(0.32)
    e2.color = (0.18, 0.18, 0.18, 1.0)
    e3 = ring_ramp.color_ramp.elements.new(0.45)
    e3.color = (0.85, 0.85, 0.85, 1.0)
    ring_ramp.color_ramp.elements[4].position = 0.50
    ring_ramp.color_ramp.elements[4].color = (0.10, 0.10, 0.10, 1.0)
    nt.links.new(vlen.outputs["Value"], ring_ramp.inputs["Fac"])

    mix_col = nt.nodes.new("ShaderNodeMix")
    mix_col.data_type = "RGBA"
    nt.links.new(ring_ramp.outputs["Color"], mix_col.inputs["Factor"])
    nt.links.new(brick.outputs["Color"], mix_col.inputs["A"])
    mix_col.inputs["B"].default_value = glow_col

    bsdf.inputs["Roughness"].default_value = 0.10
    bsdf.inputs["Metallic"].default_value = 0.12
    nt.links.new(mix_col.outputs["Result"], bsdf.inputs["Base Color"])
    if "Emission Color" in bsdf.inputs:
        nt.links.new(mix_col.outputs["Result"], bsdf.inputs["Emission Color"])
    if "Emission Strength" in bsdf.inputs:
        bsdf.inputs["Emission Strength"].default_value = 1.6
    return mat


def render_brand_contact_sheet(out_dir: Path, sheet_path: Path):
    """
    Render a crisp 1920x1080 (3x2) Blender 5.3 Studio Contact Sheet PNG showcasing all 3
    v2.6.0 Live Room Branding & Venue Theme sculpted PBR models with procedural 0..1 UV
    verification textures, front 3/4 heroes (top row) and rear/angle/lineup views (bottom row).
    """
    import tempfile

    pw, ph = 624, 516
    tmp_dir = Path(tempfile.mkdtemp(prefix="vrv_brandsheet_"))
    panel_files = []

    def spawn_fbx(model_name, local_pos_u, local_rot_u=(0.0, 0.0, 0.0), mats=None, slot_overrides=None):
        fbx_p = out_dir / f"{model_name}.fbx"
        before = set(bpy.context.scene.objects)
        bpy.ops.import_scene.fbx(filepath=str(fbx_p))
        added = [o for o in bpy.context.scene.objects if o not in before]
        holder = bpy.data.objects.new(f"Holder_{model_name}", None)
        bpy.context.collection.objects.link(holder)
        holder.location = u2b(*local_pos_u)
        holder.rotation_mode = "XYZ"
        holder.rotation_euler = (math.radians(local_rot_u[0]), 0.0, -math.radians(local_rot_u[1]))
        for o in added:
            if o.type == "MESH" and mats:
                for sl_idx, m in enumerate(o.data.materials):
                    if m is not None:
                        base_n = m.name.split(".")[0]
                        if slot_overrides and base_n in slot_overrides:
                            o.data.materials[sl_idx] = slot_overrides[base_n]
                        elif base_n in mats:
                            o.data.materials[sl_idx] = mats[base_n]
            o.parent = holder
        return holder

    def setup_panel(cam_u, target_u, lens, floor_y=0.0, show_wall=False, wall_z=0.002):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene = bpy.context.scene
        scene.render.engine = "BLENDER_EEVEE"
        if hasattr(scene, "eevee") and hasattr(scene.eevee, "taa_render_samples"):
            scene.eevee.taa_render_samples = 64
        scene.render.resolution_x = pw
        scene.render.resolution_y = ph
        scene.render.resolution_percentage = 100
        scene.render.image_settings.file_format = "PNG"

        world = bpy.data.worlds.new("BrandStudioWorld")
        scene.world = world
        if bpy.app.version < (5, 0, 0):
            world.use_nodes = True
        bg = world.node_tree.nodes.get("Background") if world.node_tree else None
        if bg:
            bg.inputs["Color"].default_value = (0.042, 0.052, 0.072, 1.0)
            bg.inputs["Strength"].default_value = 1.0

        mats = create_materials()
        bpy.ops.mesh.primitive_plane_add(size=24.0, location=(0.0, 0.0, floor_y - 0.002))
        fl = bpy.context.active_object
        fm = bpy.data.materials.new("StudioFloor")
        if bpy.app.version < (5, 0, 0):
            fm.use_nodes = True
        fb = fm.node_tree.nodes.get("Principled BSDF") if fm.node_tree else None
        if fb:
            fb.inputs["Base Color"].default_value = (0.068, 0.078, 0.098, 1.0)
            fb.inputs["Roughness"].default_value = 0.48
            fb.inputs["Metallic"].default_value = 0.14
        fl.data.materials.append(fm)

        if show_wall:
            bpy.ops.mesh.primitive_plane_add(size=10.0, location=(0.0, -wall_z, 2.0), rotation=(math.pi * 0.5, 0.0, 0.0))
            wall = bpy.context.active_object
            wm = bpy.data.materials.new("StudioWall")
            if bpy.app.version < (5, 0, 0):
                wm.use_nodes = True
            wb = wm.node_tree.nodes.get("Principled BSDF") if wm.node_tree else None
            if wb:
                wb.inputs["Base Color"].default_value = (0.12, 0.135, 0.165, 1.0)
                wb.inputs["Roughness"].default_value = 0.68
            wall.data.materials.append(wm)

        def add_area(name, pos_u, energy, size, color):
            ld = bpy.data.lights.new(name=name, type="AREA")
            ld.energy = energy
            ld.size = size
            ld.color = color
            lo = bpy.data.objects.new(name=name, object_data=ld)
            bpy.context.collection.objects.link(lo)
            lo.location = u2b(*pos_u)
            lo.rotation_euler = (u2b(*target_u) - lo.location).to_track_quat("-Z", "Y").to_euler()

        cam_dist = (Vector(cam_u) - Vector(target_u)).length
        e_scale = max(0.22, (cam_dist / 3.2) ** 2)
        tx, ty, tz = target_u
        add_area("KeyLight", (tx - cam_dist * 0.85, ty + cam_dist * 0.95, tz - cam_dist * 0.85), 980 * e_scale, cam_dist * 0.65, (1.0, 0.97, 0.93))
        add_area("FillLight", (tx + cam_dist * 1.05, ty + cam_dist * 0.55, tz - cam_dist * 0.80), 520 * e_scale, cam_dist * 0.90, (0.76, 0.88, 1.0))
        add_area("RimLight", (tx + cam_dist * 0.15, ty + cam_dist * 1.15, tz + cam_dist * 0.95), 760 * e_scale, cam_dist * 0.70, (0.84, 0.94, 1.0))

        cd = bpy.data.cameras.new("StudioCam")
        cd.lens = lens
        cd.clip_start = 0.01
        cd.clip_end = 100.0
        co = bpy.data.objects.new("StudioCam", cd)
        bpy.context.collection.objects.link(co)
        co.location = u2b(*cam_u)
        co.rotation_euler = (u2b(*target_u) - co.location).to_track_quat("-Z", "Y").to_euler()
        scene.camera = co
        return scene, mats

    # --- PANEL 1: VRV_Brand_WallSign Front 3/4 (Wall-Mounted at Z=0.000 + 1:1 Poster UV Preview) ---
    scene, mats = setup_panel(cam_u=(-1.25, 1.48, -2.55), target_u=(0.0, 1.38, -0.05), lens=38.0, floor_y=0.0, show_wall=True, wall_z=0.003)
    poster_prev = _make_brand_uv_preview_mat("PrevPoster", "poster")
    spawn_fbx("VRV_Brand_WallSign", (0.0, 1.38, 0.0), (0.0, 0.0, 0.0), mats=mats, slot_overrides={"VRV_Mat_DarkGlass": poster_prev})
    p1 = tmp_dir / "b1_wallsign_front.png"
    scene.render.filepath = str(p1)
    bpy.ops.render.render(write_still=True)
    panel_files.append(p1)

    # --- PANEL 2: VRV_Brand_StageBanner Front 3/4 (Top Truss Pipe + C-Clamps + 2:1 Banner + 0.72m Brass Logo Badges) ---
    scene, mats = setup_panel(cam_u=(-1.95, 2.38, -4.45), target_u=(0.0, 2.05, 0.0), lens=36.0, floor_y=0.0)
    banner_prev = _make_brand_uv_preview_mat("PrevBanner", "banner")
    logo_prev = _make_brand_uv_preview_mat("PrevLogo", "logo")
    bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.024, depth=3.60, location=u2b(0.0, 2.86, 0.0), rotation=(0.0, math.pi * 0.5, 0.0))
    pipe_obj = bpy.context.active_object
    pipe_obj.data.materials.append(mats["VRV_Mat_BrushedTitanium"])
    spawn_fbx(
        "VRV_Brand_StageBanner", (0.0, 2.84, 0.0), (0.0, 0.0, 0.0),
        mats=mats, slot_overrides={"VRV_Mat_DarkGlass": banner_prev, "VRV_Mat_AcousticGrille": logo_prev},
    )
    p2 = tmp_dir / "b2_stagebanner_front.png"
    scene.render.filepath = str(p2)
    bpy.ops.render.render(write_still=True)
    panel_files.append(p2)

    # --- PANEL 3: VRV_Brand_VenueConsole Front 3/4 (Floor-Grounded + Walnut/Brass + 0.56x0.24 Fascia + 22-deg UI Bezel) ---
    scene, mats = setup_panel(cam_u=(-0.95, 1.05, -1.78), target_u=(0.0, 0.66, 0.0), lens=38.0, floor_y=0.0)
    fascia_prev = _make_brand_uv_preview_mat("PrevFascia", "fascia")
    spawn_fbx(
        "VRV_Brand_VenueConsole", (0.0, 0.0, 0.0), (0.0, -8.0, 0.0),
        mats=mats, slot_overrides={"VRV_Mat_DarkGlass": fascia_prev},
    )
    p3 = tmp_dir / "b3_venueconsole_front.png"
    scene.render.filepath = str(p3)
    bpy.ops.render.render(write_still=True)
    panel_files.append(p3)

    # --- PANEL 4: VRV_Brand_WallSign Rear/Edge 3/4 (Wall Cleat Z=0.000, Chamfered Backbox & Stepped Bezel) ---
    scene, mats = setup_panel(cam_u=(1.45, 1.48, 2.25), target_u=(0.0, 1.38, -0.04), lens=38.0, floor_y=0.0)
    spawn_fbx("VRV_Brand_WallSign", (0.0, 1.38, 0.0), (0.0, 0.0, 0.0), mats=mats)
    p4 = tmp_dir / "b4_wallsign_rear.png"
    scene.render.filepath = str(p4)
    bpy.ops.render.render(write_still=True)
    panel_files.append(p4)

    # --- PANEL 5: VRV_Brand_StageBanner Rear/Top C-Clamps & Truss Lacing + Brass Badge Close-Up ---
    scene, mats = setup_panel(cam_u=(2.15, 2.95, 3.65), target_u=(0.0, 2.15, 0.0), lens=36.0, floor_y=0.0)
    spawn_fbx("VRV_Brand_StageBanner", (0.0, 2.84, 0.0), (0.0, 0.0, 0.0), mats=mats)
    p5 = tmp_dir / "b5_stagebanner_rear.png"
    scene.render.filepath = str(p5)
    bpy.ops.render.render(write_still=True)
    panel_files.append(p5)

    # --- PANEL 6: Complete 3-Model Scale & Venue Ensemble Lineup ---
    scene, mats = setup_panel(cam_u=(-1.55, 1.85, -6.30), target_u=(-0.25, 1.48, 0.0), lens=35.0, floor_y=0.0, show_wall=True, wall_z=0.58)
    poster_prev = _make_brand_uv_preview_mat("PrevPosterAll", "poster")
    banner_prev = _make_brand_uv_preview_mat("PrevBannerAll", "banner")
    logo_prev = _make_brand_uv_preview_mat("PrevLogoAll", "logo")
    fascia_prev = _make_brand_uv_preview_mat("PrevFasciaAll", "fascia")
    spawn_fbx("VRV_Brand_StageBanner", (0.15, 3.15, 0.25), (0.0, 0.0, 0.0), mats=mats, slot_overrides={"VRV_Mat_DarkGlass": banner_prev, "VRV_Mat_AcousticGrille": logo_prev})
    spawn_fbx("VRV_Brand_WallSign", (-2.10, 1.35, 0.56), (0.0, 0.0, 0.0), mats=mats, slot_overrides={"VRV_Mat_DarkGlass": poster_prev})
    spawn_fbx("VRV_Brand_VenueConsole", (1.25, 0.0, -0.65), (0.0, -22.0, 0.0), mats=mats, slot_overrides={"VRV_Mat_DarkGlass": fascia_prev})
    p6 = tmp_dir / "b6_ensemble_lineup.png"
    scene.render.filepath = str(p6)
    bpy.ops.render.render(write_still=True)
    panel_files.append(p6)

    # Composite exact 1920x1080 (3x2) studio contact sheet PNG
    cols, rows = 3, 2
    gap_x, gap_y = 12, 16
    total_w = cols * pw + (cols + 1) * gap_x  # 3*624 + 4*12 = 1920 exact
    total_h = rows * ph + (rows + 1) * gap_y  # 2*516 + 3*16 = 1080 exact

    sheet_img = bpy.data.images.new("BrandContactSheet", width=total_w, height=total_h, alpha=False)
    bg_pixel = [0.045, 0.055, 0.078, 1.0]
    buf = bg_pixel * (total_w * total_h)

    for idx, pfile in enumerate(panel_files):
        img = bpy.data.images.load(str(pfile))
        src = list(img.pixels)
        col = idx % cols
        row = idx // cols
        dest_x0 = gap_x + col * (pw + gap_x)
        dest_y0 = gap_y + (rows - 1 - row) * (ph + gap_y)
        for y in range(ph):
            src_row_start = y * pw * 4
            dst_row_start = ((dest_y0 + y) * total_w + dest_x0) * 4
            buf[dst_row_start:dst_row_start + pw * 4] = src[src_row_start:src_row_start + pw * 4]
        bpy.data.images.remove(img)

    sheet_img.pixels.foreach_set(buf)
    sheet_path.parent.mkdir(parents=True, exist_ok=True)
    sheet_img.filepath_raw = str(sheet_path)
    sheet_img.file_format = "PNG"
    sheet_img.save()

    for pfile in panel_files:
        try:
            pfile.unlink()
        except OSError:
            pass
    try:
        tmp_dir.rmdir()
    except OSError:
        pass


def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:
        argv = []
    default_out = str(
        Path(__file__).resolve().parent.parent
        / "packages"
        / "com.vrvideo.player"
        / "Runtime"
        / "Prefabs"
        / "Models"
    )
    parser = argparse.ArgumentParser(description="Generate VR-Video v2.6.0 sculpted 3D FBX models (26 total).")
    parser.add_argument("--out", default=default_out, help="Output directory for .fbx models.")
    parser.add_argument("--manifest", default="", help="Optional path to write JSON geometry/mount manifest.")
    parser.add_argument("--render-sheet", default="", help="Optional path to render 3x2 core 15-model contact sheet PNG.")
    parser.add_argument("--render-lightshow-sheet", default="", help="Optional path to render 2048x1152 v2.5.0 8-model lightshow contact sheet PNG.")
    parser.add_argument("--render-brand-sheet", default="", help="Optional path to render 1920x1080 v2.6.0 3-model branding contact sheet PNG.")
    parser.add_argument("--only", default="", help="Optional comma-separated model names to generate/audit.")
    return parser.parse_args(argv)


def main():
    args = parse_args()
    out_dir = Path(args.out).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    manifest = {
        "generator": "scripts/generate_prefab_models.py",
        "blender_version": bpy.app.version_string,
        "unity_axis_convention": {
            "front": "-Z (normal = 0, 0, -1)",
            "rear": "+Z",
            "up": "+Y",
            "right": "+X",
            "floor_pivot": "min_y == 0.000",
            "wall_pivot": "max_z == 0.000 (extends into -Z)",
            "fbx_bake_space_transform": True,
        },
        "material_slots": list(MATERIAL_SPECS.keys()),
        "models": {},
        "summary": {},
    }

    total_tris = 0
    total_bytes = 0
    audit_errors = []

    only_set = {s.strip() for s in args.only.split(",") if s.strip()} if args.only else None

    for model_name, builder_fn, uv_scale in MODEL_REGISTRY:
        if only_set is not None and model_name not in only_set:
            continue
        bpy.ops.wm.read_factory_settings(use_empty=True)
        mats = create_materials()
        builder, mount_info = builder_fn()
        obj, pre_stats = builder.build_object(mats, uv_scale=uv_scale)

        fbx_path = out_dir / f"{model_name}.fbx"
        export_single_fbx(obj, fbx_path)

        audit = audit_reimported_fbx(fbx_path)

        # Enforce strict quality & Quest budget gates!
        if audit["non_manifold_edges"] != 0:
            audit_errors.append(f"[{model_name}] Re-imported FBX has {audit['non_manifold_edges']} non-manifold edges!")
        if audit["ngons"] != 0:
            audit_errors.append(f"[{model_name}] Re-imported FBX has {audit['ngons']} ngons!")
        if not (500 <= audit["tris"] <= 4000):
            audit_errors.append(f"[{model_name}] Triangle count {audit['tris']} outside Quest-safe range [500, 4000]!")
        if audit["uv_layers"] < 1:
            audit_errors.append(f"[{model_name}] Missing UV map!")
        unknown_mats = [m for m in audit["materials"] if m not in MATERIAL_SPECS]
        if unknown_mats:
            audit_errors.append(f"[{model_name}] Unknown material slots: {unknown_mats}")

        # Verify exact floor-grounded (min_y == 0), wall-mount (max_z == 0), and lightshow pivots!
        floor_models = {
            "VRV_ModernGlass_Soundbar", "VRV_ModernGlass_Pedestal", "VRV_Cinema_Podium",
            "VRV_StudioSpeakerTower", "VRV_Club_TrussStage", "VRV_Club_DJBooth",
            "VRV_Club_SubStack", "VRV_PortableTablet_Dock", "VRV_SecondaryMonitor",
            "VRV_TabletopQrStand", "VRV_Light_Dancefloor_Tile", "VRV_Brand_VenueConsole",
        }
        wall_models = {"VRV_WallTV_Frame", "VRV_WallControlDock", "VRV_Light_LedStrobeBar", "VRV_Brand_WallSign"}
        if model_name in floor_models and abs(audit["unity_bbox_min"][1]) > 0.001:
            audit_errors.append(f"[{model_name}] Floor pivot min_y={audit['unity_bbox_min'][1]} != 0.000!")
        if model_name in wall_models and abs(audit["unity_bbox_max"][2]) > 0.001:
            audit_errors.append(f"[{model_name}] Wall pivot max_z={audit['unity_bbox_max'][2]} != 0.000!")
        if model_name == "VRV_Brand_WallSign":
            if abs(audit["unity_size"][0] - 1.560) > 0.004 or abs(audit["unity_size"][1] - 1.840) > 0.004:
                audit_errors.append(f"[{model_name}] WallSign size {audit['unity_size']} != 1.560 x 1.840m!")
            dg_uv = audit["uv_slot_bounds"].get("VRV_Mat_DarkGlass")
            if dg_uv != [0.0, 1.0, 0.0, 1.0]:
                audit_errors.append(f"[{model_name}] Poster UV bounds {dg_uv} != [0.0, 1.0, 0.0, 1.0]!")
        if model_name == "VRV_Brand_StageBanner":
            if abs(audit["unity_bbox_max"][1]) > 0.001 or abs(audit["unity_bbox_min"][1] + 1.550) > 0.004:
                audit_errors.append(f"[{model_name}] StageBanner Y span {audit['unity_bbox_min'][1]}..{audit['unity_bbox_max'][1]} != -1.550..0.000!")
            if abs(audit["unity_size"][0] - 3.600) > 0.004:
                audit_errors.append(f"[{model_name}] StageBanner width {audit['unity_size'][0]} != 3.600m!")
            dg_uv = audit["uv_slot_bounds"].get("VRV_Mat_DarkGlass")
            if dg_uv != [0.0, 1.0, 0.0, 1.0]:
                audit_errors.append(f"[{model_name}] Center Banner UV bounds {dg_uv} != [0.0, 1.0, 0.0, 1.0]!")
            ag_uv = audit["uv_slot_bounds"].get("VRV_Mat_AcousticGrille")
            if not ag_uv or any(abs(ag_uv[i] - exp) > 0.015 for i, exp in enumerate([0.0, 1.0, 0.0, 1.0])):
                audit_errors.append(f"[{model_name}] Side Logo UV bounds {ag_uv} != ~[0.0, 1.0, 0.0, 1.0]!")
        if model_name == "VRV_Brand_VenueConsole":
            if abs(audit["unity_size"][0] - 0.940) > 0.004 or abs(audit["unity_bbox_max"][1] - 1.280) > 0.004 or abs(audit["unity_size"][2] - 0.580) > 0.004:
                audit_errors.append(f"[{model_name}] VenueConsole bbox {audit['unity_size']} max_y={audit['unity_bbox_max'][1]} != 0.940 x 1.280 x 0.580m!")
            dg_uv = audit["uv_slot_bounds"].get("VRV_Mat_DarkGlass")
            if dg_uv != [0.0, 1.0, 0.0, 1.0]:
                audit_errors.append(f"[{model_name}] Fascia UV bounds {dg_uv} != [0.0, 1.0, 0.0, 1.0]!")
        if model_name == "VRV_Light_Dancefloor_Tile":
            if abs(audit["unity_bbox_max"][1] - 0.075) > 0.001:
                audit_errors.append(f"[{model_name}] Top surface max_y={audit['unity_bbox_max'][1]} != 0.075!")
            if abs(audit["unity_size"][0] - 4.0) > 0.002 or abs(audit["unity_size"][2] - 4.0) > 0.002:
                audit_errors.append(f"[{model_name}] Footprint {audit['unity_size']} != 4.0 x 4.0m!")
        if model_name == "VRV_Light_VolumetricCone":
            if abs(audit["unity_bbox_max"][2]) > 0.001 or abs(audit["unity_bbox_min"][2] + 14.0) > 0.002:
                audit_errors.append(f"[{model_name}] Cone Z span {audit['unity_bbox_min'][2]}..{audit['unity_bbox_max'][2]} != -14.0..0.0!")
        if model_name == "VRV_Light_TrussBridge_6m":
            if abs(audit["unity_bbox_max"][1]) > 0.001 or abs(audit["unity_bbox_min"][1] + 0.360) > 0.002:
                audit_errors.append(f"[{model_name}] Truss Y span {audit['unity_bbox_min'][1]}..{audit['unity_bbox_max'][1]} != -0.360..0.000!")
            if abs(audit["unity_size"][0] - 6.0) > 0.002 or abs(audit["unity_size"][2] - 0.360) > 0.002:
                audit_errors.append(f"[{model_name}] Truss X/Z size {audit['unity_size']} != 6.0 x 0.36 x 0.36m!")
        if model_name == "VRV_Light_MovingHead_Base" and abs(audit["unity_bbox_min"][1] + 0.170) > 0.001:
            audit_errors.append(f"[{model_name}] Pan bearing collar min_y={audit['unity_bbox_min'][1]} != -0.170!")
        if model_name == "VRV_Light_MovingHead_Yoke" and abs(audit["unity_bbox_max"][1]) > 0.001:
            audit_errors.append(f"[{model_name}] Pan pivot top max_y={audit['unity_bbox_max'][1]} != 0.000!")
        if model_name == "VRV_Light_LaserArray_Bar" and abs(audit["unity_size"][0] - 1.80) > 0.002:
            audit_errors.append(f"[{model_name}] Laser bar width {audit['unity_size'][0]} != 1.800m!")
        if model_name == "VRV_Light_LedStrobeBar" and abs(audit["unity_size"][0] - 2.20) > 0.002:
            audit_errors.append(f"[{model_name}] Strobe bar width {audit['unity_size'][0]} != 2.200m!")

        total_tris += audit["tris"]
        total_bytes += audit["file_bytes"]

        entry = {
            "file": f"{model_name}.fbx",
            "file_bytes": audit["file_bytes"],
            "tris": audit["tris"],
            "non_manifold_edges": audit["non_manifold_edges"],
            "ngons": audit["ngons"],
            "uv_layers": audit["uv_layers"],
            "materials": audit["materials"],
            "uv_slot_bounds": audit["uv_slot_bounds"],
            "unity_bbox_min": audit["unity_bbox_min"],
            "unity_bbox_max": audit["unity_bbox_max"],
            "unity_size": audit["unity_size"],
            "mounts": mount_info,
        }
        manifest["models"][model_name] = entry

    if total_tris > 60000:
        audit_errors.append(f"Combined triangle count {total_tris} exceeds 60,000 Quest suite budget!")

    manifest["summary"] = {
        "model_count": len(MODEL_REGISTRY),
        "total_tris": total_tris,
        "total_bytes": total_bytes,
        "max_tris_per_model": max(m["tris"] for m in manifest["models"].values()),
        "min_tris_per_model": min(m["tris"] for m in manifest["models"].values()),
        "all_manifold_clean": all(m["non_manifold_edges"] == 0 for m in manifest["models"].values()),
        "all_zero_ngons": all(m["ngons"] == 0 for m in manifest["models"].values()),
    }

    if args.manifest:
        mpath = Path(args.manifest).resolve()
        mpath.parent.mkdir(parents=True, exist_ok=True)
        mpath.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    print("=== VRVIDEO_MODEL_MANIFEST_START ===")
    print(json.dumps(manifest, indent=2))
    print("=== VRVIDEO_MODEL_MANIFEST_END ===")

    if audit_errors:
        for err in audit_errors:
            print("AUDIT ERROR:", err, file=sys.stderr)
        sys.exit(1)

    if args.render_sheet:
        render_studio_contact_sheet(out_dir, Path(args.render_sheet).resolve())
    if args.render_lightshow_sheet:
        render_lightshow_contact_sheet(out_dir, Path(args.render_lightshow_sheet).resolve())
    if args.render_brand_sheet:
        render_brand_contact_sheet(out_dir, Path(args.render_brand_sheet).resolve())


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as exc:
        import traceback
        traceback.print_exc()
        sys.exit(1)
