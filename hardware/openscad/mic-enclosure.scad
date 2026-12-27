// Poultry sound monitor enclosure — parametric OpenSCAD model. Units mm.
// Two chambers: a sealed electronics box and a separate louvred microphone chamber below it,
// so the Pi and power supply add no fan or coil noise to the recording.
// Parts: "box", "lid", "grille", "bracket", "all". Print in PETG, 0.2 mm, 4 walls.

// ---------- material profile: https://oasisagritech.org/designs/print-guide/ ----------
// Starting values, not print-tested. Export mating parts with the same profile.
material_profile = "PLA_BENCH";  // "PLA_BENCH" (geometry as drawn) | "PETG_FIELD" | "ASA_FIELD"
shrink_comp = -1;                // added size in percent; -1 = profile value (ASA 0.3, others 0)
fit_clearance = -1;              // added radial clearance in mm on sliding and snap fits; -1 = profile value
mat_shrink = shrink_comp >= 0 ? shrink_comp : material_profile == "ASA_FIELD" ? 0.3 : 0;
mat_fit = fit_clearance >= 0 ? fit_clearance : material_profile == "ASA_FIELD" ? 0.2 : material_profile == "PETG_FIELD" ? 0.1 : 0;
assert(material_profile == "PLA_BENCH" || material_profile == "PETG_FIELD" || material_profile == "ASA_FIELD", "unknown material_profile");
module mat_scale() { scale((1 + mat_shrink / 100) * [1, 1, 1]) children(); }
part = "all";

board = "pi4";             // "pi4" or "zero"
pcb = board == "zero" ? [65, 30] : [85, 56];
holes = board == "zero" ? [58, 23] : [58, 49];
wall = 2.5;
inner = [pcb[0] + 40, pcb[1] + 14, 34];
mic_x = pcb[0] + 18.5;        // microphone tube centre, clear of the board end
mic_d = 24;                // mic body diameter: UMIK-1 is ~21 mm; measure other mics
mic_len = 100;             // length of mic inside the grille
$fn = 48;

// ---- revision 3 helpers ----
// box with rounded vertical edges and a 0.6 mm chamfer on the bed edge (outer shells only)
module rbox_ch(size, r, ch = 0.6) {
  hull() for (x = [r, size[0] - r], y = [r, size[1] - r]) translate([x, y, 0]) {
    cylinder(r1 = r - ch, r2 = r, h = ch);
    translate([0, 0, ch]) cylinder(r = r, h = size[2] - ch);
  }
}
module rr2d(w, d, r) { hull() for (x = [r, w - r], y = [r, d - r]) translate([x, y]) circle(r = r); }
lid_pts = [for (x = [wall + 5, inner[0] + wall - 5], y = [wall + 5, inner[1] + wall - 5]) [x, y]];
outer = inner + [2 * wall, 2 * wall, wall];

module box() {
  difference() {
    union() {
      difference() {
        rbox_ch(outer, wall);                     // revision 3: rounded corners, wall stays 2.5 mm
        translate([wall, wall, wall]) cube(inner + [0, 0, 1]);
      }
      // lid-insert bosses: 12 mm deep at the top, blended into the corner and carried on a cone
      for (p = lid_pts) {
        cx = p[0] < outer[0] / 2 ? 2.3 : outer[0] - 2.3;
        cy = p[1] < outer[1] / 2 ? 2.3 : outer[1] - 2.3;
        hull() {
          translate([p[0], p[1], outer[2] - 12]) cylinder(d = 9, h = 12);
          translate([cx, cy, outer[2] - 12]) cylinder(d = 1, h = 12, $fn = 8);
          translate([cx, cy, outer[2] - 27]) cylinder(d = 1, h = 1, $fn = 8);
        }
      }
      // Pi standoffs with a small fillet at the floor
      for (dx = [0, holes[0]], dy = [0, holes[1]])
        translate([wall + 12 + dx, wall + (inner[1] - holes[1]) / 2 + dy, wall]) { cylinder(d = 6, h = 5); cylinder(d1 = 9, d2 = 6, h = 1.5); }
    }
    // USB pass-through to the mic chamber in the floor
    translate([mic_x, inner[1] / 2 + wall, -1]) cylinder(d = 12, h = wall + 2);
    // pilot holes for the four M3 screws of the microphone tube collar
    for (a = [45:90:315]) translate([mic_x, inner[1] / 2 + wall, -1]) rotate(a) translate([(mic_d + 16) / 2 + 2, 0, 0]) cylinder(d = 2.5, h = wall + 2);
    // power cable notch with strain relief
    translate([-1, inner[1] / 2 + wall - 3.5, wall + 4]) cube([wall + 2, 7, 5]);
    // SHT45 pocket opening (sensor must see barn air, not box air)
    translate([inner[0] + wall - 1, wall + 6, wall + 6]) cube([wall + 2, 14, 10]);
    for (p = lid_pts) translate([p[0], p[1], wall + inner[2] - 7]) cylinder(d = 4.2, h = 8);
    for (dx = [0, holes[0]], dy = [0, holes[1]])
      translate([wall + 12 + dx, wall + (inner[1] - holes[1]) / 2 + dy, wall]) cylinder(d = 2.4, h = 6);
  }
}

// Revision 3: the lid is a shallow cap, drawn top face down (the way it prints). The rain lip is a
// 2.75 mm skirt that hangs 2 mm down round the box with 0.25 mm clearance. (Before, the lip was a
// ring that touched the plate only along one edge, so it could not print.) Same screw holes.
module lid() {
  difference() {
    union() {
      translate([-3, -3, 0]) rbox_ch([outer[0] + 6, outer[1] + 6, 2.5], wall + 3);
      translate([-3, -3, 0]) difference() {
        rbox_ch([outer[0] + 6, outer[1] + 6, 4.5], wall + 3);
        translate([2.75 - mat_fit, 2.75 - mat_fit, 2.5]) linear_extrude(height = 3) rr2d(outer[0] + 0.5 + 2*mat_fit, outer[1] + 0.5 + 2*mat_fit, wall + 0.25 + mat_fit);
      }
    }
    for (p = lid_pts) translate([p[0], p[1], -1]) cylinder(d = 3.4, h = 6);
  }
}

module grille() {
  od = mic_d + 16;
  bay = mic_d + 10;          // revision 3: open bay between the mic seats, so the louvres break through (3 mm wall)
  difference() {
    union() {
      cylinder(d1 = od - 1.2, d2 = od, h = 0.6);
      translate([0, 0, 0.6]) cylinder(d = od, h = mic_len + 10 - 0.6);
    }
    translate([0, 0, 3]) cylinder(d = mic_d + 2, h = mic_len + 10);
    // bay: mic seats stay full size for 7 mm at the bottom and 4 mm at the top; steep ends
    hull() {
      translate([0, 0, 10]) cylinder(d = mic_d + 2, h = 0.01);
      translate([0, 0, 14]) cylinder(d = bay, h = 101.5 - 14);
      translate([0, 0, 106]) cylinder(d = mic_d + 2, h = 0.01);
    }
    // louvres: downward-facing slots keep dust and drips out
    for (z = [12:8:mic_len], a = [0:30:330]) rotate(a) translate([od / 2 - 4, -2, z]) rotate([0, 35, 0]) cube([10, 4, 3]);
    translate([0, 0, -1]) cylinder(d = 8, h = 5); // drain hole
  }
  // collar that screws to the box floor
  translate([0, 0, mic_len + 10]) difference() {
    cylinder(d = od + 12, h = 3);
    translate([0, 0, -1]) cylinder(d = mic_d + 2, h = 5);   // open, so the microphone goes in from the top
    for (a = [45:90:315]) rotate(a) translate([od / 2 + 2, 0, -1]) cylinder(d = 3.4, h = 5);
  }
}

module bracket() {
  bw = inner[0] + 2 * wall;
  // gothic window: 45 degree roof, so the upright prints without bridging
  module window(x0, x1, z0, z1) {
    w = x1 - x0;
    hull() {
      for (x = [x0 + 3, x1 - 3]) translate([x, z0 + 3]) circle(r = 3);
      polygon([[x0, z0 + 3], [x1, z0 + 3], [x1, z1], [x0 + w / 2, z1 + w / 2 + 3], [x0, z1]]);
    }
  }
  difference() {
    union() {
      translate([0, 4, 0]) rotate([90, 0, 0]) linear_extrude(height = 4) offset(r = -3) offset(r = 3) union() {
        translate([0, 0]) rr2d(bw, 60, 4);
        square([bw, 10]);
      }
      linear_extrude(height = 4) offset(r = -3) offset(r = 3) union() { rr2d(bw, 30, 4); square([bw, 10]); }
      // end gussets, clear of the shelf
      for (x = [0, bw - 4]) translate([x, 0, 0]) rotate([90, 0, 90]) linear_extrude(height = 4)
        offset(r = -2) offset(r = 2) polygon([[0, 0], [24, 0], [24, 4], [4, 24], [0, 24]]);
    }
    translate([0, 5, 0]) rotate([90, 0, 0]) linear_extrude(height = 6) {
      window(16, 55, 10, 18);
      window(bw - 55, bw - 16, 10, 18);
    }
    for (xx = [[10, 54], [bw - 54, bw - 10]]) translate([xx[0], 9, -1]) linear_extrude(height = 6) rr2d(xx[1] - xx[0], 15, 4);
    for (x = [12, bw - 12]) translate([x, -1, 45]) rotate([-90, 0, 0]) cylinder(d = 5, h = 6);
  }
}

mat_scale() if (part == "box") box();
else if (part == "lid") lid();
else if (part == "grille") grille();
else if (part == "bracket") bracket();
else {
  color("#d9d2c3") box();
  color("#24203d") translate([0, 0, inner[2] + wall + 2.5]) mirror([0, 0, 1]) lid();   // lid prints top-down; flipped here
  color("#d9d2c3") translate([mic_x, inner[1] / 2 + wall, -mic_len - 13]) grille();
  color("#9a96a8") translate([0, inner[1] + 2 * wall, -20]) bracket();
}
