#!/usr/bin/env python3
"""
Generate high-craft 3D-faceted polyhedral dice sprites and modular overlays
for the OBS Polyhedral Dice Roller source (d4, d6, d8, d10, d12, d20, d100).

Produces:
  - assets/bodies/<die>_<theme>.png    (512x512 blank 3D-faceted bodies for d4,d6,d8,d10,d12,d20)
  - assets/shadow.png                  (512x512 dynamic ground drop shadow)
  - assets/glow_crit.png               (512x512 golden sunburst for max / Nat 20)
  - assets/glow_fail.png               (512x512 fiery crimson aura for min / Nat 1)
  - assets/faces/face_<val>.png        (256x256 centered face numbers: 0..20 & 00,10..90)
  - assets/faces/face_crit_<val>.png   (256x256 golden glow max-roll face numbers)
  - assets/faces/face_fail_<val>.png   (256x256 crimson glow min-roll face numbers)
  - assets/banners/plaque_<style>.png  (680x164 blank plaques: normal, crit, fail)
  - assets/banners/sub_<key>.png       (680x48 crisp banner subtitles per die/crit state)
  - assets/banners/digits_<style>_<d>.png (72x96 crisp serif digits 0..9 in normal/crit/fail)
  - assets/banners/word_rolled.png     (270x96 "ROLLED" word sprite)
  - assets/banners/word_nat.png        (190x96 "NAT" gold/crimson word sprites)
  - assets/banners/word_bang.png       (44x96 "!" gold/crimson exclamation sprites)
  - ../Sprites/D4.png .. D100.png      (1024x1024 standalone showcase sprites)
"""

import argparse
import math
import random
from pathlib import Path

import cairo
from PIL import Image, ImageDraw, ImageFilter, ImageFont

REPO_ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = REPO_ROOT / "assets"
BODIES_DIR = ASSETS_DIR / "bodies"
FACES_DIR = ASSETS_DIR / "faces"
BANNERS_DIR = ASSETS_DIR / "banners"

SERIF_FONT_CANDIDATES = [
    "/usr/share/fonts/urw-base35/P052-Bold.otf",
    "/usr/share/fonts/liberation-serif-fonts/LiberationSerif-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
    "/usr/share/fonts/TTF/DejaVuSerif-Bold.ttf",
    "/System/Library/Fonts/Supplemental/Georgia Bold.ttf",
    "/System/Library/Fonts/Supplemental/Palatino.ttc",
    "C:/Windows/Fonts/georgiab.ttf",
    "C:/Windows/Fonts/palab.ttf",
    "C:/Windows/Fonts/timesbd.ttf",
]

SANS_FONT_CANDIDATES = [
    "/usr/share/fonts/urw-base35/NimbusSans-Bold.otf",
    "/usr/share/fonts/liberation-sans-fonts/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
    "C:/Windows/Fonts/arialbd.ttf",
    "C:/Windows/Fonts/segoeuib.ttf",
]


def find_font(candidates, override=None):
    if override:
        p = Path(override)
        if p.exists():
            return str(p)
        raise FileNotFoundError(f"Font not found: {override}")
    for c in candidates:
        if Path(c).exists():
            return c
    return None


def load_font(font_path, size):
    if font_path:
        return ImageFont.truetype(font_path, size)
    return ImageFont.load_default(size=size)


FONT_SERIF_BOLD = find_font(SERIF_FONT_CANDIDATES)
FONT_SANS_BOLD = find_font(SANS_FONT_CANDIDATES)

SIZE = 512
FACE_TEX_SIZE = 256

THEMES = {
    "crimson": {
        "name": "Ruby Crimson",
        "base": (0.72, 0.11, 0.16),
        "deep": (0.36, 0.04, 0.08),
        "highlight": (0.96, 0.34, 0.36),
        "edge": (0.93, 0.77, 0.36),
        "edge_dark": (0.45, 0.28, 0.08),
        "rim": (1.0, 0.65, 0.45),
    },
    "sapphire": {
        "name": "Arcane Sapphire",
        "base": (0.12, 0.32, 0.74),
        "deep": (0.05, 0.12, 0.38),
        "highlight": (0.36, 0.66, 0.98),
        "edge": (0.86, 0.90, 0.96),
        "edge_dark": (0.28, 0.36, 0.48),
        "rim": (0.55, 0.85, 1.0),
    },
    "emerald": {
        "name": "Emerald Jade",
        "base": (0.09, 0.52, 0.32),
        "deep": (0.03, 0.24, 0.14),
        "highlight": (0.30, 0.84, 0.56),
        "edge": (0.94, 0.79, 0.38),
        "edge_dark": (0.42, 0.30, 0.09),
        "rim": (0.60, 1.0, 0.75),
    },
    "obsidian": {
        "name": "Obsidian Gold",
        "base": (0.18, 0.18, 0.24),
        "deep": (0.07, 0.07, 0.11),
        "highlight": (0.42, 0.42, 0.54),
        "edge": (0.96, 0.79, 0.34),
        "edge_dark": (0.48, 0.33, 0.08),
        "rim": (0.82, 0.72, 1.0),
    },
}


# ---------- Vector Math Helpers ----------

def v_add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def v_sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def v_scale(a, s):
    return (a[0] * s, a[1] * s, a[2] * s)


def v_dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def v_cross(a, b):
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def v_len(a):
    return math.sqrt(v_dot(a, a))


def v_norm(a):
    length = v_len(a)
    if length == 0:
        return (0.0, 0.0, 0.0)
    return (a[0] / length, a[1] / length, a[2] / length)


def rot_x(v, ang):
    c, s = math.cos(ang), math.sin(ang)
    return (v[0], v[1] * c - v[2] * s, v[1] * s + v[2] * c)


def rot_y(v, ang):
    c, s = math.cos(ang), math.sin(ang)
    return (v[0] * c + v[2] * s, v[1], -v[0] * s + v[2] * c)


def rot_z(v, ang):
    c, s = math.cos(ang), math.sin(ang)
    return (v[0] * c - v[1] * s, v[0] * s + v[1] * c, v[2])


def lerp(a, b, t):
    return a + (b - a) * t


def clamp01(x):
    return max(0.0, min(1.0, x))


def mix_rgb(c1, c2, t):
    t = clamp01(t)
    return (lerp(c1[0], c2[0], t), lerp(c1[1], c2[1], t), lerp(c1[2], c2[2], t))


def face_normal_and_center(verts, face):
    pts = [verts[i] for i in face]
    center = (
        sum(p[0] for p in pts) / len(pts),
        sum(p[1] for p in pts) / len(pts),
        sum(p[2] for p in pts) / len(pts),
    )
    # Newell-style / triangle normal from first 3 vertices
    normal = v_norm(v_cross(v_sub(pts[1], pts[0]), v_sub(pts[2], pts[0])))
    return normal, center


def ensure_outward_faces(verts, faces):
    out = []
    for f in faces:
        normal, center = face_normal_and_center(verts, f)
        if v_dot(normal, center) < 0:
            out.append(tuple(reversed(f)))
        else:
            out.append(tuple(f))
    return out


# ---------- 3D Polyhedra Builders ----------

def build_d4():
    """
    Regular tetrahedron with beveled prism-like depth viewed slightly from front-above,
    giving a dramatic 3D pyramid silhouette with a large centered front triangle.
    """
    # Equilateral front face tilted slightly back, with a visible rear/top-left & top-right edge bevel
    # Build a true regular tetrahedron first, then orient cleanly
    r = 1.0
    # Base equilateral triangle in XZ plane + apex on +Y
    v_top = (0.0, 1.0, 0.0)
    base_y = -1.0 / 3.0
    base_r = math.sqrt(8.0 / 9.0)
    # Place front edge horizontally at +Z, back vertex at -Z
    v_fl = (-base_r * math.sin(math.pi / 3.0), base_y,  base_r * math.cos(math.pi / 3.0))
    v_fr = ( base_r * math.sin(math.pi / 3.0), base_y,  base_r * math.cos(math.pi / 3.0))
    v_bk = (0.0, base_y, -base_r)

    # Normalize & center vertically
    raw = [v_top, v_fl, v_fr, v_bk]
    verts = [v_norm(v) for v in raw]

    # Chamfered / beveled tetrahedron? No — a crisp slightly-pitched tetrahedron shows
    # the HUGE front triangle + a subtle sliver of the right/left pyramid flank when rotated ~16 deg,
    # OR even better: a subtly beveled 3D tetrahedron (truncated edges by 10%) so ALL 3 pyramid edges
    # show crisp 3D beveled side facets around the main front triangle symmetrically!
    # Wait: let's build a TRUE symmetric beveled tetrahedron (4 main triangles + 6 sleek bevel quads + 4 corner bevels)
    # viewed straight-on at the front triangle! That gives 100% symmetric triangular pyramid silhouette + unmistakable 3D depth!
    # Let's align the front face (v_top, v_fl, v_fr) straight toward +Z with apex UP:
    f_front = (0, 1, 2)
    f_left = (0, 3, 1)
    f_right = (0, 2, 3)
    f_bottom = (1, 3, 2)
    faces = ensure_outward_faces(verts, [f_front, f_left, f_right, f_bottom])

    # Align face 0 normal to +Z, v0 (top) straight UP
    v0, v1, v2 = verts[0], verts[1], verts[2]
    W = v_norm(v_add(v_add(v0, v1), v2))
    V = v_norm(v_sub(v0, v_scale(W, v_dot(v0, W))))
    U = v_norm(v_cross(V, W))
    aligned = [(v_dot(v, U), v_dot(v, V), v_dot(v, W)) for v in verts]

    # Now construct a symmetric 3D beveled tetrahedron by pulling an inner front triangle slightly forward
    # so the 3 side faces tilt cleanly into view around the equilateral triangle!
    # Front outer triangle vertices (at z = 0.0), inner raised plateau (at z = +0.42, shrunk 76%)
    p0, p1, p2 = aligned[0], aligned[1], aligned[2]
    # Shift vertically so the bounding triangle is centered nicely on canvas
    mid_y = (p0[1] + p1[1]) * 0.5
    outer = [(p[0], p[1] - mid_y, 0.0) for p in (p0, p1, p2)]
    # Normalize outer radius to ~1.05 for visual parity with other dice
    max_r = max(math.hypot(p[0], p[1]) for p in outer)
    outer = [(p[0] / max_r * 1.06, p[1] / max_r * 1.06, -0.15) for p in outer]
    cx = sum(p[0] for p in outer) / 3.0
    cy = sum(p[1] for p in outer) / 3.0
    shrink = 0.74
    inner = [
        (cx + (p[0] - cx) * shrink, cy + (p[1] - cy) * shrink, 0.52)
        for p in outer
    ]
    b_verts = inner + outer  # 0,1,2 = front triangle; 3,4,5 = outer pyramid rim
    b_faces = [
        (0, 1, 2),          # front equilateral face (index 0)
        (0, 3, 4, 1),       # left beveled slope
        (1, 4, 5, 2),       # bottom beveled slope
        (2, 5, 3, 0),       # right beveled slope
    ]
    b_faces = ensure_outward_faces(b_verts, b_faces)
    return {
        "verts": b_verts,
        "faces": b_faces,
        "front_idx": 0,
        "radius": 218.0,
        "cam_dist": 6.2,
        "glint_pt_idx": 0,
        "face_scale": 0.94,
    }


def build_d6():
    """
    Chamfered 3D cube viewed straight-on: big square front face + 4 gleaming angled bevel
    edges + 4 corner bevel facets. Unmistakably a 3D tabletop D6 with centered upright numbers.
    """
    # Outer square at z = -0.25, inner raised square at z = +0.55
    s_out = 0.86
    s_in = 0.66
    c_cut = 0.14  # chamfer corners slightly so it feels like real rounded tabletop dice

    # 8 vertices of chamfered front face (octagon with 4 long sides + 4 tiny chamfered corners)
    # Wait: even cleaner & bolder as a true beveled cube with 4 crisp trapezoidal bevel sides
    # and slightly inset square front face:
    inner = [
        (-s_in,  s_in, 0.58),
        (-s_in, -s_in, 0.58),
        ( s_in, -s_in, 0.58),
        ( s_in,  s_in, 0.58),
    ]
    outer = [
        (-s_out,  s_out, -0.18),
        (-s_out, -s_out, -0.18),
        ( s_out, -s_out, -0.18),
        ( s_out,  s_out, -0.18),
    ]
    verts = inner + outer
    faces = [
        (0, 1, 2, 3),  # front square (index 0)
        (0, 3, 7, 4),  # top bevel
        (3, 2, 6, 7),  # right bevel
        (2, 1, 5, 6),  # bottom bevel
        (1, 0, 4, 5),  # left bevel
    ]
    faces = ensure_outward_faces(verts, faces)
    return {
        "verts": verts,
        "faces": faces,
        "front_idx": 0,
        "radius": 212.0,
        "cam_dist": 6.0,
        "glint_pt_idx": 0,
        "face_scale": 1.16,
    }


def build_d8():
    """
    Regular octahedron oriented to show the iconic tall 4-sided diamond silhouette:
    large front upper triangle facing the camera, flanked by crisp left/right facets
    and a dramatic darker lower facet below the equator.
    """
    raw = [
        ( 1,  0,  0), (-1,  0,  0),
        ( 0,  1,  0), ( 0, -1,  0),
        ( 0,  0,  1), ( 0,  0, -1),
    ]
    # Rotate 45° around Y so an equatorial edge faces straight forward, then pitch down 18°
    # so the front-upper equilateral triangle faces nearly straight toward the camera!
    verts = []
    for v in raw:
        v = rot_y(v, math.pi / 4.0)
        v = rot_x(v, math.radians(17.0))
        # Slight vertical stretch (1.06) to accentuate the iconic D8 diamond silhouette
        verts.append((v[0] * 0.98, v[1] * 1.04, v[2]))

    # All 8 octahedral faces
    # Indices: 0:(+X), 1:(-X), 2:(+Y top), 3:(-Y bottom), 4:(+Z), 5:(-Z)
    # After +45° around Y:
    #   v0 (+X) -> (+0.707, 0, -0.707) back-right
    #   v1 (-X) -> (-0.707, 0, +0.707) front-left
    #   v4 (+Z) -> (+0.707, 0, +0.707) front-right
    #   v5 (-Z) -> (-0.707, 0, -0.707) back-left
    faces = [
        (2, 1, 4),  # front-upper main face (index 0)
        (2, 4, 0),  # right-upper flank
        (2, 0, 5),  # back-upper
        (2, 5, 1),  # left-upper flank
        (3, 4, 1),  # front-lower face
        (3, 0, 4),  # right-lower flank
        (3, 5, 0),  # back-lower
        (3, 1, 5),  # left-lower flank
    ]
    faces = ensure_outward_faces(verts, faces)
    return {
        "verts": verts,
        "faces": faces,
        "front_idx": 0,
        "radius": 208.0,
        "cam_dist": 6.8,
        "glint_pt_idx": 2,
        "face_scale": 0.90,
    }


def build_d10():
    """
    True 3D pentagonal trapezohedron (10 planar kite faces) oriented with the front kite
    facing the camera for the unmistakable wide D10 diamond-kite silhouette.
    """
    n = 5
    R = 1.0
    h = 0.96
    # Planar kite condition for a pentagonal trapezohedron:
    # z0 / h = tan^2(pi / (2*n)) = tan^2(18 deg) ≈ 0.10557
    # Using slightly deeper equator belt (0.14) enhances readability while keeping kites visually crisp
    z0 = h * (math.tan(math.pi / (2.0 * n)) ** 2)

    verts = [
        (0.0,  h, 0.0),  # 0: top pole
        (0.0, -h, 0.0),  # 1: bottom pole
    ]
    # Upper ring (indices 2..6): put vertex 2 & 3 straddling +Z so kite faces straight forward
    # Angle for front kite midline = pi/2 (so x = cos, z = sin -> +Z is pi/2)
    step = 2.0 * math.pi / n
    for k in range(n):
        ang = math.pi / 2.0 - step / 2.0 + k * step
        verts.append((R * math.cos(ang), z0, R * math.sin(ang)))
    # Lower ring (indices 7..11): shifted by +step/2 so index 7 is straight at +Z (ang = pi/2)!
    for k in range(n):
        ang = math.pi / 2.0 + k * step
        verts.append((R * math.cos(ang), -z0, R * math.sin(ang)))

    # Pitch slightly forward (20 deg) so the front-upper kite face is big and prominent!
    verts = [rot_x(v, math.radians(20.0)) for v in verts]

    # Build the 10 kite faces:
    # Upper kites: (top_pole, upper[k], lower[k], upper[(k+1)%n])
    # Wait: verify indices!
    # upper[0] is at pi/2 - step/2 (front-right: +X, +Z)
    # upper[1] is at pi/2 + step/2 (front-left:  -X, +Z)
    # lower[0] is at pi/2          (front-center: 0, +Z)
    # So front upper kite is: (0, upper[0], lower[0], upper[1]) -> (0, 2, 7, 3)
    faces = []
    for k in range(n):
        u_a = 2 + k
        u_b = 2 + ((k + 1) % n)
        l_mid = 7 + k
        faces.append((0, u_b, l_mid, u_a))
    for k in range(n):
        l_a = 7 + k
        l_b = 7 + ((k + 1) % n)
        u_mid = 2 + ((k + 1) % n)
        faces.append((1, l_a, u_mid, l_b))

    faces = ensure_outward_faces(verts, faces)
    return {
        "verts": verts,
        "faces": faces,
        "front_idx": 0,
        "radius": 208.0,
        "cam_dist": 6.8,
        "glint_pt_idx": 0,
        "face_scale": 0.92,
    }


def build_d12():
    """
    Regular dodecahedron (12 regular pentagonal faces) aligned with one pentagon facing +Z
    (apex UP, flat edge at bottom). Iconic 10-sided decagon silhouette with central pentagon!
    """
    phi = (1.0 + math.sqrt(5.0)) / 2.0
    inv = 1.0 / phi

    raw_verts = []
    # (±1, ±1, ±1)
    for sx in (-1, 1):
        for sy in (-1, 1):
            for sz in (-1, 1):
                raw_verts.append((sx, sy, sz))
    # (0, ±inv, ±phi), (±inv, ±phi, 0), (±phi, 0, ±inv)
    for s1 in (-1, 1):
        for s2 in (-1, 1):
            raw_verts.append((0, s1 * inv, s2 * phi))
            raw_verts.append((s1 * inv, s2 * phi, 0))
            raw_verts.append((s1 * phi, 0, s2 * inv))

    verts = [v_norm(v) for v in raw_verts]

    # Dual of this dodecahedron: face normals are cyclic permutations of (0, ±phi, ±1)
    # (every face's 5 vertices have identical dot product = phi^2 with its normal!)
    ico_normals = [
        v_norm(v) for v in [
            (0,  phi,  1), (0, -phi,  1), (0,  phi, -1), (0, -phi, -1),
            (phi,  1, 0), (-phi,  1, 0), (phi, -1, 0), (-phi, -1, 0),
            (1, 0,  phi), (-1, 0,  phi), (1, 0, -phi), (-1, 0, -phi),
        ]
    ]

    faces = []
    for nrm in ico_normals:
        # The 5 vertices with maximum dot product with nrm form this pentagonal face
        scored = sorted(range(len(verts)), key=lambda i: v_dot(verts[i], nrm), reverse=True)
        pent = scored[:5]
        # Order the 5 vertices counter-clockwise around nrm
        ref = v_sub(verts[pent[0]], v_scale(nrm, v_dot(verts[pent[0]], nrm)))
        u_ax = v_norm(ref)
        v_ax = v_norm(v_cross(nrm, u_ax))
        pent.sort(key=lambda i: math.atan2(v_dot(verts[i], v_ax), v_dot(verts[i], u_ax)))
        faces.append(tuple(pent))

    # Align face 0 normal to +Z, and point vertex 0 of face 0 straight UP (+Y)
    f0 = faces[0]
    W, _ = face_normal_and_center(verts, f0)
    if v_dot(W, verts[f0[0]]) < 0:
        W = v_scale(W, -1.0)
    v0 = verts[f0[0]]
    V = v_norm(v_sub(v0, v_scale(W, v_dot(v0, W))))
    U = v_norm(v_cross(V, W))
    aligned = [(v_dot(v, U), v_dot(v, V), v_dot(v, W)) for v in verts]
    faces = ensure_outward_faces(aligned, faces)

    return {
        "verts": aligned,
        "faces": faces,
        "front_idx": 0,
        "radius": 208.0,
        "cam_dist": 7.2,
        "glint_pt_idx": f0[0],
        "face_scale": 1.05,
    }


def build_d20():
    """Regular icosahedron aligned with one equilateral face toward +Z (apex UP)."""
    phi = (1.0 + math.sqrt(5.0)) / 2.0
    raw_verts = [
        (-1,  phi, 0), ( 1,  phi, 0), (-1, -phi, 0), ( 1, -phi, 0),
        ( 0, -1,  phi), ( 0,  1,  phi), ( 0, -1, -phi), ( 0,  1, -phi),
        ( phi, 0, -1), ( phi, 0,  1), (-phi, 0, -1), (-phi, 0,  1),
    ]
    verts = [v_norm(v) for v in raw_verts]

    edge_len = min(
        v_len(v_sub(verts[i], verts[j]))
        for i in range(len(verts))
        for j in range(i + 1, len(verts))
    )
    tol = 1e-4
    faces = []
    n = len(verts)
    for i in range(n):
        for j in range(i + 1, n):
            if abs(v_len(v_sub(verts[i], verts[j])) - edge_len) > tol:
                continue
            for k in range(j + 1, n):
                if (
                    abs(v_len(v_sub(verts[i], verts[k])) - edge_len) <= tol
                    and abs(v_len(v_sub(verts[j], verts[k])) - edge_len) <= tol
                ):
                    faces.append((i, j, k))

    faces = ensure_outward_faces(verts, faces)
    f0 = faces[0]
    v0, v1, v2 = verts[f0[0]], verts[f0[1]], verts[f0[2]]
    W = v_norm(v_add(v_add(v0, v1), v2))
    V = v_norm(v_sub(v0, v_scale(W, v_dot(v0, W))))
    U = v_norm(v_cross(V, W))
    aligned = [(v_dot(v, U), v_dot(v, V), v_dot(v, W)) for v in verts]
    faces = ensure_outward_faces(aligned, faces)

    return {
        "verts": aligned,
        "faces": faces,
        "front_idx": 0,
        "radius": 208.0,
        "cam_dist": 7.5,
        "glint_pt_idx": f0[0],
        "face_scale": 0.96,
    }


DICE_BUILDERS = {
    "d4": build_d4,
    "d6": build_d6,
    "d8": build_d8,
    "d10": build_d10,
    "d12": build_d12,
    "d20": build_d20,
}


# ---------- Rendering Utilities ----------

def project_point(v, radius, cx, cy, cam_dist):
    scale = cam_dist / (cam_dist - v[2])
    return (cx + v[0] * radius * scale, cy - v[1] * radius * scale)


def surface_to_pil(surface):
    w = surface.get_width()
    h = surface.get_height()
    buf = surface.get_data()
    img = Image.frombuffer("RGBA", (w, h), bytes(buf), "raw", "BGRA", 0, 1).copy()
    px = img.load()
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if 0 < a < 255:
                inv = 255.0 / a
                px[x, y] = (
                    min(255, int(r * inv + 0.5)),
                    min(255, int(g * inv + 0.5)),
                    min(255, int(b * inv + 0.5)),
                    a,
                )
    return img


def get_front_face_info(spec, size=SIZE):
    scale_factor = size / float(SIZE)
    cx, cy = size / 2.0, size / 2.0
    radius = spec["radius"] * scale_factor
    f = spec["faces"][spec["front_idx"]]
    pts = [project_point(spec["verts"][idx], radius, cx, cy, spec["cam_dist"]) for idx in f]
    fx = sum(p[0] for p in pts) / len(pts)
    fy = sum(p[1] for p in pts) / len(pts)
    return (fx, fy), pts


def draw_polyhedron_body(die_key, theme_key, size=SIZE):
    """Render any polyhedral die body with consistent jewel-toned shading & metallic trim."""
    spec = DICE_BUILDERS[die_key]()
    theme = THEMES[theme_key]
    verts = spec["verts"]
    faces = spec["faces"]
    front_idx = spec["front_idx"]
    cam_dist = spec["cam_dist"]

    scale_factor = size / float(SIZE)
    cx = size / 2.0
    cy = size / 2.0
    radius = spec["radius"] * scale_factor

    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
    ctx = cairo.Context(surface)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)

    key_light = v_norm((-0.45, 0.62, 0.78))
    rim_light = v_norm((0.68, -0.58, 0.35))
    view_dir = (0.0, 0.0, 1.0)

    visible = []
    for f_idx, face in enumerate(faces):
        normal, center = face_normal_and_center(verts, face)
        if normal[2] > 0.02:
            pts2d = [project_point(verts[i], radius, cx, cy, cam_dist) for i in face]
            visible.append((center[2], f_idx, normal, center, pts2d))

    visible.sort(key=lambda item: item[0])

    # 1. Outer crisp dark silhouette border
    ctx.save()
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    for _, _, _, _, pts in visible:
        ctx.move_to(*pts[0])
        for p in pts[1:]:
            ctx.line_to(*p)
        ctx.close_path()
        ctx.set_source_rgba(0.06, 0.04, 0.07, 0.92)
        ctx.set_line_width(14.0 * scale_factor)
        ctx.stroke()
    ctx.restore()

    # 2. Shaded facets with directional + specular + rim lighting + marbled resin sheen
    rng = random.Random(hash((die_key, 42)) & 0xFFFFFFFF)
    for _, f_idx, normal, center, pts in visible:
        ndotl = max(0.0, v_dot(normal, key_light))
        half_v = v_norm(v_add(key_light, view_dir))
        spec_val = max(0.0, v_dot(normal, half_v)) ** 14
        rim = max(0.0, v_dot(normal, rim_light)) ** 2.2

        if f_idx == front_idx:
            lit = mix_rgb(theme["deep"], theme["base"], 0.88)
            lit = mix_rgb(lit, theme["highlight"], 0.16)
        else:
            shade_t = clamp01(0.18 + 0.85 * ndotl)
            lit = mix_rgb(theme["deep"], theme["base"], shade_t)
            lit = mix_rgb(lit, theme["highlight"], spec_val * 0.55 + max(0.0, ndotl - 0.65) * 0.45)
            lit = mix_rgb(lit, theme["rim"], rim * 0.22)

        p_cx = sum(p[0] for p in pts) / len(pts)
        p_cy = sum(p[1] for p in pts) / len(pts)
        grad_dx = 75.0 * scale_factor
        grad_dy = 90.0 * scale_factor
        pat = cairo.LinearGradient(p_cx - grad_dx, p_cy - grad_dy, p_cx + grad_dx, p_cy + grad_dy)
        c_top = mix_rgb(lit, theme["highlight"], 0.22 if f_idx != front_idx else 0.14)
        c_bot = mix_rgb(lit, theme["deep"], 0.28 if f_idx != front_idx else 0.16)
        pat.add_color_stop_rgba(0.0, c_top[0], c_top[1], c_top[2], 1.0)
        pat.add_color_stop_rgba(1.0, c_bot[0], c_bot[1], c_bot[2], 1.0)

        ctx.save()
        ctx.move_to(*pts[0])
        for p in pts[1:]:
            ctx.line_to(*p)
        ctx.close_path()
        ctx.set_source(pat)
        ctx.fill_preserve()
        ctx.clip()

        # Soft marbled radial gradients
        min_x = min(p[0] for p in pts)
        max_x = max(p[0] for p in pts)
        min_y = min(p[1] for p in pts)
        max_y = max(p[1] for p in pts)
        for _ in range(10):
            bx = rng.uniform(min_x, max_x)
            by = rng.uniform(min_y, max_y)
            br = rng.uniform(26.0, 62.0) * scale_factor
            brighter = rng.random() > 0.45
            dab = theme["highlight"] if brighter else theme["deep"]
            alpha = 0.08 if f_idx == front_idx else 0.11
            rpat = cairo.RadialGradient(bx, by, 1.0, bx, by, br)
            rpat.add_color_stop_rgba(0.0, dab[0], dab[1], dab[2], alpha)
            rpat.add_color_stop_rgba(1.0, dab[0], dab[1], dab[2], 0.0)
            ctx.set_source(rpat)
            ctx.arc(bx, by, br, 0, 2 * math.pi)
            ctx.fill()

        # Subtle inner bevel hairline on the front face
        if f_idx == front_idx:
            shrink = 0.89
            inner = [
                (p_cx + (p[0] - p_cx) * shrink, p_cy + (p[1] - p_cy) * shrink)
                for p in pts
            ]
            ctx.move_to(*inner[0])
            for p in inner[1:]:
                ctx.line_to(*p)
            ctx.close_path()
            ctx.set_source_rgba(1.0, 0.96, 0.85, 0.16)
            ctx.set_line_width(2.4 * scale_factor)
            ctx.stroke()

        ctx.restore()

    # 3. Metallic gilded edge lines
    ctx.save()
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    for _, f_idx, _, _, pts in visible:
        ctx.move_to(*pts[0])
        for p in pts[1:]:
            ctx.line_to(*p)
        ctx.close_path()
        ctx.set_source_rgba(theme["edge_dark"][0], theme["edge_dark"][1], theme["edge_dark"][2], 0.85)
        ctx.set_line_width((6.8 if f_idx == front_idx else 5.4) * scale_factor)
        ctx.stroke_preserve()

        ctx.set_source_rgba(theme["edge"][0], theme["edge"][1], theme["edge"][2], 0.96)
        ctx.set_line_width((3.4 if f_idx == front_idx else 2.5) * scale_factor)
        ctx.stroke()
    ctx.restore()

    # 4. Crisp specular sheen along top-left edge of front face
    front_pts = [pts for _, f_idx, _, _, pts in visible if f_idx == front_idx][0]
    ctx.save()
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.move_to(*front_pts[0])
    ctx.line_to(*front_pts[1])
    ctx.set_source_rgba(1.0, 0.98, 0.88, 0.65)
    ctx.set_line_width(2.0 * scale_factor)
    ctx.stroke()
    ctx.restore()

    # 5. Glossy highlight glint at top vertex
    gx, gy = project_point(verts[spec["glint_pt_idx"]], radius, cx, cy, cam_dist)
    ctx.save()
    rad = cairo.RadialGradient(gx, gy, 1.0, gx, gy, 24.0 * scale_factor)
    rad.add_color_stop_rgba(0.0, 1.0, 0.99, 0.92, 0.78)
    rad.add_color_stop_rgba(0.35, 1.0, 0.95, 0.80, 0.28)
    rad.add_color_stop_rgba(1.0, 1.0, 0.95, 0.80, 0.0)
    ctx.set_source(rad)
    ctx.arc(gx, gy, 24.0 * scale_factor, 0, 2 * math.pi)
    ctx.fill()
    ctx.restore()

    return surface_to_pil(surface)


def draw_shadow(size=SIZE):
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
    ctx = cairo.Context(surface)
    ctx.save()
    ctx.translate(size / 2.0, size / 2.0)
    ctx.scale(1.0, 0.34)
    rad = cairo.RadialGradient(0, 0, 10.0, 0, 0, size * 0.40)
    rad.add_color_stop_rgba(0.0, 0.02, 0.01, 0.04, 0.70)
    rad.add_color_stop_rgba(0.55, 0.02, 0.01, 0.04, 0.34)
    rad.add_color_stop_rgba(1.0, 0.02, 0.01, 0.04, 0.0)
    ctx.set_source(rad)
    ctx.arc(0, 0, size * 0.40, 0, 2 * math.pi)
    ctx.fill()
    ctx.restore()
    return surface_to_pil(surface)


def draw_glow(is_crit=True, size=SIZE):
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
    ctx = cairo.Context(surface)
    cx = size / 2.0
    cy = size / 2.0

    rad = cairo.RadialGradient(cx, cy, 40.0, cx, cy, size * 0.49)
    if is_crit:
        rad.add_color_stop_rgba(0.0, 1.0, 0.92, 0.42, 0.95)
        rad.add_color_stop_rgba(0.45, 1.0, 0.78, 0.16, 0.52)
        rad.add_color_stop_rgba(0.78, 1.0, 0.65, 0.08, 0.16)
        rad.add_color_stop_rgba(1.0, 1.0, 0.65, 0.08, 0.0)
    else:
        rad.add_color_stop_rgba(0.0, 1.0, 0.20, 0.16, 0.90)
        rad.add_color_stop_rgba(0.45, 0.88, 0.10, 0.12, 0.48)
        rad.add_color_stop_rgba(0.78, 0.70, 0.05, 0.08, 0.14)
        rad.add_color_stop_rgba(1.0, 0.70, 0.05, 0.08, 0.0)

    ctx.set_source(rad)
    ctx.arc(cx, cy, size * 0.49, 0, 2 * math.pi)
    ctx.fill()

    num_rays = 12 if is_crit else 8
    ctx.save()
    ctx.translate(cx, cy)
    for i in range(num_rays):
        angle = (2.0 * math.pi / num_rays) * i
        ctx.save()
        ctx.rotate(angle)
        r_pat = cairo.LinearGradient(0, 0, 0, -size * 0.48)
        if is_crit:
            r_pat.add_color_stop_rgba(0.2, 1.0, 0.96, 0.65, 0.62)
            r_pat.add_color_stop_rgba(1.0, 1.0, 0.82, 0.20, 0.0)
        else:
            r_pat.add_color_stop_rgba(0.2, 1.0, 0.36, 0.24, 0.50)
            r_pat.add_color_stop_rgba(1.0, 0.85, 0.08, 0.08, 0.0)
        ctx.move_to(0, -size * 0.12)
        ctx.line_to(-16, -size * 0.46)
        ctx.line_to(16, -size * 0.46)
        ctx.close_path()
        ctx.set_source(r_pat)
        ctx.fill()
        ctx.restore()
    ctx.restore()

    return surface_to_pil(surface)


# ---------- Modular Centered Face Number Sprites ----------

def draw_face_glyph(label, style="normal", size=FACE_TEX_SIZE):
    """
    Render a centered embossed face label ("0".."20", "00", "30".."90") in a 256x256 texture.
    Underlines "6" and "9" automatically so orientation is unmistakable on any die.
    """
    scale_factor = size / float(FACE_TEX_SIZE)
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    font_size = int((114 if len(label) == 1 else 96) * scale_factor)
    font = load_font(FONT_SERIF_BOLD, font_size)

    fx = size / 2.0
    fy = size / 2.0

    bbox = draw.textbbox((0, 0), label, font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    tx = fx - tw / 2.0 - bbox[0]
    ty = fy - th / 2.0 - bbox[1]

    if style == "crit":
        fill_color = (255, 232, 118, 255)
        stroke_color = (72, 34, 4, 255)
        glow_color = (255, 200, 48, 175)
    elif style == "fail":
        fill_color = (255, 118, 102, 255)
        stroke_color = (64, 10, 12, 255)
        glow_color = (255, 58, 42, 160)
    else:
        fill_color = (255, 248, 224, 255)
        stroke_color = (34, 18, 14, 255)
        glow_color = None

    if glow_color is not None:
        glow_layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        gdraw = ImageDraw.Draw(glow_layer)
        gdraw.text(
            (tx, ty),
            label,
            font=font,
            fill=glow_color,
            stroke_width=max(2, int(6 * scale_factor)),
            stroke_fill=glow_color,
        )
        glow_layer = glow_layer.filter(ImageFilter.GaussianBlur(radius=8 * scale_factor))
        img = Image.alpha_composite(img, glow_layer)
        draw = ImageDraw.Draw(img)

    shadow_off = max(2, int(4 * scale_factor))
    draw.text(
        (tx, ty + shadow_off),
        label,
        font=font,
        fill=(15, 8, 10, 210),
        stroke_width=max(2, int(4.5 * scale_factor)),
        stroke_fill=(15, 8, 10, 210),
    )
    draw.text(
        (tx, ty),
        label,
        font=font,
        fill=fill_color,
        stroke_width=max(2, int(4.0 * scale_factor)),
        stroke_fill=stroke_color,
    )

    if label in ("6", "9"):
        bar_w = int(40 * scale_factor)
        bar_h = max(4, int(7 * scale_factor))
        bar_y = int(fy + th / 2.0 + 10 * scale_factor)
        bar_x0 = int(fx - bar_w / 2.0)
        bar_x1 = int(fx + bar_w / 2.0)
        draw.rounded_rectangle(
            [bar_x0 - 2, bar_y - 2 + shadow_off, bar_x1 + 2, bar_y + bar_h + 2 + shadow_off],
            radius=int(3 * scale_factor),
            fill=(15, 8, 10, 210),
        )
        draw.rounded_rectangle(
            [bar_x0 - 2, bar_y - 2, bar_x1 + 2, bar_y + bar_h + 2],
            radius=int(3 * scale_factor),
            fill=stroke_color,
        )
        draw.rounded_rectangle(
            [bar_x0, bar_y, bar_x1, bar_y + bar_h],
            radius=int(2 * scale_factor),
            fill=fill_color,
        )

    return img


# ---------- Modular Result Banner Components ----------

def draw_banner_plaque(style="normal"):
    """Blank medieval beveled plaque (680x164) in normal, crit (gold), or fail (crimson)."""
    w, h = 680, 164
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    ctx = cairo.Context(surface)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)

    if style == "crit":
        bg_top = (0.20, 0.13, 0.03, 0.94)
        bg_bot = (0.10, 0.06, 0.02, 0.96)
        border = (0.98, 0.80, 0.24, 1.0)
        border_inner = (1.0, 0.94, 0.62, 0.65)
    elif style == "fail":
        bg_top = (0.22, 0.04, 0.05, 0.94)
        bg_bot = (0.10, 0.02, 0.03, 0.96)
        border = (0.92, 0.25, 0.22, 1.0)
        border_inner = (1.0, 0.56, 0.48, 0.60)
    else:
        bg_top = (0.10, 0.10, 0.16, 0.93)
        bg_bot = (0.05, 0.05, 0.09, 0.95)
        border = (0.86, 0.72, 0.36, 1.0)
        border_inner = (0.98, 0.90, 0.64, 0.45)

    pad = 16
    rx = 22
    x0, y0, x1, y1 = pad, pad, w - pad, h - pad

    def rounded_rect_path(xa, ya, xb, yb, r):
        ctx.new_sub_path()
        ctx.arc(xb - r, ya + r, r, -math.pi / 2, 0)
        ctx.arc(xb - r, yb - r, r, 0, math.pi / 2)
        ctx.arc(xa + r, yb - r, r, math.pi / 2, math.pi)
        ctx.arc(xa + r, ya + r, r, math.pi, 3 * math.pi / 2)
        ctx.close_path()

    ctx.save()
    rounded_rect_path(x0, y0 + 6, x1, y1 + 6, rx)
    ctx.set_source_rgba(0.0, 0.0, 0.0, 0.55)
    ctx.fill()
    ctx.restore()

    pat = cairo.LinearGradient(0, y0, 0, y1)
    pat.add_color_stop_rgba(0.0, *bg_top)
    pat.add_color_stop_rgba(1.0, *bg_bot)
    rounded_rect_path(x0, y0, x1, y1, rx)
    ctx.set_source(pat)
    ctx.fill_preserve()

    ctx.set_source_rgba(*border)
    ctx.set_line_width(5.5)
    ctx.stroke()

    rounded_rect_path(x0 + 8, y0 + 8, x1 - 8, y1 - 8, rx - 6)
    ctx.set_source_rgba(*border_inner)
    ctx.set_line_width(1.8)
    ctx.stroke()

    for dx in (x0 + 36, x1 - 36):
        dy = h / 2.0
        ctx.move_to(dx, dy - 10)
        ctx.line_to(dx + 9, dy)
        ctx.line_to(dx, dy + 10)
        ctx.line_to(dx - 9, dy)
        ctx.close_path()
        ctx.set_source_rgba(*border)
        ctx.fill()

    return surface_to_pil(surface)


def draw_banner_subtitle(text, style="normal"):
    """Crisp centered top subtitle strip (680x44) overlaid on the plaque."""
    w, h = 680, 44
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    font_sub = load_font(FONT_SANS_BOLD, 24)
    color = (255, 140, 128, 255) if style == "fail" else (242, 206, 114, 255)

    sb = draw.textbbox((0, 0), text, font=font_sub)
    sw = sb[2] - sb[0]
    sh = sb[3] - sb[1]
    sx = (w - sw) / 2.0 - sb[0]
    sy = (h - sh) / 2.0 - sb[1]
    draw.text((sx, sy + 2), text, font=font_sub, fill=(0, 0, 0, 205))
    draw.text((sx, sy), text, font=font_sub, fill=color)
    return img


def draw_banner_token(text, w, h=96, style="normal"):
    """Render a large serif banner word or digit cleanly centered in a fixed box."""
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    font_big = load_font(FONT_SERIF_BOLD, 74)

    if style == "crit":
        fill = (255, 224, 96, 255)
    elif style == "fail":
        fill = (255, 118, 102, 255)
    else:
        fill = (255, 248, 228, 255)

    bb = draw.textbbox((0, 0), text, font=font_big)
    tw = bb[2] - bb[0]
    th = bb[3] - bb[1]
    tx = (w - tw) / 2.0 - bb[0]
    # Keep consistent baseline across digits & words using reference '0'
    ref_b = draw.textbbox((0, 0), "0", font=font_big)
    ref_h = ref_b[3] - ref_b[1]
    ty = (h - ref_h) / 2.0 - ref_b[1]

    draw.text((tx, ty + 4), text, font=font_big, fill=(0, 0, 0, 220), stroke_width=4, stroke_fill=(0, 0, 0, 220))
    draw.text((tx, ty), text, font=font_big, fill=fill, stroke_width=3, stroke_fill=(24, 14, 10, 255))
    return img


def make_standalone_sprite(die_key, label, out_path, theme_key="crimson"):
    """Composite a 1024x1024 standalone sprite for ../Sprites/."""
    spec = DICE_BUILDERS[die_key]()
    body = draw_polyhedron_body(die_key, theme_key, size=1024)
    (fx, fy), _ = get_front_face_info(spec, size=1024)
    glyph_size = int(round(512 * spec["face_scale"]))
    glyph = draw_face_glyph(label, style="crit", size=glyph_size)
    # Optical vertical centering slightly adjusted for triangles
    y_nudge = 8 if die_key in ("d4", "d8", "d20") else 0
    px = int(round(fx - glyph.width / 2.0))
    py = int(round(fy + y_nudge - glyph.height / 2.0))
    body.alpha_composite(glyph, (px, py))
    body.save(out_path)


def make_standalone_d100_sprite(out_path):
    """Composite a 1024x1024 standalone percentile pair (00 + 0) for ../Sprites/D100.png."""
    canvas = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
    spec = build_d10()
    die_sz = 580
    (fx, fy), _ = get_front_face_info(spec, size=die_sz)
    glyph_sz = int(round((die_sz / 2.0) * spec["face_scale"]))

    # Left die (tens: crimson "00")
    b_left = draw_polyhedron_body("d10", "crimson", size=die_sz)
    g_left = draw_face_glyph("00", style="crit", size=glyph_sz)
    b_left.alpha_composite(g_left, (int(round(fx - g_left.width / 2)), int(round(fy - g_left.height / 2))))

    # Right die (ones: obsidian "0")
    b_right = draw_polyhedron_body("d10", "obsidian", size=die_sz)
    g_right = draw_face_glyph("0", style="crit", size=glyph_sz)
    b_right.alpha_composite(g_right, (int(round(fx - g_right.width / 2)), int(round(fy - g_right.height / 2))))

    canvas.alpha_composite(b_left, (24, 210))
    canvas.alpha_composite(b_right, (420, 234))
    canvas.save(out_path)


def main():
    global FONT_SERIF_BOLD, FONT_SANS_BOLD

    parser = argparse.ArgumentParser(description="Generate OBS Polyhedral Dice Roller sprites and overlays.")
    parser.add_argument("--serif-font", help="Path to a bold serif TTF/OTF font for dice numbers and headlines.")
    parser.add_argument("--sans-font", help="Path to a bold sans-serif TTF/OTF font for banner subtitles.")
    parser.add_argument("--showcase-dir", help="Optional directory to also export 1024x1024 standalone D4..D100 PNGs.")
    args = parser.parse_args()

    FONT_SERIF_BOLD = find_font(SERIF_FONT_CANDIDATES, args.serif_font)
    FONT_SANS_BOLD = find_font(SANS_FONT_CANDIDATES, args.sans_font)

    BODIES_DIR.mkdir(parents=True, exist_ok=True)
    FACES_DIR.mkdir(parents=True, exist_ok=True)
    BANNERS_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Print exact normalized face offsets for obs_dice_roller.lua
    print("=== Exact Front-Face Centers (normalized to die size) ===")
    for die_key, builder in DICE_BUILDERS.items():
        spec = builder()
        (fx, fy), _ = get_front_face_info(spec, size=SIZE)
        ox = (fx - SIZE / 2.0) / float(SIZE)
        oy = (fy - SIZE / 2.0) / float(SIZE)
        print(f"  {die_key:4s}: offset=({ox:+.4f}, {oy:+.4f}), face_scale={spec['face_scale']:.2f}")

    # 2. Generate themed blank bodies for all 6 polyhedral shapes (d100 uses d10)
    for die_key in DICE_BUILDERS:
        for theme_key in THEMES:
            img = draw_polyhedron_body(die_key, theme_key, size=SIZE)
            img.save(BODIES_DIR / f"{die_key}_{theme_key}.png")
    print(f"Wrote {len(DICE_BUILDERS) * len(THEMES)} themed polyhedral die bodies")

    # 3. Shadow & crit/fail glows
    draw_shadow(SIZE).save(ASSETS_DIR / "shadow.png")
    draw_glow(is_crit=True, size=SIZE).save(ASSETS_DIR / "glow_crit.png")
    draw_glow(is_crit=False, size=SIZE).save(ASSETS_DIR / "glow_fail.png")

    # 4. Modular face glyphs (0..20 + tens 00,30..90; plus gold crit & crimson fail variants)
    all_labels = [str(n) for n in range(0, 21)] + ["00", "30", "40", "50", "60", "70", "80", "90"]
    for lbl in all_labels:
        draw_face_glyph(lbl, style="normal").save(FACES_DIR / f"face_{lbl}.png")
    for lbl in ("0", "00", "4", "6", "8", "10", "12", "20"):
        draw_face_glyph(lbl, style="crit").save(FACES_DIR / f"face_crit_{lbl}.png")
    for lbl in ("00", "1"):
        draw_face_glyph(lbl, style="fail").save(FACES_DIR / f"face_fail_{lbl}.png")
    print("Wrote modular face number sprites (normal, crit, fail)")

    # 5. Modular result banner assets
    for style in ("normal", "crit", "fail"):
        draw_banner_plaque(style).save(BANNERS_DIR / f"plaque_{style}.png")
        for d in range(10):
            draw_banner_token(str(d), w=54, h=96, style=style).save(BANNERS_DIR / f"digit_{style}_{d}.png")

    draw_banner_token("ROLLED", w=310, h=96, style="normal").save(BANNERS_DIR / "word_rolled_normal.png")
    draw_banner_token("MAX", w=190, h=96, style="crit").save(BANNERS_DIR / "word_max_crit.png")
    draw_banner_token("NAT", w=180, h=96, style="crit").save(BANNERS_DIR / "word_nat_crit.png")
    draw_banner_token("NAT", w=180, h=96, style="fail").save(BANNERS_DIR / "word_nat_fail.png")
    draw_banner_token("ROLLED", w=310, h=96, style="fail").save(BANNERS_DIR / "word_rolled_fail.png")
    draw_banner_token("!", w=36, h=96, style="crit").save(BANNERS_DIR / "word_bang_crit.png")
    draw_banner_token("!", w=36, h=96, style="fail").save(BANNERS_DIR / "word_bang_fail.png")

    subtitles = {
        "d4_normal":   ("D4 ROLL RESULT", "normal"),
        "d4_crit":     ("D4  •  MAX ROLL!", "crit"),
        "d4_fail":     ("D4  •  MINIMUM ROLL!", "fail"),
        "d6_normal":   ("D6 ROLL RESULT", "normal"),
        "d6_crit":     ("D6  •  MAX ROLL!", "crit"),
        "d6_fail":     ("D6  •  MINIMUM ROLL!", "fail"),
        "d8_normal":   ("D8 ROLL RESULT", "normal"),
        "d8_crit":     ("D8  •  MAX ROLL!", "crit"),
        "d8_fail":     ("D8  •  MINIMUM ROLL!", "fail"),
        "d10_normal":  ("D10 ROLL RESULT", "normal"),
        "d10_crit":    ("D10  •  MAX ROLL!", "crit"),
        "d10_fail":    ("D10  •  MINIMUM ROLL!", "fail"),
        "d12_normal":  ("D12 ROLL RESULT", "normal"),
        "d12_crit":    ("D12  •  MAX ROLL!", "crit"),
        "d12_fail":    ("D12  •  MINIMUM ROLL!", "fail"),
        "d20_normal":  ("D20 ROLL RESULT", "normal"),
        "d20_crit":    ("NATURAL 20  •  CRITICAL HIT!", "crit"),
        "d20_fail":    ("NATURAL 1  •  CRITICAL FAIL!", "fail"),
        "d100_normal": ("D100 PERCENTILE RESULT", "normal"),
        "d100_crit":   ("D100  •  PERFECT 100!", "crit"),
        "d100_fail":   ("D100  •  CRITICAL 01!", "fail"),
    }
    for key, (label, style) in subtitles.items():
        draw_banner_subtitle(label, style=style).save(BANNERS_DIR / f"sub_{key}.png")
    print("Wrote modular banner plaques, digits, words, and subtitles")

    # 6. Optional standalone 1024x1024 showcase sprites
    if args.showcase_dir:
        out_dir = Path(args.showcase_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        showcase = [
            ("d4",  "4",  "D4.png",  "emerald"),
            ("d6",  "6",  "D6.png",  "sapphire"),
            ("d8",  "8",  "D8.png",  "obsidian"),
            ("d10", "10", "D10.png", "sapphire"),
            ("d12", "12", "D12.png", "emerald"),
            ("d20", "20", "D20.png", "crimson"),
        ]
        for dk, lbl, fname, th in showcase:
            make_standalone_sprite(dk, lbl, out_dir / fname, theme_key=th)
        make_standalone_d100_sprite(out_dir / "D100.png")
        print(f"Wrote standalone showcase sprites D4..D100 to {out_dir}")


if __name__ == "__main__":
    main()
