"""Build the fictional product shot used by the advanced example and save it as a .blend.

  blender -b -t 4 --python-exit-code 1 --python build_scene.py -- --out shot.blend

A bottle and a carton for "Meridian Tonic" (fictional) on a curved sweep, three area
lights, depth of field. Everything is procedural; no external assets.
"""
import argparse
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector


def material(name, colour, roughness=0.4, metallic=0.0):
    mat = bpy.data.materials.new(name)
    shader = mat.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = (*colour, 1)
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Metallic"].default_value = metallic
    return mat


def mesh_object(name, vertices, faces, mat, smooth=True):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    for polygon in mesh.polygons:
        polygon.use_smooth = smooth
    mesh.materials.append(mat)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def lathe(name, profile, mat, centre=(0, 0), segments=64):
    """Solid of revolution from (radius, z) pairs."""
    cx, cy = centre
    vertices, faces = [], []
    for radius, z in profile:
        for i in range(segments):
            a = 2 * math.pi * i / segments
            vertices.append((cx + radius * math.cos(a), cy + radius * math.sin(a), z))
    for ring in range(len(profile) - 1):
        for i in range(segments):
            a, b = ring * segments + i, ring * segments + (i + 1) % segments
            faces.append((a, b, b + segments, a + segments))
    return mesh_object(name, vertices, faces, mat)


def box(name, centre, size, mat, turn=0.0, bevel=0.02):
    hx, hy, hz = (s / 2 for s in size)
    vertices = [(x, y, z) for x in (-hx, hx) for y in (-hy, hy) for z in (-hz, hz)]
    faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    obj = mesh_object(name, vertices, faces, mat, smooth=False)
    obj.location, obj.rotation_euler.z = centre, turn
    if bevel:
        modifier = obj.modifiers.new("bevel", "BEVEL")
        modifier.width, modifier.segments = bevel, 3
    return obj


def look_at(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def area_light(name, location, energy, size, colour, target=(0, 0, 0.9)):
    light = bpy.data.lights.new(name, "AREA")
    light.energy, light.size, light.color = energy, size, colour
    obj = bpy.data.objects.new(name, light)
    obj.location = location
    bpy.context.collection.objects.link(obj)
    look_at(obj, target)


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene

    sweep = material("sweep", (0.035, 0.09, 0.11), 0.65)
    glass = material("bottle", (0.55, 0.19, 0.025), 0.12, 0.35)
    cap = material("cap", (0.75, 0.6, 0.3), 0.25, 1.0)
    paper = material("paper", (0.82, 0.77, 0.66), 0.55)
    ink = material("ink", (0.02, 0.07, 0.09), 0.4)

    # Floor that curves up into a wall, so no horizon line crosses any ratio.
    profile = [(-9.0, 0.0), (1.4, 0.0)]
    radius = 2.2
    profile += [(1.4 + radius * math.sin(t), radius * (1 - math.cos(t)))
                for t in [math.pi / 2 * i / 16 for i in range(1, 17)]]
    profile.append((1.4 + radius, 9.0))
    vertices = [(x, y, z) for y, z in profile for x in (-9.0, 9.0)]
    faces = [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(profile) - 1)]
    mesh_object("sweep", vertices, faces, sweep)

    lathe("bottle", [(0, 0), (0.30, 0), (0.34, 0.05), (0.34, 1.12), (0.31, 1.24), (0.20, 1.36),
                     (0.115, 1.45), (0.11, 1.68), (0.0, 1.68)], glass, centre=(-0.36, 0))
    lathe("cap", [(0, 1.66), (0.135, 1.66), (0.14, 1.68), (0.14, 1.84), (0.125, 1.86), (0, 1.86)],
          cap, centre=(-0.36, 0))
    lathe("label", [(0.3435, 0.38), (0.3435, 0.92)], paper, centre=(-0.36, 0))
    lathe("band", [(0.345, 0.56), (0.345, 0.72)], ink, centre=(-0.36, 0))
    box("carton", (0.42, 0.18, 0.59), (0.55, 0.42, 1.18), paper, turn=math.radians(-18))
    box("stripe", (0.42, 0.18, 0.66), (0.556, 0.426, 0.2), ink, turn=math.radians(-18), bevel=0)

    area_light("key", (-3.0, -2.6, 3.4), 190, 1.6, (1.0, 0.93, 0.84))
    area_light("fill", (3.2, -2.2, 1.6), 45, 3.0, (0.8, 0.88, 1.0))
    area_light("rim", (1.8, 2.0, 2.8), 160, 0.8, (1.0, 0.78, 0.55))

    world = bpy.data.worlds.new("world")
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.02, 0.03, 0.04, 1)
    scene.world = world

    camera = bpy.data.cameras.new("Camera")
    camera.lens, camera.sensor_width = 70, 36
    obj = bpy.data.objects.new("Camera", camera)
    obj.location = (0.4, -6.4, 1.75)
    scene.collection.objects.link(obj)
    look_at(obj, (0.0, 0.0, 0.95))
    camera.dof.use_dof = True
    camera.dof.focus_distance = 6.2
    camera.dof.aperture_fstop = 1.4
    scene.camera = obj

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.seed = 3
    scene.render.resolution_x, scene.render.resolution_y = 1920, 1080
    scene.view_settings.view_transform = "AgX"


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    build()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(args.out.resolve()))


main()
