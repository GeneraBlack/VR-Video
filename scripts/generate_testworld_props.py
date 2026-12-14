#!/usr/bin/env python3
"""
Deterministic Blender 5.3 Headless 3D Architectural & Furniture Prop Generator
for the VR-Video 3-Zone Showcase Test World (Cabin, Private Cinema, Nightclub/Disco).

Generates 6 high-standard, beveled, watertight, UV-mapped PBR .fbx props under
test-world/Assets/VRVideoTestWorld/Models/ using exact Unity coordinate conventions
(+X Right, +Y Up, -Z Front toward viewer unless noted; TW_Cinema_Recliner faces +Z).

Usage:
  blender --background --python scripts/generate_testworld_props.py -- \
      [--out test-world/Assets/VRVideoTestWorld/Models] \
      [--manifest path/to/manifest.json] \
      [--render-sheet path/to/00_testworld_props_sheet.png]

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
"""

import argparse
import json
import math
import sys
import tempfile
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector


# ==============================================================================
# 16 Standardized Showcase World Material Slots (1:1 names for Unity PBR mapping)
# ==============================================================================
MATERIAL_SPECS = {
    "TW_Mat_StoneHearth": {
        "base_color": (0.115, 0.110, 0.104, 1.0),
        "metallic": 0.04,
        "roughness": 0.78,
        "emission": None,
        "emission_strength": 0.0,
    },
    "TW_Mat_WarmTimber": {
        "base_color": (0.135, 0.058, 0.022, 1.0),
        "metallic": 0.0,
        "roughness": 0.40,
        "emission": None,
        "emission_strength": 0.0,
    },
    "TW_Mat_DarkIron": {
        "base_color": (0.032, 0.035, 0.042, 1.0),
        "metallic": 0.78,
        "roughness": 0.34,
        "emission": None,
        "emission_strength": 0.0,
    },
    "TW_Mat_Firewood": {
        "base_color": (0.11, 0.056, 0.026, 1.0),
        "metallic": 0.0,
        "roughness": 0.86,
        "emission": None,
        "emission_strength": 0.0,
    },
    "TW_Mat_EmberGlow": {
        "base_color": (1.0, 0.24, 0.02, 1.0),
        "metallic": 0.0,
        "roughness": 0.35,
        "emission": (1.0, 0.22, 0.015, 1.0),
        "emission_strength": 4.2,
    },
    "TW_Mat_WarmLeather": {
        "base_color": (0.185, 0.072, 0.028, 1.0),
        "metallic": 0.0,
        "roughness": 0.36,
        "emission": None,
        "emission_strength": 0.0,
    },
    "TW_Mat_FabricAccent": {
        "base_color": (0.48, 0.34, 0.21, 1.0),
        "metallic": 0.0,
        "roughness": 0.88,
        "emission": None,
        "emission_strength": 0.0,
    },
    "TW_Mat_CinemaVelvet": {
        "base_color": (0.135, 0.010, 0.018, 1.0),
        "metallic": 0.0,
        "roughness": 0.68,
        "emission": None,
        "emission_strength": 0.0,
    },
    "TW_Mat_BrushedMetal": {
        "base_color": (0.58, 0.62, 0.68, 1.0),
        "metallic": 0.92,
        "roughness": 0.22,
        "emission": None,
        "emission_strength": 0.0,
    },
    "TW_Mat_SatinBrass": {
        "base_color": (0.72, 0.50, 0.18, 1.0),
        "metallic": 0.92,
        "roughness": 0.26,
        "emission": None,
        "emission_strength": 0.0,
    },
    "TW_Mat_WarmGlow": {
        "base_color": (1.0, 0.72, 0.34, 1.0),
        "metallic": 0.0,
        "roughness": 0.26,
        "emission": (1.0, 0.62, 0.20, 1.0),
        "emission_strength": 2.4,
    },
    "TW_Mat_Obsidian": {
        "base_color": (0.012, 0.015, 0.022, 1.0),
        "metallic": 0.18,
        "roughness": 0.07,
        "emission": None,
        "emission_strength": 0.0,
    },
    "TW_Mat_NeonCyan": {
        "base_color": (0.04, 0.88, 1.0, 1.0),
        "metallic": 0.0,
        "roughness": 0.12,
        "emission": (0.04, 0.88, 1.0, 1.0),
        "emission_strength": 4.8,
    },
    "TW_Mat_NeonMagenta": {
        "base_color": (0.98, 0.08, 0.64, 1.0),
        "metallic": 0.0,
        "roughness": 0.12,
        "emission": (1.0, 0.08, 0.66, 1.0),
        "emission_strength": 4.8,
    },
    "TW_Mat_GlassBottle": {
        "base_color": (0.04, 0.30, 0.38, 1.0),
        "metallic": 0.22,
        "roughness": 0.06,
        "emission": (0.02, 0.28, 0.38, 1.0),
        "emission_strength": 0.65,
    },
    "TW_Mat_ClubLeather": {
        "base_color": (0.028, 0.030, 0.040, 1.0),
        "metallic": 0.04,
        "roughness": 0.38,
        "emission": None,
        "emission_strength": 0.0,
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


def rounded_rect_2d(w: float, h: float, r: float, corner_segs: int = 4) -> list:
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
# Reusable Watertight Sculptural & Architectural BMesh Builder (Unity Space)
# ==============================================================================
class UnityMeshBuilder:
    """Builds 100% manifold, beveled, sculptural, UV-mapped, material-assigned meshes in Unity space."""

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
        sharp_deg: float = 42.0,
        explicit_edge_smooth: dict = None,
    ):
        """Fix winding on closed sub-mesh, mark sharp edges, assign material, merge into self.bm."""
        bmesh.ops.recalc_face_normals(sub, faces=list(sub.faces))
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

        vmap = {}
        for v in sub.verts:
            vmap[v.index] = self.bm.verts.new(v.co)
        self.bm.verts.ensure_lookup_table()

        edge_smooth_map = {}
        for e in sub.edges:
            k = (min(e.verts[0].index, e.verts[1].index), max(e.verts[0].index, e.verts[1].index))
            edge_smooth_map[k] = e.smooth

        for f in sub.faces:
            src_loops = list(f.loops)
            nf = self.bm.faces.new([vmap[l.vert.index] for l in src_loops])
            nf.material_index = f.material_index
            nf.smooth = f.smooth

        self.bm.edges.ensure_lookup_table()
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
        rake_top_x: float = 0.0,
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
            (-hx * tx + rake_top_x, hy, -hz * tz + rake_top_z),
            (hx * tx + rake_top_x, hy, -hz * tz + rake_top_z),
            (hx * tx + rake_top_x, hy, hz * tz + rake_top_z),
            (-hx * tx + rake_top_x, hy, hz * tz + rake_top_z),
        ]
        verts = [sub.verts.new(unity_xform(p, center, rot)) for p in local_pts]
        faces_idx = [
            (0, 1, 2, 3),
            (7, 6, 5, 4),
            (0, 4, 5, 1),
            (2, 6, 7, 3),
            (1, 5, 6, 2),
            (3, 7, 4, 0),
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
        """Extrude a 2D polygon along Unity axis ('X', 'Y', or 'Z')."""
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
                geom = list(set(list(f_neg.edges) + list(f_pos.edges)))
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
        sharp_deg: float = 42.0,
    ):
        """Build a watertight mitered rectangular frame opening along Z."""
        iw_b = inner_w * 0.5
        ih_b = inner_h * 0.5
        iw_f = iw_b + front_inset_w
        ih_f = ih_b + front_inset_h
        ow_f = iw_b + border_w
        oh_f = ih_b + border_h
        hd = depth * 0.5

        sub = bmesh.new()
        signs = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
        o_f = [sub.verts.new(unity_xform((sx * ow_f, sy * oh_f, -hd), center, rot)) for sx, sy in signs]
        i_f = [sub.verts.new(unity_xform((sx * iw_f, sy * ih_f, -hd), center, rot)) for sx, sy in signs]
        o_b = [sub.verts.new(unity_xform((sx * ow_f, sy * oh_f, +hd), center, rot)) for sx, sy in signs]
        i_b = [sub.verts.new(unity_xform((sx * iw_b, sy * ih_b, +hd), center, rot)) for sx, sy in signs]

        for k in range(4):
            kn = (k + 1) % 4
            sub.faces.new((o_f[k], o_f[kn], i_f[kn], i_f[k]))
            sub.faces.new((i_b[k], i_b[kn], o_b[kn], o_b[k]))
            sub.faces.new((o_b[k], o_b[kn], o_f[kn], o_f[k]))
            sub.faces.new((i_f[k], i_f[kn], i_b[kn], i_b[k]))

        bmesh.ops.recalc_face_normals(sub, faces=list(sub.faces))

        if bevel > 1e-5 and segments >= 1:
            target_edges = [
                e for e in sub.edges
                if len(e.link_faces) == 2 and e.link_faces[0].normal.angle(e.link_faces[1].normal) > math.radians(15.0)
            ]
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
        """Revolve a 2D (radius, axis_coord) profile around Unity axis ('X', 'Y', or 'Z')."""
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
                ring = [
                    sub.verts.new(pt_on_ring(max(r, 1e-5), a, (2.0 * math.pi * i) / segs))
                    for i in range(segs)
                ]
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
        segs: int = 8,
        cap: bool = True,
        r_end: float = None,
        sharp_deg: float = 48.0,
    ):
        """Connect two Unity 3D points p0 -> p1 with a closed (optionally tapered) tube."""
        r0_val = radius
        r1_val = radius if r_end is None else r_end
        v0 = u2b(*p0)
        v1 = u2b(*p1)
        delta = v1 - v0
        if delta.length < 1e-6:
            return
        d = delta.normalized()
        up = Vector((0.0, 0.0, 1.0)) if abs(d.z) < 0.9 else Vector((1.0, 0.0, 0.0))
        u_ax = d.cross(up).normalized()
        v_ax = d.cross(u_ax).normalized()

        sub = bmesh.new()
        ring0 = []
        ring1 = []
        for i in range(segs):
            th = (2.0 * math.pi * i) / segs
            dir_v = u_ax * math.cos(th) + v_ax * math.sin(th)
            ring0.append(sub.verts.new(v0 + dir_v * r0_val))
            ring1.append(sub.verts.new(v1 + dir_v * r1_val))

        for i in range(segs):
            j = (i + 1) % segs
            sub.faces.new((ring0[i], ring0[j], ring1[j], ring1[i]))
        if cap:
            sub.faces.new(list(reversed(ring0)))
            sub.faces.new(ring1)

        self._merge_sub(sub, mat, smooth=True, sharp_deg=sharp_deg)

    def add_curved_tube(
        self,
        points_u: list,
        radius: float,
        mat: str,
        segs: int = 10,
        cap: bool = True,
        closed: bool = False,
        sharp_deg: float = 55.0,
    ):
        """Sweep a watertight circular tube along a 3D Unity polyline using twist-free parallel transport."""
        pts = [u2b(*p) for p in points_u]
        n = len(pts)
        assert n >= 2

        tangents = []
        for i in range(n):
            if closed:
                t = pts[(i + 1) % n] - pts[(i - 1) % n]
            elif i == 0:
                t = pts[1] - pts[0]
            elif i == n - 1:
                t = pts[-1] - pts[-2]
            else:
                t = (pts[i + 1] - pts[i]).normalized() + (pts[i] - pts[i - 1]).normalized()
            tangents.append(t.normalized())

        # Parallel transport frame
        t0 = tangents[0]
        ref = Vector((0.0, 0.0, 1.0)) if abs(t0.z) < 0.9 else Vector((1.0, 0.0, 0.0))
        u_vec = t0.cross(ref).normalized()
        v_vec = t0.cross(u_vec).normalized()

        sub = bmesh.new()
        rings = []
        for i in range(n):
            ti = tangents[i]
            if i > 0:
                u_vec = (u_vec - ti * u_vec.dot(ti))
                if u_vec.length < 1e-6:
                    ref = Vector((0.0, 0.0, 1.0)) if abs(ti.z) < 0.9 else Vector((1.0, 0.0, 0.0))
                    u_vec = ti.cross(ref)
                u_vec.normalize()
                v_vec = ti.cross(u_vec).normalized()
            ring = []
            for k in range(segs):
                th = (2.0 * math.pi * k) / segs
                off = (u_vec * math.cos(th) + v_vec * math.sin(th)) * radius
                ring.append(sub.verts.new(pts[i] + off))
            rings.append(ring)

        pairs = [(i, i + 1) for i in range(n - 1)]
        if closed:
            pairs.append((n - 1, 0))
        for i0, i1 in pairs:
            r0, r1 = rings[i0], rings[i1]
            for k in range(segs):
                kn = (k + 1) % segs
                sub.faces.new((r0[k], r0[kn], r1[kn], r1[k]))

        if cap and not closed:
            sub.faces.new(list(reversed(rings[0])))
            sub.faces.new(rings[-1])

        self._merge_sub(sub, mat, smooth=True, sharp_deg=sharp_deg)

    def add_chamfer_slab(
        self,
        center: tuple,
        size: tuple,
        mat: str,
        chamfer: float = 0.010,
        front_axis: str = "-Z",
        rot: tuple = (0.0, 0.0, 0.0),
        sharp_deg: float = 42.0,
    ):
        """
        Build a lean 12-tri (6-quad) chiseled ashlar stone / acoustic fascia slat:
        back face stays flush at full (w, h), front face is inset by `chamfer` for crisp
        architectural light catch without wasting 32 hidden rear bevel triangles!
        """
        sx, sy, sz = size
        hx, hy, hz = sx * 0.5, sy * 0.5, sz * 0.5
        c = min(chamfer, hx * 0.42, hy * 0.42, hz * 0.45)

        if front_axis == "-Z":
            local_pts = [
                (-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz),
                (-hx + c, -hy + c, -hz), (hx - c, -hy + c, -hz), (hx - c, hy - c, -hz), (-hx + c, hy - c, -hz),
            ]
        elif front_axis == "+X":
            local_pts = [
                (-hx, -hy, -hz), (-hx, -hy, hz), (-hx, hy, hz), (-hx, hy, -hz),
                (hx, -hy + c, -hz + c), (hx, -hy + c, hz - c), (hx, hy - c, hz - c), (hx, hy - c, -hz + c),
            ]
        elif front_axis == "-X":
            local_pts = [
                (hx, -hy, hz), (hx, -hy, -hz), (hx, hy, -hz), (hx, hy, hz),
                (-hx, -hy + c, hz - c), (-hx, -hy + c, -hz + c), (-hx, hy - c, -hz + c), (-hx, hy - c, hz - c),
            ]
        else:
            raise ValueError(front_axis)

        sub = bmesh.new()
        verts = [sub.verts.new(unity_xform(p, center, rot)) for p in local_pts]
        faces_idx = [
            (0, 1, 2, 3),
            (7, 6, 5, 4),
            (0, 4, 5, 1),
            (1, 5, 6, 2),
            (2, 6, 7, 3),
            (3, 7, 4, 0),
        ]
        for fi in faces_idx:
            sub.faces.new([verts[i] for i in fi])
        self._merge_sub(sub, mat, smooth=True, sharp_deg=sharp_deg)

    def add_cushion(
        self,
        center: tuple,
        size: tuple,
        mat: str,
        rot: tuple = (0.0, 0.0, 0.0),
        dome_axis: str = "Y",
        corner_r_ratio: float = 0.22,
        corner_segs: int = 2,
        crown_top: float = 0.18,
        crown_bot: float = 0.12,
        waist_pinch: float = 0.0,
        curve_z_by_x: float = 0.0,
        curve_y_by_x: float = 0.0,
        sharp_deg: float = 72.0,
    ):
        """
        Build a genuinely plush, organic, 100% manifold upholstered cushion/pillow
        centered at `center` with exact local extents `size = (sx, sy, sz)`.
        - dome_axis == 'Y': horizontal cushion (seat, armrest pad) — rounded rect in (X, Z), puffy dome along ±Y!
        - dome_axis == 'Z': upright cushion (backrest, bolster, throw pillow) — rounded rect in (X, Y), puffy dome along ±Z!
        """
        sx, sy, sz = size
        if dome_axis == "Y":
            plan_u, plan_v, thick = sx, sz, sy
        elif dome_axis == "Z":
            plan_u, plan_v, thick = sx, sy, sz
        else:
            raise ValueError(f"Unsupported dome_axis: {dome_axis}")

        r_c = min(plan_u, plan_v) * corner_r_ratio
        base_2d = rounded_rect_2d(plan_u, plan_v, r=r_c, corner_segs=corner_segs)
        n = len(base_2d)
        ht = thick * 0.5

        pos_edge = 1.0 - crown_top
        neg_edge = -1.0 + crown_bot
        eq_scale = 1.0 - waist_pinch
        # Smooth 7-level plush pillow dome (zero octagonal corner clipping!)
        rings_spec = [
            (0.0, -1.0, True),
            (0.76, neg_edge, False),
            (0.975, neg_edge * 0.42, False),
            (eq_scale, 0.0, False),
            (0.975, pos_edge * 0.42, False),
            (0.76, pos_edge, False),
            (0.0, 1.0, True),
        ]

        sub = bmesh.new()
        rings = []
        pole_flags = []
        hx = max(sx * 0.5, 1e-5)

        for r_scale, t_norm, is_pole in rings_spec:
            if is_pole:
                loc = (0.0, t_norm * ht, 0.0) if dome_axis == "Y" else (0.0, 0.0, t_norm * ht)
                v = sub.verts.new(unity_xform(loc, center, rot))
                rings.append([v])
                pole_flags.append(True)
            else:
                ring = []
                for pu, pv in base_2d:
                    lu = pu * r_scale
                    lv = pv * r_scale
                    if dome_axis == "Y":
                        lx, ly, lz = lu, t_norm * ht, lv
                    else:
                        lx, ly, lz = lu, lv, t_norm * ht
                    x_frac = (lx / hx) ** 2
                    ly = ly + curve_y_by_x * x_frac
                    lz = lz + curve_z_by_x * x_frac
                    ring.append(sub.verts.new(unity_xform((lx, ly, lz), center, rot)))
                rings.append(ring)
                pole_flags.append(False)

        for i in range(len(rings) - 1):
            p0, p1 = pole_flags[i], pole_flags[i + 1]
            r0, r1 = rings[i], rings[i + 1]
            if p0 and not p1:
                pole = r0[0]
                for k in range(n):
                    kn = (k + 1) % n
                    sub.faces.new((pole, r1[k], r1[kn]))
            elif not p0 and p1:
                pole = r1[0]
                for k in range(n):
                    kn = (k + 1) % n
                    sub.faces.new((r0[k], r0[kn], pole))
            else:
                for k in range(n):
                    kn = (k + 1) % n
                    sub.faces.new((r0[k], r0[kn], r1[kn], r1[k]))

        self._merge_sub(sub, mat, smooth=True, sharp_deg=sharp_deg)

    def add_loft(
        self,
        rings_u: list,
        mat: str,
        cap_start: bool = True,
        cap_end: bool = True,
        tip_start_u: tuple = None,
        tip_end_u: tuple = None,
        sharp_deg: float = 55.0,
    ):
        """
        Loft a closed watertight surface through a sequence of Unity 3D point rings
        (all rings same length M >= 3), optionally welding to start/end tip poles.
        """
        m = len(rings_u[0])
        assert all(len(r) == m for r in rings_u)
        sub = bmesh.new()
        bm_rings = [[sub.verts.new(u2b(*pt)) for pt in ring] for ring in rings_u]

        for i in range(len(bm_rings) - 1):
            r0, r1 = bm_rings[i], bm_rings[i + 1]
            for k in range(m):
                kn = (k + 1) % m
                sub.faces.new((r0[k], r0[kn], r1[kn], r1[k]))

        if tip_start_u is not None:
            pole = sub.verts.new(u2b(*tip_start_u))
            r0 = bm_rings[0]
            for k in range(m):
                kn = (k + 1) % m
                sub.faces.new((pole, r0[kn], r0[k]))
        elif cap_start:
            sub.faces.new(list(reversed(bm_rings[0])))

        if tip_end_u is not None:
            pole = sub.verts.new(u2b(*tip_end_u))
            rl = bm_rings[-1]
            for k in range(m):
                kn = (k + 1) % m
                sub.faces.new((rl[k], rl[kn], pole))
        elif cap_end:
            sub.faces.new(bm_rings[-1])

        self._merge_sub(sub, mat, smooth=True, sharp_deg=sharp_deg)

    def add_swept_plan_extrusion(
        self,
        path_xz: list,
        profile_ny: list,
        mat: str,
        cap_ends: bool = True,
        sharp_deg: float = 42.0,
    ):
        """
        Sweep a closed 2D cross-section profile `[(n_offset, y), ...]` along an ordered 2D path
        in Unity XZ `[(x, z), ...]`. Outward horizontal normal points to the RIGHT of path travel
        (from left-rear -> front-left -> front-right -> right-rear, outward normal faces -X/-Z/+X!).
        Produces 100% clean manifold quads with exact mitered bevel profiles along curved bars!
        """
        n_pts = len(path_xz)
        m = len(profile_ny)
        assert n_pts >= 2 and m >= 3

        # Compute clean 2D unit outward normals (right-hand side of travel in XZ)
        # Travel dir (dx, dz): rotate 90 deg right -> (dz, -dx)? Check:
        # Travelling from (-2, +0.5) -> (-2, -0.5): dir = (0, -1). Outward left is (-1, 0) = (dz, -dx)!
        # Travelling across front (-2, -0.5) -> (+2, -0.5): dir = (+1, 0). Outward front is (0, -1) = (dz, -dx)!
        # Travelling back (+2, -0.5) -> (+2, +0.5): dir = (0, +1). Outward right is (+1, 0) = (dz, -dx)!
        normals = []
        for i in range(n_pts):
            if i == 0:
                dx = path_xz[1][0] - path_xz[0][0]
                dz = path_xz[1][1] - path_xz[0][1]
                L = math.hypot(dx, dz)
                normals.append((dz / L, -dx / L))
            elif i == n_pts - 1:
                dx = path_xz[-1][0] - path_xz[-2][0]
                dz = path_xz[-1][1] - path_xz[-2][1]
                L = math.hypot(dx, dz)
                normals.append((dz / L, -dx / L))
            else:
                dx0 = path_xz[i][0] - path_xz[i - 1][0]
                dz0 = path_xz[i][1] - path_xz[i - 1][1]
                L0 = math.hypot(dx0, dz0)
                n0 = (dz0 / L0, -dx0 / L0)
                dx1 = path_xz[i + 1][0] - path_xz[i][0]
                dz1 = path_xz[i + 1][1] - path_xz[i][1]
                L1 = math.hypot(dx1, dz1)
                n1 = (dz1 / L1, -dx1 / L1)
                mx, mz = n0[0] + n1[0], n0[1] + n1[1]
                mL = math.hypot(mx, mz)
                mx, mz = mx / mL, mz / mL
                dot = max(0.55, mx * n0[0] + mz * n0[1])
                # Miter scale keeps uniform section thickness around gentle curve segments
                normals.append((mx / dot, mz / dot))

        rings = []
        for (px, pz), (nx, nz) in zip(path_xz, normals):
            ring = [(px + nx * n_off, y_val, pz + nz * n_off) for n_off, y_val in profile_ny]
            rings.append(ring)

        self.add_loft(rings, mat=mat, cap_start=cap_ends, cap_end=cap_ends, sharp_deg=sharp_deg)

    def add_curved_arc_shell(
        self,
        radius_inner: float,
        thickness: float,
        arc_span_deg: float,
        center_angle_deg: float,
        y_bot: float,
        y_top: float,
        center_xz: tuple,
        mat: str,
        segs_arc: int = 14,
        tilt_out_top: float = 0.025,
        side_height_drop: float = 0.035,
        bevel_rim: float = 0.005,
        sharp_deg: float = 52.0,
    ):
        """
        Build a sleek curved ergonomic backrest arc shell (swept curved wall with tapered side wings
        and smooth chamfered upper/lower rim) centered at `center_xz` in Unity space.
        Angle 0 deg = +X, 90 deg = +Z (rear for -Z facing prop), 180 deg = -X, 270 deg = -Z.
        """
        cx, cz = center_xz
        a0 = math.radians(center_angle_deg - arc_span_deg * 0.5)
        a1 = math.radians(center_angle_deg + arc_span_deg * 0.5)

        # Build 6-point chamfered vertical cross-section at each arc station (watertight loft!)
        rings = []
        for i in range(segs_arc + 1):
            t = i / segs_arc
            ang = a0 + (a1 - a0) * t
            # Smooth cosine taper at the two side ends for graceful sculpted backrest silhouette
            edge_u = abs(2.0 * t - 1.0)  # 0 at center, 1 at side tips
            y_hi = y_top - side_height_drop * (edge_u ** 2.2)
            y_lo = y_bot + side_height_drop * 0.25 * (edge_u ** 2.0)
            c, s = math.cos(ang), math.sin(ang)

            ri_b = radius_inner
            ro_b = radius_inner + thickness
            ri_t = radius_inner + tilt_out_top
            ro_t = radius_inner + thickness + tilt_out_top
            b = min(bevel_rim, thickness * 0.32, (y_hi - y_lo) * 0.25)

            # 6-point sleek chamfered cross section (crisp specular rims, lean tri count!)
            sec_ry = [
                (ri_b, y_lo),
                (ro_b, y_lo),
                (ro_t, y_hi - b),
                (ro_t - b, y_hi),
                (ri_t + b, y_hi),
                (ri_t, y_hi - b),
            ]
            ring = [(cx + r * c, yv, cz + r * s) for r, yv in sec_ry]
            rings.append(ring)

        self.add_loft(rings, mat=mat, cap_start=True, cap_end=True, sharp_deg=sharp_deg)

    def add_fluted_cylinder(
        self,
        r_base: float,
        r_amp: float,
        flutes: int,
        y_bot: float,
        y_top: float,
        center_xz: tuple,
        mat: str,
        segs_per_flute: int = 3,
        cap_bevel: float = 0.008,
        sharp_deg: float = 52.0,
    ):
        """Build a true Art-Deco fluted vertical glass diffuser cylinder with beveled top/bottom collars."""
        cx, cz = center_xz
        total_segs = flutes * segs_per_flute
        b = min(cap_bevel, (y_top - y_bot) * 0.15)
        y_levels = [
            (y_bot, 0.88, 0.25),
            (y_bot + b, 1.0, 1.0),
            (y_top - b, 1.0, 1.0),
            (y_top, 0.88, 0.25),
        ]
        rings = []
        for yv, r_scale, amp_scale in y_levels:
            ring = []
            for k in range(total_segs):
                th = (2.0 * math.pi * k) / total_segs
                r = (r_base + r_amp * amp_scale * math.cos(flutes * th)) * r_scale
                ring.append((cx + r * math.cos(th), yv, cz + r * math.sin(th)))
            rings.append(ring)

        self.add_loft(
            rings,
            mat=mat,
            tip_start_u=(cx, y_bot, cz),
            tip_end_u=(cx, y_top, cz),
            sharp_deg=sharp_deg,
        )

    def apply_box_uvs(self, scale: float = 1.0):
        """Apply deterministic real-world-scale cubic/box UV projection to all faces."""
        uv_layer = self.bm.loops.layers.uv.verify()
        self.bm.normal_update()
        for f in self.bm.faces:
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
# 6 SCULPTED SHOWCASE WORLD PROPS (EXACT UNITY METERS)
# ==============================================================================

def build_cabin_fireplace():
    """
    1. TW_Cabin_Fireplace.fbx (~2,200-2,800 tris)
    Alpine modern chalet stacked-stone & walnut hearth:
      2.80m W x 2.65m H x 0.96m D, floor-grounded min_y == 0.000, front facing -Z.
    Materials:
      TW_Mat_StoneHearth, TW_Mat_WarmTimber, TW_Mat_DarkIron,
      TW_Mat_Firewood, TW_Mat_EmberGlow (exclusive glowing fire slot).
    """
    b = UnityMeshBuilder("TW_Cabin_Fireplace")

    # 1. Recessed shadow toe-kick stone plinth touching exact Y = 0.000 (Y = 0.000 .. 0.145)
    b.add_beveled_box(
        center=(0.0, 0.0725, 0.04), size=(2.60, 0.145, 0.86),
        mat="TW_Mat_StoneHearth", bevel=0.010, segments=1,
    )
    # Stepped sub-molding transition course under hearth slab
    b.add_beveled_box(
        center=(0.0, 0.150, 0.02), size=(2.70, 0.036, 0.90),
        mat="TW_Mat_StoneHearth", bevel=0.008, segments=1,
    )
    # Thick overhanging chamfered alpine hearth bench slab (EXACT 2.80m W x 0.15m H x 0.96m D!)
    b.add_beveled_box(
        center=(0.0, 0.235, 0.0), size=(2.80, 0.150, 0.96),
        mat="TW_Mat_StoneHearth", bevel=0.022, segments=2,
    )
    # Raised inner hearth stone apron sill right in front of the firebox
    b.add_beveled_box(
        center=(0.0, 0.322, -0.23), size=(1.54, 0.034, 0.28),
        mat="TW_Mat_StoneHearth", bevel=0.008, segments=1,
    )

    # 2. Solid stone rear & side core body (leaving deep open firebox bay!)
    b.add_beveled_box(
        center=(0.0, 0.90, 0.38), size=(2.32, 1.20, 0.20),
        mat="TW_Mat_StoneHearth", bevel=0.0, segments=0,
    )
    for sx in (-1.0, 1.0):
        b.add_beveled_box(
            center=(sx * 0.92, 0.89, 0.19), size=(0.50, 1.18, 0.58),
            mat="TW_Mat_StoneHearth", bevel=0.010, segments=1,
        )
    b.add_beveled_box(
        center=(0.0, 1.305, 0.19), size=(2.34, 0.35, 0.58),
        mat="TW_Mat_StoneHearth", bevel=0.008, segments=1,
    )

    # 3. Chiseled staggered stacked-stone ashlar veneer blocks with crisp mortar reveals!
    # Using lean 12-tri chiseled ashlar blocks so every stone face catches speculars with crisp mortar shadows!
    course_ys = [0.39, 0.56, 0.73, 0.90, 1.07]
    for ci, cy in enumerate(course_ys):
        odd = (ci % 2 == 1)
        for sx in (-1.0, 1.0):
            if odd:
                splits = [(sx * 0.78, 0.26, -0.116), (sx * 1.06, 0.28, -0.104)]
            else:
                splits = [(sx * 0.82, 0.34, -0.105), (sx * 1.10, 0.20, -0.120)]
            for bx, bw, bz in splits:
                b.add_chamfer_slab(
                    center=(bx, cy, bz), size=(bw - 0.012, 0.154, 0.088),
                    mat="TW_Mat_StoneHearth", chamfer=0.016, front_axis="-Z",
                )
            # Side-return stacked stone blocks on outer ±X faces of piers
            z_off = 0.04 if odd else -0.02
            b.add_chamfer_slab(
                center=(sx * 1.192, cy, 0.16 + z_off), size=(0.068, 0.154, 0.44),
                mat="TW_Mat_StoneHearth", chamfer=0.014, front_axis="+X" if sx > 0 else "-X",
            )

    # Keystone / lintel arch stone course above firebox (Y = 1.245, 5 chiseled header blocks!)
    lintel_blocks = [
        (-0.88, 0.46, 0.175, -0.114),
        (-0.42, 0.42, 0.182, -0.122),
        (0.00, 0.36, 0.206, -0.136),  # Proud central alpine keystone!
        (0.42, 0.42, 0.182, -0.122),
        (0.88, 0.46, 0.175, -0.114),
    ]
    for lx, lw, lh, lz in lintel_blocks:
        b.add_chamfer_slab(
            center=(lx, 1.245, lz), size=(lw - 0.014, lh, 0.102),
            mat="TW_Mat_StoneHearth", chamfer=0.018, front_axis="-Z",
        )
    # Upper frieze stone course tucked under walnut mantel (Y = 1.405)
    for fx, fw, fz in [(-0.84, 0.56, -0.106), (-0.22, 0.62, -0.116), (0.38, 0.54, -0.106), (0.92, 0.48, -0.116)]:
        b.add_chamfer_slab(
            center=(fx, 1.405, fz), size=(fw - 0.012, 0.128, 0.092),
            mat="TW_Mat_StoneHearth", chamfer=0.015, front_axis="-Z",
        )

    # 4. Thick Carved Walnut Mantelpiece Timber Beam & Sculpted Corbels (TW_Mat_WarmTimber)
    b.add_beveled_box(
        center=(0.0, 1.568, -0.12), size=(2.64, 0.175, 0.44),
        mat="TW_Mat_WarmTimber", bevel=0.018, segments=2,
    )
    b.add_beveled_box(
        center=(0.0, 1.462, -0.10), size=(2.46, 0.044, 0.34),
        mat="TW_Mat_WarmTimber", bevel=0.008, segments=1,
    )
    # Twin sculpted cantilevered walnut corbel brackets supporting mantel ends
    corbel_prof = [
        (-0.08, 1.26),
        (-0.08, 1.48),
        (-0.30, 1.48),
        (-0.30, 1.42),
        (-0.20, 1.36),
        (-0.14, 1.26),
    ]
    for sx in (-0.98, 0.98):
        b.add_prism_extrude(
            corbel_prof, depth=0.14, center=(sx, 0.0, 0.0),
            mat="TW_Mat_WarmTimber", axis="X", bevel=0.009, segments=1,
        )

    # 5. Tapered Stone Chimney Breast rising cleanly from Y = 1.65 to EXACT Y = 2.650m!
    b.add_beveled_box(
        center=(0.0, 2.125, 0.14), size=(2.12, 0.96, 0.68),
        mat="TW_Mat_StoneHearth", bevel=0.014, segments=1,
        taper_top=(1.80 / 2.12, 0.54 / 0.68), rake_top_z=0.070,
    )
    # 3 stepped architectural stacked-stone relief courses wrapping front AND sides of the tapered chimney breast!
    chimney_bands = [
        (1.79, 2.08, 0.66, 0.145, 0.172),
        (2.05, 1.98, 0.62, 0.165, 0.172),
        (2.31, 1.88, 0.58, 0.185, 0.172),
    ]
    for bi, (by, bw, bd, bz, bh) in enumerate(chimney_bands):
        # 3 staggered ashlar blocks across front face with crisp mortar reveals & slight depth relief
        if bi % 2 == 0:
            splits = [(-bw * 0.34, bw * 0.30, -0.024), (0.0, bw * 0.34, -0.014), (bw * 0.34, bw * 0.30, -0.026)]
        else:
            splits = [(-bw * 0.25, bw * 0.46, -0.016), (bw * 0.25, bw * 0.46, -0.025)]
        for bx, sw, dz_proud in splits:
            b.add_chamfer_slab(
                center=(bx, by, bz - bd * 0.5 + dz_proud + 0.015),
                size=(sw - 0.014, bh - 0.012, 0.060), mat="TW_Mat_StoneHearth", chamfer=0.014, front_axis="-Z",
            )
        # Matching wrap-around stone return blocks on ±X chimney flanks!
        for sx in (-1.0, 1.0):
            b.add_chamfer_slab(
                center=(sx * (bw * 0.5 + 0.006), by, bz + (0.02 if bi % 2 else -0.02)),
                size=(0.056, bh - 0.012, bd * 0.78),
                mat="TW_Mat_StoneHearth", chamfer=0.013, front_axis="+X" if sx > 0 else "-X",
            )
    # Crisp chamfered architectural stone crown coping cap touching EXACT Y = 2.650m!
    b.add_beveled_box(
        center=(0.0, 2.6075, 0.19), size=(1.94, 0.085, 0.58),
        mat="TW_Mat_StoneHearth", bevel=0.014, segments=2,
    )

    # 6. Recessed Blackened Cast-Iron Firebox & Forged Iron Log Grate (TW_Mat_DarkIron)
    b.add_hollow_frame(
        inner_w=1.22, inner_h=0.78, border_w=0.055, border_h=0.055, depth=0.075,
        center=(0.0, 0.72, -0.128), mat="TW_Mat_DarkIron",
        bevel=0.008, segments=1, front_inset_w=0.012, front_inset_h=0.012,
    )
    b.add_beveled_box(
        center=(0.0, 0.320, 0.08), size=(1.26, 0.024, 0.46),
        mat="TW_Mat_DarkIron", bevel=0.0, segments=0,
    )
    b.add_beveled_box(
        center=(0.0, 0.72, 0.265), size=(1.10, 0.80, 0.036),
        mat="TW_Mat_DarkIron", bevel=0.0, segments=0,
    )
    # 3 proud forged relief ribs on cast-iron fireback
    for rx in (-0.30, 0.0, 0.30):
        b.add_chamfer_slab(
            center=(rx, 0.71, 0.244), size=(0.030, 0.66, 0.018),
            mat="TW_Mat_DarkIron", chamfer=0.005, front_axis="-Z",
        )
    for sx in (-1.0, 1.0):
        b.add_beveled_box(
            center=(sx * 0.59, 0.72, 0.08), size=(0.036, 0.80, 0.40),
            mat="TW_Mat_DarkIron", bevel=0.0, segments=0,
            rot=(0.0, sx * 12.0, 0.0),
        )
    b.add_beveled_box(
        center=(0.0, 1.11, 0.09), size=(1.24, 0.042, 0.40),
        mat="TW_Mat_DarkIron", bevel=0.0, segments=0,
        rot=(-10.0, 0.0, 0.0),
    )

    # Forged Iron Log Grate (Y = 0.33 .. 0.49)
    for gz in (-0.06, 0.14):
        b.add_beveled_box(
            center=(0.0, 0.405, gz), size=(0.82, 0.022, 0.024),
            mat="TW_Mat_DarkIron", bevel=0.0, segments=0,
        )
    for gx in (-0.35, 0.35):
        for gz in (-0.06, 0.14):
            b.add_beveled_box(
                center=(gx, 0.368, gz), size=(0.028, 0.076, 0.028),
                mat="TW_Mat_DarkIron", bevel=0.0, segments=0,
            )
    # 5 forged U-cradle crossbars with upturned front log-retainer prongs & forged iron andiron finials!
    for gx in (-0.32, -0.16, 0.0, 0.16, 0.32):
        b.add_curved_tube(
            [
                (gx, 0.515, -0.112),
                (gx, 0.418, -0.080),
                (gx, 0.418, 0.145),
                (gx, 0.485, 0.172),
            ],
            radius=0.011,
            mat="TW_Mat_DarkIron",
            segs=6,
            cap=True,
        )
    # Pair of sculpted forged-iron hearth andiron ball-finials flanking the grate front!
    andiron_prof = [
        (0.0, 0.330), (0.042, 0.330), (0.036, 0.355), (0.018, 0.380),
        (0.016, 0.495), (0.032, 0.525), (0.036, 0.555), (0.024, 0.580), (0.0, 0.592),
    ]
    for ax in (-0.43, 0.43):
        b.add_lathe(andiron_prof, center=(ax, 0.0, -0.095), mat="TW_Mat_DarkIron", segs=10, axis="Y")

    # 7. Sculpted Stacked Split Firewood Logs (TW_Mat_Firewood)
    def add_split_log(p0, p1, radius, split_flat=True, seed_phase=0.0):
        v0 = u2b(*p0)
        v1 = u2b(*p1)
        d = (v1 - v0).normalized()
        up = Vector((0.0, 0.0, 1.0)) if abs(d.z) < 0.9 else Vector((1.0, 0.0, 0.0))
        u_ax = d.cross(up).normalized()
        v_ax = d.cross(u_ax).normalized()

        segs = 8
        rings = []
        for s_idx, t in enumerate((0.0, 0.34, 0.67, 1.0)):
            center_b = v0.lerp(v1, t)
            taper = 1.0 - 0.10 * t + 0.04 * math.sin(t * math.pi + seed_phase)
            ring = []
            for k in range(segs):
                th = (2.0 * math.pi * k) / segs + seed_phase
                r_mod = radius * taper * (1.0 + 0.09 * math.cos(3.0 * th + s_idx * 0.7))
                cx_l = math.cos(th) * r_mod
                cy_l = math.sin(th) * r_mod
                if split_flat and cy_l < -radius * 0.35:
                    cy_l = -radius * 0.35
                pt_b = center_b + u_ax * cx_l + v_ax * cy_l
                ring.append(tuple(b2u(pt_b)))
            rings.append(ring)
        b.add_loft(rings, mat="TW_Mat_Firewood", cap_start=True, cap_end=True, sharp_deg=48.0)

    add_split_log((-0.34, 0.465, 0.08), (0.34, 0.475, 0.06), 0.062, split_flat=False, seed_phase=0.3)
    add_split_log((-0.30, 0.460, -0.02), (0.28, 0.468, -0.03), 0.056, split_flat=True, seed_phase=1.2)
    add_split_log((-0.26, 0.545, 0.06), (0.22, 0.525, -0.04), 0.054, split_flat=True, seed_phase=2.4)
    add_split_log((-0.18, 0.530, -0.04), (0.28, 0.565, 0.08), 0.050, split_flat=True, seed_phase=3.8)
    add_split_log((-0.14, 0.595, 0.05), (0.16, 0.625, 0.01), 0.044, split_flat=True, seed_phase=5.1)

    # 8. Glowing Ember Bed & Stylized Sculpted Flame-Core (TW_Mat_EmberGlow — EXCLUSIVE!)
    ember_rings = []
    segs_e = 10
    for level_idx, (y_e, rx_e, rz_e) in enumerate([
        (0.332, 0.38, 0.16),
        (0.382, 0.32, 0.13),
        (0.428, 0.18, 0.08),
    ]):
        ring = []
        for k in range(segs_e):
            th = (2.0 * math.pi * k) / segs_e
            jitter = 1.0 + 0.10 * math.sin(3.0 * th + level_idx * 1.1)
            ring.append((rx_e * jitter * math.cos(th), y_e, 0.03 + rz_e * jitter * math.sin(th)))
        ember_rings.append(ring)
    b.add_loft(
        ember_rings,
        mat="TW_Mat_EmberGlow",
        tip_start_u=(0.0, 0.332, 0.03),
        tip_end_u=(0.0, 0.452, 0.03),
        sharp_deg=60.0,
    )

    def add_flame_tongue(base_u, height, rx, rz, bend_x, bend_z, twist=0.4):
        bx, by, bz = base_u
        rings = []
        segs_f = 5
        for tf, sc in ((0.18, 0.92), (0.52, 0.78), (0.80, 0.34)):
            cx_f = bx + bend_x * (tf ** 1.5)
            cy_f = by + height * tf
            cz_f = bz + bend_z * (tf ** 1.5)
            ring = []
            for k in range(segs_f):
                th = (2.0 * math.pi * k) / segs_f + twist * tf
                ring.append((cx_f + rx * sc * math.cos(th), cy_f, cz_f + rz * sc * math.sin(th)))
            rings.append(ring)
        b.add_loft(
            rings,
            mat="TW_Mat_EmberGlow",
            tip_start_u=(bx, by, bz),
            tip_end_u=(bx + bend_x, by + height, bz + bend_z),
            sharp_deg=65.0,
        )

    add_flame_tongue((0.00, 0.44, 0.03), 0.40, 0.090, 0.052, 0.035, -0.02, twist=0.5)
    add_flame_tongue((-0.14, 0.45, 0.02), 0.32, 0.070, 0.044, -0.032, 0.015, twist=-0.4)
    add_flame_tongue((0.15, 0.45, 0.04), 0.30, 0.066, 0.042, 0.028, -0.018, twist=0.6)
    add_flame_tongue((-0.04, 0.48, -0.02), 0.25, 0.055, 0.036, 0.018, -0.022, twist=-0.3)

    mount = {
        "pivot": "Floor-grounded bottom center (min_y == 0.000); front hearth & fire face -Z; rear flush at Z = +0.480",
        "facing": "-Z",
        "mantel_top_y": 1.655,
        "firebox_center": [0.0, 0.62, 0.03],
        "exclusive_glow_slot": "TW_Mat_EmberGlow",
    }
    return b, mount


def build_cabin_armchair():
    """
    2. TW_Cabin_Armchair.fbx (~1,500-2,000 tris)
    Cozy alpine chalet lounge armchair:
      0.96m W x 0.88m H x 0.94m D, floor-grounded min_y == 0.000, front facing -Z.
    Materials:
      TW_Mat_WarmTimber, TW_Mat_WarmLeather, TW_Mat_FabricAccent.
    """
    b = UnityMeshBuilder("TW_Cabin_Armchair")

    def add_splayed_leg(p_bot, p_top, r_bot, r_top, segs=8):
        """Splayed turned hardwood leg with level horizontal floor-contact foot at EXACT y = p_bot[1] == 0.000!"""
        rings = []
        for t, r in ((0.0, r_bot), (0.04, r_bot * 1.04), (0.52, (r_bot + r_top) * 0.52), (1.0, r_top)):
            cx = p_bot[0] + (p_top[0] - p_bot[0]) * t
            cy = p_bot[1] + (p_top[1] - p_bot[1]) * t
            cz = p_bot[2] + (p_top[2] - p_bot[2]) * t
            ring = [
                (cx + r * math.cos(2.0 * math.pi * k / segs), cy, cz + r * math.sin(2.0 * math.pi * k / segs))
                for k in range(segs)
            ]
            rings.append(ring)
        b.add_loft(rings, mat="TW_Mat_WarmTimber", cap_start=True, cap_end=True, sharp_deg=48.0)

    # 1. Sculpted Alpine Walnut Hardwood Frame (TW_Mat_WarmTimber)
    # 4 tapered splayed hardwood legs touching EXACT Y = 0.000!
    for sx in (-1.0, 1.0):
        add_splayed_leg((sx * 0.405, 0.000, -0.405), (sx * 0.390, 0.560, -0.340), 0.023, 0.031, segs=8)
        add_splayed_leg((sx * 0.405, 0.000, 0.435), (sx * 0.390, 0.545, 0.320), 0.023, 0.031, segs=8)
        # Sculpted angled side lower stretcher rail
        b.add_beveled_box(
            center=(sx * 0.396, 0.255, -0.01), size=(0.042, 0.068, 0.72),
            mat="TW_Mat_WarmTimber", bevel=0.009, segments=1,
            rot=(5.0, 0.0, 0.0),
        )
        # Sculpted solid walnut upper side arm-beam with curved front grip nose
        arm_rail_prof = [
            (-0.395, 0.530),
            (-0.425, 0.555),
            (-0.410, 0.585),
            (0.355, 0.560),
            (0.375, 0.530),
            (0.340, 0.512),
            (-0.355, 0.525),
        ]
        b.add_prism_extrude(
            arm_rail_prof, depth=0.064, center=(sx * 0.395, 0.0, 0.0),
            mat="TW_Mat_WarmTimber", axis="X", bevel=0.009, segments=1,
        )
        # Angled rear backrest timber side stile
        add_splayed_leg((sx * 0.382, 0.255, 0.345), (sx * 0.382, 0.770, 0.448), 0.024, 0.020, segs=8)

    # Under-seat sculpted front & rear hardwood apron beams
    b.add_beveled_box(
        center=(0.0, 0.285, -0.345), size=(0.76, 0.068, 0.046),
        mat="TW_Mat_WarmTimber", bevel=0.008, segments=1,
    )
    b.add_beveled_box(
        center=(0.0, 0.230, 0.320), size=(0.76, 0.066, 0.046),
        mat="TW_Mat_WarmTimber", bevel=0.008, segments=1,
    )
    # Recessed slatted timber seat deck supporting the plush seat cushion
    for sz in (-0.18, 0.02, 0.20):
        b.add_beveled_box(
            center=(0.0, 0.260 - sz * 0.085, sz), size=(0.74, 0.026, 0.095),
            mat="TW_Mat_WarmTimber", bevel=0.0, segments=0,
            rot=(5.0, 0.0, 0.0),
        )
    # Sculpted rear horizontal top & mid timber backrest rails
    b.add_beveled_box(
        center=(0.0, 0.755, 0.436), size=(0.78, 0.056, 0.036),
        mat="TW_Mat_WarmTimber", bevel=0.008, segments=1,
        rot=(14.0, 0.0, 0.0),
    )
    b.add_beveled_box(
        center=(0.0, 0.520, 0.376), size=(0.78, 0.052, 0.034),
        mat="TW_Mat_WarmTimber", bevel=0.008, segments=1,
        rot=(14.0, 0.0, 0.0),
    )

    # 2. Plush Beveled Seat Cushion & Reclined Ergonomic Backrest (TW_Mat_WarmLeather)
    # Exact outer envelope: 0.96m W (X ±0.480) x 0.88m H (Y 0..0.880) x 0.94m D (Z -0.470..+0.470)!
    b.add_cushion(
        center=(0.0, 0.372, -0.070), size=(0.74, 0.180, 0.822),
        mat="TW_Mat_WarmLeather", rot=(5.0, 0.0, 0.0), dome_axis="Y",
        corner_r_ratio=0.18, corner_segs=3, crown_top=0.22, crown_bot=0.12,
        waist_pinch=0.025, curve_y_by_x=0.012,
    )
    # Upright backrest uses dome_axis='Z' -> smooth tailored rounded-rectangle silhouette in (X, Y) puffing forward!
    b.add_cushion(
        center=(0.0, 0.637, 0.308), size=(0.73, 0.502, 0.185),
        mat="TW_Mat_WarmLeather", rot=(16.0, 0.0, 0.0), dome_axis="Z",
        corner_r_ratio=0.18, corner_segs=3, crown_top=0.24, crown_bot=0.28,
        waist_pinch=0.02, curve_z_by_x=-0.022,
    )
    # Sleek tailored padded leather armrests nestled cleanly atop walnut rails (outer X touches EXACT ±0.480m!)
    for sx in (-1.0, 1.0):
        b.add_cushion(
            center=(sx * 0.410, 0.592, -0.02), size=(0.140, 0.074, 0.68),
            mat="TW_Mat_WarmLeather", rot=(2.5, 0.0, 0.0), dome_axis="Y",
            corner_r_ratio=0.34, corner_segs=3, crown_top=0.28, crown_bot=0.14,
            waist_pinch=0.012,
        )

    # 3. Cozy Tucked Woven Accent Throw Pillow (TW_Mat_FabricAccent) — dome_axis='Z' for plump square pillow!
    b.add_cushion(
        center=(-0.155, 0.575, 0.118), size=(0.35, 0.33, 0.135),
        mat="TW_Mat_FabricAccent", rot=(22.0, 22.0, -8.0), dome_axis="Z",
        corner_r_ratio=0.20, corner_segs=3, crown_top=0.32, crown_bot=0.32,
        waist_pinch=0.055,
    )

    mount = {
        "pivot": "Floor-grounded bottom center (min_y == 0.000); front faces -Z",
        "facing": "-Z",
        "seat_height_y": 0.465,
    }
    return b, mount


def build_cinema_recliner():
    """
    3. TW_Cinema_Recliner.fbx (~1,700-2,200 tris)
    Authentic luxury VIP cinema theater recliner:
      0.84m W x 1.12m H x 0.98m D, floor-grounded min_y == 0.000,
      **FACING +Z TOWARD SCREEN!** (Backrest at -Z, leg-rest apron & cupholders at +Z!)
    Materials:
      TW_Mat_DarkIron, TW_Mat_CinemaVelvet, TW_Mat_BrushedMetal.
    """
    b = UnityMeshBuilder("TW_Cinema_Recliner")

    # 1. Heavy Floor Pedestal & Recline Undercarriage (TW_Mat_DarkIron)
    plinth_prof = rounded_rect_2d(0.64, 0.70, r=0.075, corner_segs=2)
    b.add_prism_extrude(
        plinth_prof, depth=0.046, center=(0.0, 0.023, -0.02),
        mat="TW_Mat_DarkIron", axis="Y", bevel=0.009, segments=1, bevel_cap_only=True,
    )
    b.add_beveled_box(
        center=(0.0, 0.152, -0.03), size=(0.54, 0.216, 0.56),
        mat="TW_Mat_DarkIron", bevel=0.012, segments=1,
        taper_top=(0.94, 0.94),
    )
    for sx in (-0.21, 0.21):
        b.add_beveled_box(
            center=(sx, 0.195, 0.26), size=(0.034, 0.058, 0.24),
            mat="TW_Mat_DarkIron", bevel=0.0, segments=0,
            rot=(12.0, 0.0, 0.0),
        )

    # 2. Plush Contoured Stadium Seat Cushion + Tailored 2-Tier Leg-Rest Apron (TW_Mat_CinemaVelvet)
    # Facing +Z: front of seat & extended leg-rest face +Z (reaches EXACT Z = +0.490)!
    b.add_cushion(
        center=(0.0, 0.372, 0.072), size=(0.555, 0.190, 0.600),
        mat="TW_Mat_CinemaVelvet", rot=(-4.0, 0.0, 0.0), dome_axis="Y",
        corner_r_ratio=0.16, corner_segs=2, crown_top=0.24, crown_bot=0.10,
        waist_pinch=0.02, curve_y_by_x=0.018,
    )
    # Tailored upper calf cushion & lower footrest pad (dome_axis='Z' for smooth rounded upholstery rolls!)
    b.add_cushion(
        center=(0.0, 0.288, 0.375), size=(0.542, 0.185, 0.135),
        mat="TW_Mat_CinemaVelvet", rot=(-24.0, 0.0, 0.0), dome_axis="Z",
        corner_r_ratio=0.24, corner_segs=2, crown_top=0.14, crown_bot=0.12,
    )
    b.add_cushion(
        center=(0.0, 0.158, 0.422), size=(0.534, 0.162, 0.118),
        mat="TW_Mat_CinemaVelvet", rot=(-22.0, 0.0, 0.0), dome_axis="Z",
        corner_r_ratio=0.24, corner_segs=2, crown_top=0.14, crown_bot=0.12,
    )

    # 3. Sculpted High-Back Ergonomic Backrest on -Z side (Lumbar Bolster + Mid-Back + Winged Headrest!)
    # Clean tailored rear shell backing (rear reaches EXACT Z = -0.490!)
    b.add_beveled_box(
        center=(0.0, 0.725, -0.365), size=(0.555, 0.67, 0.075),
        mat="TW_Mat_CinemaVelvet", bevel=0.022, segments=1,
        rot=(-15.0, 0.0, 0.0), taper_top=(0.94, 1.0),
    )
    # Zone A: Sculpted plush lower lumbar bolster (dome_axis='Z' -> smooth plush bolster roll facing +Z!)
    b.add_cushion(
        center=(0.0, 0.555, -0.245), size=(0.548, 0.235, 0.158),
        mat="TW_Mat_CinemaVelvet", rot=(-14.0, 0.0, 0.0), dome_axis="Z",
        corner_r_ratio=0.26, corner_segs=2, crown_top=0.15, crown_bot=0.14,
        curve_z_by_x=0.024,
    )
    # Zone B: Sculpted mid-thoracic back cushion with lateral cradling bolsters
    b.add_cushion(
        center=(0.0, 0.778, -0.305), size=(0.556, 0.262, 0.150),
        mat="TW_Mat_CinemaVelvet", rot=(-15.0, 0.0, 0.0), dome_axis="Z",
        corner_r_ratio=0.22, corner_segs=2, crown_top=0.14, crown_bot=0.12,
        curve_z_by_x=0.034,
    )
    # Zone C: Plush oversized VIP winged headrest pillow reaching EXACT Y = 1.120m!
    b.add_cushion(
        center=(0.0, 1.006, -0.354), size=(0.580, 0.212, 0.162),
        mat="TW_Mat_CinemaVelvet", rot=(-10.0, 0.0, 0.0), dome_axis="Z",
        corner_r_ratio=0.28, corner_segs=3, crown_top=0.16, crown_bot=0.14,
        curve_z_by_x=0.048,
    )

    # 4. Wide Dual Padded Armrests with Recessed Brushed-Metal Cupholders!
    # Outer width reaches EXACT ±0.420m (0.840m W)!
    for sx in (-1.0, 1.0):
        # Tapered sculpted theater armrest side body with sleek curved front apron profile!
        arm_body_prof = [
            (-0.375, 0.070),
            (0.320, 0.070),
            (0.355, 0.280),
            (0.365, 0.565),
            (0.335, 0.618),
            (-0.365, 0.618),
            (-0.380, 0.540),
        ]
        b.add_prism_extrude(
            arm_body_prof, depth=0.148, center=(sx * 0.345, 0.0, 0.0),
            mat="TW_Mat_CinemaVelvet", axis="X", bevel=0.018, segments=1,
        )
        # Plush padded top armrest pillow cushion sweeping cleanly back from cupholder console
        b.add_cushion(
            center=(sx * 0.345, 0.625, -0.105), size=(0.150, 0.098, 0.53),
            mat="TW_Mat_CinemaVelvet", rot=(0.0, 0.0, 0.0), dome_axis="Y",
            corner_r_ratio=0.36, corner_segs=2, crown_top=0.26, crown_bot=0.14,
        )
        # Sculpted rounded front armrest console bezel housing the recessed cupholder (+Z end)
        cup_pad_prof = rounded_rect_2d(0.148, 0.215, r=0.044, corner_segs=2)
        b.add_prism_extrude(
            cup_pad_prof, depth=0.072, center=(sx * 0.345, 0.618, 0.252),
            mat="TW_Mat_CinemaVelvet", axis="Y", bevel=0.014, segments=1, bevel_cap_only=True,
        )

        # Recessed Circular Cupholder embedded cleanly in each front armrest (+Z end)!
        cup_center = (sx * 0.345, 0.656, 0.255)
        cup_rim_prof = [
            (0.042, -0.024),
            (0.055, 0.000),
            (0.055, 0.008),
            (0.045, 0.011),
            (0.040, 0.004),
            (0.040, -0.024),
        ]
        b.add_lathe(
            cup_rim_prof, center=cup_center, mat="TW_Mat_BrushedMetal",
            segs=14, axis="Y", close_loop=True, sharp_deg=45.0,
        )
        cup_well_prof = [
            (0.0, -0.046),
            (0.038, -0.046),
            (0.040, 0.004),
            (0.035, 0.004),
            (0.033, -0.040),
            (0.0, -0.040),
        ]
        b.add_lathe(
            cup_well_prof, center=cup_center, mat="TW_Mat_DarkIron",
            segs=14, axis="Y", close_loop=False, sharp_deg=45.0,
        )

    # Brushed-metal electric recline switch plate recessed flush into right armrest cheek (stays <= +0.420!)
    b.add_beveled_box(
        center=(0.415, 0.515, 0.14), size=(0.010, 0.092, 0.046),
        mat="TW_Mat_BrushedMetal", bevel=0.002, segments=1,
    )
    for by in (0.531, 0.499):
        b.add_beveled_box(
            center=(0.417, by, 0.14), size=(0.006, 0.020, 0.020),
            mat="TW_Mat_DarkIron", bevel=0.0, segments=0,
        )

    mount = {
        "pivot": "Floor-grounded bottom center (min_y == 0.000); **FACING +Z TOWARD SCREEN** (backrest at -Z, leg-rest & cupholders at +Z)",
        "facing": "+Z",
        "seat_height_y": 0.458,
        "cupholder_centers": [[-0.345, 0.662, 0.255], [0.345, 0.662, 0.255]],
    }
    return b, mount


def build_cinema_wall_sconce():
    """
    4. TW_Cinema_WallSconce.fbx (~700-1,000 tris)
    Art-deco luxury cinema wall sconce:
      0.22m W x 0.56m H x 0.16m D,
      wall-mount contact plane max_z == 0.000, projecting toward -Z!
    Materials:
      TW_Mat_DarkIron, TW_Mat_SatinBrass, TW_Mat_WarmGlow (exclusive diffuser slot).
    """
    b = UnityMeshBuilder("TW_Cinema_WallSconce")

    # 1. Chamfered Art-Deco Dark-Bronze Wall Backplate (TW_Mat_DarkIron)
    # Rear contact plane at EXACT Z = 0.000! Outer X spans EXACT [-0.110, +0.110] (0.220m W)!
    outer_bp_prof = [
        (0.00, -0.245),
        (0.075, -0.225),
        (0.110, -0.175),
        (0.110, 0.175),
        (0.075, 0.225),
        (0.00, 0.245),
        (-0.075, 0.225),
        (-0.110, 0.175),
        (-0.110, -0.175),
        (-0.075, -0.225),
    ]
    b.add_prism_extrude(
        outer_bp_prof, depth=0.022, center=(0.0, 0.0, -0.011),
        mat="TW_Mat_DarkIron", axis="Z", bevel=0.005, segments=1, bevel_cap_only=True,
    )
    inner_bp_prof = chamfer_rect_2d(0.160, 0.410, 0.026)
    b.add_prism_extrude(
        inner_bp_prof, depth=0.018, center=(0.0, 0.0, -0.028),
        mat="TW_Mat_DarkIron", axis="Z", bevel=0.004, segments=1, bevel_cap_only=True,
    )
    for sx in (-0.095, 0.095):
        b.add_beveled_box(
            center=(sx, 0.0, -0.024), size=(0.008, 0.34, 0.008),
            mat="TW_Mat_SatinBrass", bevel=0.0, segments=0,
        )

    # 2. Warm Fluted Vertical Glass Diffuser Cylinder (TW_Mat_WarmGlow — EXCLUSIVE!)
    diff_z = -0.092
    b.add_fluted_cylinder(
        r_base=0.054, r_amp=0.0048, flutes=12,
        y_bot=-0.186, y_top=0.186, center_xz=(0.0, diff_z),
        mat="TW_Mat_WarmGlow", segs_per_flute=2, cap_bevel=0.007,
    )

    # 3. Satin-Brass Decorative Top & Bottom Tiered Art-Deco Crowns (TW_Mat_SatinBrass)
    # Exact Y in [-0.280, +0.280] -> 0.560m H!
    top_crown_prof = [
        (0.0, 0.180),
        (0.065, 0.180),
        (0.065, 0.196),
        (0.052, 0.204),
        (0.050, 0.220),
        (0.032, 0.232),
        (0.018, 0.258),
        (0.0, 0.280),
    ]
    b.add_lathe(top_crown_prof, center=(0.0, 0.0, diff_z), mat="TW_Mat_SatinBrass", segs=12, axis="Y")
    bot_crown_prof = [(r, -a) for (r, a) in reversed(top_crown_prof)]
    b.add_lathe(bot_crown_prof, center=(0.0, 0.0, diff_z), mat="TW_Mat_SatinBrass", segs=12, axis="Y")

    for sy in (-0.202, 0.202):
        b.add_beveled_box(
            center=(0.0, sy, -0.058), size=(0.082, 0.028, 0.072),
            mat="TW_Mat_SatinBrass", bevel=0.0, segments=0,
        )

    # 4. 3 Sculpted Art-Deco Vertical Satin-Brass Cage Fins cradling the fluted glass!
    # Front fin reaches EXACT Z = -0.160m!
    r_in = 0.054
    r_out = 0.068
    fprof = [
        (-r_in, -0.192),
        (-r_out + 0.005, -0.168),
        (-r_out, -0.115),
        (-r_out, 0.115),
        (-r_out + 0.005, 0.168),
        (-r_in, 0.192),
    ]
    for fin_yaw_deg in (0.0, -48.0, 48.0):
        b.add_prism_extrude(
            fprof, depth=0.008, center=(0.0, 0.0, diff_z),
            mat="TW_Mat_SatinBrass", axis="X", bevel=0.0, segments=0,
            rot=(0.0, fin_yaw_deg, 0.0),
        )

    # Central horizontal satin-brass Art-Deco belly ring band wrapping diffuser waist
    belt_prof = [
        (0.055, -0.008),
        (0.064, -0.007),
        (0.064, 0.007),
        (0.055, 0.008),
    ]
    b.add_lathe(
        belt_prof, center=(0.0, 0.0, diff_z), mat="TW_Mat_SatinBrass",
        segs=12, axis="Y", close_loop=True,
    )

    mount = {
        "pivot": "Wall-mounted backplate rear plane flush at Unity max_z == 0.000, centered in X/Y, projecting toward -Z to -0.160",
        "facing": "-Z",
        "wall_contact_z": 0.0,
        "exclusive_glow_slot": "TW_Mat_WarmGlow",
    }
    return b, mount


def build_club_bar_counter():
    """
    5. TW_Club_BarCounter.fbx (~2,200-2,800 tris)
    Sleek futuristic nightclub bar counter:
      4.80m W x 1.14m H structural counter (1.44m incl. sculpted corner liquor bottles) x 1.15m D,
      floor-grounded min_y == 0.000, guest front facing -Z.
    Materials:
      TW_Mat_Obsidian, TW_Mat_DarkIron, TW_Mat_NeonCyan (exclusive upper lip + riser),
      TW_Mat_NeonMagenta (exclusive kick-toe), TW_Mat_BrushedMetal, TW_Mat_GlassBottle.
    """
    b = UnityMeshBuilder("TW_Club_BarCounter")

    spine_x = 2.160
    spine_zf = -0.335
    spine_zb = 0.575
    corner_r = 0.240
    arc_segs = 4

    def make_u_path(sx_h, z_front, z_back, rad_c, segs_c):
        pts = [(-sx_h, z_back)]
        cx_l, cz_l = -sx_h + rad_c, z_front + rad_c
        for i in range(segs_c + 1):
            ang = math.pi + (math.pi * 0.5) * (i / segs_c)
            pts.append((cx_l + rad_c * math.cos(ang), cz_l + rad_c * math.sin(ang)))
        cx_r, cz_r = sx_h - rad_c, z_front + rad_c
        for i in range(segs_c + 1):
            ang = math.pi * 1.5 + (math.pi * 0.5) * (i / segs_c)
            pts.append((cx_r + rad_c * math.cos(ang), cz_r + rad_c * math.sin(ang)))
        pts.append((sx_h, z_back))
        return pts

    u_spine = make_u_path(spine_x, spine_zf, spine_zb, corner_r, arc_segs)

    # 1. Chamfered Dark-Obsidian Cantilevered Bar Top (TW_Mat_Obsidian)
    # Exact outer footprint: X in [-2.400, +2.400] (4.80m W), Z in [-0.575, +0.575] (1.15m D), top Y = 1.100m!
    top_profile = [
        (-0.460, 1.036),
        (0.222, 1.036),
        (0.240, 1.052),
        (0.240, 1.084),
        (0.224, 1.100),
        (-0.460, 1.100),
    ]
    b.add_swept_plan_extrusion(u_spine, top_profile, mat="TW_Mat_Obsidian", cap_ends=True, sharp_deg=38.0)

    # 2. Recessed Matte-Black Structural Bar Body & Curved Corner Returns (TW_Mat_DarkIron)
    body_profile = [
        (-0.420, 0.095),
        (0.000, 0.095),
        (0.000, 1.038),
        (-0.420, 1.038),
    ]
    b.add_swept_plan_extrusion(u_spine, body_profile, mat="TW_Mat_DarkIron", cap_ends=True, sharp_deg=38.0)

    # Recessed Toe-Kick Plinth touching EXACT Y = 0.000!
    kick_profile = [
        (-0.420, 0.000),
        (-0.075, 0.000),
        (-0.075, 0.098),
        (-0.420, 0.098),
    ]
    b.add_swept_plan_extrusion(u_spine, kick_profile, mat="TW_Mat_DarkIron", cap_ends=True, sharp_deg=38.0)

    # 3. Dual Recessed Horizontal Under-Bar Neon Strips (EXCLUSIVE SLOTS!)
    # Upper Lip Neon Strip (TW_Mat_NeonCyan): positioned right under the front cantilevered obsidian chamfer
    # (n = 0.155 .. 0.215, Y = 1.018 .. 1.038) so the glowing cyan ribbon is unmistakably visible from every angle!
    cyan_lip_profile = [
        (0.155, 1.018),
        (0.212, 1.020),
        (0.212, 1.036),
        (0.155, 1.038),
    ]
    b.add_swept_plan_extrusion(u_spine, cyan_lip_profile, mat="TW_Mat_NeonCyan", cap_ends=True, sharp_deg=45.0)

    # Lower Kick-Toe Neon Strip (TW_Mat_NeonMagenta): recessed crisp floor-wash glow along lower kick-toe reveal!
    mag_kick_profile = [
        (-0.074, 0.068),
        (-0.004, 0.072),
        (-0.004, 0.094),
        (-0.074, 0.098),
    ]
    b.add_swept_plan_extrusion(u_spine, mag_kick_profile, mat="TW_Mat_NeonMagenta", cap_ends=True, sharp_deg=45.0)

    # 4. Ribbed Matte-Black Acoustic Front Fascia Panels (TW_Mat_DarkIron) + Obsidian Divider Pilasters
    for px in (-1.86, -0.64, 0.64, 1.86):
        b.add_chamfer_slab(
            center=(px, 0.555, -0.354), size=(0.082, 0.87, 0.048),
            mat="TW_Mat_Obsidian", chamfer=0.012, front_axis="-Z",
        )
    for ry in (0.128, 0.988):
        b.add_beveled_box(
            center=(0.0, ry, -0.348), size=(3.78, 0.032, 0.036),
            mat="TW_Mat_Obsidian", bevel=0.0, segments=0,
        )
    # 18 crisp chiseled vertical matte-black acoustic fascia ribs across the 3 guest front bays (6 per bay!)
    for bc in (-1.25, 0.0, 1.25):
        for k in range(6):
            rx = bc - 0.425 + k * 0.170
            b.add_chamfer_slab(
                center=(rx, 0.558, -0.356), size=(0.068, 0.82, 0.040),
                mat="TW_Mat_DarkIron", chamfer=0.012, front_axis="-Z",
            )
    # Side return ribbed accents (3 vertical acoustic slats on each outer ±X side!)
    for sx in (-1.0, 1.0):
        for sz in (0.04, 0.22, 0.40):
            b.add_chamfer_slab(
                center=(sx * 2.178, 0.558, sz), size=(0.040, 0.82, 0.068),
                mat="TW_Mat_DarkIron", chamfer=0.012, front_axis="+X" if sx > 0 else "-X",
            )

    # 5. Heavy Tubular Brushed-Metal Guest Footrest Rail with Floor Brackets (TW_Mat_BrushedMetal)
    rail_y = 0.205
    rail_pts_2d = make_u_path(spine_x + 0.155, spine_zf - 0.155, spine_zb - 0.16, corner_r + 0.155, 4)
    rail_pts_3d = [(px, rail_y, pz) for px, pz in rail_pts_2d]
    b.add_curved_tube(rail_pts_3d, radius=0.022, mat="TW_Mat_BrushedMetal", segs=8, cap=True)

    flange_prof = [
        (0.0, 0.000),
        (0.046, 0.000),
        (0.044, 0.014),
        (0.020, 0.018),
        (0.0, 0.018),
    ]
    for bx in (-1.70, -0.85, 0.0, 0.85, 1.70):
        fz = spine_zf - 0.155
        b.add_lathe(flange_prof, center=(bx, 0.0, fz), mat="TW_Mat_BrushedMetal", segs=8, axis="Y")
        b.add_tube((bx, 0.015, fz), (bx, rail_y, fz), radius=0.014, mat="TW_Mat_BrushedMetal", segs=6)
        b.add_tube((bx, rail_y, fz), (bx, rail_y, spine_zf + 0.01), radius=0.013, mat="TW_Mat_BrushedMetal", segs=6)
    for sx in (-1.0, 1.0):
        fx = sx * (spine_x + 0.155)
        b.add_lathe(flange_prof, center=(fx, 0.0, 0.22), mat="TW_Mat_BrushedMetal", segs=8, axis="Y")
        b.add_tube((fx, 0.015, 0.22), (fx, rail_y, 0.22), radius=0.014, mat="TW_Mat_BrushedMetal", segs=6)
        b.add_tube((fx, rail_y, 0.22), (sx * (spine_x - 0.01), rail_y, 0.22), radius=0.013, mat="TW_Mat_BrushedMetal", segs=6)

    # 6. Inner Bartender Work Shelf & Recessed Stainless Ice Well (+Z Bartender Side!)
    b.add_beveled_box(
        center=(0.0, 0.34, 0.24), size=(3.44, 0.034, 0.42),
        mat="TW_Mat_DarkIron", bevel=0.0, segments=0,
    )
    b.add_beveled_box(
        center=(-1.34, 0.83, 0.24), size=(0.78, 0.044, 0.44),
        mat="TW_Mat_DarkIron", bevel=0.0, segments=0,
    )
    b.add_beveled_box(
        center=(0.79, 0.83, 0.24), size=(1.88, 0.044, 0.44),
        mat="TW_Mat_DarkIron", bevel=0.0, segments=0,
    )
    # Recessed Stainless-Steel Ice Well Basin
    iw_cx, iw_cz = -0.55, 0.25
    b.add_beveled_box(
        center=(iw_cx, 0.62, iw_cz), size=(0.78, 0.028, 0.38),
        mat="TW_Mat_BrushedMetal", bevel=0.0, segments=0,
    )
    for dz in (-0.185, 0.185):
        b.add_beveled_box(
            center=(iw_cx, 0.735, iw_cz + dz), size=(0.80, 0.23, 0.022),
            mat="TW_Mat_BrushedMetal", bevel=0.0, segments=0,
        )
    for dx in (-0.39, 0.39):
        b.add_beveled_box(
            center=(iw_cx + dx, 0.735, iw_cz), size=(0.022, 0.23, 0.38),
            mat="TW_Mat_BrushedMetal", bevel=0.0, segments=0,
        )
    for dz in (-0.195, 0.195):
        b.add_beveled_box(
            center=(iw_cx, 0.854, iw_cz + dz), size=(0.86, 0.016, 0.036),
            mat="TW_Mat_BrushedMetal", bevel=0.0, segments=0,
        )
    # Bartender stainless bottle speed-rail
    b.add_beveled_box(
        center=(0.62, 0.76, 0.48), size=(1.50, 0.095, 0.095),
        mat="TW_Mat_BrushedMetal", bevel=0.0, segments=0,
    )

    # 7. Sleek Elevated Corner Drinks-Display Riser + Stylized Glowing Glass Bottles!
    # Tier 1 obsidian riser top reaches EXACT Y = 1.140m!
    riser1_prof = chamfer_rect_2d(0.76, 0.44, 0.075)
    b.add_prism_extrude(
        riser1_prof, depth=0.040, center=(1.82, 1.120, -0.02),
        mat="TW_Mat_Obsidian", axis="Y", bevel=0.005, segments=1, bevel_cap_only=True,
    )
    b.add_prism_extrude(
        chamfer_rect_2d(0.78, 0.46, 0.080), depth=0.014, center=(1.82, 1.108, -0.02),
        mat="TW_Mat_NeonCyan", axis="Y", bevel=0.0, segments=0,
    )
    # Tier 2 sleek inner backlit pedestal step (Y = 1.140 .. 1.188)
    riser2_prof = chamfer_rect_2d(0.56, 0.24, 0.048)
    b.add_prism_extrude(
        riser2_prof, depth=0.048, center=(1.84, 1.164, 0.06),
        mat="TW_Mat_Obsidian", axis="Y", bevel=0.005, segments=1, bevel_cap_only=True,
    )
    b.add_prism_extrude(
        chamfer_rect_2d(0.58, 0.26, 0.052), depth=0.012, center=(1.84, 1.146, 0.06),
        mat="TW_Mat_NeonCyan", axis="Y", bevel=0.0, segments=0,
    )

    # 5 Stylized Glowing Sculpted Liquor Bottles (TW_Mat_GlassBottle, varied club silhouettes!)
    tall_vodka_prof = [
        (0.0, 0.000), (0.038, 0.000), (0.038, 0.165),
        (0.030, 0.195), (0.015, 0.220), (0.016, 0.285), (0.0, 0.285),
    ]
    champagne_prof = [
        (0.0, 0.000), (0.044, 0.000), (0.042, 0.125),
        (0.026, 0.185), (0.016, 0.245), (0.019, 0.265), (0.0, 0.265),
    ]
    decanter_prof = [
        (0.0, 0.000), (0.048, 0.000), (0.048, 0.120),
        (0.036, 0.150), (0.018, 0.172), (0.025, 0.220), (0.0, 0.220),
    ]
    # Back elevated row (on Tier 2 at Y = 1.188)
    b.add_lathe(tall_vodka_prof, center=(1.66, 1.188, 0.06), mat="TW_Mat_GlassBottle", segs=10, axis="Y")
    b.add_lathe(champagne_prof, center=(1.84, 1.188, 0.07), mat="TW_Mat_GlassBottle", segs=10, axis="Y")
    b.add_lathe(tall_vodka_prof, center=(2.02, 1.188, 0.05), mat="TW_Mat_GlassBottle", segs=10, axis="Y")
    # Front lower row (on Tier 1 at Y = 1.140)
    b.add_lathe(decanter_prof, center=(1.68, 1.140, -0.11), mat="TW_Mat_GlassBottle", segs=10, axis="Y")
    b.add_lathe(champagne_prof, center=(1.94, 1.140, -0.12), mat="TW_Mat_GlassBottle", segs=10, axis="Y")

    mount = {
        "pivot": "Floor-grounded bottom center (min_y == 0.000); guest front faces -Z; open bartender workstation at +Z",
        "facing": "-Z",
        "bar_top_surface_y": 1.100,
        "corner_riser_tier1_y": 1.140,
        "total_height_with_bottles_y": 1.473,
        "exclusive_glow_slots": ["TW_Mat_NeonCyan", "TW_Mat_NeonMagenta"],
    }
    return b, mount


def build_club_barstool():
    """
    6. TW_Club_Barstool.fbx (~1,000-1,400 tris)
    Modern nightclub swivel barstool:
      0.46m W x 0.88m H x 0.46m D, floor-grounded min_y == 0.000, front facing -Z.
    Materials:
      TW_Mat_BrushedMetal, TW_Mat_ClubLeather, TW_Mat_Obsidian, TW_Mat_NeonCyan.
    """
    b = UnityMeshBuilder("TW_Club_Barstool")

    # 1. Weighted Chamfered Brushed-Metal Trumpet Pedestal Base & Telescoping Hydraulic Column
    pedestal_prof = [
        (0.0, 0.000),
        (0.220, 0.000),
        (0.214, 0.020),
        (0.155, 0.048),
        (0.078, 0.088),
        (0.038, 0.158),
        (0.036, 0.415),
        (0.042, 0.428),
        (0.025, 0.440),
        (0.025, 0.655),
        (0.0, 0.655),
    ]
    b.add_lathe(pedestal_prof, center=(0.0, 0.0, 0.0), mat="TW_Mat_BrushedMetal", segs=20, axis="Y")

    # Circular Footrest Ring (Y = 0.285m, radius = 0.175m) with 4 Radial Spokes!
    ring_y = 0.285
    ring_r = 0.175
    tube_r = 0.011
    torus_prof = [
        (ring_r + tube_r * math.cos(2.0 * math.pi * k / 6), ring_y + tube_r * math.sin(2.0 * math.pi * k / 6))
        for k in range(6)
    ]
    b.add_lathe(torus_prof, center=(0.0, 0.0, 0.0), mat="TW_Mat_BrushedMetal", segs=16, axis="Y", close_loop=True)

    hub_prof = [
        (0.035, ring_y - 0.020),
        (0.047, ring_y - 0.016),
        (0.047, ring_y + 0.016),
        (0.035, ring_y + 0.020),
    ]
    b.add_lathe(hub_prof, center=(0.0, 0.0, 0.0), mat="TW_Mat_BrushedMetal", segs=10, axis="Y", close_loop=True)

    for deg in (45.0, 135.0, 225.0, 315.0):
        rad = math.radians(deg)
        c, s = math.cos(rad), math.sin(rad)
        b.add_tube(
            (0.042 * c, ring_y - 0.006, 0.042 * s),
            ((ring_r - 0.005) * c, ring_y, (ring_r - 0.005) * s),
            radius=0.0085, mat="TW_Mat_BrushedMetal", segs=5,
        )

    # Pneumatic height-adjustment lever under right side of seat (+X)
    b.add_tube((0.030, 0.642, 0.015), (0.145, 0.625, 0.020), radius=0.006, mat="TW_Mat_BrushedMetal", segs=5)
    b.add_beveled_box(
        center=(0.158, 0.622, 0.020), size=(0.040, 0.010, 0.024),
        mat="TW_Mat_Obsidian", bevel=0.0, segments=0,
    )

    # 2. Sleek Tapered Obsidian Under-Seat Pan + Crisp Neon Cyan Trim Ring!
    pan_prof = [
        (0.0, 0.642),
        (0.110, 0.646),
        (0.205, 0.676),
        (0.214, 0.692),
        (0.0, 0.692),
    ]
    b.add_lathe(pan_prof, center=(0.0, 0.0, 0.0), mat="TW_Mat_Obsidian", segs=18, axis="Y")

    neon_ring_prof = [
        (0.208, 0.686),
        (0.222, 0.689),
        (0.222, 0.701),
        (0.208, 0.703),
    ]
    b.add_lathe(
        neon_ring_prof, center=(0.0, 0.0, 0.0), mat="TW_Mat_NeonCyan",
        segs=18, axis="Y", close_loop=True,
    )

    # 3. Contoured Circular Plush Club Leather Seat (TW_Mat_ClubLeather)
    # Radius 0.230m -> exact 0.460m W x 0.460m D footprint!
    seat_prof = [
        (0.0, 0.700),
        (0.212, 0.700),
        (0.230, 0.724),
        (0.220, 0.750),
        (0.175, 0.758),
        (0.0, 0.747),
    ]
    b.add_lathe(seat_prof, center=(0.0, 0.0, 0.0), mat="TW_Mat_ClubLeather", segs=18, axis="Y", sharp_deg=60.0)

    # 4. Slim Low Curved Ergonomic Backrest Shell (Outer TW_Mat_Obsidian / Inner TW_Mat_ClubLeather)
    # Positioned on +Z rear side so sitter faces -Z! Top reaches EXACT Y = 0.880m!
    b.add_curved_arc_shell(
        radius_inner=0.192,
        thickness=0.017,
        arc_span_deg=134.0,
        center_angle_deg=90.0,
        y_bot=0.736,
        y_top=0.880,
        center_xz=(0.0, 0.0),
        mat="TW_Mat_Obsidian",
        segs_arc=8,
        tilt_out_top=0.021,
        side_height_drop=0.055,
        bevel_rim=0.004,
    )
    b.add_curved_arc_shell(
        radius_inner=0.174,
        thickness=0.019,
        arc_span_deg=124.0,
        center_angle_deg=90.0,
        y_bot=0.744,
        y_top=0.870,
        center_xz=(0.0, 0.0),
        mat="TW_Mat_ClubLeather",
        segs_arc=8,
        tilt_out_top=0.020,
        side_height_drop=0.050,
        bevel_rim=0.005,
    )
    # Twin brushed-metal sculpted rear structural spine struts linking under-seat pan to backrest shell
    for sx in (-0.075, 0.075):
        b.add_curved_tube(
            [
                (sx, 0.665, 0.145),
                (sx, 0.684, 0.202),
                (sx, 0.815, 0.214),
            ],
            radius=0.010, mat="TW_Mat_BrushedMetal", segs=5, cap=True,
        )

    mount = {
        "pivot": "Floor-grounded bottom center (min_y == 0.000); front faces -Z; low curved backrest on +Z",
        "facing": "-Z",
        "seat_height_y": 0.752,
        "exclusive_glow_slot": "TW_Mat_NeonCyan",
    }
    return b, mount


MODEL_REGISTRY = [
    ("TW_Cabin_Fireplace", build_cabin_fireplace, 1.0, (2200, 2800), "floor"),
    ("TW_Cabin_Armchair", build_cabin_armchair, 1.0, (1500, 2000), "floor"),
    ("TW_Cinema_Recliner", build_cinema_recliner, 1.0, (1700, 2200), "floor"),
    ("TW_Cinema_WallSconce", build_cinema_wall_sconce, 2.0, (700, 1000), "wall"),
    ("TW_Club_BarCounter", build_club_bar_counter, 0.5, (2200, 2800), "floor"),
    ("TW_Club_Barstool", build_club_barstool, 1.5, (1000, 1400), "floor"),
]


# ==============================================================================
# Blender Material Creation, FBX Export & Strict Re-Import Audit
# ==============================================================================
def create_materials() -> dict:
    """Create all 16 standardized Principled BSDF materials in Blender 5.3."""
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
    """Export one object using exact Unity-verified FBX settings (zero Lcl Rotation)."""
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
    """Re-import exported FBX and verify exact Unity bbox, tris, 0 non-manifold, 0 ngons, 0 Lcl Rotation."""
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
    bm.free()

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
        "unity_bbox_min": min_u,
        "unity_bbox_max": max_u,
        "unity_size": size_u,
    }


# ==============================================================================
# 2048x1152 (3x2) High-Standard Blender 5.3 Studio Lighting Contact Sheet
# ==============================================================================
def render_props_contact_sheet(out_dir: Path, sheet_path: Path):
    """
    Render a crisp 2048x1152 (3x2) studio lighting contact sheet showing all 6 sculpted
    Showcase World architectural & furniture props with realistic PBR materials & accents.
    """
    pw, ph = 664, 552
    tmp_dir = Path(tempfile.mkdtemp(prefix="tw_props_sheet_"))
    panel_files = []

    def spawn_fbx(model_name, pos_u, rot_u=(0.0, 0.0, 0.0), mats=None):
        fbx_p = out_dir / f"{model_name}.fbx"
        before = set(bpy.context.scene.objects)
        bpy.ops.import_scene.fbx(filepath=str(fbx_p))
        added = [o for o in bpy.context.scene.objects if o not in before]
        holder = bpy.data.objects.new(f"Holder_{model_name}", None)
        bpy.context.collection.objects.link(holder)
        holder.location = u2b(*pos_u)
        holder.rotation_mode = "XYZ"
        holder.rotation_euler = (math.radians(rot_u[0]), 0.0, -math.radians(rot_u[1]))
        for o in added:
            if o.type == "MESH" and mats:
                for sl_idx, m in enumerate(o.data.materials):
                    if m is not None:
                        base_n = m.name.split(".")[0]
                        if base_n in mats:
                            o.data.materials[sl_idx] = mats[base_n]
            o.parent = holder
        return holder

    def setup_panel_scene(
        cam_u, target_u, lens,
        bg_rgb=(0.048, 0.056, 0.072),
        floor_rgb=(0.085, 0.092, 0.108),
        key_rgb=(1.0, 0.96, 0.90),
        fill_rgb=(0.76, 0.86, 1.0),
        rim_rgb=(0.95, 0.88, 0.78),
        show_floor=True,
        show_back_wall=False,
        wall_z=0.002,
        wall_rgb=(0.11, 0.10, 0.12),
    ):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        scene = bpy.context.scene
        scene.render.engine = "BLENDER_EEVEE"
        if hasattr(scene, "eevee") and hasattr(scene.eevee, "taa_render_samples"):
            scene.eevee.taa_render_samples = 64
        scene.render.resolution_x = pw
        scene.render.resolution_y = ph
        scene.render.resolution_percentage = 100
        scene.render.image_settings.file_format = "PNG"

        world = bpy.data.worlds.new("PropStudioWorld")
        scene.world = world
        if bpy.app.version < (5, 0, 0):
            world.use_nodes = True
        bg = world.node_tree.nodes.get("Background") if world.node_tree else None
        if bg:
            bg.inputs["Color"].default_value = (*bg_rgb, 1.0)
            bg.inputs["Strength"].default_value = 0.95

        mats = create_materials()

        if show_floor:
            bpy.ops.mesh.primitive_plane_add(size=30.0, location=(0.0, 0.0, -0.0015))
            fl = bpy.context.active_object
            fm = bpy.data.materials.new("StudioFloor")
            if bpy.app.version < (5, 0, 0):
                fm.use_nodes = True
            fb = fm.node_tree.nodes.get("Principled BSDF") if fm.node_tree else None
            if fb:
                fb.inputs["Base Color"].default_value = (*floor_rgb, 1.0)
                fb.inputs["Roughness"].default_value = 0.42
                fb.inputs["Metallic"].default_value = 0.08
            fl.data.materials.append(fm)

        if show_back_wall:
            # Plane normal along Unity -Z (Blender +Y), positioned at Unity Z = wall_z -> Blender Y = -wall_z
            bpy.ops.mesh.primitive_plane_add(size=8.0, location=(0.0, -wall_z, 0.0), rotation=(math.pi * 0.5, 0.0, 0.0))
            wl = bpy.context.active_object
            wm = bpy.data.materials.new("StudioWall")
            if bpy.app.version < (5, 0, 0):
                wm.use_nodes = True
            wb = wm.node_tree.nodes.get("Principled BSDF") if wm.node_tree else None
            if wb:
                wb.inputs["Base Color"].default_value = (*wall_rgb, 1.0)
                wb.inputs["Roughness"].default_value = 0.62
                wb.inputs["Metallic"].default_value = 0.05
            wl.data.materials.append(wm)

        def add_area(name, pos_u, energy, size, color):
            ld = bpy.data.lights.new(name=name, type="AREA")
            ld.energy = energy
            ld.size = size
            ld.color = color
            lo = bpy.data.objects.new(name=name, object_data=ld)
            bpy.context.collection.objects.link(lo)
            lo.location = u2b(*pos_u)
            lo.rotation_euler = (u2b(*target_u) - lo.location).to_track_quat("-Z", "Y").to_euler()

        cam_v = Vector(cam_u)
        tgt_v = Vector(target_u)
        cam_dist = (cam_v - tgt_v).length
        forward_v = (cam_v - tgt_v).normalized()
        up_v = Vector((0.0, 1.0, 0.0))
        right_v = up_v.cross(forward_v).normalized()
        e_scale = max(0.22, (cam_dist / 3.0) ** 2)

        key_pos = tgt_v - right_v * (cam_dist * 0.85) + up_v * (cam_dist * 0.95) + forward_v * (cam_dist * 0.75)
        fill_pos = tgt_v + right_v * (cam_dist * 1.05) + up_v * (cam_dist * 0.55) + forward_v * (cam_dist * 0.80)
        rim_pos = tgt_v + right_v * (cam_dist * 0.20) + up_v * (cam_dist * 1.10) - forward_v * (cam_dist * 0.90)

        add_area("KeyLight", tuple(key_pos), 960 * e_scale, cam_dist * 0.65, key_rgb)
        add_area("FillLight", tuple(fill_pos), 460 * e_scale, cam_dist * 0.88, fill_rgb)
        add_area("RimLight", tuple(rim_pos), 620 * e_scale, cam_dist * 0.72, rim_rgb)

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

    def add_point_light(name, pos_u, energy, color, radius=0.08):
        ld = bpy.data.lights.new(name=name, type="POINT")
        ld.energy = energy
        ld.color = color
        ld.shadow_soft_size = radius
        lo = bpy.data.objects.new(name=name, object_data=ld)
        bpy.context.collection.objects.link(lo)
        lo.location = u2b(*pos_u)

    # --- PANEL 1: TW_Cabin_Fireplace (Warm Alpine Chalet Studio View + Practical Firebox Light!) ---
    scene, mats = setup_panel_scene(
        cam_u=(-1.85, 1.55, -3.75), target_u=(0.0, 1.28, 0.05), lens=38.0,
        bg_rgb=(0.058, 0.048, 0.042), floor_rgb=(0.11, 0.085, 0.068),
        key_rgb=(1.0, 0.93, 0.84), fill_rgb=(0.82, 0.88, 1.0), rim_rgb=(1.0, 0.82, 0.62),
    )
    spawn_fbx("TW_Cabin_Fireplace", (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), mats=mats)
    add_point_light("FireGlow", (0.0, 0.64, -0.02), 180.0, (1.0, 0.42, 0.08), radius=0.14)
    p1 = tmp_dir / "p1_cabin_fireplace.png"
    scene.render.filepath = str(p1)
    bpy.ops.render.render(write_still=True)
    panel_files.append(p1)

    # --- PANEL 2: TW_Cabin_Armchair (Front-3/4 Hero + Rear-3/4 Twin cleanly separated!) ---
    scene, mats = setup_panel_scene(
        cam_u=(-0.70, 0.92, -2.72), target_u=(0.04, 0.44, 0.04), lens=42.0,
        bg_rgb=(0.048, 0.038, 0.032), floor_rgb=(0.088, 0.068, 0.052),
        key_rgb=(1.0, 0.93, 0.84), fill_rgb=(0.82, 0.88, 1.0), rim_rgb=(1.0, 0.86, 0.70),
    )
    spawn_fbx("TW_Cabin_Armchair", (-0.48, 0.0, -0.06), (0.0, -24.0, 0.0), mats=mats)
    spawn_fbx("TW_Cabin_Armchair", (0.62, 0.0, 0.22), (0.0, 146.0, 0.0), mats=mats)
    p2 = tmp_dir / "p2_cabin_armchair.png"
    scene.render.filepath = str(p2)
    bpy.ops.render.render(write_still=True)
    panel_files.append(p2)

    # --- PANEL 3: TW_Cinema_Recliner (Camera on +Z side verifying +Z facing + Rear-3/4 pair!) ---
    scene, mats = setup_panel_scene(
        cam_u=(0.94, 1.04, 2.65), target_u=(-0.02, 0.56, -0.02), lens=42.0,
        bg_rgb=(0.042, 0.034, 0.048), floor_rgb=(0.068, 0.056, 0.072),
        key_rgb=(1.0, 0.94, 0.88), fill_rgb=(0.80, 0.84, 1.0), rim_rgb=(1.0, 0.85, 0.72),
    )
    spawn_fbx("TW_Cinema_Recliner", (0.44, 0.0, 0.06), (0.0, -22.0, 0.0), mats=mats)
    spawn_fbx("TW_Cinema_Recliner", (-0.56, 0.0, -0.22), (0.0, 142.0, 0.0), mats=mats)
    p3 = tmp_dir / "p3_cinema_recliner.png"
    scene.render.filepath = str(p3)
    bpy.ops.render.render(write_still=True)
    panel_files.append(p3)

    # --- PANEL 4: TW_Cinema_WallSconce (Flush on Architectural Wall Z=0 + Angled Side Profile Pair!) ---
    scene, mats = setup_panel_scene(
        cam_u=(-0.44, 0.12, -0.96), target_u=(0.0, 0.0, -0.06), lens=44.0,
        bg_rgb=(0.038, 0.034, 0.042), show_floor=False,
        show_back_wall=True, wall_z=0.002, wall_rgb=(0.075, 0.068, 0.088),
        key_rgb=(1.0, 0.92, 0.82), fill_rgb=(0.76, 0.84, 1.0), rim_rgb=(1.0, 0.82, 0.58),
    )
    spawn_fbx("TW_Cinema_WallSconce", (-0.19, 0.0, 0.0), (0.0, 0.0, 0.0), mats=mats)
    spawn_fbx("TW_Cinema_WallSconce", (0.19, 0.0, 0.0), (0.0, 0.0, 0.0), mats=mats)
    add_point_light("SconceWarmL", (-0.19, 0.0, -0.18), 22.0, (1.0, 0.72, 0.32), radius=0.06)
    add_point_light("SconceWarmR", (0.19, 0.0, -0.18), 22.0, (1.0, 0.72, 0.32), radius=0.06)
    p4 = tmp_dir / "p4_cinema_wallsconce.png"
    scene.render.filepath = str(p4)
    bpy.ops.render.render(write_still=True)
    panel_files.append(p4)

    # --- PANEL 5: TW_Club_BarCounter (Full-Span Hero 3/4 showcasing curved obsidian top, dual neon, footrest & corner bottles!) ---
    scene, mats = setup_panel_scene(
        cam_u=(-2.42, 1.66, -4.25), target_u=(0.02, 0.62, -0.02), lens=35.0,
        bg_rgb=(0.022, 0.026, 0.042), floor_rgb=(0.038, 0.042, 0.058),
        key_rgb=(0.94, 0.96, 1.0), fill_rgb=(0.74, 0.88, 1.0), rim_rgb=(1.0, 0.74, 0.94),
    )
    spawn_fbx("TW_Club_BarCounter", (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), mats=mats)
    add_point_light("BarCyanGlowL", (-1.10, 0.94, -0.62), 65.0, (0.06, 0.88, 1.0), radius=0.22)
    add_point_light("BarCyanGlowR", (1.10, 0.94, -0.62), 65.0, (0.06, 0.88, 1.0), radius=0.22)
    add_point_light("BarMagGlow", (0.0, 0.14, -0.58), 95.0, (1.0, 0.10, 0.68), radius=0.28)
    add_point_light("BottleGlow", (1.82, 1.32, -0.10), 42.0, (0.08, 0.90, 1.0), radius=0.14)
    p5 = tmp_dir / "p5_club_barcounter.png"
    scene.render.filepath = str(p5)
    bpy.ops.render.render(write_still=True)
    panel_files.append(p5)

    # --- PANEL 6: TW_Club_Barstool (Hero Front-3/4 & Rear-3/4 Twin showcasing curved obsidian shell & neon ring!) ---
    scene, mats = setup_panel_scene(
        cam_u=(-0.44, 0.80, -1.78), target_u=(0.0, 0.45, 0.0), lens=44.0,
        bg_rgb=(0.024, 0.030, 0.046), floor_rgb=(0.042, 0.048, 0.064),
        key_rgb=(0.96, 0.98, 1.0), fill_rgb=(0.76, 0.90, 1.0), rim_rgb=(0.80, 0.94, 1.0),
    )
    spawn_fbx("TW_Club_Barstool", (-0.30, 0.0, -0.04), (0.0, -28.0, 0.0), mats=mats)
    spawn_fbx("TW_Club_Barstool", (0.32, 0.0, 0.08), (0.0, 148.0, 0.0), mats=mats)
    add_point_light("StoolCyanL", (-0.30, 0.67, -0.22), 18.0, (0.08, 0.88, 1.0), radius=0.08)
    add_point_light("StoolCyanR", (0.32, 0.67, -0.12), 18.0, (0.08, 0.88, 1.0), radius=0.08)
    p6 = tmp_dir / "p6_club_barstool.png"
    scene.render.filepath = str(p6)
    bpy.ops.render.render(write_still=True)
    panel_files.append(p6)

    # Composite exact 2048x1152 (3x2) studio contact sheet PNG
    cols, rows = 3, 2
    gap_x, gap_y = 14, 16
    total_w = cols * pw + (cols + 1) * gap_x  # 3*664 + 4*14 = 2048 exact
    total_h = rows * ph + (rows + 1) * gap_y  # 2*552 + 3*16 = 1152 exact

    sheet_img = bpy.data.images.new("TestWorldPropsContactSheet", width=total_w, height=total_h, alpha=False)
    bg_pixel = [0.042, 0.050, 0.068, 1.0]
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
        / "test-world"
        / "Assets"
        / "VRVideoTestWorld"
        / "Models"
    )
    parser = argparse.ArgumentParser(description="Generate 6 sculpted Blender 5.3 Showcase World FBX props.")
    parser.add_argument("--out", default=default_out, help="Output directory for .fbx models.")
    parser.add_argument("--manifest", default="", help="Optional path to write JSON geometry manifest.")
    parser.add_argument("--render-sheet", default="", help="Optional path to render 2048x1152 6-panel studio contact sheet PNG.")
    return parser.parse_args(argv)


def main():
    args = parse_args()
    out_dir = Path(args.out).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    manifest = {
        "generator": "scripts/generate_testworld_props.py",
        "blender_version": bpy.app.version_string,
        "unity_axis_convention": {
            "default_front": "-Z (except TW_Cinema_Recliner which faces +Z toward screen)",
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

    for model_name, builder_fn, uv_scale, (tri_min, tri_max), mount_type in MODEL_REGISTRY:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        mats = create_materials()
        builder, mount_info = builder_fn()
        obj, pre_stats = builder.build_object(mats, uv_scale=uv_scale)

        fbx_path = out_dir / f"{model_name}.fbx"
        export_single_fbx(obj, fbx_path)
        audit = audit_reimported_fbx(fbx_path)

        if audit["non_manifold_edges"] != 0:
            audit_errors.append(f"[{model_name}] Re-imported FBX has {audit['non_manifold_edges']} non-manifold edges!")
        if audit["ngons"] != 0:
            audit_errors.append(f"[{model_name}] Re-imported FBX has {audit['ngons']} ngons!")
        if audit["uv_layers"] < 1:
            audit_errors.append(f"[{model_name}] Missing UV map!")
        unknown_mats = [m for m in audit["materials"] if m not in MATERIAL_SPECS]
        if unknown_mats:
            audit_errors.append(f"[{model_name}] Unknown material slots: {unknown_mats}")
        if mount_type == "floor" and abs(audit["unity_bbox_min"][1]) > 0.001:
            audit_errors.append(f"[{model_name}] Floor pivot min_y={audit['unity_bbox_min'][1]} != 0.000!")
        if mount_type == "wall" and abs(audit["unity_bbox_max"][2]) > 0.001:
            audit_errors.append(f"[{model_name}] Wall pivot max_z={audit['unity_bbox_max'][2]} != 0.000!")
        if not (tri_min <= audit["tris"] <= tri_max):
            audit_errors.append(
                f"[{model_name}] Triangle count {audit['tris']} outside target range [{tri_min}, {tri_max}]!"
            )

        total_tris += audit["tris"]
        total_bytes += audit["file_bytes"]

        manifest["models"][model_name] = {
            "file": f"{model_name}.fbx",
            "file_bytes": audit["file_bytes"],
            "tris": audit["tris"],
            "target_tri_range": [tri_min, tri_max],
            "non_manifold_edges": audit["non_manifold_edges"],
            "ngons": audit["ngons"],
            "uv_layers": audit["uv_layers"],
            "materials": audit["materials"],
            "unity_bbox_min": audit["unity_bbox_min"],
            "unity_bbox_max": audit["unity_bbox_max"],
            "unity_size": audit["unity_size"],
            "mounts": mount_info,
        }

    manifest["summary"] = {
        "model_count": len(MODEL_REGISTRY),
        "total_tris": total_tris,
        "total_bytes": total_bytes,
        "all_manifold_clean": all(m["non_manifold_edges"] == 0 for m in manifest["models"].values()),
        "all_zero_ngons": all(m["ngons"] == 0 for m in manifest["models"].values()),
    }

    if args.manifest:
        mpath = Path(args.manifest).resolve()
        mpath.parent.mkdir(parents=True, exist_ok=True)
        mpath.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    print("=== TESTWORLD_PROPS_MANIFEST_START ===")
    print(json.dumps(manifest, indent=2))
    print("=== TESTWORLD_PROPS_MANIFEST_END ===")

    if audit_errors:
        for err in audit_errors:
            print("AUDIT ERROR:", err, file=sys.stderr)
        sys.exit(1)

    if args.render_sheet:
        render_props_contact_sheet(out_dir, Path(args.render_sheet).resolve())
        print(f"Rendered 2048x1152 studio contact sheet -> {Path(args.render_sheet).resolve()}")


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception:
        import traceback
        traceback.print_exc()
        sys.exit(1)
