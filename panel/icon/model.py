"""The icon as a small model, made and photographed in Blender. Run it with Blender, not with Python:

    /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P panel/icon/model.py -- agent-inbox.png

A black frame lights part of a field of keys; a figure built of blocks dances on the frame's top
edge, outside it, and a few blocks drift on past the frame.

The figure is our own: it is not Clawd and is not to be made to look like it. Clawd belongs to
Anthropic, whose trademark rules ask for written permission before its marks go into another
program's icon, whatever colour they are given.
"""
import math
from pathlib import Path
import sys

import bmesh
import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
SIZE = 1024
INK, NIGHT = (0.93, 0.92, 0.89), (0.004, 0.004, 0.005)
# The frame: width, depth and height, and how round its corners are.
FRAME, ROUND = (20.0, 5.0, 15.0), 4.3
# The keys on the frame's face: where the columns and rows stand, and how each kind is lit and raised.
COLUMNS, ROWS = [-7.2 + 2.4 * at for at in range(7)], (2.9, -0.6, -4.1)
BRIGHT = {0: (2, 3), 1: (3, 4), 2: (4, 5)}
KEYS = {"dim": ((0.02, 0.02, 0.022), 0.0, 0.25), "mid": ((0.2, 0.2, 0.21), 0.0, 0.5), "lit": (INK, 1.1, 0.8)}
# The figure on a grid eleven wide and six tall, counted from its top left: a feeler, a low wide body, one arm
# flung up and the other down, one leg standing and the other kicked out.
BODY = [(5, 0)] + [(x, y) for x in range(2, 9) for y in range(1, 4)]
ARMS = [(1, 1), (0, 0), (9, 2), (10, 3)]
LEGS = [(3, 4), (3, 5), (6, 4), (7, 5)]
EYES = [(3, 2), (7, 2)]
# Which column the standing leg is in, how tall the grid is, and how much bigger than a key's width a block is.
STANDING, TALL, GROWN = 3, 6, 1.3
LEAN, STANDS_AT = math.radians(-9), -4.6
# The blocks that drift on past the frame: place and size.
DRIFT = [((11.6, -0.8, 9.6), 1.4), ((12.7, 0.6, 12.4), 1.1), ((10.9, 2.0, 14.8), 0.8)]


def material(name, colour, roughness, emission=0.0, coat=0.0):
    made = bpy.data.materials.new(name)
    made.use_nodes = True
    inputs = made.node_tree.nodes["Principled BSDF"].inputs
    inputs["Base Color"].default_value = (*colour, 1)
    inputs["Roughness"].default_value = roughness
    inputs["Emission Color"].default_value = (*colour, 1)
    inputs["Emission Strength"].default_value = emission
    inputs["Coat Weight"].default_value = coat
    return made


def box(name, size, place, look, bevel, corners=0.0):
    """A block of `size` at `place`. `corners` rounds the four edges that run from front to back."""
    mesh, shape = bpy.data.meshes.new(name), bmesh.new()
    bmesh.ops.create_cube(shape, size=1.0)
    for corner in shape.verts:
        corner.co = Vector((corner.co.x * size[0], corner.co.y * size[1], corner.co.z * size[2]))
    if corners:
        deep = [edge for edge in shape.edges if abs(edge.verts[0].co.y - edge.verts[1].co.y) > size[1] / 2]
        bmesh.ops.bevel(shape, geom=deep, offset=corners, segments=48, profile=0.5, affect="EDGES")
    shape.to_mesh(mesh)
    shape.free()
    mesh.materials.append(look)
    made = bpy.data.objects.new(name, mesh)
    made.location = place
    bpy.context.scene.collection.objects.link(made)
    edge = made.modifiers.new("edge", "BEVEL")
    edge.width, edge.segments, edge.limit_method, edge.angle_limit = bevel, 4, "ANGLE", math.radians(40)
    return made


def frame_and_keys():
    box("frame", FRAME, (0, 0, 0), material("frame", NIGHT, 0.2, coat=0.6), 0.35, ROUND)
    looks = {kind: material(kind, colour, 0.45, glow) for kind, (colour, glow, _) in KEYS.items()}
    face = -FRAME[1] / 2
    for row, height in enumerate(ROWS):
        lit = BRIGHT[row]
        for at, across in enumerate(COLUMNS):
            kind = "lit" if at in lit else "mid" if at in (lit[0] - 1, lit[1] + 1) else "dim"
            rise = KEYS[kind][2]
            box(f"key {row} {at}", (1.7, rise, 1.7), (across, face - rise / 2, height), looks[kind], 0.12)


def figure():
    """The figure, standing on the frame's top edge on one leg and leaning into its step."""
    stand = bpy.data.objects.new("figure", None)
    stand.location, stand.rotation_euler, stand.scale = (STANDS_AT, 0, FRAME[2] / 2), (0, LEAN, 0), (GROWN,) * 3
    bpy.context.scene.collection.objects.link(stand)
    body, eye = material("body", INK, 0.82, 0.12), material("eye", NIGHT, 0.6)
    for across, down in BODY + ARMS + LEGS:
        for layer in (-1, 0, 1):
            look = eye if (across, down) in EYES and layer == -1 else body
            block = box("block", (0.97, 0.97, 0.97), (across - STANDING, layer, TALL - 0.5 - down), look, 0.07)
            block.parent = stand


def drift():
    look = material("far", (0.28, 0.28, 0.3), 0.6)
    for at, (place, size) in enumerate(DRIFT):
        block = box(f"far {at}", (size, size, size), place, look, 0.1)
        block.rotation_euler = (0.3 * at, 0.5 + 0.4 * at, 0.2)


def light(name, kind, energy, place, towards=(0, 0, 3), **options):
    lamp = bpy.data.lights.new(name, kind)
    lamp.energy = energy
    for option, value in options.items():
        setattr(lamp, option, value)
    made = bpy.data.objects.new(name, lamp)
    made.location = place
    made.rotation_euler = (Vector(towards) - Vector(place)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(made)


def stage():
    """The lights and the camera: a soft key from the upper left, a low fill, and a rim from behind."""
    scene = bpy.context.scene
    world = bpy.data.worlds.new("room")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.05, 0.05, 0.055, 1)
    world.node_tree.nodes["Background"].inputs[1].default_value = 1.0
    scene.world = world
    light("key", "AREA", 14000, (-22, -30, 34), size=26)
    light("fill", "AREA", 1500, (30, -26, 2), size=30)
    light("rim", "AREA", 6000, (6, 26, 30), size=20)
    lens = bpy.data.cameras.new("lens")
    lens.type, lens.ortho_scale = "ORTHO", 31.0
    camera = bpy.data.objects.new("camera", lens)
    aim = Vector((1.0, 0, 4.2))
    camera.location = aim + Vector((-0.30, -0.93, 0.22)).normalized() * 80
    camera.rotation_euler = (aim - camera.location).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(camera)
    scene.camera = camera


def photograph(target):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples, scene.cycles.use_denoising = 128, True
    scene.render.film_transparent = True
    scene.render.resolution_x = scene.render.resolution_y = SIZE
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format, scene.render.image_settings.color_mode = "PNG", "RGBA"
    scene.view_settings.view_transform = "Standard"
    scene.render.filepath = str(target)
    bpy.ops.render.render(write_still=True)


def main(arguments):
    names = [value for value in arguments if not value.startswith("--")]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    frame_and_keys()
    figure()
    drift()
    stage()
    # A bare name is a file beside this script; a full path is taken as it is.
    photograph(HERE / (names[0] if names else "agent-inbox.png"))


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
