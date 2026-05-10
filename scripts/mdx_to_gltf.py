from __future__ import annotations

import argparse
import base64
import json
import math
import subprocess
import struct
from dataclasses import dataclass, field
from pathlib import Path
from typing import BinaryIO


COMPONENT_FLOAT = 5126
COMPONENT_USHORT = 5123
COMPONENT_UINT = 5125


@dataclass
class Chunk:
    tag: bytes
    data: bytes


@dataclass
class Sequence:
    name: str
    start: int
    end: int


@dataclass
class Track:
    interpolation: int
    global_sequence_id: int
    frames: list[int] = field(default_factory=list)
    values: list[list[float]] = field(default_factory=list)


@dataclass
class Node:
    name: str
    object_id: int
    parent_id: int
    flags: int
    pivot: tuple[float, float, float] = (0.0, 0.0, 0.0)
    translation: Track | None = None
    rotation: Track | None = None
    scaling: Track | None = None


@dataclass
class Geoset:
    positions: list[tuple[float, float, float]]
    normals: list[tuple[float, float, float]]
    uvs: list[tuple[float, float]]
    indices: list[int]
    vertex_group_indices: list[int]
    matrix_groups: list[list[int]]
    material_id: int


@dataclass
class TextureRef:
    replaceable_id: int
    path: str
    flags: int


@dataclass
class LayerRef:
    texture_id: int = -1
    filter_mode: int = 0
    alpha: float = 1.0


@dataclass
class MaterialRef:
    texture_id: int = -1
    filter_mode: int = 0
    alpha: float = 1.0
    has_texture_path: bool = False
    layers: list[LayerRef] = field(default_factory=list)


class Reader:
    def __init__(self, data: bytes) -> None:
        self.data = data
        self.offset = 0

    def remaining(self) -> int:
        return len(self.data) - self.offset

    def read(self, size: int) -> bytes:
        value = self.data[self.offset : self.offset + size]
        self.offset += size
        return value

    def u32(self) -> int:
        value = struct.unpack_from("<I", self.data, self.offset)[0]
        self.offset += 4
        return value

    def u16(self) -> int:
        value = struct.unpack_from("<H", self.data, self.offset)[0]
        self.offset += 2
        return value

    def i32(self) -> int:
        value = struct.unpack_from("<i", self.data, self.offset)[0]
        self.offset += 4
        return value

    def f32(self) -> float:
        value = struct.unpack_from("<f", self.data, self.offset)[0]
        self.offset += 4
        return value

    def vec3(self) -> tuple[float, float, float]:
        return (self.f32(), self.f32(), self.f32())

    def vec4(self) -> tuple[float, float, float, float]:
        return (self.f32(), self.f32(), self.f32(), self.f32())


def c_string(raw: bytes) -> str:
    return raw.split(b"\0", 1)[0].decode("latin1", errors="replace")


def convert_position(v: tuple[float, float, float]) -> tuple[float, float, float]:
    x, y, z = v
    return (x / 100.0, z / 100.0, -y / 100.0)


def convert_normal(v: tuple[float, float, float]) -> tuple[float, float, float]:
    x, y, z = v
    return (x, z, -y)


def convert_quat(q: list[float]) -> list[float]:
    x, y, z, w = q
    return [x, z, -y, w]


def chunks(data: bytes) -> list[Chunk]:
    if data[:4] != b"MDLX":
        raise ValueError("Input is not a Warcraft III binary MDX file.")

    out: list[Chunk] = []
    offset = 4
    while offset + 8 <= len(data):
        tag = data[offset : offset + 4]
        size = struct.unpack_from("<I", data, offset + 4)[0]
        start = offset + 8
        end = start + size
        out.append(Chunk(tag, data[start:end]))
        offset = end

    return out


def parse_sequences(data: bytes) -> list[Sequence]:
    seqs = []
    for offset in range(0, len(data), 132):
        if offset + 132 > len(data):
            break
        name = c_string(data[offset : offset + 80])
        start, end = struct.unpack_from("<II", data, offset + 80)
        seqs.append(Sequence(name, start, end))
    return seqs


def parse_pivots(data: bytes) -> list[tuple[float, float, float]]:
    r = Reader(data)
    pivots = []
    while r.remaining() >= 12:
        pivots.append(convert_position(r.vec3()))
    return pivots


def parse_textures(data: bytes) -> list[TextureRef]:
    textures = []
    for offset in range(0, len(data), 268):
        if offset + 268 > len(data):
            break
        replaceable_id = struct.unpack_from("<I", data, offset)[0]
        path = c_string(data[offset + 4 : offset + 264]).replace("/", "\\")
        flags = struct.unpack_from("<I", data, offset + 264)[0]
        textures.append(TextureRef(replaceable_id, path, flags))
    return textures


def parse_materials(data: bytes) -> list[MaterialRef]:
    materials = []
    r = Reader(data)
    while r.remaining() >= 12:
        inclusive_size = r.u32()
        if inclusive_size < 12 or r.offset + inclusive_size - 4 > len(data):
            break
        end = r.offset + inclusive_size - 4
        r.read(8)
        material = MaterialRef()
        if r.offset + 8 <= end and r.read(4) == b"LAYS":
            layer_count = r.u32()
            layers_end = end
            for _ in range(layer_count):
                if r.offset + 28 > layers_end:
                    break
                layer_size = r.u32()
                layer_end = r.offset + layer_size - 4
                layer = LayerRef()
                layer.filter_mode = r.u32()
                r.read(4)
                layer.texture_id = r.i32()
                r.read(8)
                layer.alpha = r.f32()
                material.layers.append(layer)
                r.offset = min(layer_end, layers_end)
            r.offset = layers_end
        if material.layers:
            material.texture_id = material.layers[0].texture_id
            material.filter_mode = material.layers[0].filter_mode
            material.alpha = material.layers[0].alpha
        r.offset = end
        materials.append(material)
    return materials


def parse_track_reader(tag: bytes, r: Reader, node_end: int) -> Track | None:
    count = r.u32()
    interpolation = r.u32()
    global_sequence_id = r.i32()

    dims = {b"KGTR": 3, b"KGRT": 4, b"KGSC": 3}[tag]
    floats_per_track = dims * (3 if interpolation > 1 else 1)
    bytes_per_track = 4 + floats_per_track * 4
    if count > 10000 or r.offset + count * bytes_per_track > node_end:
        r.offset = node_end
        return None

    track = Track(interpolation, global_sequence_id)

    for _ in range(count):
        frame = r.u32()
        value = [r.f32() for _ in range(dims)]
        track.frames.append(frame)
        if tag == b"KGTR":
            track.values.append(list(convert_position(tuple(value))))
        elif tag == b"KGRT":
            track.values.append(convert_quat(value))
        else:
            track.values.append(value)

        if interpolation > 1:
            r.read(4 * dims * 2)

    return track


def parse_nodes(data: bytes, pivots: list[tuple[float, float, float]], kind: str) -> list[Node]:
    nodes = []
    r = Reader(data)
    while r.remaining() >= 96:
        inclusive_size = r.u32()
        if inclusive_size < 96:
            break
        start = r.offset
        end = start + inclusive_size - 4
        if end > len(data):
            break
        name = c_string(r.read(80))
        object_id = r.i32()
        parent_id = r.i32()
        flags = r.u32()
        node = Node(name or f"{kind}_{object_id}", object_id, parent_id, flags)
        if 0 <= object_id < len(pivots):
            node.pivot = pivots[object_id]

        while r.offset + 8 <= end:
            tag = r.read(4)
            if tag == b"KGTR":
                node.translation = parse_track_reader(tag, r, end)
            elif tag == b"KGRT":
                node.rotation = parse_track_reader(tag, r, end)
            elif tag == b"KGSC":
                node.scaling = parse_track_reader(tag, r, end)
            else:
                break

        r.offset = end
        if kind == "BONE" and r.remaining() >= 8:
            r.read(8)
        nodes.append(node)
    return nodes


def parse_geosets(data: bytes) -> list[Geoset]:
    geosets = []
    r = Reader(data)
    while r.remaining() > 0:
        size = r.u32()
        body = r.read(size - 4)
        gr = Reader(body)

        positions: list[tuple[float, float, float]] = []
        normals: list[tuple[float, float, float]] = []
        uvs: list[tuple[float, float]] = []
        indices: list[int] = []
        vertex_groups: list[int] = []
        matrix_group_counts: list[int] = []
        matrix_indices: list[int] = []
        material_id = 0

        while gr.remaining() >= 4:
            tag = gr.read(4)
            if tag == b"VRTX":
                count = gr.u32()
                positions = [convert_position(gr.vec3()) for _ in range(count)]
            elif tag == b"NRMS":
                count = gr.u32()
                normals = [convert_normal(gr.vec3()) for _ in range(count)]
            elif tag in {b"PTYP", b"PCNT"}:
                count = gr.u32()
                gr.read(count * 4)
            elif tag == b"PVTX":
                count = gr.u32()
                indices = [gr.u16() for _ in range(count)]
            elif tag == b"GNDX":
                count = gr.u32()
                vertex_groups = list(gr.read(count))
            elif tag == b"MTGC":
                count = gr.u32()
                matrix_group_counts = [gr.u32() for _ in range(count)]
            elif tag == b"MATS":
                count = gr.u32()
                matrix_indices = [gr.u32() for _ in range(count)]
            elif tag == b"UVAS":
                layers = gr.u32()
                for layer in range(layers):
                    uv_tag = gr.read(4)
                    uv_count = gr.u32()
                    layer_uvs = [(gr.f32(), gr.f32()) for _ in range(uv_count)]
                    if layer == 0 and uv_tag == b"UVBS":
                        uvs = layer_uvs
            else:
                gr.offset -= 4
                material_id = gr.u32()
                if gr.remaining() >= 8:
                    gr.read(8)
                if gr.remaining() >= 28:
                    gr.read(28)
                if gr.remaining() >= 4:
                    extent_count = gr.u32()
                    if gr.remaining() >= extent_count * 28:
                        gr.read(extent_count * 28)

        matrix_groups = []
        cursor = 0
        for count in matrix_group_counts:
            matrix_groups.append(matrix_indices[cursor : cursor + count])
            cursor += count

        geosets.append(
            Geoset(
                positions=positions,
                normals=normals,
                uvs=uvs,
                indices=indices,
                vertex_group_indices=vertex_groups,
                matrix_groups=matrix_groups,
                material_id=material_id,
            )
        )
    return geosets


class GltfBuilder:
    def __init__(self) -> None:
        self.gltf: dict = {
            "asset": {"version": "2.0", "generator": "war3_dota_study mdx_to_gltf.py"},
            "scene": 0,
            "scenes": [{"nodes": []}],
            "nodes": [],
            "meshes": [],
            "skins": [],
            "animations": [],
            "buffers": [{"byteLength": 0}],
            "bufferViews": [],
            "accessors": [],
            "materials": [{"name": "WarcraftMaterial", "doubleSided": True, "pbrMetallicRoughness": {"baseColorFactor": [0.8, 0.8, 0.8, 1], "roughnessFactor": 0.7}}],
        }
        self.bin = bytearray()

    def align(self, alignment: int = 4) -> None:
        while len(self.bin) % alignment:
            self.bin.append(0)

    def accessor(self, raw: bytes, component_type: int, type_name: str, count: int, target: int | None = None, minv=None, maxv=None) -> int:
        self.align()
        offset = len(self.bin)
        self.bin.extend(raw)
        view = {"buffer": 0, "byteOffset": offset, "byteLength": len(raw)}
        if target:
            view["target"] = target
        view_index = len(self.gltf["bufferViews"])
        self.gltf["bufferViews"].append(view)
        accessor = {"bufferView": view_index, "componentType": component_type, "count": count, "type": type_name}
        if minv is not None:
            accessor["min"] = minv
        if maxv is not None:
            accessor["max"] = maxv
        index = len(self.gltf["accessors"])
        self.gltf["accessors"].append(accessor)
        return index

    def finish(self) -> dict:
        self.gltf["buffers"][0]["byteLength"] = len(self.bin)
        encoded = base64.b64encode(bytes(self.bin)).decode("ascii")
        self.gltf["buffers"][0]["uri"] = f"data:application/octet-stream;base64,{encoded}"
        return self.gltf


def pack_floats(values: list[float]) -> bytes:
    return struct.pack("<" + "f" * len(values), *values)


def pack_ushorts(values: list[int]) -> bytes:
    return struct.pack("<" + "H" * len(values), *values)


def pack_uints(values: list[int]) -> bytes:
    return struct.pack("<" + "I" * len(values), *values)


def find_asset_root(input_path: Path) -> Path | None:
    for parent in [input_path.parent, *input_path.parents]:
        if parent.name.lower() == "assets":
            return parent
    return None


def convert_blp_to_png(blp_path: Path, png_path: Path) -> bool:
    script = Path(r"E:\dota_mobile\war3_dota_study\scripts\blp_to_png.mjs")
    try:
        subprocess.run(
            ["node", str(script), str(blp_path), str(png_path)],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return True
    except Exception:
        return False


def prepare_gltf_materials(
    b: GltfBuilder,
    textures: list[TextureRef],
    materials: list[MaterialRef],
    input_path: Path,
    output_path: Path,
) -> None:
    asset_root = find_asset_root(input_path)
    b.gltf["materials"] = []
    b.gltf["images"] = []
    b.gltf["textures"] = []

    for material_index, material in enumerate(materials or [MaterialRef()]):
        selected_layer = choose_display_layer(material, textures)
        material.texture_id = selected_layer.texture_id
        material.filter_mode = selected_layer.filter_mode
        material.alpha = selected_layer.alpha
        gltf_material = {
            "name": f"WarcraftMaterial_{material_index}",
            "extras": {
                "war3FilterMode": material.filter_mode,
                "war3TextureId": material.texture_id,
                "war3Layers": [
                    {
                        "textureId": layer.texture_id,
                        "filterMode": layer.filter_mode,
                        "alpha": layer.alpha,
                        "replaceableId": textures[layer.texture_id].replaceable_id if 0 <= layer.texture_id < len(textures) else None,
                        "texturePath": resolve_texture_path(textures[layer.texture_id]) if 0 <= layer.texture_id < len(textures) else "",
                    }
                    for layer in material.layers
                ],
            },
            "pbrMetallicRoughness": {
                "baseColorFactor": [0.8, 0.8, 0.8, max(0.0, min(material.alpha, 1.0))],
                "roughnessFactor": 0.75,
                "metallicFactor": 0.0,
            },
        }

        has_texture = False
        if 0 <= material.texture_id < len(textures) and asset_root is not None:
            texture_ref = textures[material.texture_id]
            texture_path = resolve_texture_path(texture_ref)
            gltf_material["extras"]["war3ReplaceableId"] = texture_ref.replaceable_id
            gltf_material["extras"]["war3TexturePath"] = texture_path
            if texture_path:
                material.has_texture_path = True
                blp_path = find_texture_file(asset_root, texture_path)
                png_rel = Path("textures") / (Path(texture_path.replace("\\", "/")).stem + ".png")
                png_path = output_path.parent / png_rel
                if blp_path is not None and blp_path.exists() and convert_blp_to_png(blp_path, png_path):
                    image_index = len(b.gltf["images"])
                    texture_index = len(b.gltf["textures"])
                    b.gltf["images"].append({"uri": str(png_rel).replace("\\", "/")})
                    b.gltf["textures"].append({"source": image_index})
                    gltf_material["pbrMetallicRoughness"]["baseColorTexture"] = {"index": texture_index}
                    if material.filter_mode == 1:
                        gltf_material["alphaMode"] = "MASK"
                        gltf_material["alphaCutoff"] = 0.35
                    elif material.filter_mode in {2, 3, 4, 5, 6} or texture_ref.replaceable_id == 2 or material.alpha < 1.0:
                        gltf_material["alphaMode"] = "BLEND"
                        gltf_material["alphaCutoff"] = 0.05
                    if material.filter_mode in {3, 4} or texture_ref.replaceable_id == 2:
                        gltf_material["doubleSided"] = True
                    has_texture = True

        if "alphaMode" not in gltf_material and material.filter_mode == 1:
            gltf_material["alphaMode"] = "MASK"
            gltf_material["alphaCutoff"] = 0.35
        elif "alphaMode" not in gltf_material and material.filter_mode in {2, 4, 5, 6}:
            gltf_material["alphaMode"] = "BLEND"

        if not has_texture:
            # Keep unresolved materials visible as a debug color. Do not hide them:
            # unresolved layers often indicate replaceable/team-color/material parsing work.
            gltf_material["pbrMetallicRoughness"]["baseColorFactor"] = [1.0, 0.0, 1.0, max(0.35, min(material.alpha, 1.0))]
            gltf_material["alphaMode"] = "BLEND"

        b.gltf["materials"].append(gltf_material)

    if not b.gltf["materials"]:
        b.gltf["materials"].append({"name": "WarcraftMaterial"})


def choose_display_layer(material: MaterialRef, textures: list[TextureRef]) -> LayerRef:
    if not material.layers:
        return LayerRef(material.texture_id, material.filter_mode, material.alpha)

    for layer in reversed(material.layers):
        if 0 <= layer.texture_id < len(textures) and textures[layer.texture_id].replaceable_id != 1:
            return layer

    return material.layers[0]


def resolve_texture_path(texture: TextureRef) -> str:
    if texture.path:
        return texture.path
    if texture.replaceable_id == 1:
        return r"ReplaceableTextures\TeamColor\TeamColor00.blp"
    if texture.replaceable_id == 2:
        return r"ReplaceableTextures\TeamGlow\TeamGlow00.blp"
    return ""


def find_texture_file(asset_root: Path, texture_path: str) -> Path | None:
    candidates = [
        asset_root / texture_path,
        Path(r"E:\dota_mobile\war3_dota_study\models\original") / texture_path,
        Path(r"E:\dota_mobile\war3_dota_study\models\original\heroes_20") / texture_path,
    ]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    lower = texture_path.replace("\\", "/").lower()
    for root in [asset_root, Path(r"E:\dota_mobile\war3_dota_study\models\original")]:
        for candidate in root.rglob("*.blp"):
            if str(candidate.relative_to(root)).replace("\\", "/").lower() == lower:
                return candidate
    return None


def add_model_to_gltf(
    name: str,
    geosets: list[Geoset],
    nodes: list[Node],
    sequences: list[Sequence],
    textures: list[TextureRef],
    materials: list[MaterialRef],
    input_path: Path,
    output_path: Path,
) -> GltfBuilder:
    b = GltfBuilder()
    prepare_gltf_materials(b, textures, materials, input_path, output_path)
    node_by_object_id = {}

    root_node = len(b.gltf["nodes"])
    b.gltf["nodes"].append({"name": name})
    b.gltf["scenes"][0]["nodes"].append(root_node)

    for node in sorted(nodes, key=lambda n: n.object_id):
        parent_pivot = nodes_by_id(nodes).get(node.parent_id).pivot if node.parent_id in nodes_by_id(nodes) else (0.0, 0.0, 0.0)
        translation = [node.pivot[i] - parent_pivot[i] for i in range(3)]
        gltf_node = {"name": node.name, "translation": translation}
        node_index = len(b.gltf["nodes"])
        node_by_object_id[node.object_id] = node_index
        b.gltf["nodes"].append(gltf_node)

    for node in nodes:
        node_index = node_by_object_id[node.object_id]
        if node.parent_id in node_by_object_id:
            parent_index = node_by_object_id[node.parent_id]
        else:
            parent_index = root_node
        b.gltf["nodes"][parent_index].setdefault("children", []).append(node_index)

    joints = [node_by_object_id[n.object_id] for n in nodes if n.object_id in node_by_object_id]
    if joints:
        ibm = []
        id_to_node = nodes_by_id(nodes)
        for node in nodes:
            p = id_to_node[node.object_id].pivot
            ibm.extend([1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, -p[0], -p[1], -p[2], 1])
        ibm_accessor = b.accessor(pack_floats(ibm), COMPONENT_FLOAT, "MAT4", len(nodes))
        skin_index = len(b.gltf["skins"])
        b.gltf["skins"].append({"joints": joints, "inverseBindMatrices": ibm_accessor})
    else:
        skin_index = None

    for geoset_index, geoset in enumerate(geosets):
        if not geoset.positions or not geoset.indices:
            continue

        pos_flat = [x for v in geoset.positions for x in v]
        nrm_flat = [x for v in geoset.normals for x in v] if geoset.normals else [0.0, 1.0, 0.0] * len(geoset.positions)
        uv_flat = [x for v in geoset.uvs for x in v] if geoset.uvs else [0.0, 0.0] * len(geoset.positions)
        mins = [min(v[i] for v in geoset.positions) for i in range(3)]
        maxs = [max(v[i] for v in geoset.positions) for i in range(3)]

        attrs = {
            "POSITION": b.accessor(pack_floats(pos_flat), COMPONENT_FLOAT, "VEC3", len(geoset.positions), 34962, mins, maxs),
            "NORMAL": b.accessor(pack_floats(nrm_flat), COMPONENT_FLOAT, "VEC3", len(geoset.positions), 34962),
            "TEXCOORD_0": b.accessor(pack_floats(uv_flat), COMPONENT_FLOAT, "VEC2", len(geoset.positions), 34962),
        }

        has_skin_attributes = False
        if skin_index is not None and len(geoset.vertex_group_indices) == len(geoset.positions) and geoset.matrix_groups:
            joints0 = []
            weights0 = []
            object_to_joint = {node.object_id: i for i, node in enumerate(nodes)}
            for group_index in geoset.vertex_group_indices:
                matrix_ids = geoset.matrix_groups[group_index] if group_index < len(geoset.matrix_groups) else []
                joint_ids = [object_to_joint[matrix_id] for matrix_id in matrix_ids if matrix_id in object_to_joint][:4]
                influence_count = max(1, len(joint_ids))
                while len(joint_ids) < 4:
                    joint_ids.append(0)
                weight = 1.0 / influence_count
                weights = [weight if idx < influence_count else 0.0 for idx in range(4)]
                joints0.extend(joint_ids)
                weights0.extend(weights)
            if len(joints0) == len(geoset.positions) * 4 and len(weights0) == len(geoset.positions) * 4:
                attrs["JOINTS_0"] = b.accessor(pack_ushorts(joints0), COMPONENT_USHORT, "VEC4", len(geoset.positions), 34962)
                attrs["WEIGHTS_0"] = b.accessor(pack_floats(weights0), COMPONENT_FLOAT, "VEC4", len(geoset.positions), 34962)
                has_skin_attributes = True

        component = COMPONENT_USHORT if max(geoset.indices) < 65536 else COMPONENT_UINT
        index_raw = pack_ushorts(geoset.indices) if component == COMPONENT_USHORT else pack_uints(geoset.indices)
        index_accessor = b.accessor(index_raw, component, "SCALAR", len(geoset.indices), 34963)
        mesh_index = len(b.gltf["meshes"])
        material_index = geoset.material_id if 0 <= geoset.material_id < len(b.gltf["materials"]) else 0
        b.gltf["meshes"].append({"name": f"{name}_geoset_{geoset_index}", "primitives": [{"attributes": attrs, "indices": index_accessor, "material": material_index}]})
        mesh_node = len(b.gltf["nodes"])
        mesh_node_data = {"name": f"{name}_mesh_{geoset_index}", "mesh": mesh_index}
        if skin_index is not None and has_skin_attributes:
            mesh_node_data["skin"] = skin_index
        b.gltf["nodes"].append(mesh_node_data)
        b.gltf["nodes"][root_node].setdefault("children", []).append(mesh_node)

    add_animations(b, nodes, node_by_object_id, sequences)
    return b


def nodes_by_id(nodes: list[Node]) -> dict[int, Node]:
    return {n.object_id: n for n in nodes}


def add_animations(b: GltfBuilder, nodes: list[Node], node_by_object_id: dict[int, int], sequences: list[Sequence]) -> None:
    id_to_node = nodes_by_id(nodes)
    for seq in sequences:
        samplers = []
        channels = []
        for node in nodes:
            node_index = node_by_object_id.get(node.object_id)
            if node_index is None:
                continue
            for path, track in (("translation", node.translation), ("rotation", node.rotation), ("scale", node.scaling)):
                if not track:
                    continue
                pairs = [(frame, value) for frame, value in zip(track.frames, track.values) if seq.start <= frame <= seq.end]
                if len(pairs) < 1:
                    continue
                times = [(frame - seq.start) / 1000.0 for frame, _ in pairs]
                if path == "translation":
                    parent_pivot = id_to_node.get(node.parent_id).pivot if node.parent_id in id_to_node else (0.0, 0.0, 0.0)
                    base_translation = [node.pivot[i] - parent_pivot[i] for i in range(3)]
                    values = [component for _, value in pairs for component in [base_translation[i] + value[i] for i in range(3)]]
                else:
                    values = [component for _, value in pairs for component in value]
                input_accessor = b.accessor(pack_floats(times), COMPONENT_FLOAT, "SCALAR", len(times), minv=[min(times)], maxv=[max(times)])
                output_type = "VEC4" if path == "rotation" else "VEC3"
                output_accessor = b.accessor(pack_floats(values), COMPONENT_FLOAT, output_type, len(times))
                sampler_index = len(samplers)
                samplers.append({"input": input_accessor, "output": output_accessor, "interpolation": "LINEAR"})
                channels.append({"sampler": sampler_index, "target": {"node": node_index, "path": path}})
        if channels:
            b.gltf["animations"].append({"name": seq.name, "samplers": samplers, "channels": channels})


def convert(input_path: Path, output_path: Path) -> None:
    data = input_path.read_bytes()
    top = chunks(data)
    sequences: list[Sequence] = []
    pivots: list[tuple[float, float, float]] = []
    nodes: list[Node] = []
    geosets: list[Geoset] = []
    textures: list[TextureRef] = []
    materials: list[MaterialRef] = []

    for chunk in top:
        if chunk.tag == b"SEQS":
            sequences = parse_sequences(chunk.data)
        elif chunk.tag == b"PIVT":
            pivots = parse_pivots(chunk.data)
        elif chunk.tag == b"TEXS":
            textures = parse_textures(chunk.data)
        elif chunk.tag == b"MTLS":
            materials = parse_materials(chunk.data)

    for chunk in top:
        if chunk.tag in {b"BONE", b"HELP"}:
            nodes.extend(parse_nodes(chunk.data, pivots, chunk.tag.decode("ascii")))
        elif chunk.tag == b"GEOS":
            geosets = parse_geosets(chunk.data)

    builder = add_model_to_gltf(input_path.stem, geosets, nodes, sequences, textures, materials, input_path, output_path)
    gltf = builder.finish()
    gltf["extras"] = {
        "source": str(input_path),
        "sequences": [{"name": s.name, "start": s.start, "end": s.end} for s in sequences],
        "notes": "First-pass MDX to glTF conversion. BLP texture image conversion is not embedded yet.",
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(gltf, indent=2), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    convert(args.input, args.output)
    print(f"Wrote {args.output}")


if __name__ == "__main__":
    main()
