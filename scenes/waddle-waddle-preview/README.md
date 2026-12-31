# Waddle Waddle - Blue Player View

The final three-player arrangement is saved in `final-scene.json` and in the
editable, texture-packed `final-scene.blend`. Its ray-traced output is
`images\final-raytraced.png`. The game artwork, fish mesh, and approved
firmware/LVGL screen captures are supplied assets; the housing details, 42 mm
screen size, USB-C receptacle, furnishings and room are modeled approximations.
Lighting and color management affect how the textures appear in the render.
The white plastic housings, photographic wood grain, matte embossed board and
cards, and softly blurred modeled background are defined by the Blender
renderer rather than baked into the original artwork. The USB-C port is an
approximate rounded receptacle, not a fully modeled connector.
A soft fill light is linked only to the YouGo housings to lighten their sides.
The board is modeled as 2.5 mm thick with dark-blue textured wrapped edges;
this thickness is an approximation, not a measured manufacturing dimension.
The five victory-point tokens use the supplied token-sheet artwork, with the
point-value faces up. Their approximately 46.9 x 31.8 mm size is measured
from the supplied sheet; their 2 mm chipboard thickness is an approximation.
The background contains a black 4 x 4 KALLAX-style unit with upright, front-facing
Waddle Waddle boxes and the supplied `Official Idol.stl` in the upper-right
visible cube. The STL is interpreted in millimeters, approximately 163 mm tall,
and given a shiny gold material. The supplied `anubis.stl` replaces the third
box in the second visible row, uniformly scaled to approximately 315 mm tall
and rendered with a procedural sandstone material and a statue-only soft fill.
The supplied Persian helmet FBX and `Persian_5.fbm` color atlas replace the
second box in the top visible row. The helmet is approximately 210 mm tall.
The imported material's normal input is disconnected because the supplied
atlas is a color image, not a normal map; a helmet-only soft fill illuminates it.
The supplied `3d-model.fbx` replaces the left box in the second visible row.
It retains its imported materials and is displayed on a small stand, with
a fill light linked only to the model and stand.
The unit follows IKEA's approximate
147 x 146.5 x 39 cm dimensions and 33.5 cm openings. The boxes are modeled
at the supplied approximate dimensions of 13 x 13 x 2.4 inches and use lid
and side artwork cropped from the supplied game-box PDF.
The wall turns 60 degrees next to the unit, and its wall-mounted 16:9 LCD TV
displays a static dark-mode capture of the actual YouGo Hub turn tracker using
simulated blue, green, and purple players, with blue player Sandra active.
The scene does not specify the coordinator or turn order, so the capture assumes
blue is the coordinator and play proceeds clockwise. The Hub does not track the
physical game's scores or cards; the TV image is not a live connection.

The tabletop uses the color and normal maps from Poly Haven's
[Wood Table 001](https://polyhaven.com/a/wood_table_001).
These textures are [CC0](https://polyhaven.com/license). The game artwork
remains the original supplied imagery. Its procedural crosshatch represents
the embossed surface of linen-finish card stock, not actual fabric; see
[Hero Time's finish guide](https://herotime1.com/academy/pieces/playing-card-finishes/)
and [Classic Decks' explanation](https://classicdecks.com/pages/playing-card-finishes-and-stocks).
The embossing is easiest to see close up and may be softened by denoising at
the full-scene camera distance.

The board and cards already have zero specular reflection; their diffuse
brightness is reduced for a less glaring appearance.

## Ray-traced final scene

Version 1's full-resolution render is preserved at
`..\..\ReferenceImages\waddle-waddle-scene-v1.png`, together with its WebP.
The website now uses version 2's refreshed firmware and Hub screens:
`..\..\ReferenceImages\waddle-waddle-scene-v2.png` and the
1920 x 1080 lossless WebP at
`..\..\html\assets\waddle-waddle-scene-v2.webp`.

Before rendering, regenerate the firmware repository's
`build\lvgl-screen-capture\captures` using
`tools\lvgl-screen-capture\capture-all.ps1`. Copy `coordinator-active.png` into
`files\firmware-active.png` and `waiting.png` into `files\firmware-waiting.png`,
preserving their native 480 x 480 resolution. The active blue device is the
coordinator; the other two devices are stations. Export the actual Hub widgets
with the Hub repository's opt-in `test\artwork_capture_test.dart` (see its
README), then copy `build\artwork\yougo-hub-tv.png` into
`files\yougo-hub-tv.png`. These captures use deterministic simulated data,
not a live device connection.

To re-render the saved scene, open `final-scene.blend` in Blender 4.5.18 LTS
or a compatible version. Enable an NVIDIA OptiX device in Blender's Cycles
preferences, choose **Render > Render Image**, then use **Image > Save As**
in the render window. The packed Blender file contains its image textures.
This method preserves edits made directly in Blender.

Edit object positions and camera settings in `final-scene.json`, then run from
this directory using Python with `bpy` (tested with Blender 4.5.18 LTS) and
Pillow installed. The script also needs the supplied source models in
`..\..\ReferenceImages` and the existing assets in `files`. It requires an
NVIDIA GPU with OptiX support:

```powershell
python .\render_blender.py --preview
python .\render_blender.py
```

The preview writes `images\raytrace-preview.png` at 60% resolution with 24
samples. The final render writes a 3840 x 2160 denoised image with 256 samples,
and rebuilds a losslessly compressed `final-scene.blend` with packed textures.
Generated card and token textures are temporary; the originals in `files`
are still required. Blender may create a `.blend1` backup when saving; retain
it if you need to recover the prior scene, or remove it after verifying the
new scene. A preview does not save the Blender file. The `.blend` may also
be edited directly in Blender, including the furnishings; those edits are not
written back to the JSON and will be overwritten by the next final render
from the script. Neither rendering method updates the version 1 reference or
website images automatically.

`images\photorealistic-three-devices.png` is an AI-generated composition
reference, not the source of the final image. The physically modeled scene
does not match it exactly.

## 2.5D layout previews

The earlier four-device layout is saved separately in `scene.json`. The 2.5D
renderer requires Python, NumPy and Pillow. Run either command from this
directory:

```powershell
python .\render_scene.py
python .\render_scene.py --scene .\final-scene.json
```

These write `images\rendered.png` and `images\final-scene-rendered.png`,
respectively. The `files` directory contains the artwork and screen captures
needed by the renderers.

## Editing the scene

- Positions are `[x, y]` in millimeters, measured from the board and table
  center. Positive x points toward the purple side; positive y toward the
  orange side. The entire table is then rotated for the camera.
- Edit the `position_mm` and `rotation_degrees` fields under `devices`,
  `hero_cards`, `penguin_cards`, `table_fish`, and `table_tokens` to move
  individual items. Rotations are counterclockwise viewed from above.
- Each `penguin_cards` entry references an image by `card_index` (0-11).
- The front Gentoo card's `richer_cyan` setting selectively deepens its cyan
  print in the render; it does not change the supplied artwork image.
- `board_fish` records the generated fish individually; their rotations are in
  radians. Score marker positions are pixels in the 1024-square board artwork,
  measured from its upper-left corner.
- `victory_tokens` uses the same board-artwork pixel coordinates; each entry
  selects a token image and its counterclockwise rotation in degrees.
- The camera starts at `initial_position_mm`, then moves horizontally toward
  the center by `dolly_towards_center_mm`. Its height is the third coordinate.
  The camera always points toward the table center. Table rotation is clockwise
  viewed from above.
- The final JSON's `set_dressing` entries position the drink and bowl in the
  ray-traced scene. Their shapes and other room details are
  defined in `render_blender.py`.
- The 55-card stack and its card thickness are renderer constants. Screen
  content, component dimensions, and artwork are also defined in the renderer.
  The screen textures are the approved 480 x 480 firmware/LVGL captures in
  `files\firmware-active.png` and `files\firmware-waiting.png`.

The 2.5D renderer draws objects in a fixed order, rather than performing true
3D depth sorting. Large changes can create overlaps or cropping in either
render; inspect the result.
