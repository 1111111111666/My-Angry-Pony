"""Create lightweight WebP versions of the game's PNG assets.

Usage (inside any Python environment with Pillow):
    python scripts/optimize_images.py
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "frontend" / "assets"


def target_size(path: Path) -> int:
    relative = path.relative_to(ASSETS)
    folder = relative.parts[0]
    name = path.stem

    if folder in {"ponies", "enemies"}:
        return 384
    if folder == "effects":
        return 320
    if folder == "levels":
        return 1280
    if name == "back":
        return 1280
    if folder == "ui":
        return 640
    return 640


def optimize(path: Path) -> tuple[int, int]:
    destination = path.with_suffix(".webp")
    before = path.stat().st_size

    with Image.open(path) as source:
        image = source.convert("RGBA" if "A" in source.getbands() else "RGB")
        limit = target_size(path)
        if max(image.size) > limit:
            image.thumbnail((limit, limit), Image.Resampling.LANCZOS)
        image.save(destination, "WEBP", quality=82, method=6)

    return before, destination.stat().st_size


def main() -> None:
    total_before = 0
    total_after = 0
    for path in sorted(ASSETS.rglob("*.png")):
        before, after = optimize(path)
        total_before += before
        total_after += after
        print(
            f"{path.relative_to(ROOT)}: "
            f"{before / 1024:.1f} -> {after / 1024:.1f} KiB"
        )

    print(
        "TOTAL: "
        f"{total_before / 1024 / 1024:.2f} -> "
        f"{total_after / 1024 / 1024:.2f} MiB"
    )


if __name__ == "__main__":
    main()
