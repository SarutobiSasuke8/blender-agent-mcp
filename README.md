# Blender Agent MCP

Revise a Blender game prop, export a GLB and check what Godot actually loads. Each run produces a new folder with editable Blender files, previews and a report. The server runs locally over MCP stdio.

<img src="docs/flask.png" alt="The crimson flask sample with the original blue stopper and brass crescent" width="360">

In this example, the agent changed the flask body while keeping the blue stopper and 5 other parts intact. The game mesh has 3,548 triangles. You can try the same change with the bundled sample.

## New in 1.3

Use [blender_prepare](docs/PREPARE.md) to finish chosen materials and build a standalone Godot scene. Compare the prop under daylight, warm light and moonlight. Inspect the smallest retained level of detail before placing the model. The static collider and mesh levels stay in the Godot scene, while the GLB retains the full geometry.

## Where it helps

- **Compare revisions.** Request the same view of up to 4 models. Check the change in dimensions, triangles and material surfaces against a budget. A cheaper mesh can still need more surfaces.
- **Revise a prop you already own.** Register a trusted, joined, flat-colour model and choose which material slots the agent can change. Add details and check that they touch the model.
- **Build a static prop.** Start with a chest, market stall, handcart or lantern. Fit the proportions against optional silhouette references, bake materials and compare Blender and Godot renders.
- **Review a set.** Place 2 to 4 exports on a metre grid and inspect their relative scale in daylight and at dusk.

The toolset is deliberately limited to static props and defined operations. It cannot sculpt arbitrary characters, edit your current Blender session or place objects in a game project. Visual approval stays with the artist.

## Install on Windows

Tested with Node 22.22.1, Blender 5.2.3 LTS and Godot 4.7.2. Install those applications first. Use an existing Node installation with npm and put Godot on your PATH, or supply its absolute executable path.

```powershell
git clone https://github.com/SarutobiSasuke8/blender-agent-mcp.git
Set-Location blender-agent-mcp
npm.cmd ci --ignore-scripts
$env:BLENDER_EXE = 'C:\Program Files\Blender Foundation\Blender 5.2\blender.exe'
$env:GODOT_EXE = (Get-Command godot.exe).Source
$env:BLENDER_OUTPUT = (New-Item -ItemType Directory -Force -Path "$env:LOCALAPPDATA\BlenderAgentMCP\Output").FullName
$env:CAPTURE = '1'
node --test test/design.test.mjs test/study.test.mjs test/review.test.mjs test/prepare.test.mjs
```

For a full test with real processes, run `npm.cmd run check` with these settings. It writes disposable sample revisions. Run `node test/release.mjs` to test a baked chest and verify every returned image. Set `CAPTURE` to `0` for headless Godot validation with Blender studio images only.

## Connect a client

Launch Node with the absolute path to `src/stdio.mjs`. Set the environment on the server in your MCP client. For a client that accepts JSON, adapt this example to your own paths. Allow 420 seconds for long renders.

```json
{
  "mcpServers": {
    "blender_agent": {
      "command": "node",
      "args": ["C:/Tools/blender-agent-mcp/src/stdio.mjs"],
      "env": {
        "BLENDER_EXE": "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe",
        "GODOT_EXE": "C:/Tools/Godot/godot.exe",
        "BLENDER_OUTPUT": "C:/Art/PrivateOutput",
        "ALLOW_WRITES": "1",
        "CAPTURE": "1"
      }
    }
  }
}
```

Create the private output directory before connecting. Without `ALLOW_WRITES=1`, only discovery and viewing are available. No Blender add-on, network listener or cloud account is required. Use only trusted executables and models. Keep outputs outside repos, asset catalogues and game projects. Disabling Blender scripts and limiting paths do not provide a sandbox for untrusted files.

## First comparison

1. Call `blender_brief` to see the available tools, families, styles and approved models.
2. Call `blender_revise` with `{"asset":"flask","finish":"original","flare_pct":0}` and then `{"asset":"flask","finish":"crimson","flare_pct":5}`.
3. Give `blender_review` the 2 returned IDs in order. Replace the illustrative IDs below.

```json
{
  "revisions": ["pass-Ab1234", "pass-Cd5678"],
  "view": "studio",
  "max_triangles": 4000,
  "max_surfaces": 6,
  "max_height_mm": 540
}
```

The first ID is the baseline. Each row lists signed changes and any overages. Check `within_budget` in the response. A successful review can report an over-budget model. You can also set `max_width_mm`, `max_depth_mm` and `require_editor`. The 2 starter fixtures use runtime checks only. Generated props and catalogue studies also go through editor import.

Review uses no build allowance. Each server session allows 8 build attempts, one at a time. Restarting clears the IDs and leaves the files in place. Look inside `BLENDER_OUTPUT/<revision>/` for `model.glb`, `review.json` and Blender sources. Keep only the revisions you need.

## Guides

- [Materials, proportional checks, collision and level of detail](docs/PREPARE.md)
- [Tools and validation limits](docs/PROJECT_BRIEF.md)
- [Design, references, materials and scene reviews](docs/DESIGN.md)
- [Bring your own static prop and compare variants](docs/STUDY.md)

The GitHub release includes the local server, original samples, scripts and tests. The package is marked private to prevent accidental npm publication. [MIT licence](LICENSE).
