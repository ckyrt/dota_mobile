# Warcraft III / DotA Data Study

Local Warcraft III install:

```text
E:\software\WarcraftIII1.26a\WarcraftIII 1.26a
```

Observed DotA maps:

```text
Maps\Download\DotA v6.74c.w3x
Maps\Download\DotA v6.75b.w3x
Maps\Download\DotA v6.76.w3x
Maps\Download\DotA v6.76b.w3x
Maps\Download\DotA v6.76c.w3x
Maps\Download\DotA v6.77.w3x
```

Local copied maps:

```text
raw\maps\DotA v6.74c.w3x
raw\maps\DotA v6.75b.w3x
raw\maps\DotA v6.76.w3x
raw\maps\DotA v6.76b.w3x
raw\maps\DotA v6.76c.w3x
raw\maps\DotA v6.77.w3x
```

Local copied Warcraft III resource archives:

```text
raw\mpq\war3.mpq
raw\mpq\War3x.mpq
raw\mpq\War3Patch.mpq
raw\mpq\War3xlocal.mpq
```

Current baseline:

```text
Primary map for study: DotA v6.77.w3x
Expected hero count: 110
Archive format: MPQ
```

Version reasoning:

```text
6.75 added Arc Warden and Winter Wyvern.
6.77 is after 6.75, so both are present.
6.78 added Oracle and Earth Spirit.
6.77 is before 6.78, so Oracle and Earth Spirit are not present.
Final classic DotA Allstars later reached 112 pre-Dota-2-exclusive heroes.
Therefore DotA v6.77 should have 110 playable heroes.
```

Data extraction targets:

```text
war3map.w3u  custom unit data
war3map.w3a  custom ability data
war3map.w3t  custom item data
war3map.w3q  custom upgrade data
war3map.j    JASS script logic
war3map.wts  localized trigger strings
war3map.doo  placed doodads
war3mapUnits.doo placed units
```

Model and animation targets:

```text
*.mdx / *.mdl  model, skeleton, animation, particles
*.blp          textures
```

Next useful tool:

```text
MPQ editor/extractor, then MDX/MDL viewer such as Retera Model Studio.
```

Custom model replacement notes:

```text
Warcraft III units reference model paths in object data.
To replace a hero model, import a custom .mdx plus its .blp textures into the map.
Then change that hero unit's model path to the imported .mdx path.
The imported texture paths must match the paths referenced by the model material data.
```

Start here:

```text
STRUCTURE.md
raw\MANIFEST.md
notes\model_replacement.md
```

Extracted starter model samples:

```text
models\original\Units\Human\Rifleman\Rifleman.mdx
models\original\Units\Human\Footman\Footman.mdx
models\original\Units\Orc\Grunt\Grunt.mdx
```

Extracted 20 hero model study set:

```text
models\original\heroes_20
```

Standalone per-hero folders:

```text
models\original\heroes_20_by_hero
```

This folder currently contains:

```text
20 .mdx model files
64 .blp texture files
280 animation sequences parsed from the .mdx files
```

The per-hero folder set currently contains:

```text
20 hero folders
20 .mdx model files
84 copied .blp texture files
20 hero.json metadata files
0 missing texture references
```

Animation sequence index:

```text
exports\heroes_20_animation_sequences.json
```

Extraction helper:

```text
tools\MpqExtract\MpqExtract.csproj
```
