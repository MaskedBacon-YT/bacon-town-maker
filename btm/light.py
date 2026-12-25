"""Moods of light. Change one line in a story ("light": "storm") and the whole place feels different."""
import math

import bpy

from . import Oops
from .build import FOG, rgb

#            sky top    horizon    ground     sky   sun colour  power  height side  fog(near far most)  face light
LIGHTS = {
    "day": ("#3f8fdc", "#cfe8f5", "#8fa070", 0.75, "#fff0d8", 3.6, 48, -35, (40, 160, .6), 0.25),
    "morning": ("#86b9e6", "#ffe0bd", "#a59a80", 0.7, "#ffd9a6", 3.4, 22, 40, (24, 100, .7), 0.3),
    "golden": ("#5f78b8", "#ffb26b", "#93735a", 0.6, "#ffa552", 4.2, 14, -48, (28, 140, .6), 0.4),
    "dusk": ("#2b2456", "#d98094", "#4a3b5c", 0.7, "#ffa070", 1.7, 14, -55, (22, 120, .6), 0.75),
    "purple": ("#24164f", "#8a4fb0", "#3a2a5a", 0.8, "#c98cff", 1.1, 24, -50, (20, 110, .62), 0.8),
    "night": ("#070b22", "#1f2f5c", "#1a2440", 1.25, "#9fbcff", 1.5, 42, 35, (18, 95, .65), 0.85),
    "storm": ("#20262f", "#5b6672", "#333a40", 0.7, "#b9c9d8", 0.7, 55, 20, (9, 55, .85), 0.6),
    "blood": ("#160308", "#8e1a1f", "#2a0b10", 0.55, "#ff4a3a", 1.3, 18, -40, (10, 60, .8), 0.65),
    "snow": ("#8fa6c4", "#e3ebf4", "#c4cfdc", 0.8, "#fff3e2", 1.7, 30, -30, (14, 70, .85), 0.3),
    "inside": ("#d9d4cb", "#efe9de", "#a89c8c", 0.62, "#fff0dc", 1.2, 55, -25, (99, 999, 0), 0.35),
    "inside_night": ("#141b38", "#2b355f", "#232846", 2.6, "#9fbcff", 0.8, 40, 30, (99, 999, 0), 0.55),
    "inside_dark": ("#07080f", "#121526", "#0a0c14", 1.5, "#7f9fe8", 0.4, 35, 30, (99, 999, 0), 0.35),
}


def set_light(name, room=False):
    if name not in LIGHTS:
        raise Oops(f'There is no light called "{name}". Try: {", ".join(LIGHTS)}.')
    top, horizon, ground, sky, sun, power, high, side, fog, face = LIGHTS[name]
    FOG.update(color=(*[a * .68 + b * .32 for a, b in zip(rgb(horizon), rgb(top))], 1), near=fog[0], far=fog[1], most=fog[2])
    scene = bpy.context.scene
    world = bpy.data.worlds.new("sky")
    scene.world = world
    if not world.node_tree:
        world.use_nodes = True
    n, link = world.node_tree.nodes, world.node_tree.links
    n.clear()
    co, sep = n.new("ShaderNodeTexCoord"), n.new("ShaderNodeSeparateXYZ")
    ramp, bg, out = n.new("ShaderNodeValToRGB"), n.new("ShaderNodeBackground"), n.new("ShaderNodeOutputWorld")
    link.new(co.outputs["Generated"], sep.inputs[0])
    shift = n.new("ShaderNodeMapRange")
    shift.inputs["From Min"].default_value = -1
    link.new(sep.outputs[2], shift.inputs["Value"])
    link.new(shift.outputs[0], ramp.inputs[0])
    els = ramp.color_ramp.elements
    els[0].position, els[0].color = 0.44, (*rgb(ground), 1)
    els[1].position, els[1].color = 0.72, (*rgb(top), 1)
    mid = els.new(0.505)
    mid.color = (*rgb(horizon), 1)
    link.new(ramp.outputs[0], bg.inputs[0])
    bg.inputs[1].default_value = sky
    if room:                                                    # outside a room the camera sees plain dark, like a stage
        path, dark, mix = n.new("ShaderNodeLightPath"), n.new("ShaderNodeBackground"), n.new("ShaderNodeMixShader")
        dark.inputs[0].default_value = (*rgb("#1a1524"), 1)
        link.new(path.outputs["Is Camera Ray"], mix.inputs[0])
        link.new(bg.outputs[0], mix.inputs[1])
        link.new(dark.outputs[0], mix.inputs[2])
        link.new(mix.outputs[0], out.inputs[0])
    else:
        link.new(bg.outputs[0], out.inputs[0])
    data = bpy.data.lights.new("sun", "SUN")
    data.energy, data.color, data.angle = power, rgb(sun), math.radians(2.5)
    ob = bpy.data.objects.new("sun", data)
    ob.rotation_euler = (math.radians(90 - high), 0, math.radians(side))
    scene.collection.objects.link(ob)
    # A soft light that travels with the camera, so faces can always be read.
    data = bpy.data.lights.new("face light", "AREA")
    data.size = 1.6
    data.color = rgb("#c9d4ff" if name in ("inside_night", "inside_dark") else "#ffe6cf")
    lamp = bpy.data.objects.new("face light", data)
    scene.collection.objects.link(lamp)
    return lamp, face
