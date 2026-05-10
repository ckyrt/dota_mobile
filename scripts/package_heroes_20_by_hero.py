from __future__ import annotations

import json
import re
import shutil
from pathlib import Path


ROOT = Path(r"E:\dota_mobile\war3_dota_study")
SOURCE_ROOT = ROOT / "models" / "original" / "heroes_20"
OUT_ROOT = ROOT / "models" / "original" / "heroes_20_by_hero"
SEQUENCES_PATH = ROOT / "exports" / "heroes_20_animation_sequences.json"
INDEX_PATH = OUT_ROOT / "index.json"


def archive_path(path: Path) -> str:
    return str(path.relative_to(SOURCE_ROOT)).replace("/", "\\")


def safe_name(model_path: str) -> str:
    stem = Path(model_path.replace("\\", "/")).stem
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", stem)


def read_blp_refs(mdx_path: Path) -> list[str]:
    data = mdx_path.read_bytes()
    text = data.decode("latin1", errors="ignore")
    refs = re.findall(r"[A-Za-z0-9_\\/ .-]+\.blp", text, flags=re.IGNORECASE)
    return sorted({ref.replace("/", "\\") for ref in refs})


def find_source(path: str) -> Path | None:
    direct = SOURCE_ROOT / path
    if direct.exists():
        return direct

    normalized = path.replace("\\", "/").lower()
    for candidate in SOURCE_ROOT.rglob("*"):
        if candidate.is_file() and str(candidate.relative_to(SOURCE_ROOT)).replace("\\", "/").lower() == normalized:
            return candidate

    return None


def copy_asset(source: Path, hero_dir: Path) -> str:
    rel = archive_path(source)
    dest = hero_dir / "assets" / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, dest)
    return str(dest.relative_to(hero_dir)).replace("/", "\\")


def main() -> None:
    sequences_by_model = {
        item["model"]: item["sequences"]
        for item in json.loads(SEQUENCES_PATH.read_text(encoding="utf-8"))
    }

    if OUT_ROOT.exists():
        shutil.rmtree(OUT_ROOT)
    OUT_ROOT.mkdir(parents=True)

    index = []
    for mdx_path in sorted(SOURCE_ROOT.rglob("*.mdx")):
        model_rel = archive_path(mdx_path)
        hero_name = safe_name(model_rel)
        hero_dir = OUT_ROOT / hero_name
        hero_dir.mkdir(parents=True, exist_ok=True)

        local_model = copy_asset(mdx_path, hero_dir)
        texture_refs = read_blp_refs(mdx_path)
        copied_textures = []
        missing_textures = []

        for texture_ref in texture_refs:
            source = find_source(texture_ref)
            if source is None:
                missing_textures.append(texture_ref)
                continue

            copied_textures.append(
                {
                    "archivePath": texture_ref,
                    "localPath": copy_asset(source, hero_dir),
                }
            )

        hero_json = {
            "name": hero_name,
            "modelArchivePath": model_rel,
            "modelLocalPath": local_model,
            "textureCount": len(copied_textures),
            "textures": copied_textures,
            "missingTextures": missing_textures,
            "animationCount": len(sequences_by_model.get(model_rel, [])),
            "animations": sequences_by_model.get(model_rel, []),
        }

        (hero_dir / "hero.json").write_text(
            json.dumps(hero_json, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

        index.append(
            {
                "name": hero_name,
                "folder": str(hero_dir.relative_to(OUT_ROOT)).replace("/", "\\"),
                "modelArchivePath": model_rel,
                "animationCount": hero_json["animationCount"],
                "textureCount": hero_json["textureCount"],
                "missingTextureCount": len(missing_textures),
            }
        )

    INDEX_PATH.write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Packaged {len(index)} heroes into {OUT_ROOT}")
    print(f"Wrote {INDEX_PATH}")


if __name__ == "__main__":
    main()
