from __future__ import annotations

import json
import struct
from pathlib import Path

import mdx_to_gltf as mdx


ROOT = Path(r"E:\dota_mobile\war3_dota_study")
HERO_ROOT = ROOT / "models" / "original" / "heroes_20_by_hero"
OUT = ROOT / "exports" / "heroes_20_effect_metadata.json"


NODE_CHUNKS = {
    b"ATCH": "attachments",
    b"PREM": "particleEmitters",
    b"PRE2": "particleEmitters2",
    b"RIBB": "ribbonEmitters",
    b"EVTS": "eventObjects",
    b"LITE": "lights",
}


def c_string(raw: bytes) -> str:
    return raw.split(b"\0", 1)[0].decode("latin1", errors="replace")


def parse_node_records(data: bytes, chunk: bytes) -> list[dict[str, object]]:
    records = []
    offset = 0
    while offset + 96 <= len(data):
        size = struct.unpack_from("<I", data, offset)[0]
        if size < 96 or offset + size > len(data):
            break

        name = c_string(data[offset + 4 : offset + 84])
        object_id, parent_id, flags = struct.unpack_from("<iiI", data, offset + 84)
        record: dict[str, object] = {
            "name": name,
            "objectId": object_id,
            "parentId": parent_id,
            "flags": flags,
            "byteSize": size,
        }

        if chunk == b"ATCH" and offset + 264 <= len(data):
            # Node header + attachment path + attachment id. Enough for manifest/debug.
            record["path"] = c_string(data[offset + 96 : offset + 356])

        records.append(record)
        offset += size

    return records


def main() -> None:
    report = []
    for hero_json_path in sorted(HERO_ROOT.glob("*/hero.json")):
        hero = json.loads(hero_json_path.read_text(encoding="utf-8"))
        model_path = hero_json_path.parent / hero["modelLocalPath"]
        data = model_path.read_bytes()
        chunks = mdx.chunks(data)
        entry = {
            "hero": hero["name"],
            "model": hero["modelArchivePath"],
            "chunks": {},
            "attachments": [],
            "particleEmitters": [],
            "particleEmitters2": [],
            "ribbonEmitters": [],
            "eventObjects": [],
            "lights": [],
        }

        for chunk in chunks:
            tag = chunk.tag.decode("latin1")
            entry["chunks"][tag] = len(chunk.data)
            if chunk.tag in NODE_CHUNKS:
                entry[NODE_CHUNKS[chunk.tag]] = parse_node_records(chunk.data, chunk.tag)

        report.append(entry)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {OUT} with {len(report)} heroes")


if __name__ == "__main__":
    main()
