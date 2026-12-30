$fn = 32;

// =====================================================================
// SELECT WHICH SEPARATE PART TO EXPORT:
// "both"       -> Base and Lid laid out separately side-by-side on bed
// "base"       -> Base tray STL only
// "lid_body"   -> Main lid shell STL only (Extruder 1)
// "lid_inlay"  -> Combined meeple + "You Go!" text inlay STL (Extruder 2)
// "lid_meeple" -> Meeple inlay STL only (optional 3-color print)
// "lid_text"   -> "You Go!" text inlay STL only (optional 3-color print)
// "open"       -> Assembly preview swung open 110 degrees
// "closed"     -> Assembly preview closed
// =====================================================================
render_part = "both";

num_bays = 6;         // Even number from 2 to 12 (2, 4, 6, 8, 10, 12)
assert(num_bays >= 2 && num_bays <= 12 && (num_bays % 2 == 0), "num_bays: 2..12 even");

// --- Device & Grid Parameters ---
rows = 2; cols = num_bays / rows;
dev_w = 46.0; dev_t = 23.0; dev_h = 46.0; // Device dimensions (46 x 23 x 46 mm)
slot_tol = 0.45;                          // Clearance around each device

// --- Minimal Wall & Shell Parameters ---
outer_wall = 2.6;     // Minimal outer perimeter wall thickness
divider_w = 2.4;      // Minimal internal divider thickness
floor_h = 2.0;        // Solid integrated bottom & lid roof thickness
corner_r = 3.0;       // Exterior corner fillet radius
base_pocket_h = 24.0; // Lower tray pocket depth
chamfer_w = 0.6;      // Entry chamfer at top of each pocket (must stay < lip_t)
front_clearance = 6.0; // Extra space ahead of the front row for lid travel

// --- Lid & Alignment Lip Parameters ---
lid_headroom = 3.5;   // Nominal headroom above dev_h before alignment-lip overlap
lip_h = 1.8;          // Perimeter step height to prevent lateral lid shift
lip_t = 1.2;          // Wall thickness of the perimeter step
lip_tol = 0.25;       // Radial clearance on alignment step

// --- Two-Color Logo Inlay Parameters ---
logo_scale = 0.72;    // Fraction of usable lid roof span (0.50 to 0.85)
inlay_h = 0.6;        // Inlay depth from build plate (0.6mm = 3 layers at 0.2mm)
inlay_tol = 0.05;     // XY clearance between lid cavity and inlay (0.0 - 0.1mm)

// --- Rear Filament-Pin Hinge Parameters ---
hinge_od = 7.0;       // Outer diameter of hinge barrel
pin_d = 2.05;         // Pin bore diameter (fits 1.75mm filament cleanly)
hinge_gap = 0.35;     // Axial clearance between base & lid knuckles
hinge_len = 28.0;     // Total width of each 3-knuckle hinge assembly

// --- Support-Free Front Snap-Latch Parameters ---
latch_w = 16.0;       // Width of front snap clasp
latch_t = 1.6;        // Flex arm thickness
latch_hook = 1.2;     // Locking barb depth (45-deg diamond profile)
latch_gap = 0.25;     // Clearance between lid flex arm and base front wall

// --- Derived Dimensions ---
slot_w = dev_w + slot_tol * 2;
slot_t = dev_t + slot_tol * 2;
pitch_x = slot_w + divider_w;
pitch_y = slot_t + divider_w;

total_w = cols * slot_w + (cols - 1) * divider_w + outer_wall * 2;
total_d = rows * slot_t + (rows - 1) * divider_w + outer_wall * 2 + front_clearance;

base_h = floor_h + base_pocket_h;
lid_cavity_h = (dev_h - base_pocket_h) + lid_headroom;
lid_h = floor_h + lid_cavity_h;
hinge_r = hinge_od / 2;

hinge_y = total_d + hinge_r + 0.8;
base_hinge_z = base_h - lip_h;
// The lid's outer rim seats at base_h - lip_h, so its pin axis is at its rim.
lid_hinge_z  = lid_h;

function hinge_xs() = (cols == 1)
    ? [total_w / 2]
    : [outer_wall + slot_w/2, total_w - outer_wall - slot_w/2];

module rounded_box_2d(w, d, r) {
    rc = min(r, min(w, d)/2 - 0.01);
    translate([w/2, d/2])
        offset(r = rc) square([w - rc*2, d - rc*2], center = true);
}

// =====================================================================
// EMBEDDED "YOU GO!" MEEPLE VECTOR ARTWORK
// =====================================================================
module yougo_meeple_2d() {
    offset(r = 2.4) offset(delta = -2.4)
        polygon([
            [  0.0,  46.0],
            [  6.8,  45.2], [ 11.4,  41.0], [ 13.4,  34.2], [ 13.8,  29.5],
            [ 26.5,  23.5], [ 37.5,  17.2], [ 41.2,  12.2], [ 40.4,   8.2],
            [ 35.0,   5.2], [ 23.6,   2.8],
            [ 31.5,  -8.2], [ 39.2, -18.5], [ 41.2, -25.5], [ 39.5, -29.5],
            [ 10.8, -29.5], [  6.5, -21.5], [  2.2, -14.2], [  0.0, -12.4],
            [ -2.2, -14.2], [ -6.5, -21.5], [-10.8, -29.5],
            [-39.5, -29.5], [-41.2, -25.5], [-39.2, -18.5], [-31.5,  -8.2],
            [-23.6,   2.8], [-35.0,   5.2], [-40.4,   8.2], [-41.2,  12.2],
            [-37.5,  17.2], [-26.5,  23.5],
            [-13.8,  29.5], [-13.4,  34.2], [-11.4,  41.0], [ -6.8,  45.2]
        ]);
}

module rounded_glyph_bar(w, h, r) {
    rc = min(r, min(w, h)/2 - 0.01);
    offset(r = rc) square([w - rc*2, h - rc*2], center = true);
}

module yougo_text_2d() {
    y_top = -34.2; y_bot = -48.5; y_mid = (y_top + y_bot) / 2;
    h_cap = y_top - y_bot; h_x = 11.4; y_xmid = y_bot + h_x / 2;

    polygon([
        [-42.5, y_top], [-38.1, y_top], [-34.35, -40.8],
        [-30.6, y_top], [-26.2, y_top], [-32.4, -42.4],
        [-32.4, y_bot], [-36.3, y_bot], [-36.3, -42.4]
    ]);
    translate([-19.1, y_xmid]) difference() {
        rounded_glyph_bar(13.8, h_x, 3.6);
        rounded_glyph_bar(6.6, h_x - 6.0, 1.4);
    }
    translate([-4.0, y_xmid]) difference() {
        union() {
            rounded_glyph_bar(13.6, h_x, 3.6);
            translate([0, h_x/2 - 2.0]) square([13.6, 4.0], center = true);
        }
        translate([0, 1.6]) rounded_glyph_bar(6.4, h_x - 2.8, 1.4);
    }
    translate([15.5, y_mid]) difference() {
        rounded_glyph_bar(14.6, h_cap, 3.8);
        rounded_glyph_bar(7.4, h_cap - 6.4, 1.5);
        translate([4.5, 2.2]) square([7.0, 3.4], center = true);
    }
    translate([18.8, y_mid - 0.6]) square([8.0, 3.2], center = true);
    translate([30.9, y_xmid]) difference() {
        rounded_glyph_bar(13.8, h_x, 3.6);
        rounded_glyph_bar(6.6, h_x - 6.0, 1.4);
    }
    translate([40.9, -39.4]) square([3.4, 10.4], center = true);
    translate([40.9, -46.8]) circle(d = 3.5);
}

module positioned_logo_2d(part = "all") {
    usable_span = min(total_w - outer_wall * 2 - 4, total_d - outer_wall * 2 - 4);
    s = (usable_span * logo_scale) / 96.0;

    translate([total_w / 2, total_d / 2])
        rotate(180)
        mirror([0, 1, 0])
        scale([s, s]) {
            if (part == "all" || part == "meeple") yougo_meeple_2d();
            if (part == "all" || part == "text")   yougo_text_2d();
        }
}

module lid_inlay_3d(part = "all") {
    linear_extrude(inlay_h)
        offset(delta = -inlay_tol)
            positioned_logo_2d(part);
}

// =====================================================================
// CASE GEOMETRY, HINGE, & 45-DEGREE SUPPORT-FREE LATCH
// =====================================================================
module device_pocket() {
    translate([-slot_w/2, -slot_t/2, 0])
        cube([slot_w, slot_t, base_pocket_h + 1]);
    translate([0, 0, base_pocket_h - chamfer_w]) hull() {
        translate([-slot_w/2, -slot_t/2, 0]) cube([slot_w, slot_t, 0.01]);
        translate([-(slot_w + chamfer_w*2)/2, -(slot_t + chamfer_w*2)/2, chamfer_w + 0.01])
            cube([slot_w + chamfer_w*2, slot_t + chamfer_w*2, 0.01]);
    }
}

module hinge_knuckle(w, bore = true) {
    neck = hinge_r + 1.0;
    difference() {
        rotate([0, 90, 0]) translate([0, 0, -w/2]) linear_extrude(w)
            hull() {
                circle(r = hinge_r);
                polygon([
                    [0, -neck],
                    [hinge_r + neck, -neck],
                    [0, 0]
                ]);
            }
        if (bore)
            rotate([0, 90, 0]) cylinder(h = w + 0.4, d = pin_d, center = true);
    }
}

module barrel_hinge_set(part_type) {
    k_w = (hinge_len - hinge_gap * 2) / 3;
    for (hx = hinge_xs()) {
        if (part_type == "base") {
            for (dir = [-1, 1])
                translate([hx + dir * (k_w + hinge_gap), hinge_y, base_hinge_z])
                    hinge_knuckle(k_w, true);
        } else {
            translate([hx, hinge_y, lid_hinge_z])
                hinge_knuckle(k_w, true);
        }
    }
}

module case_base() {
    catch_depth = latch_hook - latch_gap + 0.25;
    assert(catch_depth > 0, "Latch hook must reach into the base catch");
    difference() {
        union() {
            linear_extrude(base_h) rounded_box_2d(total_w, total_d, corner_r);
            barrel_hinge_set("base");
        }

        // Raised inner alignment tenon step at the top rim
        translate([0, 0, base_h - lip_h]) difference() {
            translate([-0.2, -0.2, 0]) cube([total_w + 0.4, total_d + 0.4, lip_h + 0.1]);
            translate([lip_t + lip_tol, lip_t + lip_tol, -0.05])
                linear_extrude(lip_h + 0.2)
                    rounded_box_2d(total_w - (lip_t + lip_tol)*2, total_d - (lip_t + lip_tol)*2, max(0.5, corner_r - lip_t));
        }

        // 100% support-free recessed catch pocket on front wall (Y = 0)
        // Match the barb's 45-degree faces with 0.25mm clearance.
        translate([total_w/2, 0, base_h - lip_h]) {
            rotate([90, 0, 90]) translate([0, 0, -(latch_w + 0.8)/2])
                linear_extrude(latch_w + 0.8)
                    polygon([
                        [-0.01, -4.6 + catch_depth + 0.01],
                        [catch_depth, -4.6],
                        [-0.01, -4.6 - catch_depth - 0.01]
                    ]);
        }

        // Device storage pockets
        for (c = [0 : cols - 1], r = [0 : rows - 1]) {
            cx = outer_wall + slot_w/2 + c * pitch_x;
            cy = outer_wall + front_clearance + slot_t/2 + r * pitch_y;
            translate([cx, cy, floor_h]) device_pocket();
        }
    }
}

module case_lid_body() {
    y_arm_in  = -latch_gap;               // Inner face of flex arm (-0.25mm)
    y_arm_out = -latch_gap - latch_t;     // Outer face of flex arm (-1.85mm)
    y_barb    = y_arm_in + latch_hook;    // Locking barb tip (+0.50mm)
y_tab     = y_arm_out - 1.1;          // Thumb pull flare (-2.95mm)
z_root_start = -3.8;                  // 45-deg flare starts 3.8mm below lid rim
z_root_end   = z_root_start + abs(y_arm_out); // Reaches full arm thickness at 45 deg
difference() {
union() {
linear_extrude(lid_h) rounded_box_2d(total_w, total_d, corner_r);
barrel_hinge_set("lid");
// 100% support-free front cantilever latch (all overhangs <= 45 degrees)
translate([total_w/2, 0, lid_h]) {
rotate([90, 0, 90]) translate([0, 0, -latch_w/2])
linear_extrude(latch_w)
polygon([
[0.4,        z_root_start],             // Anchored inside front wall
[0.0,        z_root_start],             // Outer wall face
[y_arm_out,  z_root_end],               // 45-deg support-free transition out
[y_arm_out,  4.8],                      // Outer flex arm wall
[y_tab,      4.8 + abs(y_tab - y_arm_out)], // 45-deg thumb tab flare
[y_arm_out,  6.8],                      // 45-deg tip bevel
[y_arm_in,   6.8],                      // Top edge of latch
[y_arm_in,   4.6 + latch_hook],         // Above locking barb
[y_barb,     4.6],                      // Locking barb peak (45-deg wedge)
[y_arm_in,   4.6 - latch_hook],         // Below locking barb
[y_arm_in,   0.0],                      // Inner arm clearance to lid rim
[0.4,        0.0]                       // Back into lid front wall
]);
}
}
// Subtract flush two-color logo cavity from the bottom face (Z = -0.01 .. inlay_h)
translate([0, 0, -0.01])
linear_extrude(inlay_h + 0.01)
positioned_logo_2d("all");
// Hollow interior cavity
translate([outer_wall, outer_wall, floor_h])
linear_extrude(lid_cavity_h + 0.1)
rounded_box_2d(total_w - outer_wall * 2, total_d - outer_wall * 2, max(0.5, corner_r - outer_wall));
// Trim the hinge neck where it would dip into the base's rear seating wall.
translate([-0.1, total_d - outer_wall, lid_h])
cube([total_w + 0.2, outer_wall + 0.1, hinge_r + 0.1]);
// Perimeter alignment step recess at the rim
translate([lip_t, lip_t, lid_h - lip_h])
linear_extrude(lip_h + 0.1)
rounded_box_2d(total_w - lip_t * 2, total_d - lip_t * 2, max(0.5, corner_r - lip_t));
}
}
module assembled_lid(open_angle = 0) {
translate([0, hinge_y, base_hinge_z])
rotate([-open_angle, 0, 0])
translate([total_w, -hinge_y, lid_hinge_z])
rotate([0, 180, 0]) {
color("WhiteSmoke") case_lid_body();
color("#0bb5d8") lid_inlay_3d("meeple");
color("#000066") lid_inlay_3d("text");
}
}
// =====================================================================
// RENDER DISPATCH
// =====================================================================
if (render_part == "base") {
case_base();
} else if (render_part == "lid_body") {
case_lid_body();
} else if (render_part == "lid_inlay") {
lid_inlay_3d("all");
} else if (render_part == "lid_meeple") {
lid_inlay_3d("meeple");
} else if (render_part == "lid_text") {
lid_inlay_3d("text");
} else if (render_part == "closed") {
color("WhiteSmoke") case_base();
assembled_lid(0);
} else if (render_part == "open") {
color("WhiteSmoke") case_base();
assembled_lid(110);
} else {
// Support-free print bed layout (separate base and lid side-by-side)
color("WhiteSmoke") case_base();
translate([total_w + 15, 0, 0]) {
color("WhiteSmoke") case_lid_body();
color("#0bb5d8") lid_inlay_3d("meeple");
color("#000066") lid_inlay_3d("text");
}
}