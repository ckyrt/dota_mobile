from __future__ import annotations

import sys
import time
from pathlib import Path

import mdx_to_gltf as m


LOG = Path(r"E:\dota_mobile\war3_dota_study\exports\gltf\debug_mdx_convert.log")


def log(text: str) -> None:
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(f"{time.time():.3f} {text}\n")


def main() -> None:
    LOG.write_text("", encoding="utf-8")
    p = Path(sys.argv[1])
    data = p.read_bytes()
    log(f"read {len(data)}")
    cs = m.chunks(data)
    log(f"chunks {[(c.tag.decode('latin1'), len(c.data)) for c in cs]}")
    piv = []
    seq = []
    nodes = []
    geos = []
    textures = []
    materials = []
    for c in cs:
        if c.tag == b"SEQS":
            seq = m.parse_sequences(c.data)
            log(f"seq {len(seq)}")
        if c.tag == b"PIVT":
            piv = m.parse_pivots(c.data)
            log(f"piv {len(piv)}")
        if c.tag == b"TEXS":
            textures = m.parse_textures(c.data)
            log(f"textures {len(textures)}")
        if c.tag == b"MTLS":
            materials = m.parse_materials(c.data)
            log(f"materials {len(materials)}")
    for c in cs:
        if c.tag == b"GEOS":
            log("geos start")
            geos = m.parse_geosets(c.data)
            log(f"geos done {len(geos)}")
        if c.tag in {b"BONE", b"HELP"}:
            log(f"{c.tag!r} start")
            part = m.parse_nodes(c.data, piv, c.tag.decode("ascii"))
            nodes.extend(part)
            log(f"{c.tag!r} done {len(part)} total {len(nodes)}")
    log("builder start")
    builder = m.add_model_to_gltf(p.stem, geos, nodes, seq, textures, materials, p, Path(sys.argv[2]))
    log(f"builder done meshes={len(builder.gltf['meshes'])} animations={len(builder.gltf['animations'])}")
    gltf = builder.finish()
    log("finish done")
    out = Path(sys.argv[2])
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(__import__("json").dumps(gltf), encoding="utf-8")
    log("write done")


if __name__ == "__main__":
    main()
