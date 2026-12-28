from pathlib import Path
import argparse
import hashlib
import json
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent
REF = ROOT / "files"
parser = argparse.ArgumentParser(description="Render a saved Waddle Waddle scene")
parser.add_argument("--scene", type=Path, default=ROOT / "scene.json")
args = parser.parse_args()
with args.scene.open(encoding="utf-8") as file:
    scene = json.load(file)
W, H = 1920, 1080
FOCAL_LENGTH = W / (2 * math.tan(math.radians(scene["camera"]["horizontal_field_of_view_degrees"]) / 2))
CAMERA = np.array(scene["camera"]["initial_position_mm"], dtype=float)
CAMERA[:2] *= (np.linalg.norm(CAMERA[:2]) - scene["camera"]["dolly_towards_center_mm"]) / np.linalg.norm(CAMERA[:2])
FORWARD = -CAMERA / np.linalg.norm(CAMERA)
RIGHT = np.cross(FORWARD, [0.0, 0.0, 1.0])
RIGHT /= np.linalg.norm(RIGHT)
UP = np.cross(RIGHT, FORWARD)
BOARD = 457.2
TABLE_DIAMETER = 1066.8
DEVICE = 46.0
HEIGHT = 22.0
RADIUS = 5.0
CARD_W, CARD_H = 63.5, 88.9
CARD_RADIUS = 6.35
CARD_THICKNESS = 0.30
STACK_COUNT = 55
FISH_LENGTH, FISH_HEIGHT = 13.0, 4.0
TOKEN_DIAMETER, TOKEN_HEIGHT = 16.0, 7.0
VICTORY_TOKEN_WIDTH, VICTORY_TOKEN_HEIGHT = 46.9, 31.8
BAG_W, BAG_H = 55.0, 75.0
BAG_FILLED_HEIGHT = 30.0
BAG_CAPACITY = 25


def project(x, y, z=0):
    angle = math.radians(scene["camera"]["table_rotation_clockwise_degrees"])
    direction = np.array([x * math.cos(angle) + y * math.sin(angle),
                          -x * math.sin(angle) + y * math.cos(angle), z]) - CAMERA
    depth = direction @ FORWARD
    return (
        W / 2 + FOCAL_LENGTH * (direction @ RIGHT) / depth,
        500 - FOCAL_LENGTH * (direction @ UP) / depth,
    )


def local(x, y, cx, cy, angle):
    return (
        cx + math.cos(angle) * x - math.sin(angle) * y,
        cy + math.sin(angle) * x + math.cos(angle) * y,
    )


def rounded_points(size, radius, cx, cy, angle, z):
    points = []
    for x, y, start in [
        (size / 2 - radius, size / 2 - radius, 0),
        (-size / 2 + radius, size / 2 - radius, 90),
        (-size / 2 + radius, -size / 2 + radius, 180),
        (size / 2 - radius, -size / 2 + radius, 270),
    ]:
        for deg in np.linspace(start, start + 90, 8):
            rad = math.radians(deg)
            px, py = local(x + radius * math.cos(rad), y + radius * math.sin(rad), cx, cy, angle)
            points.append(project(px, py, z))
    return points


def warp(image, points):
    x0 = max(0, math.floor(min(p[0] for p in points)) - 2)
    y0 = max(0, math.floor(min(p[1] for p in points)) - 2)
    x1 = min(W, math.ceil(max(p[0] for p in points)) + 3)
    y1 = min(H, math.ceil(max(p[1] for p in points)) + 3)
    if x0 >= x1 or y0 >= y1:
        return
    dst = [(x - x0, y - y0) for x, y in points]
    src = [(0, 0), (image.width - 1, 0), (image.width - 1, image.height - 1), (0, image.height - 1)]
    matrix, vals = [], []
    for (x, y), (u, v) in zip(dst, src):
        matrix.extend([[x, y, 1, 0, 0, 0, -u*x, -u*y], [0, 0, 0, x, y, 1, -v*x, -v*y]])
        vals.extend([u, v])
    coef = np.linalg.solve(np.asarray(matrix, float), np.asarray(vals, float))
    result = image.transform((x1-x0, y1-y0), Image.Transform.PERSPECTIVE, coef, Image.Resampling.BICUBIC)
    canvas.alpha_composite(result, (x0, y0))


def textured(image, cx, cy, width, height, angle=0, z=0.5):
    corners = [(-width/2, height/2), (width/2, height/2), (width/2, -height/2), (-width/2, -height/2)]
    points = [project(*local(x, y, cx, cy, angle), z) for x, y in corners]
    warp(image, points)


def shadow(cx, cy, wx, wy, opacity=70, blur=8):
    layer = Image.new("RGBA", (W, H))
    d = ImageDraw.Draw(layer)
    points = [project(cx + wx/2*math.cos(a), cy + wy/2*math.sin(a))
              for a in np.linspace(0, 2*math.pi, 48, endpoint=False)]
    d.polygon(points, fill=(20, 10, 4, opacity))
    canvas.alpha_composite(layer.filter(ImageFilter.GaussianBlur(blur)))


def device(cx, cy, active=False, angle=None):
    if angle is None:
        angle = math.atan2(-cx, cy) + math.pi if not active else 0
    shadow(cx, cy - 5, DEVICE + 14, DEVICE + 15, 85, 8)
    bottom = rounded_points(DEVICE, RADIUS, cx, cy, angle, 0)
    top = rounded_points(DEVICE, RADIUS, cx, cy, angle, HEIGHT)
    d = ImageDraw.Draw(canvas)
    for i in range(len(top)):
        j = (i + 1) % len(top)
        d.polygon([bottom[i], bottom[j], top[j], top[i]], fill=(65, 69, 69, 255))
    if active:
        def port_outline(width, height, radius):
            points = []
            for x, z, start in [
                (width / 2 - radius, height / 2 - radius, 0),
                (-width / 2 + radius, height / 2 - radius, 90),
                (-width / 2 + radius, -height / 2 + radius, 180),
                (width / 2 - radius, -height / 2 + radius, 270),
            ]:
                for deg in np.linspace(start, start + 90, 6):
                    rad = math.radians(deg)
                    px, py = local(x + radius * math.cos(rad), -DEVICE / 2 - 0.05, cx, cy, angle)
                    points.append(project(px, py, 9 + z + radius * math.sin(rad)))
            return points

        d.polygon(port_outline(9.0, 3.6, 1.8), fill=(155, 159, 158, 255))
        d.polygon(port_outline(8.4, 2.6, 1.3), fill=(12, 14, 14, 255))
        d.polygon(port_outline(5.2, 0.55, 0.275), fill=(105, 107, 104, 255))
    d.polygon(top, fill=(19, 23, 24, 255), outline=(141, 146, 145, 255), width=2)
    source = active_screen if active else wait_screen
    textured(source, cx, cy, 42, 42, angle, HEIGHT + 0.1)


def card(image, cx, cy, angle=0, z=1):
    shadow(cx, cy - 1, CARD_W, CARD_H, 35, 3)
    textured(image, cx, cy, CARD_W, CARD_H, angle, z)


def rounded_card(image):
    image = image.resize((635, 889), Image.Resampling.LANCZOS)
    mask = Image.new("L", image.size)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, 634, 888), radius=round(CARD_RADIUS * 10), fill=255)
    image.putalpha(mask)
    return image


def stack(image, cx, cy):
    shadow(cx, cy, CARD_W, CARD_H, 55, 5)
    d = ImageDraw.Draw(canvas)
    corners = []
    for x, y, start in [
        (CARD_W/2-CARD_RADIUS, CARD_H/2-CARD_RADIUS, 0),
        (-CARD_W/2+CARD_RADIUS, CARD_H/2-CARD_RADIUS, 90),
        (-CARD_W/2+CARD_RADIUS, -CARD_H/2+CARD_RADIUS, 180),
        (CARD_W/2-CARD_RADIUS, -CARD_H/2+CARD_RADIUS, 270),
    ]:
        for deg in np.linspace(start, start+90, 8):
            rad = math.radians(deg)
            corners.append((x + CARD_RADIUS*math.cos(rad), y + CARD_RADIUS*math.sin(rad)))
    base = [project(cx+x, cy+y) for x, y in corners]
    top = [project(cx+x, cy+y, STACK_COUNT * CARD_THICKNESS) for x, y in corners]
    for i in range(len(corners)):
        j = (i + 1) % len(corners)
        d.polygon([base[i], base[j], top[j], top[i]], fill=(202, 202, 193, 255))
    for i in range(1, STACK_COUNT):
        z = i * CARD_THICKNESS
        d.line([project(cx+x, cy+y, z) for x, y in corners[16:32]], fill=(165, 165, 155, 255), width=1)
    textured(image, cx, cy, CARD_W, CARD_H, 0, STACK_COUNT * CARD_THICKNESS)


def wooden_token(cx, cy, color="blue", ground_z=0):
    shadow(cx, cy, TOKEN_DIAMETER + 3, TOKEN_DIAMETER + 3, 55, 3)
    steps = 48
    angles = np.linspace(0, 2 * math.pi, steps, endpoint=False)
    bottom = [project(cx + 8 * math.cos(a), cy + 8 * math.sin(a), ground_z) for a in angles]
    top = [project(cx + 8 * math.cos(a), cy + 8 * math.sin(a), ground_z + TOKEN_HEIGHT) for a in angles]
    d = ImageDraw.Draw(canvas)
    base_color = token_colors[color]
    for i in range(steps):
        j = (i + 1) % steps
        shade = 0.62 + 0.05 * math.sin(i / 3)
        d.polygon([bottom[i], bottom[j], top[j], top[i]],
                  fill=tuple(round(c * shade) for c in base_color) + (255,))
    textured(token_faces[color], cx, cy, TOKEN_DIAMETER, TOKEN_DIAMETER, 0, ground_z + TOKEN_HEIGHT)


def silk_art(path, size, content_only=False):
    source = Image.open(path).convert("L")
    if content_only:
        bounds = Image.fromarray(255 - np.asarray(source)).getbbox()
        if bounds is None:
            raise ValueError(f"No silkscreen artwork found in {path}")
        source = source.crop(bounds)
    source = source.resize(size, Image.Resampling.LANCZOS)
    alpha = Image.fromarray(255 - np.asarray(source))
    ink = Image.new("RGBA", size, (255, 255, 255, 0))
    ink.putalpha(alpha)
    return ink


def filled_bag(image, cx, cy):
    shadow(cx, cy, BAG_W + 8, BAG_H + 8, 75, 8)
    columns, rows = 10, 14
    for row in range(rows):
        y0, y1 = round(row * image.height / rows), round((row + 1) * image.height / rows)
        for col in range(columns):
            x0, x1 = round(col * image.width / columns), round((col + 1) * image.width / columns)
            tile = image.crop((x0, y0, x1 + 1, y1 + 1))
            points = []
            for px, py in [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]:
                nx, ny = 2 * px / image.width - 1, 1 - 2 * py / image.height
                bulge = max(0, (1 - abs(nx)**1.4) * (1 - abs(ny)**1.4))
                points.append(project(cx + nx * BAG_W/2, cy + ny * BAG_H/2,
                                      BAG_FILLED_HEIGHT * bulge))
            warp(tile, points)


def score_position(x_px, y_px):
    return ((x_px / 1024 - 0.5) * BOARD, (0.5 - y_px / 1024) * BOARD)


def draw_fish(cx, cy, angle, ground_z):
    shadow(cx, cy, 14, 6, 65, 2)
    fish_width = FISH_LENGTH * 5.2969 / 13.42583
    for z in np.linspace(0, FISH_HEIGHT, 9):
        textured(fish_side, cx, cy, FISH_LENGTH, fish_width, angle, ground_z + z)
    textured(fish, cx, cy, FISH_LENGTH, fish_width, angle, ground_z + FISH_HEIGHT)


np.random.seed(23)
y = np.arange(H)[:, None]
x = np.arange(W)[None, :]
noise = np.random.normal(0, 1.8, (H, W))
grain = 3.5*np.sin(y/8 + np.sin(x/130)*2) + 2.5*np.sin(y/23 + np.sin(x/55))
base = np.empty((H, W, 3), np.uint8)
for i, color in enumerate((125, 76, 43)):
    base[:, :, i] = np.clip(color + grain + noise, 0, 255).astype(np.uint8)
table = Image.fromarray(base, "RGB").convert("RGBA")
canvas = Image.new("RGBA", (W, H), (32, 35, 33, 255))
table_mask = Image.new("L", (W, H))
table_outline = [project(TABLE_DIAMETER/2*math.cos(a), TABLE_DIAMETER/2*math.sin(a))
                 for a in np.linspace(0, 2*math.pi, 720, endpoint=False)]
ImageDraw.Draw(table_mask).polygon(table_outline, fill=255)
canvas.paste(table, (0, 0), table_mask)
ImageDraw.Draw(canvas).line(table_outline + table_outline[:1], fill=(89, 49, 25, 255), width=3)

board = Image.open(REF / "gameboard 1024x1024.jpg").convert("RGBA")
active_screen = Image.open(ROOT / "files" / "firmware-active.png").convert("RGBA")
wait_screen = Image.open(ROOT / "files" / "firmware-waiting.png").convert("RGBA")
back = rounded_card(Image.open(ROOT / "files" / "card-back.png").convert("RGBA"))
shark = rounded_card(Image.open(ROOT / "files" / "shark.png").convert("RGBA"))
sanccob = rounded_card(Image.open(ROOT / "files" / "sanccob.png").convert("RGBA"))
heroes = {color: rounded_card(Image.open(ROOT / "files" / f"hero-{color}.png").convert("RGBA"))
          for color in ("green", "orange", "purple")}
cards = Image.open(ROOT / "files" / "twelve-penguins.png").convert("RGBA")
penguins = []
for index in range(12):
    col, row = index % 6, index // 6
    x, y = col * 334 + 3, row * 454 + 3
    penguins.append(rounded_card(cards.crop((x, y, x + 328, y + 448))))
assert len({hashlib.sha256(card_image.tobytes()).digest() for card_image in penguins}) == 12
fish = Image.open(ROOT / "files" / "fish-stl.png").convert("RGBA").crop((35, 165, 480, 345))
fish_array = np.array(fish)
fish_grain = (2 * np.sin(np.arange(fish.height)[:, None] / 3)).astype(np.int16)
fish_array[:, :, :3] = np.clip(fish_array[:, :, :3].astype(np.int16) + fish_grain[:, :, None], 0, 255)
fish = Image.fromarray(fish_array)
fish_side = fish.copy()
side_array = np.array(fish_side)
side_array[:, :, :3] = (side_array[:, :, :3] * 0.72).astype(np.uint8)
fish_side = Image.fromarray(side_array)
token_colors = {"blue": (24, 54, 158), "green": (33, 137, 54),
                "orange": (230, 110, 22), "purple": (125, 38, 166)}
token_faces = {}
for color, rgb in token_colors.items():
    face = Image.new("RGBA", (256, 256))
    td = ImageDraw.Draw(face)
    td.ellipse((1, 1, 254, 254), fill=rgb + (255,))
    for yy in range(16, 242, 11):
        half = int(math.sqrt(max(0, 127**2 - (yy-128)**2)))
        grain = tuple(min(255, component + 7) for component in rgb)
        td.line((128-half, yy, 128+half, yy), fill=grain + (255,), width=1)
    artwork = "disc-art.png" if color == "blue" else f"disc-{color.title()}.png"
    face.alpha_composite(silk_art(ROOT / "files" / artwork, (256, 256)))
    token_faces[color] = face

shadow(0, -3, BOARD + 10, BOARD + 10, 80, 9)
textured(board, 0, 0, BOARD, BOARD, 0, 1)

for token in scene.get("victory_tokens", []):
    x, y = score_position(*token["board_artwork_pixel"])
    artwork = Image.open(REF / token["artwork"]).convert("RGBA")
    textured(artwork, x, y, VICTORY_TOKEN_WIDTH, VICTORY_TOKEN_HEIGHT,
             math.radians(token["rotation_degrees"]), 3)

for fish_item in scene["board_fish"]:
    draw_fish(*fish_item["position_mm"], fish_item["rotation_radians"], 1)

stack(back, *scene["card_stack"]["position_mm"])
shark_item = scene["shark_card"]
card(shark, *shark_item["position_mm"], math.radians(shark_item["rotation_degrees"]))
hero_images = {"blue": sanccob, **heroes}
for hero in scene["hero_cards"]:
    card(hero_images[hero["player"]], *hero["position_mm"], math.radians(hero["rotation_degrees"]))
for penguin in scene["penguin_cards"]:
    card(penguins[penguin["card_index"]], *penguin["position_mm"], math.radians(penguin["rotation_degrees"]))
for marker in scene["score_markers"]:
    wooden_token(*score_position(*marker["board_artwork_pixel"]), marker["player"], ground_z=1)
for fish_item in scene["table_fish"]:
    draw_fish(*fish_item["position_mm"], math.radians(fish_item["rotation_degrees"]), 0)
for token in scene["table_tokens"]:
    wooden_token(*token["position_mm"], token["player"])
for device_item in scene["devices"]:
    device(*device_item["position_mm"], active=device_item["active"],
           angle=math.radians(device_item["rotation_degrees"]))

output = ROOT / "images" / ("rendered.png" if args.scene.name == "scene.json" else f"{args.scene.stem}-rendered.png")
canvas.convert("RGB").save(output, optimize=True)
print(f"Board: {BOARD:.1f} x {BOARD:.1f} mm")
print(f"Round table: {TABLE_DIAMETER:.1f} mm diameter")
print(f"Devices: {DEVICE:.1f} x {DEVICE:.1f} x {HEIGHT:.1f} mm; corner radius {RADIUS:.1f} mm")
print(f"Cards: {CARD_W:.1f} x {CARD_H:.1f} mm; corner radius {CARD_RADIUS:.1f} mm")
print(f"Stack: {STACK_COUNT} x {CARD_THICKNESS:.2f} mm = {STACK_COUNT * CARD_THICKNESS:.1f} mm")
print(f"Fish: {FISH_LENGTH:.1f} mm long x {FISH_HEIGHT:.1f} mm thick; STL outline")
print(f"Round tokens: {TOKEN_DIAMETER:.1f} mm diameter x {TOKEN_HEIGHT:.1f} mm thick")
print(f"Scene: {scene['name']}")
print(output)
