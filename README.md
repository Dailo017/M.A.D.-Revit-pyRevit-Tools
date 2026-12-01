# M.A.D – Revit pyRevit Tools

A [pyRevit](https://github.com/pyrevitlabs/pyRevit) extension that adds a **M.A.D tools** tab to the Revit ribbon with tools for general modelling, MEP and structure.

---

## Installation

### Option 1 – pyRevit CLI (recommended)

```bash
pyrevit extend ui MAD https://github.com/Dailo017/M.A.D-Revit-pyRevit-Tools.git
```

Then click **pyRevit ▸ Reload** (or restart Revit).

### Option 2 – Manual

1. Clone or download this repository into a folder named **`MAD.extension`**
   (the `.extension` suffix is required for pyRevit to recognize it).
2. In Revit, go to **pyRevit ▸ Settings ▸ Custom Extension Directories** and add the
   **parent** folder of `MAD.extension`.
3. Click **Save Settings and Reload**.

### Requirements

- Autodesk Revit
- [pyRevit](https://github.com/pyrevitlabs/pyRevit/releases) (includes IronPython and `rpw`, used by some tools)

---

## Tools

### GEN – General

| Tool | Description |
|------|-------------|
| **Delete Duplicates** | Deletes the duplicated elements, keeping **one** element of each set: those reported in the Revit warnings (*identical instances in the same place*), plus walls, ducts, pipes, conduits and cable trays that are identical but not in that warning (Revit only says *walls overlap* for identical walls): same type, same axis (also drawn reversed; a straight and an arc wall with the same ends are different), same size, same system, same phase and design option. The element kept is a tagged one first (several tagged: one at random, preferring one that hosts doors / windows / families or is connected to the MEP network), otherwise the one that hosts doors / windows / families (also in curtain walls) or is connected to the MEP network, otherwise the oldest one. **MEP networks**: when a whole network was copied in place, the elements kept can come from both copies; each one is connected again to the neighbours of the deleted copy, so the network is not cut. **Groups**: duplicates inside a model group are removed from the group type, so every instance is fixed without moving; a copy outside a group of a group member is deleted. Groups with attached detail groups and duplicates spread over different groups are left untouched and reported. One Undo. |
| **Reference Level** | Changes the reference level of the selected elements **without moving them** (the offset is recalculated): pipes, ducts, cable trays, conduits, fittings, equipment, lighting fixtures, electrical/data devices, generic models, doors, windows, walls, shafts, floors, foundations, columns, beams (also horizontal ones drawn on their level), ceilings, roofs, stairs and model groups. Elements are processed in blocks with a single regeneration each. After the change, each element, what it hosts and what it is connected to are compared with the original: misaligned MEP joints may be re-aligned by Revit (up to 5 mm); anything that would move more, or that gives a Revit error (disconnection, line too short…), is left untouched. Curtain panels, wall foundations and wall-hosted families take their host's level and follow it. Beams drawn on their own level (work plane) are changed only if Revit keeps their end joins; otherwise they are left untouched. The elements that could not be changed stay selected. One Undo. |
| **Room Tags From Link** | Places a room tag on every room of a linked model, in every floor plan view of the project. |
| **UPPER / Lowercase** | Renames the families and/or types of the project to UPPERCASE or lowercase. |
| **Why Not Here?** ⚠️ *Not my work – by Dimitris Koumantakis* | Pick one host-model element and a target graphical view: a modeless window reports why the element is not visible there, grouped into confirmed blockers, possible issues and passed checks (individual hide, category visibility, filters, view range, crop region, phase, discipline…). Offers safe, reversible fixes with undo for scoped view settings only. **This tool is entirely written by [Dimitris Koumantakis](#credits) and is included here as-is, copied without changes.** |

### MEP

| Tool | Description |
|------|-------------|
| **Clear Height MEP** | Calculates the free space between pipes, ducts and cable trays and the floor below them (floors of a linked model). A ray is cast down from the start, middle and end of each element; the shortest distance is stored in the chosen parameter. |
| **Copy Room Name** | Copies the name of the room (from a linked model) containing each plumbing fixture, plumbing equipment and pipe accessory into the chosen parameter. Uses a 15 cm tolerance to the room boundary; otherwise writes `Outside Room`. |
| **Host Parameter** | Copies a parameter value from each duct / pipe to its insulation and lining (same parameter name on both). |
| **MEP Network** | Creates networks of ducts and / or pipes from the layers of a DWG (linked or imported), on the level of the active plan: pick the DWG, then for each layer a duct type, a pipe type or nothing, plus the system type, the height (middle elevation from the level) and the dimensions. Layers with the same type, system, height and size make one network, so a duct drawn on several layers gets connected. Ducts drawn with several parallel lines (edges, edges + axis) are reduced to their center line and their width / Ø is read from the DWG (inner contour, rounded to the closest size of the type); single lines use the size of the form. A wide duct is recognised even when one edge runs on past a reduction or is cut by a branch. Closed boxes (grilles, risers, equipment), flanges and end caps are ignored. **Elbows drawn with arcs** (inner + outer edge, with or without the axis) are followed: the ducts in front of both ends of the elbow are extended to its corner, so S bends, offsets with 45° pieces and short collars become ducts with elbows; arcs whose ducts are on a layer of another network are ignored. The other ends are extended / trimmed so that the network connects (elbow = 2, tee = 3, cross = 4): a duct drawn past a branch makes a tee, the main of a tee stays continuous, and reductions are added where the width changes (also eccentric ones, with one flat side). Placeholders are connected and converted into real ducts / pipes; fittings Revit cannot make are left open and reported per layer. The system types used are set to *Performance* (no network calculation). Progress bar with cancel (layers already finished are kept). One Undo. |
| **Pipe Orientation** | Classifies each pipe as vertical, horizontal or sloped and writes the result in the chosen parameter. |
| **TagHVAC** | Tags every vertical pipe and duct in the active 2D view (10° tolerance), grouped by system type, with a tag type (`Family : Type`) chosen per system in a scrollable, resizable form that remembers the last choice. Segments seen on the same vertical (e.g. a riser split per floor) get a single tag. Tags have a leader and are laid out in aligned columns per zone, with leaders that do not cross; columns avoid MEP networks (pipes, ducts, cable trays, conduits, using their real path), existing tags and the tagged elements, moving at most 25 mm on paper. Distances are in paper mm, so the result is the same at any scale. Already-tagged verticals can be skipped. All tags are created in a single transaction (one Undo). |
| **TagPLBG** | Same vertical detection and form as TagHVAC (each system can also be set to *No tag*), but tags are placed centered on the element's midpoint, without a leader. Same-system elements on the same vertical get a single tag. The visible part of each tag type (arrow, symbols, text) is read from the tag family, and each new tag is rotated around its point (0°, +7°, −7°, +14°…) until it does not cross any other tag, new or existing, never leaving text upside down. |

### STR – Structure

| Tool | Description |
|------|-------------|
| **Attach Walls** | Allows the join at both ends of the selected walls. |
| **Detach Walls** | Disallows the join at both ends of the selected walls. |
| **Clear Height** | Calculates the free space between each beam and the floor below it and writes it in the chosen parameter. |
| **RSV NGF** | Calculates the NGF elevation of the bottom of the selected reservations: `level elevation + offset − (RSV_H or RSV_D) / 2`. |
| **Select Thick Walls** | Selects every wall in the project thicker than 35 cm. |
| **Split Walls** | Splits each selected wall into one independent wall per layer thicker than 5 cm (plaster, membranes... are ignored), creating (or reusing) a wall type per layer named `<Material> (<width>cm)`, placed exactly at the layer position, measured on the real faces of the wall, whatever its location line (straight or curved walls). **No wall moves**: the real footprint of every wall (the split ones and the walls next to them) is measured before splitting; while splitting, the joins of the layer walls and of the walls joined to them (T, L) are released so they are not dragged, and they are joined again at the end, a wall that ended against a split wall being joined to the layer that has the face it ended against. Every wall end is then checked on its real geometry (again after Revit re-joins the walls): an end that cannot be joined without moving the wall is left unjoined, exactly where it was (reported). **Basic walls**: every layer becomes a copy of the wall that keeps all its doors, windows and wall openings, so deleting one of the new walls leaves the openings in the others; other hosted elements stay in the nearest layer. **Stacked walls**: each layer of each member becomes a new basic wall with the member's position, base/top constraints and height; it gets a copy of the doors/windows that cut that member in the original (type, parameters, sill, orientation) plus a uniform rectangular opening through the whole wall with the largest size the opening had in that layer. **Corners**: when two split walls meet in an L, each layer wraps around the corner with the matching layer of the other wall (structure with structure, then outer / inner layers in order); in a T, the layers stop at the face of the other wall. Only structural layers keep the *Structural* flag. Multi-selection safe (one transaction per wall, errors reported per wall). |
| **Sync Doors Windows** | Synchronizes the doors and windows of a linked ARC model into the active STR model using **one door family and one window family** of the active model: creates (or reuses) a type for each width × height found (nominal or rough-opening dimensions), places each element in the matching wall (same position, bottom elevation and facing/hand orientation), updates previously synced elements and deletes those whose source no longer exists. STR doors/windows overlapping an ARC opening are replaced; decorative ARC openings that do not cut through their wall are ignored. Synced elements are tracked with Extensible Storage (*Comments* stays free; v1.0 elements are migrated automatically). |
| **Walls From Lines** | Creates walls from pairs of parallel model lines (e.g. both faces of a wall in a CAD plan): finds the pairs, draws a center line and creates a wall of the chosen type on it. |
| **Walls From DWG** | Creates walls, doors and windows from the layers of a DWG (linked or imported): pick the DWG, the wall type, the height and the width of single lines, the door / window families with their height (and the sill of the windows), then the role of each layer (walls / doors / windows, guessed from the layer name). Where both faces of a wall stop and a door / window is drawn in the gap, the wall goes on through the opening and a door / window is placed with the width of the gap (missing sizes get a new `<width> x <height>` type); a gap with a door and a side window / fixed panel is split using the door arcs; doors are flipped to swing like the arc of the DWG. A door / window must be drawn from jamb to jamb: gaps with nothing drawn, or with lines at one end only (passages), stay open, and gaps under 25 cm are joints (the wall goes on, nothing is placed). Two parallel lines closer than the max width are the faces of a wall: the wall goes on their center line with the width measured in the DWG (rounded to 5 mm). Walls drawn with all their layers (several parallel lines) are read as one wall with their whole width, and a wall drawn on two layers is created once. Short thick blocks that touch no wall (columns / piers) are skipped. A line without a partner is the center line of a wall with the chosen width. Missing widths get a new type duplicated from the chosen one (`<type> (<width>cm)`). Ends are moved to the center line of the wall they run into (extended at a T, trimmed at an L corner) so Revit joins them (L, T, cross); at a T junction the main wall stays continuous. Progress bar with cancel (walls already finished are kept). One Undo. |

> Each button's tooltip in Revit shows the full description, how-to steps and changelog.

### Parameters

Several tools write their result into a parameter you type in a form
(Clear Height, Clear Height MEP, Copy Room Name, Pipe Orientation, RSV NGF).
That parameter must already exist as an **instance project parameter** of the right type
(text or length) on the target categories — the tool will warn you if it doesn't.

---

## Repository structure

```
MAD.extension/
├── README.md
├── LICENSE
└── M.A.D tools.tab/
    ├── GEN.panel/
    ├── MEP.panel/
    └── STR.panel/
        └── <Tool>.pushbutton/
            ├── script.py
            └── icon.png
```

---

## Credits

- **Dailo Lorenzo Perez** – author of most tools.
- **Split Walls** – adapted from Mohamed Mostafa Bedair, Joven Mark Gumana and Erik Frits.
- **Walls From Lines** – adapted from Aaron Rumple.
- **Why Not Here?** – **not my work.** This tool is entirely authored by **Dimitris Koumantakis**
  and is copied into this extension without modification. All credit for its design and code
  belongs to him; I am only redistributing it alongside the M.A.D tools.

## License

[MIT](LICENSE) © 2026 Dailo017 — applies to the tools authored by me.
**Why Not Here?** is the work of Dimitris Koumantakis and is not covered by my authorship claim.
