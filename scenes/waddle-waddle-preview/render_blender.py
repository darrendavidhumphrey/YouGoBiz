from pathlib import Path
import argparse
import json
import math
import random
import tempfile

import bpy
from mathutils import Matrix, Vector
from PIL import Image, ImageDraw, ImageOps

ROOT = Path(__file__).resolve().parent
FILES = ROOT / "files"
MM = 0.001
BOARD_THICKNESS_MM = 2.5
VICTORY_TOKEN_WIDTH_MM = 46.9
VICTORY_TOKEN_HEIGHT_MM = 31.8
VICTORY_TOKEN_THICKNESS_MM = 2.0

parser = argparse.ArgumentParser(description="Ray trace the saved Waddle Waddle scene")
parser.add_argument("--preview", action="store_true", help="Render a smaller, faster preview")
args = parser.parse_args()
with (ROOT / "final-scene.json").open(encoding="utf-8") as file:
    scene_data = json.load(file)

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
cycles_preferences = bpy.context.preferences.addons["cycles"].preferences
cycles_preferences.compute_device_type = "OPTIX"
cycles_preferences.get_devices()
gpu_devices = [device for device in cycles_preferences.devices if device.type == "OPTIX"]
if not gpu_devices:
    raise RuntimeError("No NVIDIA OptiX rendering device is available")
for device in cycles_preferences.devices:
    device.use = device in gpu_devices
scene.cycles.device = "GPU"
scene.cycles.samples = 24 if args.preview else 256
scene.cycles.use_denoising = True
scene.render.resolution_x = 3840
scene.render.resolution_y = 2160
scene.render.resolution_percentage = 60 if args.preview else 100
scene.render.image_settings.file_format = "PNG"
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"
scene.world.color = (0.18, 0.18, 0.18)
random.seed(19)


def material(name, color, roughness=0.5, metallic=0.0):
    result = bpy.data.materials.new(name)
    result.diffuse_color = (*color, 1)
    result.use_nodes = True
    shader = result.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (*color, 1)
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Metallic"].default_value = metallic
    return result


def image_material(name, path, roughness=0.6, screen=False, linen_scale=None):
    result = material(name, (1, 1, 1), roughness)
    nodes = result.node_tree.nodes
    texture = nodes.new("ShaderNodeTexImage")
    texture.image = bpy.data.images.load(str(path), check_existing=True)
    texture.interpolation = "Linear"
    shader = nodes.get("Principled BSDF")
    if linen_scale is not None:
        shader.inputs["Roughness"].default_value = 1
        shader.inputs["Specular IOR Level"].default_value = 0
        absorb = nodes.new("ShaderNodeMixRGB")
        absorb.blend_type = "MULTIPLY"
        absorb.inputs[0].default_value = 1
        absorb.inputs[2].default_value = (0.62, 0.62, 0.62, 1)
        result.node_tree.links.new(texture.outputs["Color"], absorb.inputs[1])
        result.node_tree.links.new(absorb.outputs["Color"], shader.inputs["Base Color"])
        coords = nodes.new("ShaderNodeTexCoord")
        mapping = nodes.new("ShaderNodeMapping")
        mapping.inputs["Scale"].default_value = (*linen_scale, 1)
        result.node_tree.links.new(coords.outputs["UV"], mapping.inputs["Vector"])
        waves = []
        for axis in ("X", "Y"):
            wave = nodes.new("ShaderNodeTexWave")
            wave.bands_direction = axis
            wave.inputs["Scale"].default_value = 1
            result.node_tree.links.new(mapping.outputs["Vector"], wave.inputs["Vector"])
            waves.append(wave)
        weave = nodes.new("ShaderNodeMath")
        weave.operation = "MULTIPLY"
        result.node_tree.links.new(waves[0].outputs["Color"], weave.inputs[0])
        result.node_tree.links.new(waves[1].outputs["Color"], weave.inputs[1])
        bump = nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.65
        bump.inputs["Distance"].default_value = 0.00012
        result.node_tree.links.new(weave.outputs[0], bump.inputs["Height"])
        result.node_tree.links.new(bump.outputs["Normal"], shader.inputs["Normal"])
    else:
        result.node_tree.links.new(texture.outputs["Color"], shader.inputs["Base Color"])
    if screen:
        emission = nodes.new("ShaderNodeEmission")
        result.node_tree.links.new(texture.outputs["Color"], emission.inputs["Color"])
        result.node_tree.links.new(emission.outputs["Emission"], nodes.get("Material Output").inputs["Surface"])
    return result


def wood_material(name, light, dark, scale=4, grain=(2.5, 85, 5), roughness=0.36):
    result = material(name, light, roughness)
    nodes = result.node_tree.nodes
    links = result.node_tree.links
    coordinates = nodes.new("ShaderNodeTexCoord")
    mapping = nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = grain
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = scale
    noise.inputs["Detail"].default_value = 3
    noise.inputs["Roughness"].default_value = 0.65
    noise.inputs["Distortion"].default_value = 0.35
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.2
    ramp.color_ramp.elements[0].color = (*dark, 1)
    ramp.color_ramp.elements[1].position = 0.8
    ramp.color_ramp.elements[1].color = (*light, 1)
    links.new(coordinates.outputs["Generated"], mapping.inputs["Vector"])
    links.new(mapping.outputs["Vector"], noise.inputs["Vector"])
    links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], nodes.get("Principled BSDF").inputs["Base Color"])
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.1
    bump.inputs["Distance"].default_value = 0.00015
    links.new(noise.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], nodes.get("Principled BSDF").inputs["Normal"])
    return result


def rounded_box(name, width, length, height, radius, position, angle, side, top=None,
                corner_segments=8, smooth_sides=False):
    points = []
    for x, y, start in [
        (width / 2 - radius, length / 2 - radius, 0),
        (-width / 2 + radius, length / 2 - radius, 90),
        (-width / 2 + radius, -length / 2 + radius, 180),
        (width / 2 - radius, -length / 2 + radius, 270),
    ]:
        for index in range(corner_segments + 1):
            theta = math.radians(start + index * 90 / corner_segments)
            points.append((x + radius * math.cos(theta), y + radius * math.sin(theta)))
    count = len(points)
    vertices = [(x * MM, y * MM, z * MM) for z in (0, height) for x, y in points]
    faces = [tuple(reversed(range(count)))]
    faces += [(i, (i + 1) % count, (i + 1) % count + count, i + count)
              for i in range(count)]
    faces.append(tuple(range(count, 2 * count)))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    if smooth_sides:
        for polygon in mesh.polygons[1:-1]:
            polygon.use_smooth = True
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = tuple(value * MM for value in position)
    obj.rotation_euler.z = math.radians(angle)
    obj.data.materials.append(side)
    if top is not None:
        obj.data.materials.append(top)
        obj.data.polygons[-1].material_index = 1
        uv = mesh.uv_layers.new(name="Artwork")
        for polygon in mesh.polygons:
            for loop_index in polygon.loop_indices:
                vertex = mesh.vertices[mesh.loops[loop_index].vertex_index].co
                uv.data[loop_index].uv = (vertex.x / (width * MM) + 0.5,
                                           vertex.y / (length * MM) + 0.5)
    return obj


def victory_token(name, image, position, angle, side, top):
    with Image.open(image) as artwork:
        width, height = artwork.size
        mask = artwork.getchannel("A")
        rows = list(range(0, height, 5))
        if rows[-1] != height - 1:
            rows.append(height - 1)
        left, right = [], []
        for y in rows:
            bounds = mask.crop((0, y, width, y + 1)).getbbox()
            if bounds:
                left.append((bounds[0], y))
                right.append((bounds[2] - 1, y))
    outline = left + right[::-1]
    if len(outline) < 6:
        raise ValueError(f"Invalid victory token outline: {image}")
    vertices = [((x / (width - 1) - 0.5) * VICTORY_TOKEN_WIDTH_MM * MM,
                 (0.5 - y / (height - 1)) * VICTORY_TOKEN_HEIGHT_MM * MM,
                 z * MM)
                for z in (0, VICTORY_TOKEN_THICKNESS_MM) for x, y in outline]
    count = len(outline)
    faces = [tuple(reversed(range(count)))]
    faces += [(i, (i + 1) % count, (i + 1) % count + count, i + count)
              for i in range(count)]
    faces.append(tuple(range(count, 2 * count)))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = tuple(value * MM for value in position)
    obj.rotation_euler.z = math.radians(angle)
    mesh.materials.append(side)
    mesh.materials.append(top)
    mesh.polygons[-1].material_index = 1
    uv = mesh.uv_layers.new(name="Artwork")
    for polygon in mesh.polygons:
        for loop_index in polygon.loop_indices:
            vertex = mesh.vertices[mesh.loops[loop_index].vertex_index].co
            uv.data[loop_index].uv = (vertex.x / (VICTORY_TOKEN_WIDTH_MM * MM) + 0.5,
                                     vertex.y / (VICTORY_TOKEN_HEIGHT_MM * MM) + 0.5)
    return obj


def box(name, dimensions, center, surface):
    bpy.ops.mesh.primitive_cube_add(size=1, location=tuple(v * MM for v in center))
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = tuple(v * MM for v in dimensions)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(surface)
    return obj


def beveled_box(name, dimensions, center, surface, radius):
    obj = box(name, dimensions, center, surface)
    bevel = obj.modifiers.new("Soft edges", "BEVEL")
    bevel.width = radius * MM
    bevel.segments = 4
    obj.modifiers.new("Weighted normals", "WEIGHTED_NORMAL")
    return obj


def cylinder(name, radius, height, center, surface, vertices=64):
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=vertices, radius=radius * MM, depth=height * MM,
        location=tuple(v * MM for v in center),
    )
    obj = bpy.context.object
    obj.name = name
    obj.data.materials.append(surface)
    return obj


def light(name, location, energy, size, target):
    data = bpy.data.lights.new(name, type="AREA")
    data.energy = energy
    data.color = (1, 0.73, 0.48)
    data.shape = "DISK"
    data.size = size * MM
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    obj.location = tuple(v * MM for v in location)
    obj.rotation_euler = (Vector(tuple(v * MM for v in target)) - obj.location).to_track_quat("-Z", "Y").to_euler()
    return obj


table_wood = material("Photographic warm wood table", (0.3, 0.1, 0.025), 0.45)
wood_nodes = table_wood.node_tree.nodes
wood_links = table_wood.node_tree.links
wood_coord = wood_nodes.new("ShaderNodeTexCoord")
wood_mapping = wood_nodes.new("ShaderNodeMapping")
wood_mapping.inputs["Rotation"].default_value[2] = math.pi / 2
wood_links.new(wood_coord.outputs["Generated"], wood_mapping.inputs["Vector"])
wood_color = wood_nodes.new("ShaderNodeTexImage")
wood_color.image = bpy.data.images.load(str(FILES / "wood_table_001_diff_4k.jpg"), check_existing=True)
wood_links.new(wood_mapping.outputs["Vector"], wood_color.inputs["Vector"])
wood_tone = wood_nodes.new("ShaderNodeHueSaturation")
wood_tone.inputs["Value"].default_value = 2.0
wood_links.new(wood_color.outputs["Color"], wood_tone.inputs["Color"])
wood_shader = wood_nodes.get("Principled BSDF")
wood_links.new(wood_tone.outputs["Color"], wood_shader.inputs["Base Color"])
wood_normal = wood_nodes.new("ShaderNodeTexImage")
wood_normal.image = bpy.data.images.load(str(FILES / "wood_table_001_nor_gl_4k.jpg"), check_existing=True)
wood_normal.image.colorspace_settings.name = "Non-Color"
wood_links.new(wood_mapping.outputs["Vector"], wood_normal.inputs["Vector"])
normal_map = wood_nodes.new("ShaderNodeNormalMap")
normal_map.inputs["Strength"].default_value = 1.8
wood_links.new(wood_normal.outputs["Color"], normal_map.inputs["Color"])
grain_bump = wood_nodes.new("ShaderNodeBump")
grain_bump.inputs["Strength"].default_value = 0.32
grain_bump.inputs["Distance"].default_value = 0.00025
wood_links.new(wood_color.outputs["Color"], grain_bump.inputs["Height"])
wood_links.new(normal_map.outputs["Normal"], grain_bump.inputs["Normal"])
wood_links.new(grain_bump.outputs["Normal"], wood_shader.inputs["Normal"])
paper = material("Card edges", (0.85, 0.84, 0.79), 0.7)
paper.node_tree.nodes.get("Principled BSDF").inputs["Specular IOR Level"].default_value = 0.05
board_edge = material("Dark blue textured board wrap", (0.008, 0.025, 0.055), 0.92)
edge_noise = board_edge.node_tree.nodes.new("ShaderNodeTexNoise")
edge_noise.inputs["Scale"].default_value = 180
edge_noise.inputs["Detail"].default_value = 2
edge_bump = board_edge.node_tree.nodes.new("ShaderNodeBump")
edge_bump.inputs["Strength"].default_value = 0.24
edge_bump.inputs["Distance"].default_value = 0.00008
board_edge.node_tree.links.new(edge_noise.outputs["Fac"], edge_bump.inputs["Height"])
board_edge.node_tree.links.new(edge_bump.outputs["Normal"],
                               board_edge.node_tree.nodes.get("Principled BSDF").inputs["Normal"])
housing = material("Shiny white plastic YouGo housing", (0.91, 0.92, 0.91), 0.23)
glass_black = material("Black glass bezel", (0.004, 0.005, 0.006), 0.16)
socket = material("USB-C opening", (0.008, 0.009, 0.01), 0.3)
metal = material("USB-C edge", (0.35, 0.37, 0.38), 0.24, 0.8)
usb_tongue = material("USB-C inner tongue", (0.17, 0.18, 0.18), 0.4)
fish_paint = wood_material("Painted wood fish", (0.65, 0.59, 0.44),
                           (0.43, 0.38, 0.27), 2, roughness=0.7)
fish_paint.node_tree.nodes.get("Principled BSDF").inputs["Specular IOR Level"].default_value = 0.05

table = cylinder("42 inch round table", 533.4, 25, (0, 0, -12.5), table_wood, 192)
table_bevel = table.modifiers.new("Rounded table edge", "BEVEL")
table_bevel.width = 2 * MM
table_bevel.segments = 3
table.modifiers.new("Weighted normals", "WEIGHTED_NORMAL")
board_mat = image_material("Waddle Waddle board", FILES / "gameboard 1024x1024.jpg",
                           linen_scale=(140, 140))
rounded_box("18 inch board", 457.2, 457.2, BOARD_THICKNESS_MM, 0.15,
            (0, 0, 0), 0, board_edge, board_mat)
chipboard = wood_material("Victory token chipboard edge", (0.34, 0.26, 0.17),
                          (0.20, 0.14, 0.08), 3, (20, 20, 80), 0.95)
for item in scene_data.get("victory_tokens", []):
    path = FILES / item["artwork"]
    top = image_material(f"Victory points {path.stem}", path, roughness=1)
    top.node_tree.nodes.get("Principled BSDF").inputs["Specular IOR Level"].default_value = 0
    px, py = item["board_artwork_pixel"]
    victory_token(f"Victory token {path.stem}", path,
                  ((px / 1024 - 0.5) * 457.2, (0.5 - py / 1024) * 457.2,
                   BOARD_THICKNESS_MM),
                  item["rotation_degrees"], chipboard, top)

generated_dir = tempfile.TemporaryDirectory(prefix="yougo-render-art-")
generated = Path(generated_dir.name)
sheet = Image.open(FILES / "twelve-penguins.png").convert("RGB")
penguin_mats = []
for index in range(12):
    col, row = index % 6, index // 6
    x, y = col * 334 + 3, row * 454 + 3
    path = generated / f"penguin-{index:02}.png"
    sheet.crop((x, y, x + 328, y + 448)).save(path)
    penguin_mats.append(image_material(f"Penguin card {index}", path, linen_scale=(20, 28)))

card_back = image_material("Card back", FILES / "card-back.png", linen_scale=(20, 28))
shark_mat = image_material("Shark card", FILES / "shark.png", linen_scale=(20, 28))
hero_mats = {"blue": image_material("SANCCOB hero", FILES / "sanccob.png", linen_scale=(20, 28))}
for player in ("green", "purple"):
    hero_mats[player] = image_material(f"{player} hero", FILES / f"hero-{player}.png",
                                       linen_scale=(20, 28))

for i in range(55):
    x, y = scene_data["card_stack"]["position_mm"]
    rounded_box(f"Stack card {i + 1}", 63.5, 88.9, 0.30, 6.35,
                (x, y, i * 0.30), 0, paper, card_back if i == 54 else None)


def place_card(name, item, surface):
    x, y = item["position_mm"]
    return rounded_box(name, 63.5, 88.9, 0.30, 6.35, (x, y, 0.05),
                       item["rotation_degrees"], paper, surface)


def richer_cyan_material(original):
    result = original.copy()
    result.name = f"{original.name} - richer cyan"
    nodes = result.node_tree.nodes
    links = result.node_tree.links
    texture = next(node for node in nodes if node.type == "TEX_IMAGE")
    shader = nodes.get("Principled BSDF")
    base_color = shader.inputs["Base Color"].links[0].from_socket
    channels = nodes.new("ShaderNodeSeparateColor")
    links.new(texture.outputs["Color"], channels.inputs["Color"])
    cyan = nodes.new("ShaderNodeMath")
    cyan.operation = "MINIMUM"
    links.new(channels.outputs["Green"], cyan.inputs[0])
    links.new(channels.outputs["Blue"], cyan.inputs[1])
    difference = nodes.new("ShaderNodeMath")
    difference.operation = "SUBTRACT"
    links.new(cyan.outputs[0], difference.inputs[0])
    links.new(channels.outputs["Red"], difference.inputs[1])
    mask = nodes.new("ShaderNodeMapRange")
    mask.inputs["From Min"].default_value = 0.12
    mask.inputs["From Max"].default_value = 0.45
    mask.interpolation_type = "SMOOTHERSTEP"
    links.new(difference.outputs[0], mask.inputs["Value"])
    tint = nodes.new("ShaderNodeMixRGB")
    tint.blend_type = "MULTIPLY"
    tint.inputs[2].default_value = (0.22, 0.78, 0.78, 1)
    links.new(mask.outputs["Result"], tint.inputs[0])
    links.new(base_color, tint.inputs[1])
    links.new(tint.outputs["Color"], shader.inputs["Base Color"])
    return result


place_card("Shark card", scene_data["shark_card"], shark_mat)
for hero in scene_data["hero_cards"]:
    place_card(f"{hero['player']} hero", hero, hero_mats[hero["player"]])
for number, item in enumerate(scene_data["penguin_cards"]):
    surface = penguin_mats[item["card_index"]]
    if item.get("richer_cyan", False):
        surface = richer_cyan_material(surface)
    place_card(f"Penguin card {number + 1}", item, surface)

screen_mats = {
    True: image_material("Approved active firmware screen", FILES / "firmware-active.png", 0.2, True),
    False: image_material("Approved waiting firmware screen", FILES / "firmware-waiting.png", 0.2, True),
}
for filename in ("firmware-active.png", "firmware-waiting.png"):
    with Image.open(FILES / filename) as screen:
        if screen.size != (480, 480):
            raise ValueError(f"{filename} must be a 480 x 480 firmware capture")
housing_receivers = bpy.data.collections.new("YouGo housing fill receivers")
scene.collection.children.link(housing_receivers)
for item in scene_data["devices"]:
    x, y = item["position_mm"]
    angle = item["rotation_degrees"]
    device_housing = rounded_box(f"{item['player']} YouGo", 46, 46, 22, 5,
                                 (x, y, 0), angle, housing,
                                 corner_segments=32, smooth_sides=True)
    housing_receivers.objects.link(device_housing)
    rounded_box(f"{item['player']} bezel", 45.4, 45.4, 0.12, 4.7,
                (x, y, 22), angle, glass_black, corner_segments=32, smooth_sides=True)
    rounded_box(f"{item['player']} firmware screen", 42, 42, 0.02, 0.05,
                (x, y, 22.12), angle, glass_black, screen_mats[item["active"]])
    theta = math.radians(angle)
    orientation = (Matrix.Rotation(theta, 4, "Z") @
                   Matrix.Rotation(math.pi / 2, 4, "X")).to_euler()
    for name, width, height, radius, depth, offset, surface in (
        ("USB-C rim", 9.0, 3.6, 1.8, 0.12, 0.01, metal),
        ("USB-C opening", 8.3, 2.6, 1.3, 0.08, 0.14, socket),
        ("USB-C tongue", 4.8, 0.55, 0.275, 0.04, 0.23, usb_tongue),
    ):
        distance = 23 + offset
        port = rounded_box(name, width, height, depth, radius,
                           (x + math.sin(theta) * distance,
                            y - math.cos(theta) * distance, 9),
                           0, surface)
        port.rotation_euler = orientation

token_colors = {"blue": (24, 54, 158), "green": (33, 137, 54), "purple": (125, 38, 166)}
token_materials = {}
token_top = {}
for player, rgb in token_colors.items():
    token_materials[player] = wood_material(f"{player} painted wood",
        tuple(min(1, (channel + 8) / 255) for channel in rgb),
        tuple(channel * 0.7 / 255 for channel in rgb), 2, roughness=0.7)
    token_materials[player].node_tree.nodes.get("Principled BSDF").inputs["Specular IOR Level"].default_value = 0.05
    source = "disc-art.png" if player == "blue" else f"disc-{player.title()}.png"
    ink = Image.open(FILES / source).convert("L").resize((256, 256), Image.Resampling.LANCZOS)
    face = Image.new("RGB", (256, 256), rgb)
    face.paste((255, 255, 255), (0, 0, 256, 256), ImageOps.invert(ink))
    path = generated / f"{player}-token.png"
    face.save(path)
    token_top[player] = image_material(f"{player} silkscreen", path, roughness=0.85)
    token_top[player].node_tree.nodes.get("Principled BSDF").inputs["Specular IOR Level"].default_value = 0.05


def place_token(player, x, y, z):
    cylinder(f"{player} wooden token", 8, 7, (x, y, z + 3.5), token_materials[player])
    rounded_box(f"{player} token silkscreen", 16, 16, 0.01, 7.999,
                (x, y, z + 7.005), 0, token_materials[player], token_top[player])


for marker in scene_data["score_markers"]:
    px, py = marker["board_artwork_pixel"]
    place_token(marker["player"], (px / 1024 - 0.5) * 457.2,
                (0.5 - py / 1024) * 457.2, BOARD_THICKNESS_MM)
for item in scene_data["table_tokens"]:
    place_token(item["player"], *item["position_mm"], 0)

raw_vertices = []
with (FILES / "WaddleWaddle_Fish_V2.stl").open(encoding="ascii") as file:
    for line in file:
        parts = line.split()
        if parts and parts[0] == "vertex":
            raw_vertices.append(tuple(map(float, parts[1:4])))
if not raw_vertices or len(raw_vertices) % 3:
    raise ValueError("Invalid fish STL")
minimum = [min(v[i] for v in raw_vertices) for i in range(3)]
maximum = [max(v[i] for v in raw_vertices) for i in range(3)]
xy_scale = 13 / (maximum[0] - minimum[0])
z_scale = 4 / (maximum[2] - minimum[2])
vertices = [((v[0] - (minimum[0] + maximum[0]) / 2) * xy_scale * MM,
             (v[1] - (minimum[1] + maximum[1]) / 2) * xy_scale * MM,
             (v[2] - minimum[2]) * z_scale * MM) for v in raw_vertices]
fish_mesh = bpy.data.meshes.new("Supplied fish STL, 13 x 4 mm")
fish_mesh.from_pydata(vertices, [], [(i, i + 1, i + 2) for i in range(0, len(vertices), 3)])
fish_mesh.materials.append(fish_paint)
fish_mesh.update()
for index, item in enumerate(scene_data["board_fish"] + scene_data["table_fish"]):
    obj = bpy.data.objects.new(f"Fish {index + 1}", fish_mesh)
    bpy.context.collection.objects.link(obj)
    x, y = item["position_mm"]
    obj.location = (x * MM, y * MM,
                    (BOARD_THICKNESS_MM if "rotation_radians" in item else 0) * MM)
    obj.rotation_euler.z = item.get("rotation_radians", math.radians(item.get("rotation_degrees", 0)))

# The background objects are modeled set dressing, not game artwork.
bowl_mat = wood_material("Dark wooden pretzel bowl", (0.17, 0.068, 0.023),
                         (0.065, 0.022, 0.007), 3, (8, 12, 4), 0.48)
pretzel_mat = material("Pretzel", (0.28, 0.085, 0.018), 0.38)
cork = wood_material("Cork coasters", (0.28, 0.15, 0.065),
                     (0.11, 0.05, 0.018), 5, (12, 12, 3), 0.85)
glass = material("Glass", (1, 1, 1), 0.05)
glass_shader = glass.node_tree.nodes.get("Principled BSDF")
glass_shader.inputs["Transmission Weight"].default_value = 1
glass_shader.inputs["IOR"].default_value = 1.2
ginger = material("Ginger ale", (0.62, 0.29, 0.045), 0.18)
ginger_shader = ginger.node_tree.nodes.get("Principled BSDF")
ginger_shader.inputs["Transmission Weight"].default_value = 0.15
ginger_shader.inputs["IOR"].default_value = 1.333
ginger_shader.inputs["Emission Color"].default_value = (0.32, 0.12, 0.012, 1)
ginger_shader.inputs["Emission Strength"].default_value = 0.16


def vessel(name, x, y, radius, height, thickness, surface, bottom_radius=None):
    count = 64
    bottom_radius = radius if bottom_radius is None else bottom_radius
    rings = [(bottom_radius - thickness, thickness), (radius - thickness, height - thickness),
             (radius, height), (bottom_radius, 0)]
    vertices = [(x * MM + r * MM * math.cos(2 * math.pi * i / count),
                 y * MM + r * MM * math.sin(2 * math.pi * i / count), z * MM)
                for r, z in rings for i in range(count)]
    faces = []
    for j in range(len(rings) - 1):
        faces.extend((j*count+i, j*count+(i+1)%count,
                      (j+1)*count+(i+1)%count, (j+1)*count+i) for i in range(count))
    faces.append(tuple(reversed(range(count))))
    faces.append(tuple(range(3 * count, 4 * count)))
    faces = [tuple(reversed(face)) for face in faces]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(surface)
    for poly in mesh.polygons:
        poly.use_smooth = len(poly.vertices) == 4
    return obj


glass_x, glass_y = scene_data["set_dressing"]["ginger_ale"]["position_mm"]
bowl_x, bowl_y = scene_data["set_dressing"]["pretzel_bowl"]["position_mm"]
for name, x, y, radius in (("Glass coaster", glass_x, glass_y, 43),
                            ("Bowl coaster", bowl_x, bowl_y, 53)):
    cylinder(name, radius, 2, (x, y, 1), cork)
vessel("Ginger ale glass", glass_x, glass_y, 34, 112, 2.5, glass).location.z = 2 * MM
cylinder("Ginger ale", 30.5, 83, (glass_x, glass_y, 46), ginger)
bubble = material("Ginger ale bubbles", (0.8, 0.57, 0.25), 0.2)
for i in range(60):
    angle = random.uniform(0, 2 * math.pi)
    z = random.uniform(8, 84)
    bpy.ops.mesh.primitive_ico_sphere_add(
        subdivisions=1, radius=random.uniform(0.35, 0.7) * MM,
        location=((glass_x + 30.4 * math.cos(angle)) * MM,
                  (glass_y + 30.4 * math.sin(angle)) * MM, (z + 2) * MM))
    bpy.context.object.name = "Ginger ale bubble"
    bpy.context.object.data.materials.append(bubble)
vessel("Pretzel bowl", bowl_x, bowl_y, 57, 38, 4, bowl_mat, bottom_radius=36).location.z = 2 * MM
for i in range(18):
    angle = random.uniform(0, 2 * math.pi)
    distance = random.uniform(0, 35)
    x = bowl_x + distance * math.cos(angle)
    y = bowl_y + distance * math.sin(angle)
    z = random.uniform(38, 46)
    curve = bpy.data.curves.new(f"Pretzel {i + 1}", "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = 1.8 * MM
    curve.bevel_resolution = 3
    spline = curve.splines.new("POLY")
    spline.points.add(95)
    for j, point in enumerate(spline.points):
        t = 2 * math.pi * j / 96
        point.co = ((math.sin(t) + 2 * math.sin(2 * t)) * 3.3 * MM,
                    (math.cos(t) - 2 * math.cos(2 * t)) * 3.3 * MM,
                    0.4 * MM * math.sin(3 * t), 1)
    spline.use_cyclic_u = True
    obj = bpy.data.objects.new(f"Pretzel {i + 1}", curve)
    bpy.context.collection.objects.link(obj)
    obj.location = (x * MM, y * MM, z * MM)
    obj.rotation_euler = (random.uniform(-0.3, 0.3), random.uniform(-0.3, 0.3), angle)
    obj.data.materials.append(pretzel_mat)

wall = material("Warm wall", (0.25, 0.145, 0.075), 0.9)
floor_mat = wood_material("Dark room floor", (0.10, 0.045, 0.018),
                          (0.035, 0.012, 0.004), 2, (3, 25, 3), 0.6)
kallax_wood = wood_material("KALLAX black finish", (0.045, 0.043, 0.040),
                            (0.012, 0.011, 0.010), 2, (2.5, 5, 12), 0.62)
box("Room floor", (8000, 8000, 20), (0, 0, -665), floor_mat)
wall_corner = Vector((850, 1880))
wall_angle = math.radians(-60)
wall_axis = Vector((math.cos(wall_angle), math.sin(wall_angle)))
wall_back = Vector((-math.sin(wall_angle), math.cos(wall_angle)))
box("Background wall", (4850, 40, 2500), (-1575, 1900, 400), wall)
angled_wall_center = wall_corner + wall_axis * 1200 + wall_back * 20
angled_wall = box("Angled background wall", (2400, 40, 2500),
                  (*angled_wall_center, 400), wall)
angled_wall.rotation_euler.z = wall_angle

kallax_width, kallax_height, kallax_depth = 1470, 1465, 390
cube_size = 335
frame_x, frame_z = 39, 37
divider_x = (kallax_width - 2 * frame_x - 4 * cube_size) / 3
divider_z = (kallax_height - 2 * frame_z - 4 * cube_size) / 3
shelf_floor, shelf_front = -655, 1490
shelf_y = shelf_front + kallax_depth / 2
for z in (shelf_floor + frame_z / 2, shelf_floor + kallax_height - frame_z / 2):
    beveled_box("KALLAX outer horizontal frame", (kallax_width, kallax_depth, frame_z),
                (0, shelf_y, z), kallax_wood, 1)
for x in (-kallax_width / 2 + frame_x / 2, kallax_width / 2 - frame_x / 2):
    beveled_box("KALLAX outer vertical frame",
                (frame_x, kallax_depth, kallax_height - 2 * frame_z),
                (x, shelf_y, shelf_floor + kallax_height / 2), kallax_wood, 1)
for row in range(3):
    z = shelf_floor + frame_z + (row + 1) * cube_size + row * divider_z + divider_z / 2
    beveled_box("KALLAX horizontal divider", (kallax_width - 2 * frame_x, kallax_depth, divider_z),
                (0, shelf_y, z), kallax_wood, 0.6)
for row in range(4):
    z = shelf_floor + frame_z + row * (cube_size + divider_z) + cube_size / 2
    for column in range(3):
        x = -kallax_width / 2 + frame_x + (column + 1) * cube_size + column * divider_x + divider_x / 2
        beveled_box("KALLAX vertical divider", (divider_x, kallax_depth, cube_size),
                    (x, shelf_y, z), kallax_wood, 0.6)

game_width, game_depth, game_height = 330.2, 330.2, 60.96
game_body = material("Waddle Waddle box edges", (0.03, 0.20, 0.27), 0.75)
game_cover = image_material("Waddle Waddle box cover", FILES / "box-cover.png", roughness=0.85)
game_side = image_material("Waddle Waddle box side", FILES / "box-side.png", roughness=0.85)
for surface in (game_cover, game_side):
    surface.node_tree.nodes.get("Principled BSDF").inputs["Specular IOR Level"].default_value = 0.05
half_x, half_y, half_z = game_width * MM / 2, game_depth * MM / 2, game_height * MM / 2
vertices = [(-half_x, -half_y, -half_z), (half_x, -half_y, -half_z),
            (half_x, half_y, -half_z), (-half_x, half_y, -half_z),
            (-half_x, -half_y, half_z), (half_x, -half_y, half_z),
            (half_x, half_y, half_z), (-half_x, half_y, half_z)]
faces = [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4),
         (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
game_mesh = bpy.data.meshes.new("Waddle Waddle box with original artwork")
game_mesh.from_pydata(vertices, [], faces)
game_mesh.materials.append(game_body)
game_mesh.materials.append(game_cover)
game_mesh.materials.append(game_side)
game_mesh.update()
uv = game_mesh.uv_layers.new(name="Box artwork")
for polygon in game_mesh.polygons:
    polygon.material_index = 0 if polygon.index == 0 else (1 if polygon.index == 1 else 2)
    for loop_index, coordinate in zip(polygon.loop_indices, ((0, 0), (1, 0), (1, 1), (0, 1))):
        uv.data[loop_index].uv = coordinate
for row in range(4):
    bottom = shelf_floor + frame_z + row * (cube_size + divider_z)
    for column in range(4):
        if (row, column) in ((2, 3), (2, 1), (1, 2), (1, 0)):
            continue
        x = -kallax_width / 2 + frame_x + column * (cube_size + divider_x) + cube_size / 2
        name = f"Waddle Waddle box row {row + 1} cube {column + 1}"
        obj = bpy.data.objects.new(name, game_mesh)
        bpy.context.collection.objects.link(obj)
        obj.location = (x * MM, (shelf_front + 10 + game_height / 2) * MM,
                        (bottom + game_depth / 2) * MM)
        obj.rotation_euler.x = math.pi / 2
        bevel = obj.modifiers.new("Soft box edges", "BEVEL")
        bevel.width = 0.5 * MM
        bevel.segments = 2

idol_path = ROOT.parent.parent / "ReferenceImages" / "Official Idol.stl"
bpy.ops.wm.stl_import(filepath=str(idol_path), global_scale=MM)
idol = bpy.context.selected_objects[0]
idol.name = "Supplied idol"
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
idol_min = [min(vertex.co[axis] for vertex in idol.data.vertices) for axis in range(3)]
idol_max = [max(vertex.co[axis] for vertex in idol.data.vertices) for axis in range(3)]
idol_x = -kallax_width / 2 + frame_x + 3 * (cube_size + divider_x) + cube_size / 2
idol_bottom = shelf_floor + frame_z + 2 * (cube_size + divider_z)
idol.location = (idol_x * MM - (idol_min[0] + idol_max[0]) / 2,
                 (shelf_front + 70) * MM - (idol_min[1] + idol_max[1]) / 2,
                 idol_bottom * MM - idol_min[2])
idol.data.materials.append(material("Shiny gold idol", (0.83, 0.47, 0.09), 0.18, 1))
for polygon in idol.data.polygons:
    polygon.use_smooth = True

anubis_path = ROOT.parent.parent / "ReferenceImages" / "anubis.stl"
bpy.ops.wm.stl_import(filepath=str(anubis_path), global_scale=MM)
anubis = bpy.context.selected_objects[0]
anubis.name = "Supplied Anubis"
if min(anubis.dimensions) <= 0:
    raise ValueError("Anubis STL has invalid dimensions")
anubis.scale *= 315 * MM / max(anubis.dimensions)
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
anubis_min = [min(vertex.co[axis] for vertex in anubis.data.vertices) for axis in range(3)]
anubis_max = [max(vertex.co[axis] for vertex in anubis.data.vertices) for axis in range(3)]
anubis_x = -kallax_width / 2 + frame_x + 2 * (cube_size + divider_x) + cube_size / 2
anubis_bottom = shelf_floor + frame_z + cube_size + divider_z
anubis.location = (anubis_x * MM - (anubis_min[0] + anubis_max[0]) / 2,
                   (shelf_front + 10) * MM - anubis_min[1],
                   anubis_bottom * MM - anubis_min[2])
sandstone = material("Weathered sandstone", (0.55, 0.36, 0.20), 0.95)
sand_nodes = sandstone.node_tree.nodes
sand_links = sandstone.node_tree.links
sand_shader = sand_nodes.get("Principled BSDF")
sand_shader.inputs["Specular IOR Level"].default_value = 0.1
sand_noise = sand_nodes.new("ShaderNodeTexNoise")
sand_noise.inputs["Scale"].default_value = 7
sand_noise.inputs["Detail"].default_value = 3
sand_ramp = sand_nodes.new("ShaderNodeValToRGB")
sand_ramp.color_ramp.elements[0].color = (0.38, 0.22, 0.11, 1)
sand_ramp.color_ramp.elements[1].color = (0.68, 0.48, 0.29, 1)
sand_links.new(sand_noise.outputs["Fac"], sand_ramp.inputs["Fac"])
sand_links.new(sand_ramp.outputs["Color"], sand_shader.inputs["Base Color"])
sand_grain = sand_nodes.new("ShaderNodeTexNoise")
sand_grain.inputs["Scale"].default_value = 180
sand_grain.inputs["Detail"].default_value = 2
sand_bump = sand_nodes.new("ShaderNodeBump")
sand_bump.inputs["Strength"].default_value = 0.3
sand_bump.inputs["Distance"].default_value = 0.00015
sand_links.new(sand_grain.outputs["Fac"], sand_bump.inputs["Height"])
sand_links.new(sand_bump.outputs["Normal"], sand_shader.inputs["Normal"])
anubis.data.materials.append(sandstone)
for polygon in anubis.data.polygons:
    polygon.use_smooth = True

reference_dir = ROOT.parent.parent / "ReferenceImages"
helmet_path = reference_dir / "cgtrader_optimized_Persian_1.fbx"
helmet_texture = reference_dir / "Persian_5.fbm"
before_import = set(bpy.data.objects)
bpy.ops.import_scene.fbx(filepath=str(helmet_path), use_image_search=False)
helmet_objects = [obj for obj in bpy.data.objects if obj not in before_import]
if len(helmet_objects) != 1 or helmet_objects[0].type != "MESH":
    raise ValueError("Expected one helmet mesh in the supplied FBX")
helmet = helmet_objects[0]
helmet.name = "Supplied Persian helmet"
bpy.ops.object.select_all(action="DESELECT")
helmet.select_set(True)
bpy.context.view_layer.objects.active = helmet
bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
helmet_min = [min(vertex.co[axis] for vertex in helmet.data.vertices) for axis in range(3)]
helmet_max = [max(vertex.co[axis] for vertex in helmet.data.vertices) for axis in range(3)]
helmet_height = helmet_max[2] - helmet_min[2]
if helmet_height <= 0:
    raise ValueError("Helmet FBX has invalid height")
helmet.scale *= 210 * MM / helmet_height
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
helmet_min = [min(vertex.co[axis] for vertex in helmet.data.vertices) for axis in range(3)]
helmet_max = [max(vertex.co[axis] for vertex in helmet.data.vertices) for axis in range(3)]
if (helmet_max[0] - helmet_min[0] >= cube_size * MM or
        helmet_max[1] - helmet_min[1] >= kallax_depth * MM):
    raise ValueError("Helmet does not fit the shelf opening")
helmet_x = -kallax_width / 2 + frame_x + (cube_size + divider_x) + cube_size / 2
helmet_bottom = shelf_floor + frame_z + 2 * (cube_size + divider_z)
helmet.location = (helmet_x * MM - (helmet_min[0] + helmet_max[0]) / 2,
                   (shelf_front + 10) * MM - helmet_min[1],
                   helmet_bottom * MM - helmet_min[2])
if len(helmet.data.materials) != 1 or not helmet.data.materials[0].use_nodes:
    raise ValueError("Helmet FBX has unexpected materials")
helmet_nodes = helmet.data.materials[0].node_tree.nodes
helmet_shader = helmet_nodes.get("Principled BSDF")
base_links = helmet_shader.inputs["Base Color"].links
if len(base_links) != 1 or base_links[0].from_node.type != "TEX_IMAGE":
    raise ValueError("Helmet FBX is missing its color texture")
helmet_image = base_links[0].from_node.image
if (helmet_image is None or not helmet_image.has_data or
        Path(bpy.path.abspath(helmet_image.filepath)).resolve() != helmet_texture.resolve()):
    raise ValueError("Helmet color texture was not loaded from the supplied material file")
for link in list(helmet_shader.inputs["Normal"].links):
    normal_node = link.from_node
    if normal_node.type == "NORMAL_MAP" and normal_node.inputs["Color"].is_linked:
        image_node = normal_node.inputs["Color"].links[0].from_node
        if (image_node.type == "TEX_IMAGE" and image_node.image and
                Path(bpy.path.abspath(image_node.image.filepath)).resolve() == helmet_texture.resolve()):
            helmet_nodes.remove(normal_node)
            helmet_nodes.remove(image_node)

display_path = reference_dir / "3d-model.fbx"
before_import = set(bpy.data.objects)
bpy.ops.import_scene.fbx(filepath=str(display_path), use_image_search=False)
display_objects = [obj for obj in bpy.data.objects if obj not in before_import]
if not display_objects or any(obj.type != "MESH" or obj.parent for obj in display_objects):
    raise ValueError("Unexpected objects in the supplied display model")
bpy.context.view_layer.update()
display_rotation = Matrix.Rotation(math.radians(215), 4, "Z") @ Matrix.Rotation(math.radians(-45), 4, "X")
display_corners = [
    display_rotation @ obj.matrix_world @ Vector(corner)
    for obj in display_objects for corner in obj.bound_box
]
display_min = [min(corner[axis] for corner in display_corners) for axis in range(3)]
display_max = [max(corner[axis] for corner in display_corners) for axis in range(3)]
display_size = [display_max[axis] - display_min[axis] for axis in range(3)]
if min(display_size) <= 0:
    raise ValueError("Supplied display model has invalid dimensions")
display_scale = min(260 * MM / display_size[0], 260 * MM / display_size[1],
                    200 * MM / display_size[2])
display_x = -kallax_width / 2 + frame_x + cube_size / 2
display_y = shelf_front + 10 + display_size[1] * display_scale / (2 * MM)
display_floor = shelf_floor + frame_z + cube_size + divider_z
display_bottom = display_floor + cube_size - 35 - display_size[2] * display_scale / MM
display_translation = Vector((
    display_x * MM - (display_min[0] + display_max[0]) * display_scale / 2,
    display_y * MM - (display_min[1] + display_max[1]) * display_scale / 2,
    display_bottom * MM - display_min[2] * display_scale,
))
display_transform = Matrix.Translation(display_translation) @ Matrix.Scale(display_scale, 4) @ display_rotation
for index, obj in enumerate(display_objects, 1):
    obj.name = f"Supplied display model {index}"
    obj.matrix_world = display_transform @ obj.matrix_world
stand_x, stand_y = display_x + 9, shelf_front + 70
stand_origin = Vector((stand_x * MM, stand_y * MM, display_floor * MM))
stand_hits = []
for obj in display_objects:
    inverse = obj.matrix_world.inverted()
    hit, point, _, _ = obj.ray_cast(inverse @ stand_origin,
                                    inverse.to_3x3() @ Vector((0, 0, 1)))
    if hit:
        stand_hits.append((obj.matrix_world @ point).z / MM)
if not stand_hits:
    raise ValueError("Display stand does not align with the supplied model")
stand_mat = material("Display stand", (0.22, 0.22, 0.22), 0.4, metallic=0.25)
stand_base = cylinder("Display stand base", 25, 3,
                      (stand_x, stand_y, display_floor + 1.5), stand_mat)
stand_height = min(stand_hits) - display_floor + 2
if stand_height <= 0:
    raise ValueError("Supplied display model leaves no room for its stand")
stand_post = cylinder("Display stand post", 5, stand_height,
                      (stand_x, stand_y, display_floor + stand_height / 2), stand_mat)

tv_z = 65
tv_center = wall_corner + wall_axis * 760 - wall_back * 22
tv_width, tv_height = 800, 450
tv_housing = material("TV black bezel", (0.012, 0.014, 0.016), 0.3)
tv_body = beveled_box("Wall-mounted LCD TV", (tv_width + 20, 44, tv_height + 20),
                      (*tv_center, tv_z), tv_housing, 3)
tv_body.rotation_euler.z = wall_angle
tv_screen = image_material("YouGo Hub TV screen", FILES / "yougo-hub-tv.png", screen=True)
tv_vertices = [
    (-tv_width / 2 * MM, -22.2 * MM, -tv_height / 2 * MM),
    (tv_width / 2 * MM, -22.2 * MM, -tv_height / 2 * MM),
    (tv_width / 2 * MM, -22.2 * MM, tv_height / 2 * MM),
    (-tv_width / 2 * MM, -22.2 * MM, tv_height / 2 * MM),
]
tv_mesh = bpy.data.meshes.new("TV 16 by 9 screen")
tv_mesh.from_pydata(tv_vertices, [], [(0, 1, 2, 3)])
tv_mesh.materials.append(tv_screen)
tv_mesh.update()
tv_uv = tv_mesh.uv_layers.new(name="Hub screen")
for index, coordinate in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))):
    tv_uv.data[index].uv = coordinate
tv = bpy.data.objects.new("YouGo Hub TV display", tv_mesh)
bpy.context.collection.objects.link(tv)
tv.location = (tv_center.x * MM, tv_center.y * MM, tv_z * MM)
tv.rotation_euler.z = wall_angle

camera_data = bpy.data.cameras.new("Saved camera")
camera = bpy.data.objects.new("Saved camera", camera_data)
bpy.context.collection.objects.link(camera)
initial = Vector(scene_data["camera"]["initial_position_mm"])
horizontal = Vector((initial.x, initial.y, 0))
horizontal *= (horizontal.length - scene_data["camera"]["dolly_towards_center_mm"]) / horizontal.length
theta = math.radians(scene_data["camera"]["table_rotation_clockwise_degrees"])
camera.location = ((horizontal.x * math.cos(theta) - horizontal.y * math.sin(theta)) * MM,
                   (horizontal.x * math.sin(theta) + horizontal.y * math.cos(theta)) * MM,
                   initial.z * MM)
camera.rotation_euler = (-camera.location).to_track_quat("-Z", "Y").to_euler()
camera_data.type = "PERSP"
camera_data.lens_unit = "FOV"
camera_data.angle = math.radians(scene_data["camera"]["horizontal_field_of_view_degrees"])
camera_data.shift_y = -40 / 1920
scene.camera = camera
light("Large warm overhead", (-300, -250, 1000), 13, 900, (0, 0, 0))
light("Soft side fill", (800, -100, 700), 4.5, 800, (0, 0, 0))
light("Warm backlight", (-300, 1100, 700), 6, 800, (0, 0, 0))
light("KALLAX glow", (1100, 1100, 600), 13, 650, (600, 1600, 250))
housing_fill = light("YouGo housing soft fill", (-450, -1100, 300), 3, 900, (0, 0, 0))
housing_fill.data.color = (1, 0.93, 0.84)
housing_fill.light_linking.receiver_collection = housing_receivers
sand_receivers = bpy.data.collections.new("Anubis fill receivers")
scene.collection.children.link(sand_receivers)
sand_receivers.objects.link(anubis)
sand_fill = light("Anubis soft fill", (0, 1000, 250), 1.2, 400, (anubis_x, 1550, -100))
sand_fill.light_linking.receiver_collection = sand_receivers
helmet_receivers = bpy.data.collections.new("Helmet fill receivers")
scene.collection.children.link(helmet_receivers)
helmet_receivers.objects.link(helmet)
helmet_fill = light("Helmet soft fill", (-200, 1050, 450), 1, 400, (helmet_x, 1600, 200))
helmet_fill.light_linking.receiver_collection = helmet_receivers
display_receivers = bpy.data.collections.new("Display model fill receivers")
scene.collection.children.link(display_receivers)
for obj in (*display_objects, stand_base, stand_post):
    display_receivers.objects.link(obj)
display_fill = light("Display model soft fill", (-600, 1000, 250), 1, 400,
                     (display_x, display_y, display_bottom + 70))
display_fill.light_linking.receiver_collection = display_receivers

scene.view_layers[0].use_pass_z = True
scene.use_nodes = True
nodes = scene.node_tree.nodes
nodes.clear()
layers = nodes.new("CompositorNodeRLayers")
blur = nodes.new("CompositorNodeBlur")
blur.filter_type = "GAUSS"
blur.size_x = 2
blur.size_y = 2
depth = nodes.new("CompositorNodeMapRange")
depth.use_clamp = True
depth.inputs["From Min"].default_value = 1.45
depth.inputs["From Max"].default_value = 1.8
mix = nodes.new("CompositorNodeMixRGB")
output_node = nodes.new("CompositorNodeComposite")
links = scene.node_tree.links
links.new(layers.outputs["Image"], blur.inputs["Image"])
links.new(layers.outputs["Depth"], depth.inputs["Value"])
links.new(depth.outputs["Value"], mix.inputs[0])
links.new(layers.outputs["Image"], mix.inputs[1])
links.new(blur.outputs["Image"], mix.inputs[2])
links.new(mix.outputs["Image"], output_node.inputs["Image"])

output = ROOT / "images" / ("raytrace-preview.png" if args.preview else "final-raytraced.png")
scene.render.filepath = str(output)
if not args.preview:
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT / "final-scene.blend"), compress=True)
bpy.ops.render.render(write_still=True)
print(f"Rendered {output}")
