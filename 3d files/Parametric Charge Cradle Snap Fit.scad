$fn = 32;
render_part = "both"; // "tray", "plate", "both", or "section"
num_bays = 2;        // Even number from 2 to 12 (2, 4, 6, 8, 10, 12)
assert(num_bays >= 2 && num_bays <= 16 && (num_bays % 2 == 0), "num_bays: 2..12 even");

rows = 2; cols = num_bays / rows;
dev_w = 46.0; dev_t = 23.0; port_from_side = 6.4; port_side = "front";
slot_tol = 0.5; divider_w = 6.0; outer_wall = 6.0; chute_h = 15.0; chamfer_w = 2.0;

boot_w = 12.0; boot_t = 7.5; boot_h = 10.5; boot_float = 0.35;
usb_tip_w = 8.4; usb_tip_t = 2.6; usb_tip_h = 6.5;
cord_d = 4.2; cord_tol = 0.4; front_jog_x = 16.0;

// --- Solid Flat Bottom Plate + Vertical Cantilever Snap Towers ---
plate_h = 3.2;        // Solid flat base thickness
clip_w = 14.0;        // Width of each vertical snap clip
clip_t = 2.8;         // Thick cantilever wall (6 perimeters at 0.45mm)
clip_h = 6.5;         // Height of snap tower rising above plate_h
clip_hook = 0.65;     // Reduced 45-degree locking barb depth for easy removal
clip_inset = 1.6;     // Inset from outer edge into the 6.0mm perimeter wall
clip_tol = 0.25;      // Clearance inside upper tray snap pocket

slot_w = dev_w + slot_tol * 2; slot_t = dev_t + slot_tol * 2;
port_y_offset = (port_side == "front") ? (-dev_t/2 + port_from_side) : (dev_t/2 - port_from_side);
pitch_x = slot_w + divider_w; pitch_y = slot_t + divider_w;
total_w = cols * slot_w + (cols - 1) * divider_w + outer_wall * 2;
total_d = rows * slot_t + (rows - 1) * divider_w + outer_wall * 2;

bw_total = boot_w + boot_float * 2; bt_total = boot_t + boot_float * 2;
tip_w_total = usb_tip_w + boot_float * 2; tip_t_total = usb_tip_t + boot_float * 2;
roof_transition_h = max(1.5, max((bw_total - tip_w_total) / 2, (bt_total - tip_t_total) / 2));
tray_base_h = boot_h + roof_transition_h;

function front_clip_xs() = [for (c = [0 : cols - 1]) outer_wall + slot_w/2 + c * pitch_x];
function rear_clip_xs()  = [for (c = [0 : cols - 1]) outer_wall + slot_w/2 + c * pitch_x - 10.0];

module rounded_rect_2d(w, t, r) {
    rc = min(r, min(w, t)/2 - 0.01);
    offset(r = rc) square([w - rc*2, t - rc*2], center = true);
}

module peaked_channel_y(w, hr, len) {
    translate([0, len/2, 0]) rotate([90, 0, 0]) linear_extrude(height = len)
        polygon([[-w/2, 0], [w/2, 0], [w/2, hr], [0, hr + w/2], [-w/2, hr]]);
}

module boot_and_usb_cutout() {
    translate([-bw_total/2, -bt_total/2, 0]) cube([bw_total, bt_total, boot_h]);
    translate([0, 0, boot_h - 0.01]) hull() {
        translate([-bw_total/2, -bt_total/2, 0]) cube([bw_total, bt_total, 0.01]);
        translate([0, 0, roof_transition_h + 0.01]) linear_extrude(0.01)
            rounded_rect_2d(tip_w_total, tip_t_total, 1.2);
    }
    translate([0, 0, boot_h + roof_transition_h - 0.01]) linear_extrude(1.0)
        rounded_rect_2d(tip_w_total, tip_t_total, 1.2);
}

module device_chute() {
    translate([-slot_w/2, -slot_t/2, 0]) cube([slot_w, slot_t, chute_h + 1]);
    translate([0, 0, chute_h - chamfer_w]) hull() {
        translate([-slot_w/2, -slot_t/2, 0]) cube([slot_w, slot_t, 0.01]);
        translate([-(slot_w + chamfer_w*2)/2, -(slot_t + chamfer_w*2)/2, chamfer_w + 0.01])
            cube([slot_w + chamfer_w*2, slot_t + chamfer_w*2, 0.01]);
    }
}

module snap_clip_male(dir_y) {
    h_barb = clip_hook * 2;
    z_barb = clip_h - h_barb - 0.6;
    rotate([90, 0, 90]) translate([0, 0, -clip_w/2]) linear_extrude(clip_w)
        polygon([
            [0.0, 0.0],
            [dir_y * clip_t, 0.0],
            [dir_y * clip_t, z_barb],
            [dir_y * (clip_t + clip_hook), z_barb + clip_hook],
            [dir_y * clip_t, z_barb + h_barb],
            [dir_y * clip_t, clip_h],
            [0.0, clip_h]
        ]);
}

module snap_pocket_female(dir_y) {
    w_soc = clip_w + clip_tol * 2;
    t_base = clip_t + clip_hook + clip_tol * 2;
    h_barb = clip_hook * 2;
    z_barb = clip_h - h_barb - 0.6;
    z_top = clip_h + 0.5;
    rotate([90, 0, 90]) translate([0, 0, -w_soc/2]) linear_extrude(w_soc)
        polygon([
            [-dir_y * clip_tol, -0.01],
            [dir_y * t_base, -0.01],
            [dir_y * t_base, z_barb + clip_hook + 0.15],
            [dir_y * (clip_t + clip_tol), z_barb + h_barb + 0.15],
            [dir_y * (clip_t + clip_tol), z_top],
            [-dir_y * clip_tol, z_top + (clip_t + clip_tol*2)]
        ]);
}

module upper_tray() {
    difference() {
        cube([total_w, total_d, tray_base_h + chute_h]);

        for (sx = front_clip_xs())
            translate([sx, clip_inset + clip_t, 0]) snap_pocket_female(-1);
        for (sx = rear_clip_xs())
            translate([sx, total_d - clip_inset - clip_t, 0]) snap_pocket_female(1);

        for (c = [0 : cols - 1], r = [0 : rows - 1]) {
            cx = outer_wall + slot_w/2 + c * pitch_x;
            cy = outer_wall + slot_t/2 + r * pitch_y;
            pcy = cy + port_y_offset;
            translate([cx, cy, tray_base_h]) device_chute();
            translate([cx, pcy, -0.01]) boot_and_usb_cutout();

            cw = cord_d + cord_tol * 2; chr = cord_d * 0.65;
            if (r == 1) {
                translate([cx, pcy + (total_d - pcy)/2, -0.01])
                    peaked_channel_y(cw, chr, total_d - pcy + 1);
            } else {
                jx = cx + front_jog_x; ys = pcy + bt_total/2;
                ye = (cy + pitch_y) + port_y_offset - bt_total/2 - 2.5;
                hull() {
                    translate([cx, ys, -0.01]) peaked_channel_y(cw, chr, 1.0);
                    translate([jx, ye, -0.01]) peaked_channel_y(cw, chr, 1.0);
                }
                translate([jx, ye + (total_d - ye)/2 - 0.5, -0.01])
                    peaked_channel_y(cw, chr, total_d - ye + 1.5);
            }
        }
    }
}

module bottom_plate() {
    difference() {
        cube([total_w, total_d, plate_h]);
        // Open-top flathead screwdriver pry notches on front seam (no bridges)
        for (px = [outer_wall + slot_w/2, total_w - outer_wall - slot_w/2])
            translate([px - 3.0, -0.01, plate_h - 1.4])
                cube([6.0, 2.2, 1.41]);
    }
    for (sx = front_clip_xs())
        translate([sx, clip_inset + clip_t, plate_h - 0.01]) snap_clip_male(-1);
    for (sx = rear_clip_xs())
        translate([sx, total_d - clip_inset - clip_t, plate_h - 0.01]) snap_clip_male(1);
}

if (render_part == "tray") upper_tray();
else if (render_part == "plate") bottom_plate();
else if (render_part == "section") {
    difference() {
        union() {
            upper_tray();
            translate([0, 0, -plate_h]) bottom_plate();
        }
        translate([outer_wall + slot_w/2, -1, -plate_h - 1])
            cube([total_w, total_d + 2, tray_base_h + chute_h + plate_h + 2]);
    }
} else {
    upper_tray();
    translate([0, total_d + 15, 0]) bottom_plate();
}
