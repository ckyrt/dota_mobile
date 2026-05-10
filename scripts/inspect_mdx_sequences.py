from __future__ import annotations

import json
import struct
from pathlib import Path


ROOT = Path(r"E:\dota_mobile\war3_dota_study")
MODEL_ROOT = ROOT / "models" / "original" / "heroes_20"
OUT_PATH = ROOT / "exports" / "heroes_20_animation_sequences.json"


def read_c_string(raw: bytes) -> str:
    return raw.split(b"\0", 1)[0].decode("latin1", errors="replace")


def parse_sequences(path: Path) -> list[dict[str, object]]:
    data = path.read_bytes()
    sequences: list[dict[str, object]] = []
    offset = 4

    if data[:4] != b"MDLX":
        return sequences

    while offset + 8 <= len(data):
        tag = data[offset : offset + 4]
        size = struct.unpack_from("<I", data, offset + 4)[0]
        body_start = offset + 8
        body_end = body_start + size

        if tag == b"SEQS":
            entry_size = 132
            for entry_start in range(body_start, body_end, entry_size):
                if entry_start + entry_size > body_end:
                    break

                name = read_c_string(data[entry_start : entry_start + 80])
                start, end = struct.unpack_from("<II", data, entry_start + 80)
                sequences.append(
                    {
                        "name": name,
                        "start": start,
                        "end": end,
                        "duration": end - start,
                    }
                )

        offset = body_end

    return sequences


def main() -> None:
    result = []
    for path in sorted(MODEL_ROOT.rglob("*.mdx")):
        result.append(
            {
                "model": str(path.relative_to(MODEL_ROOT)),
                "sequences": parse_sequences(path),
            }
        )

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {OUT_PATH} with {len(result)} models")


if __name__ == "__main__":
    main()
