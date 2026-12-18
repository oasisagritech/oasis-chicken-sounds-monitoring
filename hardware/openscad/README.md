# Poultry sound monitor: 3D-printable parts

Electronics box, lid, louvred microphone grille and wall bracket.

**Status:** CAD available: drafted in OpenSCAD and rendered to STL. Not sliced, printed or fit-checked.

Source: `mic-enclosure.scad` (OpenSCAD 2021.01 or later). Board and sensor sizes are nominal: measure yours and edit the source before printing.

| File | Size X × Y × Z (mm) | Solid volume, before (cm³) | Revision 3 (cm³) | Saved |
|---|---|---|---|---|
| `stl/box.stl` | 120 × 75 × 36.5 | 62.8 | 59.0 | 6% |
| `stl/lid.stl` | 126 × 81 × 4.5 | 24.8 | 27.5 | -11% (heavier, see below) |
| `stl/grille.stl` | 52 × 52 × 113 | 80.5 | 46.5 | 42% |
| `stl/bracket.stl` | 120 × 30 × 60 | 41.1 | 31.5 | 23% |
| **All** | | 209.2 | 164.5 | 21% |

**Revision 3 (2026-12-18):** the box gets rounded corners, a 0.6 mm bed chamfer, filleted Pi standoffs and lid-insert bosses that stop 12 mm below the rim and blend into the corners instead of running to the floor. The grille keeps its 26 mm mic seats at the bottom and top, but between them the bore opens to 34 mm (3 mm wall), so the louvres now break through to the microphone (before, they were blind pockets that stopped 3 mm short of the bore). The bracket has two pointed windows in the upright (they print without bridging), two slots in the shelf and end gussets. The lid is now a shallow cap drawn top face down, the way it prints, with a 2 mm rain skirt round the box (0.25 mm clearance): the old rain lip was a ring that touched the plate only along one edge and could not print, and fixing it costs 2.7 cm³. Every hole, cut-out, standoff, insert position and the mic seats are unchanged (checked by `parts_check.json` with `tools/parts_check/parts_check.py` from the website repo). Volumes are solid volumes; actual filament depends on infill.

3D view: https://oasisagritech.org/designs/chicken/

Licence: CERN-OHL-P-2.0 (hardware).
