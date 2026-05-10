from __future__ import annotations

import json
from pathlib import Path

from mdx_to_gltf import convert


ROOT = Path(r"E:\dota_mobile\war3_dota_study")
HERO_ROOT = ROOT / "models" / "original" / "heroes_20_by_hero"
OUT_ROOT = ROOT / "exports" / "gltf" / "heroes_20"


def main() -> None:
    index = json.loads((HERO_ROOT / "index.json").read_text(encoding="utf-8"))
    results = []

    for hero in index:
        hero_json = json.loads((HERO_ROOT / hero["folder"] / "hero.json").read_text(encoding="utf-8"))
        model_path = HERO_ROOT / hero["folder"] / hero_json["modelLocalPath"]
        out_path = OUT_ROOT / hero["name"] / f"{hero['name']}.gltf"
        try:
            convert(model_path, out_path)
            results.append({"name": hero["name"], "status": "ok", "output": str(out_path)})
            print(f"OK {hero['name']}")
        except Exception as exc:
            results.append({"name": hero["name"], "status": "error", "error": str(exc)})
            print(f"ERROR {hero['name']}: {exc}")

    OUT_ROOT.mkdir(parents=True, exist_ok=True)
    (OUT_ROOT / "conversion_report.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
