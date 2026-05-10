# Study Directory Structure

```text
war3_dota_study/
  raw/
    maps/           original DotA .w3x maps copied from Warcraft III
    mpq/            original Warcraft III 1.26a MPQ archives
    platform_mpq/   reserved for 09 platform MPQ archives if needed later
  extracted/
    dota_6_77/      target output folder for unpacked DotA v6.77 data
  models/
    original/       exported original Warcraft III / DotA model files
    custom/         custom replacement model files
  exports/          parsed JSON, CSV, glTF, or analysis outputs
  scripts/          local extraction and conversion scripts
  tools/            MPQ/model tools, once added
  notes/            study notes
```

Recommended first extraction target:

```text
raw\maps\DotA v6.77.w3x
```

Recommended first model target after MPQ extraction:

```text
Units\Human\Rifleman\Rifleman.mdx
```

Extracted starter model samples:

```text
models\original\Units\Human\Rifleman\Rifleman.mdx
models\original\Units\Human\Rifleman\Rifleman.blp
models\original\Units\Human\Footman\Footman.mdx
models\original\Units\Orc\Grunt\Grunt.mdx
models\original\Units\Orc\Grunt\Grunt.blp
models\original\Textures\Dust3x.blp
models\original\Textures\Flame4.blp
models\original\Textures\Footman.blp
models\original\Textures\gutz.blp
models\original\Textures\Shockwave_Ice1.blp
```

Extracted 20 hero model study set:

```text
models\original\heroes_20
models\original\heroes_20_by_hero
exports\heroes_20_animation_sequences.json
config\heroes_20_models.txt
```

Current `heroes_20` contents:

```text
20 .mdx model files
64 .blp texture files
280 animation sequences parsed from SEQS chunks
```

Current `heroes_20_by_hero` contents:

```text
20 standalone hero folders
Each folder contains assets\... plus hero.json
Each hero.json contains the model path, copied textures, missing texture list, and animation sequences
```

Recommended first DotA data targets:

```text
war3map.w3u
war3map.w3a
war3map.w3t
war3map.j
war3map.wts
```

MPQ extraction helper:

```text
tools\MpqExtract\MpqExtract.csproj
```

Run the default starter extraction:

```text
dotnet run --project tools\MpqExtract\MpqExtract.csproj
```

Extract one known file:

```text
dotnet run --project tools\MpqExtract\MpqExtract.csproj -- --archive raw\mpq\war3.mpq --file Units\Human\Rifleman\Rifleman.mdx --out models\original
```
