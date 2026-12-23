import json
from pathlib import Path

maps_dir = Path("maps")

files = []

for path in sorted(maps_dir.glob("*.json")):

    if path.name == "map_list.json":
        continue

    if path.stem == "初期設定ファイル":
        continue

    if path.stem.endswith(("_tile", "_player")):
        continue

    files.append(path.name)

with open(
    maps_dir / "map_list.json",
    "w",
    encoding="utf-8"
) as f:

    json.dump(
        files,
        f,
        ensure_ascii=False,
        indent=4
    )

print("問題ファイル数:", len(files))
print("問題一覧を作成しました")