// Poultry sound monitor enclosure — parametric OpenSCAD model. Units mm.
// Two chambers: a sealed electronics box and a separate louvred microphone chamber below it,
// so the Pi and power supply add no fan or coil noise to the recording.
// Parts: "box", "lid", "grille", "bracket", "all". Print in PETG, 0.2 mm, 4 walls.
part = "all";

board = "pi4";             // "pi4" or "zero"
pcb = board == "zero" ? [65, 30] : [85, 56];
holes = board == "zero" ? [58, 23] : [58, 49];
wall = 2.5;
inner = [pcb[0] + 30, pcb[1] + 14, 34];
mic_d = 24;                // mic body diameter: UMIK-1 is ~21 mm; measure other mics
mic_len = 100;             // length of mic inside the grille
$fn = 48;

module box() {
  difference() {
    cube(inner + [2 * wall, 2 * wall, wall]);
    translate([wall, wall, wall]) cube(inner + [0, 0, 1]);
    // USB pass-through to the mic chamber in the floor
    translate([inner[0] - 14 + wall, inner[1] / 2 + wall, -1]) cylinder(d = 12, h = wall + 2);
    // power cable notch with strain relief
    translate([-1, inner[1] / 2 + wall - 3.5, wall + 4]) cube([wall + 2, 7, 5]);
    // SHT45 pocket opening (sensor must see barn air, not box air)
    translate([inner[0] + wall - 1, wall + 6, wall + 6]) cube([wall + 2, 14, 10]);
    for (x = [wall + 5, inner[0] + wall - 5], y = [wall + 5, inner[1] + wall - 5])
      translate([x, y, inner[2] - 6]) cylinder(d = 4.2, h = 10);
  }
  for (x = [wall + 5, inner[0] + wall - 5], y = [wall + 5, inner[1] + wall - 5])
    translate([x, y, wall]) difference() { cylinder(d = 9, h = inner[2]); translate([0, 0, inner[2] - 7]) cylinder(d = 4.2, h = 8); }
  for (dx = [0, holes[0]], dy = [0, holes[1]])
    translate([wall + 12 + dx, wall + (inner[1] - holes[1]) / 2 + dy, wall]) difference() { cylinder(d = 6, h = 5); cylinder(d = 2.4, h = 6); }
}

module lid() {
  difference() {
    cube([inner[0] + 2 * wall, inner[1] + 2 * wall, 2.5]);
    for (x = [wall + 5, inner[0] + wall - 5], y = [wall + 5, inner[1] + wall - 5]) translate([x, y, -1]) cylinder(d = 3.4, h = 5);
  }
  // rain lip
  translate([-3, -3, 2.5]) difference() { cube([inner[0] + 2 * wall + 6, inner[1] + 2 * wall + 6, 2]); translate([3, 3, -1]) cube([inner[0] + 2 * wall, inner[1] + 2 * wall, 4]); }
}

module grille() {
  od = mic_d + 16;
  difference() {
    cylinder(d = od, h = mic_len + 10);
    translate([0, 0, 3]) cylinder(d = mic_d + 2, h = mic_len + 10);
    // louvres: downward-facing slots keep dust and drips out
    for (z = [12:8:mic_len], a = [0:30:330]) rotate(a) translate([od / 2 - 4, -2, z]) rotate([0, 35, 0]) cube([10, 4, 3]);
    translate([0, 0, -1]) cylinder(d = 8, h = 5); // drain hole
  }
  // collar that screws to the box floor
  translate([0, 0, mic_len + 10]) difference() { cylinder(d = od + 12, h = 3); cylinder(d = 12, h = 4); for (a = [45:90:315]) rotate(a) translate([od / 2 + 2, 0, -1]) cylinder(d = 3.4, h = 5); }
}

module bracket() {
  difference() {
    cube([inner[0] + 2 * wall, 4, 60]);
    for (x = [12, inner[0] + 2 * wall - 12]) translate([x, -1, 45]) rotate([-90, 0, 0]) cylinder(d = 5, h = 6);
  }
  translate([0, 0, 0]) cube([inner[0] + 2 * wall, 30, 4]);
}

if (part == "box") box();
else if (part == "lid") lid();
else if (part == "grille") grille();
else if (part == "bracket") bracket();
else {
  color("#d9d2c3") box();
  color("#24203d") translate([0, 0, inner[2] + wall + 0.5]) lid();
  color("#d9d2c3") translate([inner[0] - 14 + wall, inner[1] / 2 + wall, -mic_len - 14]) grille();
  color("#9a96a8") translate([0, inner[1] + 2 * wall, -20]) bracket();
}
