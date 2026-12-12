# Tool contract

An agent should be able to revise one part, retain an artist's existing details and inspect the game export without rebuilding the whole asset.

| Tool | Access | Contract |
| --- | --- | --- |
| blender_brief | Read | No arguments. Lists approved parts, views, remaining runs and session IDs. |
| blender_revise | Writes to a fresh directory | Asset flask or lantern. Finish original, jade, crimson or indigo. Integer flare_pct from 0 to 10. Deforms the body shoulder or crown within a fixed band. Returns a studio image and a technical report. |
| blender_view | Read | A known successful pass ID and an available view. Returns the image and the report. |
| blender_study | Writes to a fresh directory | Also requires BLENDER_LIBRARY. See [the catalogue and review workflow](STUDY.md). |
| blender_design | New directory | Generate one of four static prop families. See [design options](DESIGN.md). |
| blender_recipe | New directory | Build one approved study by ID. Requires BLENDER_RECIPES and the library. |
| blender_refine | Up to 2 new directories | Adjust a generated prop against gameplay luma. Requires CAPTURE=1. |
| blender_lineup | New directory | Check GLB hashes and render 2 to 4 session revisions in Godot. Requires CAPTURE=1. |
| blender_prepare | New directory | Finish selected materials, check reference widths and test the [standalone Godot scene](PREPARE.md). |
| blender_review | Read in a writable session | Check budgets and signed changes across 1 to 4 successful revisions. Optionally request a shared view. |

## Safety and verification

Local stdio only. Use a private, trusted checkout. The operator supplies executable paths. The caller cannot supply a script, path or executable. ALLOW_WRITES=1 opts into Blender and Godot process execution, exports and preview files. Write mode requires an existing absolute BLENDER_OUTPUT directory. Use a private, dedicated folder and keep other processes from modifying it. No user project is opened. Each source is verified against a pinned digest before use. One build runs at a time, at most eight attempts per server session. Preparation in Blender has a 240 second timeout. Other public engine processes have a 90 second timeout. No automatic replay. Standard error carries a content-free outcome for revision requests handled by the tool.

For the two bundled fixtures, use blender_revise. Blender saves and reopens the copy with scripts disabled. The comparison covers mesh coordinates, polygon indices, material slot assignments and direct Principled values (base colour, metallic, roughness, emission colour and strength, alpha, IOR, coat and transmission weights), UV coordinates, world transforms, the artist_mark property and named empties. Floating point values are rounded to six places. The test does not fingerprint every node graph, animation, normal, custom attribute or file reference. It checks which parts changed, not every possible alteration inside an authorised part.

A disposable merged copy is exported. Godot loads it at runtime, checks mesh count, material surfaces, triangles, UV presence, base, height and named sockets. Blender checks for degenerate faces and non-manifold edges. The trial budget is 5,500 triangles and six surfaces. These thresholds apply to these props only. The fixtures use runtime loading only. The optional preparation step adds collision and LODs to a separate Godot scene. No UV-overlap test, rigging or gameplay integration is included.

For catalogue studies, a SHA-256 digest covers the original mesh positions, world transform, material names and polygon assignments, polygon indices, smooth flags, UVs and corner normals after rounding to six decimal places. Direct shader input values are compared across save and reopen. Only copies are joined for export. The original, edits and review outputs remain separate. Changed materials can affect several regions on a single mesh.

Godot runs a runtime load plus a separate headless editor import and scene load in an empty project containing only the generated GLB, project settings and inspection script. Both paths check triangle and surface budgets, one mesh, UV presence, bounds within 2 mm, material names, linear base colour, emission, metallic and roughness within 0.015. Screenshots come from the runtime path. The validator assumes opaque inputs. For painted materials it checks white factors and all 3 texture dimensions. It cannot verify the individual texels or judge the appearance.

Never run with untrusted executables, editable scripts or a shared output directory. Background processes have the user's privileges. This is not an OS sandbox.
