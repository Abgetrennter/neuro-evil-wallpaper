import json
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage

ROOT = Path(r"e:\Code\wallpaper")
WORK = ROOT / "work" / "neuro-sama"
CHAR_CUTOUT = WORK / "char_cutout.png"
CHAR_META = WORK / "char_meta.json"
DENOISED_EVIL = WORK / "denoised" / "evil_raw_esrgan60_l0.png"
OUT_CUTOUT = WORK / "evil_cutout.png"
OUT_META = WORK / "evil_meta.json"
OUT_PREVIEW = WORK / "evil_matte_preview.png"


def compute_evil_alignment(evil_im: Image.Image) -> tuple[float, float, float]:
    """Align Evil portrait 1:1 onto Neuro's exact 1920x1080 rendered eye & head coordinates."""
    char_meta = json.loads(CHAR_META.read_text(encoding="utf-8"))
    neuro_rect = char_meta["alignedRect1080"]
    neuro_cut = Image.open(CHAR_CUTOUT).convert("RGBA")

    # Place Neuro cutout at her exact 1920x1080 position
    neuro_canvas = Image.new("RGBA", (1920, 1080), (0, 0, 0, 0))
    nc_resized = neuro_cut.resize((round(neuro_rect["w"]), round(neuro_rect["h"])), Image.LANCZOS)
    neuro_canvas.alpha_composite(nc_resized, (round(neuro_rect["x"]), round(neuro_rect["y"])))
    na = np.asarray(neuro_canvas)

    # Neuro blue eyes in central face ROI
    n_roi = na[220:460, 820:1180]
    nys, nxs = np.where((n_roi[:, :, 3] > 200) & (n_roi[:, :, 2] > n_roi[:, :, 0].astype(int) + 35) & (n_roi[:, :, 2] > 110))
    n_eye = (float(nxs.mean() + 820), float(nys.mean() + 220))
    n_eye_span_x = float(nxs.max() - nxs.min())

    # Scale Evil source to 1920x1080 for direct comparison
    evil_1080 = evil_im.resize((1920, 1080), Image.LANCZOS)
    ea = np.asarray(evil_1080)
    # Evil crimson eyes strictly inside central face ROI (excludes side hair bows)
    e_roi = ea[250:420, 870:1145]
    eys, exs = np.where(
        (e_roi[:, :, 0] > e_roi[:, :, 1].astype(int) + 45)
        & (e_roi[:, :, 0] > e_roi[:, :, 2].astype(int) + 35)
        & (e_roi[:, :, 0] > 90)
    )
    e_eye = (float(exs.mean() + 870), float(eys.mean() + 250))
    e_eye_span_x = float(exs.max() - exs.min())

    scale = float(np.clip(n_eye_span_x / max(e_eye_span_x, 1.0), 0.96, 1.04))
    dx = n_eye[0] - e_eye[0] * scale
    dy = n_eye[1] - e_eye[1] * scale
    print(f"Neuro eye={n_eye} spanX={n_eye_span_x:.1f} | Evil eye={e_eye} spanX={e_eye_span_x:.1f}")
    return scale, float(dx), float(dy)


def main() -> None:
    if not DENOISED_EVIL.exists():
        raise SystemExit(f"Missing denoised Evil image: {DENOISED_EVIL}")

    im = Image.open(DENOISED_EVIL).convert("RGB")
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
    print(f"Detected Evil bg RGB median: {bg_rgb.round(1).tolist()}")

    diff = rgb - bg_rgb[None, None, :]
    dist = np.linalg.norm(diff, axis=2)
    m_score = np.minimum(rgb[:, :, 0], rgb[:, :, 2]) - rgb[:, :, 1]

    # Strictly key on magenta excess (protects dark crimson eyes/bows & black/white dress)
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

    interior_pockets = (dist < 110.0) & (m_score > 55.0)
    bg_mask = bg_mask | interior_pockets

    fg_raw = ~bg_mask
    fg_lbl, n_fg = ndimage.label(fg_raw)
    if n_fg > 1:
        sizes = np.bincount(fg_lbl.ravel())
        keep = sizes >= 220
        keep[0] = False
        fg_raw = keep[fg_lbl]
        bg_mask = ~fg_raw

    dist_fg = ndimage.distance_transform_edt(fg_raw)
    dist_bg = ndimage.distance_transform_edt(~fg_raw)

    alpha = np.where(fg_raw, 1.0, 0.0).astype(np.float32)

    edge_band = (dist_fg > 0) & (dist_fg <= 2.0)
    ramp = np.clip((dist_fg - 0.25) / 1.6, 0.0, 1.0)
    magenta_ratio = np.clip((m_score - 6.0) / 85.0, 0.0, 1.0)
    alpha[edge_band] = np.clip(ramp[edge_band] * (1.0 - 0.85 * magenta_ratio[edge_band]), 0.0, 1.0)

    wisp_band = (dist_fg > 0) & (dist_fg <= 5.0) & (m_score > 22.0)
    alpha[wisp_band] = np.minimum(alpha[wisp_band], np.clip(1.0 - (m_score[wisp_band] - 22.0) / 55.0, 0.0, 1.0))

    outer_band = (dist_bg > 0) & (dist_bg <= 1.2) & (m_score < 110.0)
    alpha[outer_band] = np.clip((1.0 - dist_bg[outer_band] / 1.2) * (1.0 - m_score[outer_band] / 120.0), 0.0, 0.55)

    despill_zone = ((dist_fg <= 5.5) | outer_band | (m_score > 16.0)) & (alpha > 0.01)
    rgb_clean = rgb.copy()

    mask_semi = despill_zone & (alpha > 0.08) & (alpha < 0.99)
    for c in range(3):
        unmixed = (rgb_clean[:, :, c] - (1.0 - alpha) * bg_rgb[c]) / np.maximum(alpha, 0.2)
        rgb_clean[:, :, c] = np.where(mask_semi, np.clip(unmixed, 0.0, 255.0), rgb_clean[:, :, c])

    spill2 = np.maximum(0.0, np.minimum(rgb_clean[:, :, 0], rgb_clean[:, :, 2]) - rgb_clean[:, :, 1])
    apply_spill = despill_zone & (spill2 > 2.0)
    # Remove blue/magenta spike cleanly while keeping warm R >= G so edges never turn olive-green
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

    scale, dx1080, dy1080 = compute_evil_alignment(im)
    print(f"Evil Alignment at 1920x1080: scale={scale:.4f}, dx={dx1080:.1f}, dy={dy1080:.1f}")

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
    print(f"Saved Evil cutout ({OUT_CUTOUT.stat().st_size} bytes, {cw}x{ch}) -> {OUT_CUTOUT}")

    # Split background check + 50% overlay over Neuro cutout
    pw, ph = 1920, 1080
    preview = Image.new("RGBA", (pw, ph), (4, 10, 7, 255))
    cream_half = Image.new("RGBA", (pw // 2, ph), (230, 220, 197, 255))
    preview.paste(cream_half, (pw // 2, 0))
    resized_evil = crop.resize((round(rw), round(rh)), Image.LANCZOS)
    preview.alpha_composite(resized_evil, (round(rx), round(ry)))

    char_meta = json.loads(CHAR_META.read_text(encoding="utf-8"))
    nr = char_meta["alignedRect1080"]
    neuro_cut = Image.open(CHAR_CUTOUT).convert("RGBA").resize((round(nr["w"]), round(nr["h"])), Image.LANCZOS)
    neuro_bg = Image.new("RGBA", (pw, ph), (9, 9, 11, 255))
    neuro_bg.alpha_composite(neuro_cut, (round(nr["x"]), round(nr["y"])))

    evil_bg = Image.new("RGBA", (pw, ph), (4, 10, 7, 255))
    evil_bg.alpha_composite(resized_evil, (round(rx), round(ry)))
    overlay = Image.blend(neuro_bg, evil_bg, 0.5)

    combined = Image.new("RGBA", (pw, ph * 2))
    combined.paste(preview, (0, 0))
    combined.paste(overlay, (0, ph))
    combined.convert("RGB").save(OUT_PREVIEW, format="PNG")
    print(f"Saved preview -> {OUT_PREVIEW}")


if __name__ == "__main__":
    main()
