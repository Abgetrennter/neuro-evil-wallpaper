import base64
from pathlib import Path
import requests

ROOT = Path(r"e:\Code\wallpaper")
ENV_PATH = ROOT / ".env"
WORK = ROOT / "work" / "neuro-sama"
ANCHOR_IMG = WORK / "char_raw.png"
REF_EVIL = ROOT / "Illustration_Evil_v2_Witche.png"
OUT_IMG = WORK / "evil_raw.png"


def load_env(path: Path) -> dict[str, str]:
    env: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip().strip('"').strip("'")
    return env


PROMPT = (
    "Edit Image 1 using Image 2 as the character/outfit reference. "
    "Strictly preserve Image 1's EXACT head position, face contour, eye coordinates, head tilt, "
    "camera framing, scale, flowing light-brown twin-tails silhouette, sharp low-poly geometric "
    "faceted anime shading style, and completely flat solid pure bright magenta (#FF00FF) background. "
    "Transform the character into Evil Neuro from Image 2: "
    "1) Replace her blue eyes with intense deep crimson-red eyes and give her a subtle mischievous, "
    "confident smirk instead of a neutral pout. "
    "2) Give her dark crimson-red ribbon bows on BOTH left and right twin-tails, and replace the "
    "cream heart hairpin on the right side with a matte black hollow heart-shaped hairpin (as in Image 2). "
    "3) Replace her beige school blazer, collar, and teal bow with Evil's black Gothic off-shoulder "
    "dress from Image 2: white ruffled collar/shoulder lace trim, a large dark crimson-red neck ribbon "
    "bow, vertical white lace trim down the center front with tiny red heart buttons, and black sleeves "
    "rendered in the EXACT same sharp low-poly geometric faceted shading style as Image 1. "
    "Zero text, zero background patterns, zero drop shadows, crisp silhouette edges against pure flat #FF00FF magenta."
)


def call_edits(base_url: str, api_key: str, field_name: str, size: str) -> requests.Response:
    url = f"{base_url.rstrip('/')}/v1/images/edits"
    headers = {"Authorization": f"Bearer {api_key}"}
    with ANCHOR_IMG.open("rb") as f1, REF_EVIL.open("rb") as f2:
        files = [
            (field_name, (ANCHOR_IMG.name, f1, "image/png")),
            (field_name, (REF_EVIL.name, f2, "image/png")),
        ]
        data = {
            "model": "gpt-image-2.6-sunburst",
            "prompt": PROMPT,
            "n": "1",
            "size": size,
            "quality": "high",
            "output_format": "png",
        }
        return requests.post(url, headers=headers, files=files, data=data, timeout=(30, 600))


def main() -> None:
    if not ANCHOR_IMG.exists() or not REF_EVIL.exists():
        raise SystemExit("Missing input images")
    env = load_env(ENV_PATH)
    api_key = env.get("PACKY_API_KEY", "")
    base_url = env.get("PACKY_API_BASE_URL", "https://cf.api.fan")
    if not api_key:
        raise SystemExit("PACKY_API_KEY missing in .env")

    field_name = "image[]"
    size = "2048x1152"
    print(f"Calling {base_url.rstrip('/')}/v1/images/edits field={field_name} size={size} ...")
    resp = call_edits(base_url, api_key, field_name, size)

    if resp.status_code == 400 and ("image[]" in resp.text or "image" in resp.text.lower()):
        print(f"HTTP 400 on field={field_name}: {resp.text[:300]}")
        field_name = "image"
        print(f"Retrying with field={field_name} size={size} ...")
        resp = call_edits(base_url, api_key, field_name, size)

    if resp.status_code == 400:
        print(f"HTTP 400 on size={size}: {resp.text[:300]}")
        size = "auto"
        print(f"Retrying with field={field_name} size={size} ...")
        resp = call_edits(base_url, api_key, field_name, size)

    if resp.status_code != 200:
        raise SystemExit(f"Request failed: HTTP {resp.status_code} -> {resp.text[:800]}")

    payload = resp.json()
    item = payload["data"][0]
    if item.get("b64_json"):
        raw = base64.b64decode(item["b64_json"])
        OUT_IMG.write_bytes(raw)
        print(f"Saved b64_json image ({len(raw)} bytes) -> {OUT_IMG}")
    elif item.get("url"):
        dl = requests.get(item["url"], timeout=(30, 300))
        dl.raise_for_status()
        OUT_IMG.write_bytes(dl.content)
        print(f"Downloaded image ({len(dl.content)} bytes) -> {OUT_IMG}")
    else:
        raise SystemExit(f"Unexpected payload keys: {list(item.keys())}")

    if "revised_prompt" in item:
        (WORK / "evil_revised_prompt.txt").write_text(str(item["revised_prompt"]), encoding="utf-8")


if __name__ == "__main__":
    main()
