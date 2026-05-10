# MDX to glTF Conversion Notes

Current converter:

```text
scripts\mdx_to_gltf.py
scripts\convert_heroes_20_to_gltf.py
scripts\blp_to_png.mjs
```

Current viewer:

```text
web_viewer
```

Implemented:

```text
MDX geosets -> glTF meshes
MDX bones/helpers -> glTF nodes and skin
MDX SEQS/KGTR/KGRT/KGSC -> glTF animations
MDX BONE objects include an extra GeosetId/GeosetAnimId after the generic node payload
MDX MATS matrix indices -> glTF JOINTS_0 by matching BONE.ObjectId values
MDX UVBS texture coordinates are written to glTF without flipping V
BLP -> PNG
TEXS/MTLS first layer -> glTF materials
MTLS layers are parsed and preserved in material extras as war3Layers
For preview, multi-layer materials prefer a non-TeamColor display layer over pure TeamColor
replaceableId 1 -> TeamColor00.blp
replaceableId 2 -> TeamGlow00.blp
Warcraft filterMode metadata -> material extras
Three.js viewer applies additive/transparent blend rules after GLTFLoader
```

Important Warcraft III material rules:

```text
filterMode 1: transparent/cutout
filterMode 2: normal blend
filterMode 3: additive
filterMode 4: add alpha
filterMode 5: modulate
filterMode 6: modulate 2x
replaceableId 1: team color
replaceableId 2: team glow
```

Animation conversion details:

```text
glTF translation tracks are absolute local node translations.
MDX KGTR values are applied as offsets around the node pivot.
The converter adds each node's bind-pose pivot translation to KGTR values before writing glTF tracks.

MDX BONE chunks are not just the generic node block.
After each generic node payload, BONE stores GeosetId and GeosetAnimId.
If those 8 bytes are not consumed, the remaining bones are skipped or parsed off by one.

MATS entries in classic Warcraft III MDX hero models reference BONE.ObjectId values.
For example HeroDemonHunter has 155 BONE objects with ObjectId 0..154, while animated helper bones start at 156.
The vertex bones inherit animation through their parent helpers.
Treating MATS as the current parsed-node array index makes heads and limbs detach during animation.

UVBS coordinates should not be converted with 1.0 - v for the current BLP->PNG/glTF path.
GLTFLoader loads glTF textures with glTF's texture orientation rules.
Flipping V in the converter caused texture islands to land on the wrong body parts, for example HeroFarSeer showing face/wolf texture regions on cloak/body panels.

replaceableId 1 is TeamColor. It is not a missing texture.
Some materials place TeamColor in the first layer and the model texture in a later blended layer.
If only the first layer is used, large cloak/body geosets render as flat red blocks, as seen on HeroLich.
The preview converter now selects the later non-TeamColor layer for these materials and stores all layers in extras.war3Layers.
```

Do not hide unresolved materials silently.

```text
Unresolved materials should stay visible with a debug color.
If a surface looks wrong, inspect TEXS replaceableId and MTLS layer fields.
```

Known remaining work:

```text
True multi-pass material rendering for multiple MTLS layers
Texture animations
Geoset animations
ParticleEmitter / ParticleEmitter2
RibbonEmitter
Attachment points
Event objects
Accurate Warcraft blend modes beyond basic Three.js approximations
DotA map data extraction for Missile Art / Buff Art / Target Art / Special Art
```
