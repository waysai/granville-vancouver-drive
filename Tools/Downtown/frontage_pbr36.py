"""Drive36 Phase 3: Synthesize DirectX Normal (T_Frontage_N.png) & Wet Glass/Masonry Roughness (T_Frontage_R.png)
from Tools/Downtown/T_Frontage.png (4096x2048) so EVERY outer Downtown building catches realistic wet specular sheen
and 3D window-frame / mullion / sill relief at zero extra geometry cost (CAD $0, 100% original procedural).

Run from project root:
    uv run --no-project --with numpy --with pillow python Tools/Downtown/frontage_pbr36.py
"""

from pathlib import Path
import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent


def main() -> None:
    src = HERE / "T_Frontage.png"
    assert src.exists(), f"Missing {src}"
    img = Image.open(src).convert("RGB")
    arr = np.asarray(img, dtype=np.float32) / 255.0  # (H, W, 3)
    h, w, _ = arr.shape

    # Luminance for crisp architectural relief Sobel gradients
    lum = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]

    # Sobel derivatives (dx, dy) with clamped borders
    pad = np.pad(lum, 1, mode="edge")
    gx = (
        (pad[:-2, 2:] + 2.0 * pad[1:-1, 2:] + pad[2:, 2:])
        - (pad[:-2, :-2] + 2.0 * pad[1:-1, :-2] + pad[2:, :-2])
    )
    gy = (
        (pad[2:, :-2] + 2.0 * pad[2:, 1:-1] + pad[2:, 2:])
        - (pad[:-2, :-2] + 2.0 * pad[:-2, 1:-1] + pad[:-2, 2:])
    )

    # DirectX Normal map (X right, Y down, Z up) — crisp bevels around frames, mullions, awnings & shelves
    strength = 2.6
    nx = -gx * strength
    ny = gy * strength
    nz = np.ones_like(lum)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz)
    nx *= inv_len
    ny *= inv_len
    nz *= inv_len

    nor = np.stack([nx * 0.5 + 0.5, ny * 0.5 + 0.5, nz * 0.5 + 0.5], axis=-1)
    nor_u8 = np.clip(nor * 255.0, 0, 255).astype(np.uint8)
    out_n = HERE / "T_Frontage_N.png"
    Image.fromarray(nor_u8, mode="RGB").save(out_n, optimize=True)

    # Roughness map:
    #   - Glossy wet glass panes (lit interiors & smooth dark glass) -> low roughness (~0.10 - 0.16)
    #   - High-gradient mullions / frames / trim edges -> satin metal/paint (~0.38 - 0.52)
    #   - Matte architectural concrete/brick spandrels -> higher roughness (~0.56 - 0.68)
    edge_mag = np.clip(np.sqrt(gx * gx + gy * gy) * 2.2, 0.0, 1.0)
    sat = np.max(arr, axis=-1) - np.min(arr, axis=-1)
    # Smooth glass panes have low local gradient; bright warm interiors & tinted dark glass look sleek & reflective
    is_glass = np.clip(1.0 - edge_mag * 1.4, 0.0, 1.0)
    rough = 0.54 - 0.40 * is_glass + 0.18 * edge_mag - 0.06 * np.clip(sat * 1.8, 0.0, 1.0)
    # Subtle vertical rain-streak roughness variation so wet skyscrapers shimmer organically
    xs = np.linspace(0.0, 64.0 * np.pi, w, dtype=np.float32)
    streak = 0.03 * np.sin(xs) * np.sin(xs * 0.37 + 1.1)
    rough = np.clip(rough + streak[None, :], 0.08, 0.72)

    rough_u8 = np.clip(rough * 255.0, 0, 255).astype(np.uint8)
    out_r = HERE / "T_Frontage_R.png"
    Image.fromarray(rough_u8, mode="L").save(out_r, optimize=True)

    print(
        f"FRONTAGE_PBR36_OK size={w}x{h} "
        f"normal={out_n.stat().st_size/1024:.1f}KB rough={out_r.stat().st_size/1024:.1f}KB "
        f"rough_mean={float(rough.mean()):.3f}"
    )


if __name__ == "__main__":
    main()
