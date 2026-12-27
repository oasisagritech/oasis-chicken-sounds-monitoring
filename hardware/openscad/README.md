# Poultry sound monitor: 3D-printable parts

Electronics box, lid, louvred microphone grille and wall bracket.

**Status:** CAD available: drafted in OpenSCAD and rendered to STL. Not sliced, printed or fit-checked.

Source: `mic-enclosure.scad` (OpenSCAD 2021.01 or later). Board and sensor sizes are nominal: measure yours and edit the source before printing.

| File | Size X × Y × Z (mm) | Solid volume, before (cm³) | Revision 3 (cm³) | Saved |
|---|---|---|---|---|
| `stl/box.stl` | 130 × 75 × 36.5 | 62.8 | 62.5 | see fix note |
| `stl/lid.stl` | 136 × 81 × 4.5 | 24.8 | 29.6 | see fix note |
| `stl/grille.stl` | 52 × 52 × 113 | 80.5 | 45.3 | see fix note |
| `stl/bracket.stl` | 130 × 30 × 60 | 41.1 | 35.0 | see fix note |
| **All** | | 209.2 | 172.3 | see fix note |

**Revision 3 (2026-12-18):** the box gets rounded corners, a 0.6 mm bed chamfer, filleted Pi standoffs and lid-insert bosses that stop 12 mm below the rim and blend into the corners instead of running to the floor. The grille keeps its 26 mm mic seats at the bottom and top, but between them the bore opens to 34 mm (3 mm wall), so the louvres now break through to the microphone (before, they were blind pockets that stopped 3 mm short of the bore). The bracket has two pointed windows in the upright (they print without bridging), two slots in the shelf and end gussets. The lid is now a shallow cap drawn top face down, the way it prints, with a 2 mm rain skirt round the box (0.25 mm clearance): the old rain lip was a ring that touched the plate only along one edge and could not print, and fixing it costs 2.7 cm³. Every hole, cut-out, standoff, insert position and the mic seats are unchanged (checked by `parts_check.json` with `tools/parts_check/parts_check.py` from the website repo). Volumes are solid volumes; actual filament depends on infill.

## Printing

- Stage 1, bench and demo: PLA+, indoors only. It softens at about 55–60 °C: never outdoors or in a barn, and never left in a parked vehicle or closed trunk in a warm climate.
- Stage 2, field trial, once the geometry is settled: ASA for sun and barns, or PETG for shade. Set `material_profile` to `ASA_FIELD` or `PETG_FIELD` and export again; the STL files are `PLA_BENCH`.
- Guide: https://oasisagritech.org/designs/print-guide/

3D view: https://oasisagritech.org/designs/chicken/

Licence: CERN-OHL-P-2.0 (hardware).

**Fix (2026-12-22):** the microphone could not be put into its tube, because the collar closed the top to a 12 mm hole; the collar is now open to the 26 mm bore. The collar also stuck out 9.5 mm past the box, so the box, lid and bracket are 10 mm longer, and the box floor now has four pilot holes for the collar screws. Checked in CAD only.
