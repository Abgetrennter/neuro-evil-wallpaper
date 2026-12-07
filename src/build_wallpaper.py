import base64
from pathlib import Path

ROOT = Path(r"e:\Code\wallpaper")
WORK = ROOT / "work" / "neuro-sama"
TEMPLATE_PATH = WORK / "template.html"
CUTOUT_PATH = WORK / "char_cutout.png"
META_PATH = WORK / "char_meta.json"
EVIL_CUTOUT_PATH = WORK / "evil_cutout.png"
EVIL_META_PATH = WORK / "evil_meta.json"
OUT_DIR = ROOT / "h5-wallpapers" / "neuro-sama"
OUT_HTML = OUT_DIR / "index.html"


def to_data_uri(path: Path) -> str:
    b64 = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:image/png;base64,{b64}"


def main() -> None:
    for p in (TEMPLATE_PATH, CUTOUT_PATH, META_PATH, EVIL_CUTOUT_PATH, EVIL_META_PATH):
        if not p.exists():
            raise SystemExit(f"Missing required build input: {p}")

    out = TEMPLATE_PATH.read_text(encoding="utf-8")
    out = out.replace("__CHAR_META_JSON__", META_PATH.read_text(encoding="utf-8").strip())
    out = out.replace("__CHAR_IMG_DATA_URI__", to_data_uri(CUTOUT_PATH))
    out = out.replace("__EVIL_META_JSON__", EVIL_META_PATH.read_text(encoding="utf-8").strip())
    out = out.replace("__EVIL_IMG_DATA_URI__", to_data_uri(EVIL_CUTOUT_PATH))

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    OUT_HTML.write_text(out, encoding="utf-8")
    print(f"Built {OUT_HTML} ({OUT_HTML.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
