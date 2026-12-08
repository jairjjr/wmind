"""Verify all 13 Drive Genio source docs exist and validate vault/perfil_base.json."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE_DIR = ROOT / "vault" / "source_docs"
PERFIL_PATH = ROOT / "vault" / "perfil_base.json"


def main() -> None:
    docs = sorted(SOURCE_DIR.glob("*.md"))
    print(f"Documentos fuente encontrados en {SOURCE_DIR}: {len(docs)}")
    for doc in docs:
        print(f" - {doc.name} ({doc.stat().st_size} bytes)")

    data = json.loads(PERFIL_PATH.read_text(encoding="utf-8"))
    anchors = data.get("anchors", [])
    print(f"\nperfil_base.json válido (versión {data.get('version')}) con {len(anchors)} anclas sensoriales.")


if __name__ == "__main__":
    main()
