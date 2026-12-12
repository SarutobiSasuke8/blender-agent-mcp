# Finish and package a static prop

Call `blender_prepare` on a successful model from this session. It writes one new revision and keeps the original files intact. Create a fresh parent after restarting the server. Use the same parent to compare different finishes.

## First run

1. Call `blender_revise` with `{"asset":"flask","finish":"crimson","flare_pct":5}`.
2. Read the resulting `engine.materials` names. Insert the returned revision ID into this request to `blender_prepare`.

```json
{
  "revision": "pass-Ab1234",
  "collision": "convex",
  "resolution": 512,
  "layers": [
    {"material":"M_Flask_Gold","finish":"antique_brass","strength":0.8,"wear":0.5}
  ]
}
```

3. With CAPTURE=1 open the offline `scene.html` in the revision directory for paired views. Use `blender_view` with the new revision and `daylight`, `candle`, `moonlight` or `lowest` when CAPTURE=1. Use `blender_review` to compare costs. Check the lowest detail preview for lost trim. The 3 lighting rigs are controlled tests. Check the scene again under the lights in your own game.
4. Import `model.glb` in your engine, or copy `prop.scn` into a compatible Godot project. The Godot scene includes the collider and distance levels. The GLB retains the full mesh.

## Material control

Omit layers for a byte-identical GLB. Otherwise choose up to 4 distinct material names. Each receives tiled colour, metallic-roughness and tangent-space normal maps at 512 or 1024 px. Use `burnished_steel`, `blued_steel`, `antique_brass`, `walnut` or `oxblood_leather`. Strength blends the material from 0.05 to 1. Wear varies the procedural surface from 0 to 1. Wear follows the existing UVs, so overlapping islands repeat, tiny islands may lose detail and the effect does not infer actual contact or edge damage.

The builder appends new texture data and preserves the original geometry buffers. Existing embedded images remain in the GLB and can increase its size. Exports must stay within 32 MiB. The new `model.blend` contains the imported mesh with its packed materials. Use the parent Blender file for separate editable parts. Prepared models cannot be used as preparation inputs.

## Reference comparisons

Optionally supply `reference` and `side_reference` from the approved [reference catalogue](DESIGN.md). Use isolated, straight-on front and right views with consistent orientation. Side requires a distinct front. The report compares projected silhouette overlap and average occupied width across 8 bands, numbered upwards from the base. Positive deltas mean the export fills more width than the reference, as a percentage of model height. A base or stand affects the result. Inspect the worst band before adjusting the source. These measurements do not reconstruct an arbitrary photograph.

## What gets tested

The full GLB goes through runtime and editor loading. The checks compare triangle and surface counts, UV presence, bounds, sockets, emission, untouched materials and texture sizes. The tool then creates a static body with a box (default) or convex hull. Both cover recesses. Check that the collision proxy suits the room and does not obstruct a walkable opening.

Godot proposes simpler indices per surface. Each connected piece retains its original faces when a proposal drops it, keeps less than 29% of its indices, changes its surface area by more than 5.5%, or shifts either bounds corner by more than 3.5% of its diagonal (0.5 mm minimum tolerance). If a discarded vertex is too far from the simplified surface, the original piece stays. The tolerance is 2.5% of its diagonal, clamped to 1.6–4 mm. Expensive comparisons also retain the original. A level must save over 6% against the previous surface level. Some props retain full detail.

A second Godot process opens the packed scene without access to adjacent models in its project. It checks materials, map sizes, base triangles, LOD counts, markers, bounds and a physics ray through the collider. The lowest view forces each surface's smallest saved level. The actual engine selects levels using screen coverage. Counts alone cannot predict performance.

Run `node test/prepare.mjs` after the [Windows setup](../README.md) to exercise the sample through MCP, Blender and Godot. Tested on Godot 4.7.2. Prefer the standard GLB for interchange across engine versions.
