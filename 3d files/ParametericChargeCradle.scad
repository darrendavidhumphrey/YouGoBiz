// ============================================================================
// Parametric ESP32 Charging Cradle (2 to 12 Bays, Multiples of 2)
// 100% Support-Free 2-Part Design for Prusa XL (360 x 360 mm bed)
// ============================================================================

$fn = 32;

// --- Rendering & Bay Count Controls ---
render_part = "both"; // "tray", "plate", "both", or "section" (X-ray cross-section)
num_bays = 2;        // Must be an even number from 2 to 12 (2, 4, 6, 8, 10, 12)

assert(num_bays >= 2 && num_bays <= 12 && (num_bays % 2 == 0),
       "num_bays must be a multiple of 2 between 2 and 12.");

rows = 2;
cols = num_bays / rows;

// --- Device & Port Position Dimensions ---
dev_w = 46.0;           // Enclosure length (X-axis)
dev_t = 23.0;           // Enclosure width/thickness (Y-axis)
port_from_side = 6.4;   // Distance from the 23mm enclosure edge to USB-C center
port_side = "front";    // "front" (6.4mm from -Y edge) or "rear" (6.4mm from +Y edge)

slot_tol = 0.5;         // Drop-in clearance per side
divider_w = 6.0;        // Finger-spacing wall thickness between all slots
outer_wall = 6.0;       // Perimeter wall thickness (matches divider_w)
chute_h = 15.0;         // Alignment chute wall height
chamfer_w = 2.0;        // Lead-in chamfer width at top of chute

// --- Cable & Right-Angle Plug Boot Dimensions (Measure your cables!) ---
boot_w = 12.0;          // Width of right-angle USB-C plug overmold (along 46mm axis)
boot_t = 7.5;           // Thickness of plug overmold (along 23mm axis)
boot_h = 10.5;          // Height of plug overmold below enclosure floor
boot_float = 0.35;      // Lateral float clearance around boot (anti-strain)

// --- USB-C Metal Plug Tip Dimensions ---
usb_tip_w = 8.4;        // Standard USB-C metal shell width (~8.34 mm)
usb_tip_t = 2.6;        // Standard USB-C metal shell thickness (~2.56 mm)
usb_tip_h = 6.5;        // Total exposed metal tip height

cord_d = 4.2;           // Cable jacket diameter
cord_tol = 0.4;         // Clearance in cord routing channels
front_jog_x = 16.0;     // X-offset jog so front-row cords bypass rear-row boots

// --- Base & Fastener Dimensions ---
plate_h = 4.0;          // Thickness of flat bottom clamping plate
m3_tap_d = 2.85;        // Pilot hole for M3 thread-forming or heat-set
m3_clr_d = 3.4;         // Through-hole clearance for M3 screw
m3_cbore_d = 6.0;       // Counterbore diameter for M3 socket head
m3_cbore_h = 2.6;       // Counterbore depth

// --- Calculated Pitch & Overall Dimensions ---
slot_w = dev_w + slot_tol * 2;
slot_t = dev_t + slot_tol * 2;

// Port Y-offset relative to slot center (centered lengthwise in X)
port_y_offset = (port_side == "front")
    ? (-dev_t/2 + port_from_side)
    : ( dev_t/2 - port_from_side);

pitch_x = slot_w + divider_w;
pitch_y = slot_t + divider_w; // Uniform 6.0 mm center divider matching outer_wall

total_w = cols * slot_w + (cols - 1) * divider_w + outer_wall * 2;
total_d = rows * slot_t + (rows - 1) * divider_w + outer_wall * 2;

// Calculate 45-degree internal roof transition height from boot to USB-C tip
bw_total = boot_w + boot_float * 2;
bt_total = boot_t + boot_float * 2;
tip_w_total = usb_tip_w + boot_float * 2;
tip_t_total = usb_tip_t + boot_float * 2;

step_in = max((bw_total - tip_w_total) / 2, (bt_total - tip_t_total) / 2);
roof_transition_h = max(1.5, step_in);
tray_base_h = boot_h + roof_transition_h;

echo(str("Configuration: ", num_bays, " bays (", cols, "x", rows, ")"));
echo(str("Total Footprint: ", total_w, " mm x ", total_d, " mm"));
echo(str("USB-C Tip Protrusion into Chute: ", usb_tip_h - roof_transition_h, " mm"));

// ============================================================================
// Helper Modules
// ============================================================================

module rounded_rect_2d(w, t, r) {
    r_clamped = min(r, min(w, t)/2 - 0.01);
    offset(r = r_clamped)
        square([w - r_clamped*2, t - r_clamped*2], center = true);
}

// 45-degree peaked channel extruded along Y-axis (support-free overhang)
module peaked_channel_y(w, h_rect, len) {
    peak_h = w / 2;
    translate([0, len/2, 0])
    rotate([90, 0, 0])
    linear_extrude(height = len)
        polygon([
            [-w/2, 0],
            [ w/2, 0],
            [ w/2, h_rect],
            [ 0,   h_rect + peak_h],
            [-w/2, h_rect]
        ]);
}

// Support-free pocket for right-angle boot + 45-degree roof taper to USB-C tip
module boot_and_usb_cutout() {
    union() {
        // 1. Lower rectangular cavity for the right-angle plug overmold
        translate([-bw_total/2, -bt_total/2, 0])
            cube([bw_total, bt_total, boot_h]);

        // 2. 45-degree internal roof transition tapering to the USB-C tip slot
        translate([0, 0, boot_h - 0.01])
        hull() {
            translate([-bw_total/2, -bt_total/2, 0])
                cube([bw_total, bt_total, 0.01]);
            translate([0, 0, roof_transition_h + 0.01])
                linear_extrude(height = 0.01)
                    rounded_rect_2d(tip_w_total, tip_t_total, 1.2);
        }

        // 3. Clean vertical pass-through into the bottom of the device chute
        translate([0, 0, tray_base_h - 0.01])
            linear_extrude(height = 1.0)
                rounded_rect_2d(tip_w_total, tip_t_total, 1.2);
    }
}

// Single device alignment chute with 45-degree top lead-in chamfers
module device_chute() {
    union() {
        translate([-slot_w/2, -slot_t/2, 0])
            cube([slot_w, slot_t, chute_h + 1]);
        translate([0, 0, chute_h - chamfer_w])
        hull() {
            translate([-slot_w/2, -slot_t/2, 0])
                cube([slot_w, slot_t, 0.01]);
            translate([-(slot_w + chamfer_w*2)/2, -(slot_t + chamfer_w*2)/2, chamfer_w + 0.01])
                cube([slot_w + chamfer_w*2, slot_t + chamfer_w*2, 0.01]);
        }
    }
}

// M3 screw hole pattern positions (centered on all 6.0 mm wall intersections)
function screw_positions() = [
    for (c = [0 : cols]) 
        for (r = [0 : rows])
            [
                outer_wall/2 + c * pitch_x - (c == 0 ? 0 : (c == cols ? (outer_wall - divider_w)/2 : 0)),
                outer_wall/2 + r * pitch_y - (r == 0 ? 0 : (r == rows ? (outer_wall - divider_w)/2 : 0))
            ]
];

// ============================================================================
// Part 1: Upper Charging Tray
// ============================================================================
module upper_tray() {
    difference() {
        cube([total_w, total_d, tray_base_h + chute_h]);

        for (c = [0 : cols - 1]) {
            for (r = [0 : rows - 1]) {
                cx = outer_wall + slot_w/2 + c * pitch_x;
                cy = outer_wall + slot_t/2 + r * pitch_y;
                
                // Offset USB-C port center along Y (6.4 mm from the device side)
                port_cy = cy + port_y_offset;

                // Top alignment chute (centered on slot)
                translate([cx, cy, tray_base_h])
                    device_chute();

                // Plug boot pocket + 45-deg roof transition + USB-C tip pass-through
                translate([cx, port_cy, -0.01])
                    boot_and_usb_cutout();

                // Cable Routing Channels (Exiting out Y = total_d rear wall)
                cw = cord_d + cord_tol * 2;
                ch_rect = cord_d * 0.65;

                if (r == 1) {
                    // Rear row: straight exit from port_cy out the back wall
                    translate([cx, port_cy + (total_d - port_cy)/2, -0.01])
                        peaked_channel_y(cw, ch_rect, total_d - port_cy + 1);
                } else {
                    // Front row: angled jog in X to bypass rear boot, then straight out
                    jog_x = cx + front_jog_x;
                    y_jog_start = port_cy + bt_total/2;
                    rear_port_cy = (cy + pitch_y) + port_y_offset;
                    y_jog_end = rear_port_cy - bt_total/2 - 2.5;

                    // Swept diagonal channel for X-jog
                    hull() {
                        translate([cx, y_jog_start, -0.01])
                            peaked_channel_y(cw, ch_rect, 1.0);
                        translate([jog_x, y_jog_end, -0.01])
                            peaked_channel_y(cw, ch_rect, 1.0);
                    }
                    // Straight rear exit channel alongside rear-row cord
                    translate([jog_x, y_jog_end + (total_d - y_jog_end)/2 - 0.5, -0.01])
                        peaked_channel_y(cw, ch_rect, total_d - y_jog_end + 1.5);
                }
            }
        }

        // Cut M3 Pilot Holes in Underside
        for (pos = screw_positions()) {
            translate([pos[0], pos[1], -0.01])
                cylinder(d = m3_tap_d, h = 10.0);
        }
    }
}

// ============================================================================
// Part 2: Flat Bottom Clamping Plate
// ============================================================================
module bottom_plate() {
    difference() {
        cube([total_w, total_d, plate_h]);

        for (pos = screw_positions()) {
            translate([pos[0], pos[1], -0.01])
                cylinder(d = m3_clr_d, h = plate_h + 0.02);
            translate([pos[0], pos[1], -0.01])
                cylinder(d = m3_cbore_d, h = m3_cbore_h + 0.01);
        }
    }
}

// ============================================================================
// Render Selection
// ============================================================================
if (render_part == "tray") {
    upper_tray();
} else if (render_part == "plate") {
    bottom_plate();
} else if (render_part == "section") {
    // Slices right through the first column's USB-C ports to inspect internal geometry
    difference() {
        upper_tray();
translate([outer_wall + slot_w/2, -1, -1])
cube([total_w, total_d + 2, tray_base_h + chute_h + 2]);
}
} else {
upper_tray();
translate([0, total_d + 15, 0])
bottom_plate();
}