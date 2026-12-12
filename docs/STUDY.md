# Study a trusted flat-colour prop

The `blender_study` tool works with a local catalogue of approved Blender files. It is designed for static, joined, untextured props. Give an agent a brief and ask it to measure the original, explain the proposed changes, then compare the result in Godot.

## Set up the catalogue

Use copies in a private directory outside the checkout. Choose a simple filename without spaces, one mesh at identity transform with UVs, no modifiers, animation, shape keys or external libraries. Each material must use a direct Principled BSDF and Material Output pair with no linked shader inputs. Reserve the name `Accent` for the supplied brass. Use trusted files only. Disabling script execution is only one precaution.

Example in PowerShell, assuming a copy named Gate.blend with an object named Gate and a material named Roof. Set the triangle and surface limits for your own project. Use a fresh catalogue filename.

```powershell
$dir = 'C:\Art\Study'
$env:BLENDER_LIBRARY = Join-Path $dir 'catalog.json'
$env:BLENDER_OUTPUT = (New-Item -ItemType Directory -Force -Path 'C:\Art\PrivateOutput').FullName
$rows = @(@{
  id='gate'
  file='Gate.blend'
  object='Gate'
  sha256=(Get-FileHash (Join-Path $dir 'Gate.blend')).Hash.ToLowerInvariant()
  slots=@('Roof')
  triangles=2200
  surfaces=6
})
$json = ConvertTo-Json -InputObject $rows -Depth 4
[IO.File]::WriteAllText($env:BLENDER_LIBRARY, $json, [Text.UTF8Encoding]::new($false))
```

Set the executable paths and CAPTURE as in the README. For stdio clients add ALLOW_WRITES=1. Use a tool timeout of 390 seconds to allow for cold starts. The catalogue allows 32 unique aliases, 16 approved materials per entry and 16 MiB per file. Recheck the file and update its hash deliberately after source edits. Restart the server to reload the catalogue. Never give the model permission to edit the catalogue or code.

## Check attachment and control triangle count

The study tests surface intersections after reopening the editable copy. An added part can touch another addition that connects to the source. A group of additions with no such path is rejected before rendering or GLB export. Use the zero-based indices in `contact.detached_details` to correct the request. Rejected passes have no image and are unavailable to blender_view.

Set `require_connected` to true for a prop where the whole assembly must form one group. Leave it off to inspect a loose original or preserve intentionally separate pieces. The report lists the number of groups before and after the edit. Island indices refer to `original.islands.largest` and detail indices refer to the request. Above 64 source islands only the added parts are checked against the combined source. In that case strict mode fails with `too_many_islands`.

The test looks for triangle surface intersections. A small gap, a fully enclosed piece or an exactly coplanar join can appear separate. A single intersection can connect two parts without producing a good-looking join. Inspect the result. Meshes stay independently editable.

For a lighter version, set `segments` to 8 or 12 on rings, discs, bands or pins. The default is 16. Keep the same camera and compare the results at gameplay size and close up.

## Shape a curved profile

The added `roof`, `beam` and `cord` shapes run along local X. Each is a closed mesh with editable vertices. Size is span, centre depth and centre height in metres. The centre is the midpoint of the middle cross-section. Check contact against the measured source before reusing a design.

| Field | Effect |
| --- | --- |
| rise | Signed endpoint elevation relative to the centre, at most half the span in either direction. Default 0. Positive raises both ends. |
| taper | Endpoint depth and height multiplier, 0.5 to 1.5. Default 1. |
| ridge | Roof only. Flat top width as a fraction of roof depth, 0.05 to 0.65. Default 0.09. |
| segments | 8, 12 or 16 intervals along X. Defaults to 12 for sweeps. |
| bevel | Box only. Chamfer width in metres from 0.0001 to 0.1 and at most 40% of the smallest dimension. Omit for sharp edges. |

Example detail for a roof. Adjust the placement and material for the target mesh.

```json
{"shape":"roof","material":"Roof","center":[0,0,3.055],"size":[3.59,0.998,0.252],"rise":0.218,"taper":0.86,"ridge":0.55,"segments":12}
```

The cord uses a parabolic curve with a hexagonal section. Roof and beam use a gentler centre and steeper ends. The profile keeps sharp corners and smooths along the sweep. Bevelled boxes use face-area weighted normals, checked for presence after reopening. Extra geometry costs triangles. A 12-segment roof costs 204 triangles, a beam 100 and a cord 152. A bevelled box costs 44 compared with 12 for a plain one.

## Make a comparison

1. Call `blender_brief` and choose a library ID. Call `blender_study` with just `{"asset":"gate"}`. Read `original.islands.largest` for disconnected mesh regions, material names and bounds. A connected mesh can contain multiple materials. The response includes up to 64 regions ordered by vertex count. RGB values in measurements are linear.
2. Submit the full design from the same original for each variant. Finishes affect all faces using that slot. Use six-digit sRGB hex, optional metallic and roughness from 0 to 1, and optional glow with colour and strength from 0 to 3. Only approved materials can change.
3. Add up to 64 independently editable details. Use metres, XYZ with Z up and front towards negative Y. Supply centre, full dimensions, material and optional rotation around Y in degrees. Front-facing profiles are disc, star, diamond and ring. Band and pin are vertical cylinders. Box is rectangular. All must stay within the original bounding box plus 10% of its longest side on each face.
4. Use `blender_view` with the returned revision and each of `distance`, `godot` and `studio`. With CAPTURE=1, use the additional study angles from `blender_brief.studyViews`. The 8 directions are front, front_right, right, back_right, back, back_left, left and front_left. These are separate Godot renders at 45 degree intervals. Inspect joins, negative space, readability and lighting. These are isolated views with consistent framing per source. Test in the destination game before accepting an asset.

The batch client accepts an array of 1 to 8 requests and enables writes in its child process. Here is an example requests.json. Adjust the placement after measuring the original.

```json
[
  {"asset":"gate"},
  {"asset":"gate","finishes":[{"material":"Roof","color":"#142843"}]},
  {"asset":"gate","finishes":[{"material":"Roof","color":"#142843","roughness":0.32}],
   "details":[{"shape":"star","material":"Accent","center":[0,-0.196,2.596],"size":[0.193,0.055,0.235]}]}
]
```

```powershell
npm.cmd run study -- C:\Art\Study\requests.json
```

## Review locally

Set CAPTURE=1 when building. Enter the returned revision IDs in an array like this in comparisons.json. Each group needs 2 or 3 successful passes with the same source, geometry digest, camera and versions. Use trusted pass directories and a new filename for the report.

```json
[{"title":"Gate","brief":"Which silhouette is easier to read?",
  "options":[{"label":"Original","revision":"pass-123abc"},{"label":"Revision","revision":"pass-456def"}]}]
```

```powershell
npm.cmd run compare -- C:\Art\Study\comparisons.json C:\Art\Study\review.html
```

Open the HTML locally. Select **Rotate** and drag the slider or use the arrow buttons to turn all variants together. A group must use matching camera sets. Older three-view comparisons still work. The generator randomises each row once. The reviewer can choose a version or no preference, add feedback, then reveal all labels and save the decisions as JSON. Choices stay in memory until saved. The file embeds images and labels, so use it for informal review only. The saved JSON maps every choice back to the exact pass directory.

## Limits

Every successful study produces model.blend with editable additions, a merged model.glb, review.json, mesh.json and Godot evidence. The source copy stays private. A failed job may leave partial files. Use only passes with a successful report. The output path must be a private, existing directory. If omitted on the server it falls back to the checkout. The two fixture tools continue using the checkout. Keep private assets and reports outside Git.

The validator checks geometry, shader values and imports. It cannot judge the design, guarantee UV packing, measure performance or cover arbitrary artist data. Without baking, details have independent UVs and may overlap after merging. To unwrap the export and paint selected finishes, see [texture options](DESIGN.md). No live server configuration, game files or installed add-on is changed.
