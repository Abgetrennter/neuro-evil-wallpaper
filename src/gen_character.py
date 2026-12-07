import base64
import json
import os
from pathlib import Path
import requests

ROOT = Path(r"e:\Code\wallpaper")
ENV_PATH = ROOT / ".env"
SRC_IMG = ROOT / "ChatGPT Image 2026年5月23日 01_16_41.png"
OUT_DIR = ROOT / "work" / "neuro-sama"
OUT_IMG = OUT_DIR / "char_raw.png"


def load_env(path: Path) -> dict[str, str]:
    env: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k = k.strip()
        v = v.strip().strip('"').strip("'")
        env[k] = v
    return env


PROMPT = (
    "Edit this image to isolate ONLY the anime girl character (Neuro-sama) in her EXACT original "
    "position, scale, framing, head tilt, facial expression, blue eyes, low-poly geometric faceted "
    "shading style, light brown twin-tails hair, red left hair bow, small right heart hairpin, "
    "teal neck ribbon bow, beige blazer, dark circular 'NEURO' brain badge, red heart pin, and "
    "black star pin. Completely REMOVE all background and foreground graphic design elements: "
    "remove the black background, all red concentric target rings, all diagonal red/cream/blue "
    "stripes, all English/Russian/binary text, the triangle brain logo, the entire bottom-left red "
    "'GODDESS ONLINE' wedge, and the entire bottom-right blue 'DATA FLOW' rail. "
    "Cleanly reconstruct and extend the parts of her lower-left flowing hair tips, lower blazer, "
    "and lower-right hair/sleeve that were previously covered by the red wedge and blue rail, "
    "continuing them naturally in the exact same sharp low-poly geometric faceted anime style. "
    "Place her against a completely flat, uniform, solid pure bright magenta (#FF00FF) background "
    "with zero gradients, zero drop shadows, zero paper texture, and razor-sharp edges."
)


def call_edits(base_url: str, api_key: str, size: str) -> requests.Response:
    url = f"{base_url.rstrip('/')}/v1/images/edits"
    headers = {"Authorization": f"Bearer {api_key}"}
    with SRC_IMG.open("rb") as f:
        files = {
            "image": (SRC_IMG.name, f, "image/png"),
        }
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
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    env = load_env(ENV_PATH)
    api_key = env.get("PACKY_API_KEY", "")
    base_url = env.get("PACKY_API_BASE_URL", "https://cf.api.fan")
    if not api_key:
        raise SystemExit("PACKY_API_KEY missing in .env")

    print(f"Calling {base_url.rstrip('/')}/v1/images/edits with size=2048x1152 ...")
    resp = call_edits(base_url, api_key, "2048x1152")
    if resp.status_code == 400:
        print(f"HTTP 400 on size=2048x1152: {resp.text[:400]}")
        print("Retrying once with size=auto ...")
        resp = call_edits(base_url, api_key, "auto")

    if resp.status_code != 200:
        raise SystemExit(f"Request failed: HTTP {resp.status_code} -> {resp.text[:800]}")

    payload = resp.json()
    item = payload["data"][0]
    if "b64_json" in item and item["b64_json"]:
        raw = base64.b64decode(item["b64_json"])
        OUT_IMG.write_bytes(raw)
        print(f"Saved b64_json image ({len(raw)} bytes) -> {OUT_IMG}")
    elif "url" in item and item["url"]:
        dl = requests.get(item["url"], timeout=(30, 300))
        dl.raise_for_status()
        OUT_IMG.write_bytes(dl.content)
        print(f"Downloaded image ({len(dl.content)} bytes) -> {OUT_IMG}")
    else:
        raise SystemExit(f"Unexpected response payload keys: {list(item.keys())}")

    if "revised_prompt" in item:
        (OUT_DIR / "revised_prompt.txt").write_text(str(item["revised_prompt"]), encoding="utf-8")


if __name__ == "__main__":
    main()
