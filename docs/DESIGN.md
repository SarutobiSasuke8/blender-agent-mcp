# Design and review a prop

In a writable session call `blender_brief` first. Choose a style and call `blender_design` with the following example.

```json
{"style":"tide","scale":1,"bake":true}
```

This creates one original static chest. The built-in finishes are tide, ember, grove and festival. Scale ranges from 0.4 to 2. At 1 the width including handles is about 1.65 m. Check the returned report for the measured dimensions. The budget is 3,500 triangles and 5 surfaces. The model has no rig, collision or lid animation.

Open `parts.blend` for 70 separate objects, `model.blend` for the joined base model and `textured.blend` for the packed texture version. Export uses `model.glb`. Setting bake to false skips painting and the packed file. The report compares a runtime load with an isolated Godot editor import. Failed checks can leave intermediate files. Only use revisions with passed set to true.

Use `blender_view` with the revision and view from the report. With CAPTURE=1 check distance (160 px), godot, studio and 8 angles. Ask a person which one best fits the game. The [offline comparison](STUDY.md) requires matching geometry, camera and source within each group.

## Collections

Choose a family with `blender_design`. Every generated design has a budget of 5 surfaces. The first example above defaults to voyager.

| Family | Asset | Triangle limit |
| --- | --- | ---: |
| voyager | Travel chest | 3,500 |
| stall | Canopied market stall | 4,800 |
| cart | Loaded handcart | 4,200 |
| beacon | Standing lantern | 3,500 |

```json
{"family":"cart","style":"festival","resolution":1024,"wear":0.65}
```

With baking enabled choose a 512 or 1,024 px atlas. Wear ranges from 0 to 1. It uses distance to convex edges and baked occlusion to vary albedo and roughness. The default is a clean 512 px finish. Cloth and metal take different finishes. Use `parts.blend` for the individual objects. There are no moving parts in the game exports.

With CAPTURE=1 call `blender_lineup` with a revisions array containing 2 to 4 distinct passing model IDs from this session. It checks each GLB digest and places copies on a metre grid, centred and grounded individually without rescaling. This consumes one build. The lineup and dusk views, the report and a self-contained `collection.html` are written into the returned revision folder. Use the HTML to inspect the group or select a model, switch distance and step through angles. The fixture revisions have fewer views. Use [the blind comparison](STUDY.md) to compare finishes of the same mesh without labels.

## Reference and revision

An operator may set BLENDER_REFERENCES to an absolute path to a JSON array. Each entry has an id and the lowercase sha256 of a trusted PNG beside the catalogue, named after the id. Use 32 to 2,048 px per side and at most 8 MiB. Keep isolated orthographic front and optionally right views on a solid or transparent background. The foreground height divided by width must be between 0.16 and 7. Supply sRGB bytes. A shadow or a cropped edge can distort the mask.

```json
{"style":"ember","reference":"sample","rounds":2,"sample_colour":true}
```

The generator projects the mesh onto front and right planes. It centres each silhouette horizontally, grounds it and compares the masks on a 192 px square. A front reference guides height. A separate side_reference also guides depth. Zero rounds scores the baseline. Round 1 tests aspect ratios. Round 2 searches nearby proportions. Each axis is limited to 0.72 through 1.36 times its original size. The highest mean intersection over union wins among candidates that preserve or improve both baseline scores. A front-only run keeps depth fixed. This is global scaling. It cannot change proportions of individual features. Changes to scale can distort round parts. Check them manually. On request, sample_colour uses a common chromatic swatch from the front for the boards.

```json
{"family":"stall","style":"festival","reference":"awning-front","side_reference":"awning-side"}
```

To reproduce the test reference pair, run test/awning.py with background Blender from a fresh private directory and point BLENDER_REFERENCES at the resulting awning.json. The reference is a separate, deliberately simple blockout. Version 1.0 used a different raster size and normalisation. Compare scores only within the same test.

With capture enabled call `blender_refine` in the same session, replacing the example revision with the returned ID.

```json
{"revision":"pass-Abc123","target_luma":0.51,"attempts":1}
```

The default target is the reference foreground mean or 0.43, clamped to 0.2 through 0.75. The tool adjusts non-emissive finishes and measures each new render. The score is absolute display luma error plus the fraction of white pixels. Lower wins, including the original if appropriate. It stops early within 0.008. Inspect history for failed trials. A refinement can use up to 2 of the 8 builds per server process. A client timeout of 420 seconds allows for long renders. Restarting clears available IDs and keeps files on disk. Manage retention in the private output directory.

## Operator settings

Set optional catalogues before launching the server. They use absolute paths to UTF-8 JSON arrays of up to 32 entries each. Keep them separate from the output directory. Restart after any change.

* BLENDER_STYLES adds distinct IDs with boards, frame, trim, enamel and jewel as 6-digit sRGB hex colours including the leading #.
* BLENDER_RECIPES holds entries with id and spec. The spec is a complete [blender_study request](STUDY.md) for a pinned BLENDER_LIBRARY asset. Call `blender_recipe` with just its id.
* A finish can specify texture as timber, lacquer, cloth, brass or stone. The export copy gets a new UV atlas. Cycles bakes ambient occlusion, which shades the albedo. The separate ORM file holds occlusion, roughness and metallic in RGB. The shader uses the green and blue channels for roughness and metallic. Inspect seams and hidden parts. A check for collapsed UV triangles cannot prove the atlas is free of overlaps.

## Test an installation

Run the README setup from a development checkout. The client in test/release.mjs needs development dependencies. With no arguments it generates a baked Tide chest. To test a separate installation, supply its absolute src/stdio.mjs path as the first argument and optionally a JSON array file as the second. Each entry has tool and args. A refine entry uses the previous successful generated revision. Use a target far enough away to exercise a second render. The client checks the selected score, imported counts and image bytes.
