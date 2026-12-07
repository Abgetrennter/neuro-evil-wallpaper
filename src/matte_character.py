import json
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage

ROOT = Path(r"e:\Code\wallpaper")
WORK = ROOT / "work" / "neuro-sama"
SRC_POSTER = ROOT / "ChatGPT Image 2026年5月23日 01_16_41.png"
DENOISED_IMG = WORK / "denoised" / "char_raw_esrgan60_l0.png"
OUT_CUTOUT = WORK / "char_cutout.png"
OUT_META = WORK / "char_meta.json"
OUT_PREVIEW = WORK / "matte_preview.png"


def compute_alignment_offset(cutout_full_size: tuple[int, int]) -> tuple[float, float, float]:
    """Compare eye & bow centers against original poster at 1920x1080."""
    src = Image.open(SRC_POSTER).convert("RGB").resize((1920, 1080), Image.LANCZOS)
    gen = Image.open(DENOISED_IMG).convert("RGB").resize((1920, 1080), Image.LANCZOS)
    a = np.asarray(src)
    b = np.asarray(gen)

    def eye_center(arr: np.ndarray) -> tuple[float, float]:
        roi = arr[200:450, 700:1300]
        ys, xs = np.where((roi[:, :, 2] > roi[:, :, 0].astype(int) + 35) & (roi[:, :, 2] > 110))
        return float(xs.mean() + 700), float(ys.mean() + 200)

    def bow_center(arr: np.ndarray) -> tuple[float, float]:
        roi = arr[500:850, 600:1150]
        ys, xs = np.where(
            (roi[:, :, 1] > roi[:, :, 0].astype(int) + 20)
            & (roi[:, :, 2] > roi[:, :, 0].astype(int) + 10)
            & (roi[:, :, 1] > 70)
        )
        return float(xs.mean() + 600), float(ys.mean() + 500)

    se, sb = eye_center(a), bow_center(a)
    ge, gb = eye_center(b), bow_center(b)
    s_span = np.hypot(sb[0] - se[0], sb[1] - se[1])
    g_span = np.hypot(gb[0] - ge[0], gb[1] - ge[1])
    scale = float(np.clip(s_span / max(g_span, 1.0), 0.94, 1.06))
    # Weighted anchor between eyes (0.7) and bow (0.3)
    dx = (se[0] - ge[0] * scale) * 0.7 + (sb[0] - gb[0] * scale) * 0.3
    dy = (se[1] - ge[1] * scale) * 0.7 + (sb[1] - gb[1] * scale) * 0.3
    return scale, float(dx), float(dy)


def main() -> None:
    if not DENOISED_IMG.exists():
        raise SystemExit(f"Missing denoised image: {DENOISED_IMG}")

    im = Image.open(DENOISED_IMG).convert("RGB")
    W, H = im.size
    rgb = np.asarray(im, dtype=np.float32)

    border_pixels = np.concatenate(
        [
            rgb[:12, :, :].reshape(-1, 3),
            rgb[:, :12, :].reshape(-1, 3),
            rgb[:, -12:, :].reshape(-1, 3),
        ],
        axis=0,
    )
    bg_rgb = np.median(border_pixels, axis=0)
    print(f"Detected background RGB median: {bg_rgb.round(1).tolist()}")

    diff = rgb - bg_rgb[None, None, :]
    dist = np.linalg.norm(diff, axis=2)
    m_score = np.minimum(rgb[:, :, 0], rgb[:, :, 2]) - rgb[:, :, 1]

    # Broad border-connected background
    cand = (dist < 135.0) & (m_score > 25.0)
    lbl, _ = ndimage.label(cand)
    border_labels = (
        set(np.unique(lbl[0, :]))
        | set(np.unique(lbl[-1, :]))
        | set(np.unique(lbl[:, 0]))
        | set(np.unique(lbl[:, -1]))
    )
    border_labels.discard(0)
    bg_mask = np.isin(lbl, list(border_labels))

    # Enclosed interior pockets between hair strands
    interior_pockets = (dist < 110.0) & (m_score > 55.0)
    bg_mask = bg_mask | interior_pockets

    # Remove tiny isolated fg specks (noise) inside bg
    fg_raw = ~bg_mask
    fg_lbl, n_fg = ndimage.label(fg_raw)
    if n_fg > 1:
        sizes = np.bincount(fg_lbl.ravel())
        keep = sizes >= 96
        keep[0] = False
        fg_raw = keep[fg_lbl]
        bg_mask = ~fg_raw

    dist_fg = ndimage.distance_transform_edt(fg_raw)
    dist_bg = ndimage.distance_transform_edt(~fg_raw)

    alpha = np.where(fg_raw, 1.0, 0.0).astype(np.float32)

    # Smooth 1.8px edge transition + suppress residual magenta on thin hair tips
    edge_band = (dist_fg > 0) & (dist_fg <= 2.0)
    ramp = np.clip((dist_fg - 0.25) / 1.6, 0.0, 1.0)
    magenta_ratio = np.clip((m_score - 6.0) / 85.0, 0.0, 1.0)
    alpha[edge_band] = np.clip(ramp[edge_band] * (1.0 - 0.85 * magenta_ratio[edge_band]), 0.0, 1.0)

    # Also catch any thin edge wisps within 5px that still have magenta cast
    wisp_band = (dist_fg > 0) & (dist_fg <= 5.0) & (m_score > 22.0)
    alpha[wisp_band] = np.minimum(alpha[wisp_band], np.clip(1.0 - (m_score[wisp_band] - 22.0) / 55.0, 0.0, 1.0))

    outer_band = (dist_bg > 0) & (dist_bg <= 1.2) & (m_score < 110.0)
    alpha[outer_band] = np.clip((1.0 - dist_bg[outer_band] / 1.2) * (1.0 - m_score[outer_band] / 120.0), 0.0, 0.55)

    # Despill across edge zone (up to 5.5px inward) + any remaining magenta-tinted pixels near background
    despill_zone = ((dist_fg <= 5.5) | outer_band | (m_score > 16.0)) & (alpha > 0.01)
    rgb_clean = rgb.copy()

    mask_semi = despill_zone & (alpha > 0.08) & (alpha < 0.99)
    for c in range(3):
        unmixed = (rgb_clean[:, :, c] - (1.0 - alpha) * bg_rgb[c]) / np.maximum(alpha, 0.2)
        rgb_clean[:, :, c] = np.where(mask_semi, np.clip(unmixed, 0.0, 255.0), rgb_clean[:, :, c])

    spill2 = np.maximum(0.0, np.minimum(rgb_clean[:, :, 0], rgb_clean[:, :, 2]) - rgb_clean[:, :, 1])
    apply_spill = despill_zone & (spill2 > 2.0)
    rgb_clean[:, :, 2] = np.where(apply_spill, np.minimum(rgb_clean[:, :, 2], rgb_clean[:, :, 1] * 0.92), rgb_clean[:, :, 2])
    rgb_clean[:, :, 0] = np.where(apply_spill, np.maximum(rgb_clean[:, :, 1] + 6.0, rgb_clean[:, :, 0] - spill2 * 0.45), rgb_clean[:, :, 0])

    a_u8 = np.clip(np.round(alpha * 255.0), 0, 255).astype(np.uint8)
    rgb_u8 = np.clip(np.round(rgb_clean), 0, 255).astype(np.uint8)
    rgb_u8[a_u8 == 0] = 0

    rgba = np.dstack([rgb_u8, a_u8])
    ys, xs = np.where(a_u8 > 8)
    x0 = max(0, int(xs.min()) - 4)
    y0 = max(0, int(ys.min()) - 4)
    x1 = min(W, int(xs.max()) + 5)
    y1 = min(H, int(ys.max()) + 5)

    crop = Image.fromarray(rgba[y0:y1, x0:x1])
    cw, ch = crop.size

    scale, dx1080, dy1080 = compute_alignment_offset((W, H))
    print(f"Alignment at 1920x1080: scale={scale:.4f}, dx={dx1080:.1f}, dy={dy1080:.1f}")

    # Compute exact 1920x1080 destination rect aligned to original poster
    rx = (x0 / W) * 1920.0 * scale + dx1080
    ry = (y0 / H) * 1080.0 * scale + dy1080
    rw = (cw / W) * 1920.0 * scale
    rh = (ch / H) * 1080.0 * scale

    meta = {
        "srcWidth": W,
        "srcHeight": H,
        "bbox": [x0, y0, cw, ch],
        "cutoutSize": [cw, ch],
        "alignedRect1080": {
            "x": round(rx, 2),
            "y": round(ry, 2),
            "w": round(rw, 2),
            "h": round(rh, 2),
        },
        "alignment": {"scale": round(scale, 5), "dx1080": round(dx1080, 2), "dy1080": round(dy1080, 2)},
    }
    OUT_META.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    crop.save(OUT_CUTOUT, format="PNG", optimize=True)
    print(f"Saved cutout ({OUT_CUTOUT.stat().st_size} bytes, {cw}x{ch}) -> {OUT_CUTOUT}")

    pw, ph = 1920, 1080
    preview = Image.new("RGBA", (pw, ph), (9, 9, 11, 255))
    cream_half = Image.new("RGBA", (pw // 2, ph), (230, 220, 197, 255))
    preview.paste(cream_half, (pw // 2, 0))

    resized_cutout = crop.resize((round(rw), round(rh)), Image.LANCZOS)
    preview.alpha_composite(resized_cutout, (round(rx), round(ry)))

    poster = Image.open(SRC_POSTER).convert("RGBA").resize((pw, ph), Image.LANCZOS)
    overlay = Image.blend(poster, preview, 0.5)
    combined = Image.new("RGBA", (pw, ph * 2))
    combined.paste(preview, (0, 0))
    combined.paste(overlay, (0, ph))
    combined.convert("RGB").save(OUT_PREVIEW, format="PNG")
    print(f"Saved preview -> {OUT_PREVIEW}")


if __name__ == "__main__":
    main()
