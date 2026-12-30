#!/usr/bin/env python3
"""Deterministic high-resolution asset generator for TahoeOS 26 (Light/Azure Liquid Glass).

Generates:
  - tahoe-26-light-wave.png (3840x2160) & tahoe-26-light-wave-1080p.png (1920x1080)
  - tahoe-26-dark-wave.png  (3840x2160) & tahoe-26-dark-wave-1080p.png  (1920x1080)
  - tahoe-photo-mountain.png (1024x1024)
  - tahoe-menu-emblem.svg & tahoe-menu-emblem-dark.svg
  - icon-tint-{default,dark,clear,blue}.svg
  - folders/folder-{blue,purple,pink,red,orange,yellow,green,rainbow,grey}.svg
  - folders/glyph-{star,heart,music,code,camera,cloud,bolt,lock,home,doc}.svg
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter
from scipy.ndimage import gaussian_filter

OUT_DIR = Path(__file__).resolve().parent
FOLDERS_DIR = OUT_DIR / "folders"


def smoothstep(edge0: float | np.ndarray, edge1: float | np.ndarray, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - edge0) / (edge1 - edge0 + 1e-8), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def lerp(a: np.ndarray, b: np.ndarray, t: np.ndarray) -> np.ndarray:
    return a * (1.0 - t) + b * t


def rgb(hex_str: str) -> np.ndarray:
    h = hex_str.lstrip("#")
    return np.array([int(h[i:i+2], 16) for i in (0, 2, 4)], dtype=np.float32) / 255.0


def blend(base: np.ndarray, top: np.ndarray, alpha: np.ndarray) -> np.ndarray:
    a = np.clip(alpha, 0.0, 1.0)[..., None]
    return base * (1.0 - a) + top * a


def fbm_noise(
    h: int,
    w: int,
    octaves: int = 5,
    seed: int = 42,
    base_sigma: float = 40.0,
    stretch_x: float = 1.0,
    ridged: bool = False,
) -> np.ndarray:
    rng = np.random.default_rng(seed)
    acc = np.zeros((h, w), dtype=np.float32)
    amp = 1.0
    norm = 0.0
    sigma = base_sigma
    for _ in range(octaves):
        ch = max(4, int(h / max(1.0, sigma * 0.5)))
        cw = max(4, int(w / max(1.0, sigma * 0.5 * stretch_x)))
        coarse = rng.standard_normal((ch, cw)).astype(np.float32)
        img = Image.fromarray(coarse, mode="F").resize((w, h), resample=Image.Resampling.BICUBIC)
        arr = np.asarray(img, dtype=np.float32)
        arr = gaussian_filter(arr, sigma=(max(0.6, sigma * 0.12), max(0.6, sigma * 0.12 * stretch_x)))
        if ridged:
            arr = (arr - arr.min()) / (arr.max() - arr.min() + 1e-6)
            arr = 1.0 - np.abs(arr * 2.0 - 1.0)
            arr = arr * arr
        acc += arr * amp
        norm += amp
        amp *= 0.52
        sigma *= 0.52
    acc /= max(norm, 1e-6)
    acc = (acc - acc.min()) / (acc.max() - acc.min() + 1e-6)
    return acc


def render_tahoe_wave(width: int, height: int, dark: bool = False) -> Image.Image:
    """Render macOS Tahoe 26 flowing diagonal satin blue/cyan/silver/cream wave."""
    # Render at clean working grid then softly upscale if 4K for ultra-smooth gradients & speed
    work_w = min(width, 2560)
    work_h = int(round(work_w * height / width))

    u = np.linspace(0.0, 1.0, work_w, dtype=np.float32)[None, :]
    v = np.linspace(0.0, 1.0, work_h, dtype=np.float32)[:, None]
    U = np.broadcast_to(u, (work_h, work_w))
    V = np.broadcast_to(v, (work_h, work_w))

    # 1. Base sky/atmosphere backdrop (cool sky blue top-left -> creamy silver mid-left -> deep cerulean right)
    if not dark:
        c_top_left = rgb("#569ACA")
        c_top_mid = rgb("#8FC2DF")
        c_cream = rgb("#E9E2CE")
        c_silver = rgb("#CFDDE7")
        c_right_sky = rgb("#2A83C2")
        c_deep_edge = rgb("#0049BD")
    else:
        c_top_left = rgb("#0B2A52")
        c_top_mid = rgb("#16467A")
        c_cream = rgb("#265180")
        c_silver = rgb("#1B3B64")
        c_right_sky = rgb("#08336B")
        c_deep_edge = rgb("#02163D")

    # Vertical sky gradient
    bg = lerp(c_top_left[None, None, :], c_silver[None, None, :], smoothstep(0.0, 0.45, V)[..., None])
    # Warm pale cream-silver glow in mid-left (behind the AI / photo widgets in reference Image 1)
    cream_blob = np.exp(-(((U - 0.16) / 0.34) ** 2 + ((V - 0.46) / 0.25) ** 2))
    cream_band = smoothstep(0.05, 0.55, V) * (1.0 - smoothstep(0.28, 0.72, U))
    bg = blend(bg, c_cream[None, None, :], np.clip(cream_blob * 0.92 + cream_band * 0.35, 0.0, 0.92))

    # Bright icy haze curving through upper center
    sky_haze = np.exp(-(((U - 0.42) / 0.30) ** 2 + ((V - 0.14) / 0.22) ** 2))
    bg = blend(bg, c_top_mid[None, None, :], sky_haze * (0.55 if not dark else 0.45))

    # Right sky darkening into cerulean teal
    bg = blend(bg, c_right_sky[None, None, :], smoothstep(0.45, 0.95, U) * (1.0 - smoothstep(0.25, 0.85, V)) * 0.72)

    # 2. Secondary left-edge swooping cobalt-cyan satin wave (behind mid-left crease)
    sec_crest_v = 0.495 - 0.095 * np.sin(np.clip(U / 0.56, 0.0, 1.0) * math.pi * 0.88) + 0.13 * (U ** 1.65)
    d_sec = V - sec_crest_v
    in_sec = smoothstep(-0.008, 0.010, d_sec) * (1.0 - smoothstep(0.40, 0.66, U))
    sec_t = np.clip(d_sec / 0.28, 0.0, 1.0)
    if not dark:
        sec_col = lerp(rgb("#52BEFC")[None, None, :], rgb("#0060E0")[None, None, :], smoothstep(0.0, 0.34, sec_t)[..., None])
        sec_col = lerp(sec_col, rgb("#0034A6")[None, None, :], smoothstep(0.38, 0.86, sec_t)[..., None])
        sec_rim = np.exp(-((d_sec - 0.006) / 0.022) ** 2) * (1.0 - smoothstep(0.30, 0.58, U))
        sec_col = blend(sec_col, rgb("#C8EEFF")[None, None, :], sec_rim * 0.80)
        sec_alpha = in_sec * (0.97 - 0.10 * smoothstep(0.30, 0.60, U))
        bg = blend(bg, sec_col, sec_alpha)
    else:
        sec_col = lerp(rgb("#1E90FF")[None, None, :], rgb("#0039A0")[None, None, :], smoothstep(0.0, 0.42, sec_t)[..., None])
        sec_col = lerp(sec_col, rgb("#021B5B")[None, None, :], smoothstep(0.46, 0.92, sec_t)[..., None])
        sec_rim = np.exp(-((d_sec - 0.006) / 0.022) ** 2) * (1.0 - smoothstep(0.30, 0.58, U))
        sec_col = blend(sec_col, rgb("#6EC9FF")[None, None, :], sec_rim * 0.58)
        bg = blend(bg, sec_col, in_sec * 0.92)

    # Extra crisp cerulean-azure sweep tucked under cream
    tongue_v = 0.57 - 0.24 * smoothstep(0.0, 0.44, U)
    d_tongue = V - tongue_v
    tongue_mask = np.exp(-((d_tongue - 0.025) / 0.072) ** 2) * smoothstep(-0.04, 0.07, U) * (1.0 - smoothstep(0.26, 0.52, U))
    bg = blend(bg, rgb("#006EF2" if not dark else "#0D6CE8")[None, None, :], tongue_mask * 0.72)

    # 3. Main sweeping diagonal satin glass/silk wave (exact Image 1 S-curve)
    pts_u = np.array([-0.05, 0.00, 0.12, 0.24, 0.35, 0.45, 0.55, 0.64, 0.74, 0.85], dtype=np.float32)
    pts_v = np.array([0.895, 0.860, 0.760, 0.640, 0.505, 0.355, 0.215, 0.112, 0.032, -0.04], dtype=np.float32)
    curve_v = gaussian_filter(np.interp(U, pts_u, pts_v).astype(np.float32), sigma=(0.0, work_w * 0.032))

    # Signed perpendicular distance (positive = below/right of the main ridge crease)
    dv_du = np.gradient(curve_v, axis=1) * (work_w / max(work_h, 1))
    perp_scale = np.sqrt(1.0 + dv_du * dv_du)
    d_main = (V - curve_v) / perp_scale
    in_main = smoothstep(-0.003, 0.004, d_main)

    # Interior silk fold ridge
    inner_pts_u = np.array([-0.05, 0.10, 0.30, 0.48, 0.66, 0.84, 1.05], dtype=np.float32)
    inner_pts_v = np.array([0.92, 0.82, 0.66, 0.49, 0.32, 0.19, 0.13], dtype=np.float32)
    inner_v = gaussian_filter(np.interp(U, inner_pts_u, inner_pts_v).astype(np.float32), sigma=(0.0, work_w * 0.05))
    d_inner = V - inner_v

    # Flowing upper-right satin drape (soft teal-cyan highlights over cerulean/cobalt)
    upper_pts_u = np.array([0.38, 0.55, 0.72, 0.88, 1.05], dtype=np.float32)
    upper_pts_v = np.array([0.36, 0.20, 0.11, 0.06, 0.045], dtype=np.float32)
    upper_v = gaussian_filter(np.interp(U, upper_pts_u, upper_pts_v).astype(np.float32), sigma=(0.0, work_w * 0.05))
    d_upper = V - upper_v

    if not dark:
        c_ice_edge = rgb("#BFE6FD")
        c_azure_bright = rgb("#2899F4")
        c_cobalt_vivid = rgb("#0060E6")
        c_royal_deep = rgb("#0039B2")
        c_velvet_navy = rgb("#00268F")
        c_teal_soft = rgb("#1E88C7")
        c_teal_light = rgb("#70C1E6")
        c_left_sage = rgb("#B1C9D4")
        c_left_sage_deep = rgb("#6A96B0")
        c_right_ice = rgb("#C5D7EA")
        c_right_ice_mid = rgb("#82A7CE")
    else:
        c_ice_edge = rgb("#4BB2FF")
        c_azure_bright = rgb("#0F6CE0")
        c_cobalt_vivid = rgb("#0043B8")
        c_royal_deep = rgb("#002373")
        c_velvet_navy = rgb("#00144A")
        c_teal_soft = rgb("#0F5E9C")
        c_teal_light = rgb("#2B8EC7")
        c_left_sage = rgb("#163963")
        c_left_sage_deep = rgb("#0A2145")
        c_right_ice = rgb("#20497D")
        c_right_ice_mid = rgb("#0C2A5A")

    # Base velvet blue gradient inside main fold
    main_col = lerp(c_azure_bright[None, None, :], c_cobalt_vivid[None, None, :], smoothstep(0.0, 0.15, d_main)[..., None])
    main_col = lerp(main_col, c_royal_deep[None, None, :], smoothstep(0.13, 0.44, d_main)[..., None])
    main_col = lerp(main_col, c_velvet_navy[None, None, :], smoothstep(0.38, 0.72, d_main)[..., None])

    # Silky luminous cyan-cerulean band sweeping through the center of the main fold
    cyan_sheen = np.exp(-((d_main - 0.088) / 0.108) ** 2) * (0.74 + 0.26 * np.sin((U - 0.22) * 3.1))
    main_col = blend(main_col, c_azure_bright[None, None, :], cyan_sheen * (0.80 if not dark else 0.62))

    # Dramatic deep cobalt velvet pocket (center-left to bottom-center belly)
    belly_mask = np.exp(-(((U - 0.56) / 0.36) ** 2 + ((V - 0.70) / 0.30) ** 2))
    main_col = blend(main_col, c_velvet_navy[None, None, :], belly_mask * (0.82 if not dark else 0.88))

    # Soft sweeping teal/cerulean upper-right ribbon folds (behind Control Center)
    ur_zone = smoothstep(0.44, 0.68, U) * (1.0 - smoothstep(0.20, 0.58, V))
    ur_fold1 = np.exp(-((d_upper - 0.045) / 0.115) ** 2) * ur_zone
    ur_fold2 = np.exp(-((d_upper - 0.21) / 0.125) ** 2) * ur_zone
    main_col = blend(main_col, c_teal_soft[None, None, :], ur_fold1 * 0.88)
    main_col = blend(main_col, c_teal_light[None, None, :], np.exp(-((d_upper - 0.015) / 0.048) ** 2) * ur_zone * 0.78)
    main_col = blend(main_col, c_cobalt_vivid[None, None, :], ur_fold2 * 0.50)

    # Diagonal silk highlight sweep across middle-right
    silk_sweep = np.exp(-((d_inner - 0.012) / 0.078) ** 2) * smoothstep(0.30, 0.58, U)
    main_col = blend(main_col, c_ice_edge[None, None, :], silk_sweep * (0.48 if not dark else 0.36))

    # Luminous icy-white specular sheen hugging the upper slope inside the main ridge
    slope_spec = np.exp(-((d_main - 0.022) / 0.048) ** 2) * (0.88 - 0.20 * smoothstep(0.66, 0.96, U))
    main_col = blend(main_col, c_ice_edge[None, None, :], slope_spec * (0.80 if not dark else 0.60))

    # Crisp velvet crease shadow right next to specular ridge
    crease_shadow = np.exp(-((d_main - 0.010) / 0.015) ** 2)
    main_col = blend(main_col, rgb("#002070" if not dark else "#000C2E")[None, None, :], crease_shadow * 0.38)

    # Lower-right smooth sweeping parabolic icy pearl-blue wedge (matches Image 1!)
    lr_t = np.clip((U - 0.65) / 0.35, 0.0, 1.0)
    lr_v = 1.03 - 0.54 * np.power(lr_t, 0.78)
    d_lr = V - lr_v
    in_lr = smoothstep(-0.075, 0.055, d_lr) * smoothstep(0.58, 0.72, U)
    lr_col = lerp(c_right_ice_mid[None, None, :], c_right_ice[None, None, :], smoothstep(-0.02, 0.28, d_lr)[..., None])
    main_col = blend(main_col, lr_col, in_lr * (0.96 if not dark else 0.82))

    # Lower-left silky icy-sage ribbon strictly tucked beneath the diagonal crease curve
    ll_right_edge = 0.14 + 0.44 * np.power(np.clip((V - 0.70) / 0.30, 0.0, 1.0), 1.08)
    in_ll = (
        smoothstep(0.0, 0.012, d_main)
        * smoothstep(0.71, 0.80, V)
        * (1.0 - smoothstep(-0.05, 0.10, U - ll_right_edge))
    )
    ll_col = lerp(c_left_sage_deep[None, None, :], c_left_sage[None, None, :], smoothstep(0.70, 0.99, V)[..., None])
    ll_col = blend(ll_col, rgb("#E1EDF2" if not dark else "#2C639E")[None, None, :], np.exp(-((d_main - 0.016) / 0.042) ** 2) * 0.58)
    main_col = blend(main_col, ll_col, in_ll * 0.90)

    # Subtle specular silky wave micro-ripples along the diagonal flow
    flow_coord = U * 0.72 + V * 0.55
    cross_coord = -U * 0.55 + V * 0.72
    silk_ripple = (
        0.5
        + 0.28 * np.sin(cross_coord * 14.0 + 1.4 * np.sin(flow_coord * 4.5))
        + 0.22 * np.sin(cross_coord * 25.0 - 0.9 * flow_coord * 6.0)
    )
    main_col = np.clip(main_col + (silk_ripple[..., None] - 0.5) * (0.028 if not dark else 0.020), 0.0, 1.0)

    # Composite main ribbon over sky/cream background
    img = blend(bg, main_col, in_main)

    # 4. Signature Tahoe 26 crisp razor-thin luminous white-cyan highlight along the main crease
    razor_w = 0.0028 if not dark else 0.0026
    razor = np.exp(-((d_main - 0.0008) / razor_w) ** 2)
    razor_halo = np.exp(-((d_main - 0.0028) / 0.014) ** 2)
    dark_lip = np.exp(-((d_main + 0.0038) / 0.0075) ** 2)
    img = blend(img, rgb("#1B56A2" if not dark else "#00143D")[None, None, :], dark_lip * 0.45)
    img = blend(img, rgb("#C9ECFF" if not dark else "#5BC4FF")[None, None, :], razor_halo * (0.56 if not dark else 0.44))
    img = blend(img, rgb("#F7FCFF" if not dark else "#C2EBFF")[None, None, :], razor * (0.96 if not dark else 0.84))

    # 5. Subtle smooth atmospheric lighting & fine dither to eliminate 8-bit banding
    rad = np.sqrt(((U - 0.48) / 0.72) ** 2 + ((V - 0.46) / 0.70) ** 2)
    vig = 1.0 - (0.04 if not dark else 0.14) * np.clip(rad - 0.55, 0.0, 1.0) ** 1.6
    img *= vig[..., None]

    rng = np.random.default_rng(2026 if not dark else 2027)
    dither = (rng.random((work_h, work_w, 1), dtype=np.float32) - 0.5) / 255.0 * 0.75
    img_u8 = np.clip((img + dither) * 255.0, 0, 255).astype(np.uint8)

    pil_img = Image.fromarray(img_u8, mode="RGB")
    if (work_w, work_h) != (width, height):
        pil_img = pil_img.resize((width, height), resample=Image.Resampling.BICUBIC)
    return pil_img


def render_mountain_photo(size: int = 1024) -> Image.Image:
    """Render photorealistic alpine ridge landscape matching Image 1's 2x2 photo widget."""
    h = w = size
    u = np.linspace(0.0, 1.0, w, dtype=np.float32)[None, :]
    v = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    U = np.broadcast_to(u, (h, w))
    V = np.broadcast_to(v, (h, w))

    # Crisp high-altitude sky gradient (deep alpine blue -> pale horizon haze)
    sky = lerp(rgb("#4D729B")[None, None, :], rgb("#8FB0CA")[None, None, :], smoothstep(0.0, 0.36, V)[..., None])
    sky = lerp(sky, rgb("#C7D6DF")[None, None, :], smoothstep(0.24, 0.54, V)[..., None])

    # Horizontally stretched layered stratocumulus clouds (authentic mountain sky)
    n_c1 = fbm_noise(h, w, octaves=5, seed=108, base_sigma=90.0, stretch_x=3.4)
    n_c2 = fbm_noise(h, w, octaves=4, seed=209, base_sigma=36.0, stretch_x=2.6)
    cloud_field = n_c1 * 0.72 + n_c2 * 0.28
    # Concentrate cloud bank gracefully across upper-middle sky
    band_env = np.exp(-((V - 0.24) / 0.22) ** 2) * 0.85 + (1.0 - smoothstep(0.18, 0.50, V)) * 0.45
    cloud_density = smoothstep(0.42, 0.76, cloud_field) * np.clip(band_env, 0.0, 1.0)
    # Natural top-down sunlit cloud shading (gentle multiplier for soft feathery clouds)
    cloud_grad = np.gradient(gaussian_filter(cloud_field, sigma=3.5), axis=0) * 18.0
    cloud_lit = np.clip(0.62 - cloud_grad + (n_c2 - 0.5) * 0.25 - smoothstep(0.15, 0.44, V) * 0.22, 0.0, 1.0)
    cloud_col = lerp(rgb("#6E8091")[None, None, :], rgb("#EBF0F4")[None, None, :], cloud_lit[..., None])
    img = blend(sky, cloud_col, gaussian_filter(cloud_density, sigma=2.2) * 0.88)

    # Ridged multifractal alpine terrain textures (softened for photorealistic atmospheric depth)
    n_ridge = gaussian_filter(fbm_noise(h, w, octaves=5, seed=315, base_sigma=62.0, ridged=True), sigma=1.6)
    n_gully = gaussian_filter(fbm_noise(h, w, octaves=4, seed=418, base_sigma=28.0, stretch_x=0.75, ridged=True), sigma=1.4)
    n_fine = gaussian_filter(fbm_noise(h, w, octaves=4, seed=521, base_sigma=14.0), sigma=1.0)

    # Helper to shade terrain height with gentle, natural upper-left sunlight
    def shade_mountain(elev: np.ndarray, c_shad: np.ndarray, c_mid: np.ndarray, c_hi: np.ndarray, strength: float = 24.0) -> np.ndarray:
        smooth_e = gaussian_filter(elev, sigma=2.2)
        gy, gx = np.gradient(smooth_e)
        dot = np.clip((-gx * strength - gy * strength * 0.8) * 0.5 + 0.5, 0.0, 1.0)
        col = lerp(c_shad[None, None, :], c_mid[None, None, :], smoothstep(0.15, 0.58, dot)[..., None])
        col = lerp(col, c_hi[None, None, :], smoothstep(0.55, 0.92, dot)[..., None])
        return col

    # Layer 1: Distant hazy slate-blue mountain flanks
    r1_profile = 0.455 - 0.065 * np.sin((U + 0.14) * 5.8) - 0.025 * np.sin(U * 12.0) + 0.022 * (n_ridge - 0.5)
    r1_mask = smoothstep(-0.0025, 0.0025, V - r1_profile)
    r1_elev = (V - r1_profile) * 1.4 + n_ridge * 0.25
    r1_col = shade_mountain(r1_elev, rgb("#4C6679"), rgb("#617B8E"), rgb("#7D97A9"), strength=16.0)
    r1_col = blend(r1_col, rgb("#A6BAC9")[None, None, :], (1.0 - smoothstep(0.42, 0.64, V)) * 0.38)
    img = blend(img, r1_col, r1_mask)

    # Layer 2: Hero central dark alpine ridge peak (exact Image 1 balance: peak ~u=0.49, v=0.415)
    d_peak = U - 0.49
    ridge_shape = 0.415 + 0.30 * np.power(np.abs(d_peak) / 0.48, 1.42) - 0.06 * np.exp(-((U - 0.80) / 0.18) ** 2)
    ridge_shape += 0.035 * smoothstep(0.52, 0.86, U) - 0.015 * np.exp(-((U - 0.24) / 0.12) ** 2)
    r2_profile = ridge_shape + 0.022 * (n_ridge - 0.5) + 0.008 * (n_gully - 0.5)
    r2_mask = smoothstep(-0.0025, 0.0025, V - r2_profile)

    # Subtle radial rocky gullies from summit down the flanks
    angle_to_peak = np.arctan2(V - 0.39, U - 0.49)
    radial_ribs = 0.5 + 0.5 * np.sin(angle_to_peak * 18.0 + n_ridge * 3.2)
    r2_elev = (
        0.55 * n_ridge
        + 0.30 * n_gully
        + 0.12 * radial_ribs
        - 0.45 * np.abs(d_peak)
    )
    hero_col = shade_mountain(r2_elev, rgb("#203437"), rgb("#3C5550"), rgb("#687863"), strength=28.0)
    # Expose soft pale granite/scree on sunlit upper slopes
    rock_mask = smoothstep(0.54, 0.84, n_ridge * 0.65 + n_gully * 0.35) * (1.0 - smoothstep(0.45, 0.72, V))
    hero_col = blend(hero_col, rgb("#898D82")[None, None, :], rock_mask * 0.34)
    # Subtle alpine forest texture in lower valleys
    hero_col *= (0.90 + 0.20 * n_fine[..., None])
    # Cool atmospheric rim mist near ridge line
    rim_mist = np.exp(-((V - r2_profile) / 0.07) ** 2) * 0.24
    hero_col = blend(hero_col, rgb("#A0B4C2")[None, None, :], rim_mist)
    img = blend(img, hero_col, r2_mask)

    # Layer 3: Sweeping dark forested foreground diagonal slope (bottom-left to bottom-right)
    r3_profile = 0.58 + 0.34 * smoothstep(-0.02, 0.92, U) + 0.03 * np.sin(U * 6.5) + 0.020 * (n_ridge - 0.5)
    r3_mask = smoothstep(-0.0025, 0.0025, V - r3_profile)
    r3_elev = n_ridge * 0.6 + n_fine * 0.4
    fg_col = shade_mountain(r3_elev, rgb("#1B2D23"), rgb("#344D36"), rgb("#5D6E47"), strength=20.0)
    # Warm sunlit left shoulder fading into deep pine shadow lower-right
    fg_col *= (0.80 + 0.30 * (1.0 - smoothstep(0.0, 0.82, U))[..., None])
    img = blend(img, fg_col, r3_mask)

    # Layer 4: Subtle lower-right rocky/pine ridge lip
    r4_profile = 0.93 - 0.08 * np.exp(-((U - 0.14) / 0.20) ** 2) - 0.025 * n_fine
    r4_mask = smoothstep(-0.006, 0.006, V - r4_profile)
    img = blend(img, rgb("#1C2C1F")[None, None, :] * (0.82 + 0.32 * n_fine[..., None]), r4_mask * 0.78)

    img_u8 = np.clip(img * 255.0, 0, 255).astype(np.uint8)
    out = Image.fromarray(img_u8, mode="RGB").filter(ImageFilter.GaussianBlur(radius=0.35))
    return out


def write_svgs() -> None:
    FOLDERS_DIR.mkdir(parents=True, exist_ok=True)

    # Crisp Tahoe/Apple-inspired menu bar emblem (geometric twin peak + water reflection arc)
    emblem_white = """<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="24" height="24">
  <defs>
    <linearGradient id="tahoeEmblem" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0.98"/>
      <stop offset="100%" stop-color="#DDF2FF" stop-opacity="0.92"/>
    </linearGradient>
  </defs>
  <path fill="url(#tahoeEmblem)" d="M12 2.4c-0.5 0-0.98 0.26-1.26 0.69L3.4 14.5c-0.46 0.72 0.05 1.66 0.91 1.66h15.38c0.86 0 1.37-0.94 0.91-1.66L13.26 3.09C12.98 2.66 12.5 2.4 12 2.4zm0 3.5l4.95 7.72h-3.1l-1.85-2.95-1.85 2.95h-3.1L12 5.9z"/>
  <path fill="url(#tahoeEmblem)" d="M3.5 18.1c2.55 1.25 5.45 1.85 8.5 1.85s5.95-0.6 8.5-1.85c0.45-0.22 0.95 0.14 0.86 0.63-0.12 0.62-0.55 1.12-1.14 1.38-2.46 1.07-5.26 1.64-8.22 1.64s-5.76-0.57-8.22-1.64c-0.59-0.26-1.02-0.76-1.14-1.38-0.09-0.49 0.41-0.85 0.86-0.63z"/>
</svg>
"""
    emblem_dark = emblem_white.replace("#FFFFFF", "#0F172A").replace("#DDF2FF", "#1E3A8A")
    (OUT_DIR / "tahoe-menu-emblem.svg").write_text(emblem_white, encoding="utf-8")
    (OUT_DIR / "tahoe-menu-emblem-dark.svg").write_text(emblem_dark, encoding="utf-8")

    # Glossy Liquid Glass icon tint squircle overlays
    tints = {
        "default": ("#FFFFFF", "0.28", "#7CCBFF", "0.10", "#FFFFFF", "0.65"),
        "dark":    ("#0F172A", "0.42", "#1E293B", "0.55", "#94A3B8", "0.38"),
        "clear":   ("#FFFFFF", "0.18", "#E0F2FE", "0.08", "#FFFFFF", "0.78"),
        "blue":    ("#38BDF8", "0.34", "#0052D4", "0.46", "#CBEBFF", "0.68"),
    }
    for name, (c1, o1, c2, o2, rim, ro) in tints.items():
        svg = f"""<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128" width="128" height="128">
  <defs>
    <linearGradient id="bg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{c1}" stop-opacity="{o1}"/>
      <stop offset="100%" stop-color="{c2}" stop-opacity="{o2}"/>
    </linearGradient>
    <linearGradient id="gloss" x1="0%" y1="0%" x2="0%" y2="55%">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0.46"/>
      <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0.0"/>
    </linearGradient>
    <linearGradient id="rim" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{rim}" stop-opacity="{ro}"/>
      <stop offset="50%" stop-color="{rim}" stop-opacity="0.16"/>
      <stop offset="100%" stop-color="{rim}" stop-opacity="0.42"/>
    </linearGradient>
  </defs>
  <rect x="4" y="4" width="120" height="120" rx="28" ry="28" fill="url(#bg)"/>
  <rect x="5" y="5" width="118" height="58" rx="26" ry="26" fill="url(#gloss)"/>
  <rect x="4" y="4" width="120" height="120" rx="28" ry="28" fill="none" stroke="url(#rim)" stroke-width="2.5"/>
</svg>
"""
        (OUT_DIR / f"icon-tint-{name}.svg").write_text(svg, encoding="utf-8")

    # Tahoe 26 customized rainbow folder SVG templates (matching Image 2 feature sheet!)
    folder_palettes = {
        "blue":    ("#7CD0FF", "#2897FF", "#0066E0", "#004BB5"),
        "purple":  ("#D8B4FE", "#A855F7", "#7E22CE", "#581C87"),
        "pink":    ("#F9A8D4", "#EC4899", "#DB2777", "#9D174D"),
        "red":     ("#FCA5A5", "#F87171", "#EF4444", "#B91C1C"),
        "orange":  ("#FDBA74", "#FB923C", "#F97316", "#C2410C"),
        "yellow":  ("#FEF08A", "#FACC15", "#EAB308", "#A16207"),
        "green":   ("#86EFAC", "#4ADE80", "#22C55E", "#15803D"),
        "grey":    ("#E2E8F0", "#94A3B8", "#64748B", "#334155"),
        "rainbow": ("#38BDF8", "#A855F7", "#F43F5E", "#FACC15"),
    }
    for name, (top_hi, front_hi, front_lo, back_lo) in folder_palettes.items():
        if name == "rainbow":
            front_grad = """
    <linearGradient id="front" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#38BDF8"/>
      <stop offset="32%" stop-color="#34D399"/>
      <stop offset="62%" stop-color="#FACC15"/>
      <stop offset="82%" stop-color="#FB923C"/>
      <stop offset="100%" stop-color="#F43F5E"/>
    </linearGradient>"""
        else:
            front_grad = f"""
    <linearGradient id="front" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{front_hi}"/>
      <stop offset="100%" stop-color="{front_lo}"/>
    </linearGradient>"""
        fsvg = f"""<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128" width="128" height="128">
  <defs>
    <linearGradient id="back" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{top_hi}"/>
      <stop offset="100%" stop-color="{back_lo}"/>
    </linearGradient>{front_grad}
    <linearGradient id="sheen" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0.45"/>
      <stop offset="18%" stop-color="#FFFFFF" stop-opacity="0.08"/>
      <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0.0"/>
    </linearGradient>
  </defs>
  <path d="M12 30c0-6.6 5.4-12 12-12h24.5c4.2 0 8.1 2.2 10.2 5.8l3.5 5.8c1.1 1.8 3 2.9 5.1 2.9H104c6.6 0 12 5.4 12 12v54c0 6.6-5.4 12-12 12H24c-6.6 0-12-5.4-12-12V30z" fill="url(#back)"/>
  <rect x="12" y="38" width="104" height="72" rx="12" ry="12" fill="url(#front)"/>
  <rect x="12" y="38" width="104" height="72" rx="12" ry="12" fill="url(#sheen)"/>
  <rect x="12.75" y="38.75" width="102.5" height="70.5" rx="11.25" ry="11.25" fill="none" stroke="#FFFFFF" stroke-opacity="0.42" stroke-width="1.5"/>
</svg>
"""
        (FOLDERS_DIR / f"folder-{name}.svg").write_text(fsvg, encoding="utf-8")

    # Crisp folder glyph templates (white translucent emboss style)
    glyphs = {
        "star": '<path d="M32 6l7.7 15.6 17.3 2.5-12.5 12.2 3 17.2L32 45.4 16.5 53.5l3-17.2L7 24.1l17.3-2.5z"/>',
        "heart": '<path d="M32 54.5L28.5 51.3C16.2 40.2 8 32.8 8 23.7 8 16.2 13.8 10.5 21.2 10.5c4.2 0 8.2 2 10.8 5 2.6-3 6.6-5 10.8-5 7.4 0 13.2 5.7 13.2 13.2 0 9.1-8.2 16.5-20.5 27.6L32 54.5z"/>',
        "music": '<path d="M44 10v30.2c-1.8-1-4-1.5-6.2-1.5-6.1 0-11 4-11 8.9s4.9 8.9 11 8.9 11-4 11-8.9V21.2l11-2.8v-11L44 10zM22 24v20.2c-1.8-1-4-1.5-6.2-1.5-6.1 0-11 4-11 8.9s4.9 8.9 11 8.9 11-4 11-8.9V24h-4.8z"/>',
        "code": '<path d="M23 18L9 32l14 14 4.2-4.2L17.4 32l9.8-9.8L23 18zm18 0l-4.2 4.2 9.8 9.8-9.8 9.8L41 46l14-14-14-14z"/>',
        "camera": '<path d="M23 12l-4 5H11c-3.3 0-6 2.7-6 6v24c0 3.3 2.7 6 6 6h42c3.3 0 6-2.7 6-6V23c0-3.3-2.7-6-6-6h-8l-4-5H23zm9 33c-6.1 0-11-4.9-11-11s4.9-11 11-11 11 4.9 11 11-4.9 11-11 11z"/>',
        "cloud": '<path d="M48.5 28.4C47.2 19.6 39.7 13 30.6 13c-7.5 0-14 4.6-16.6 11.4C7.9 25.4 3.5 30.6 3.5 36.9 3.5 44 9.2 49.7 16.3 49.7h31.2c6.1 0 11-4.9 11-11 0-5.7-4.3-10.3-10-10.3z"/>',
        "bolt": '<path d="M35.5 6L12 36h18l-3.5 22L52 28H34l1.5-22z"/>',
        "lock": '<path d="M46 26h-3v-7c0-6.1-4.9-11-11-11s-11 4.9-11 11v7h-3c-3.3 0-6 2.7-6 6v19c0 3.3 2.7 6 6 6h28c3.3 0 6-2.7 6-6V32c0-3.3-2.7-6-6-6zm-19-7c0-2.8 2.2-5 5-5s5 2.2 5 5v7H27v-7z"/>',
        "home": '<path d="M32 9L8 29h7v22h12V37h10v14h12V29h7L32 9z"/>',
        "doc": '<path d="M18 8c-3.3 0-6 2.7-6 6v36c0 3.3 2.7 6 6 6h28c3.3 0 6-2.7 6-6V23L37 8H18zm17 4.5L47.5 25H35V12.5zM21 33h22v4H21v-4zm0 9h16v4H21v-4z"/>',
    }
    for name, body in glyphs.items():
        gsvg = f"""<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="64" height="64" fill="#FFFFFF" fill-opacity="0.72">
  {body}
</svg>
"""
        (FOLDERS_DIR / f"glyph-{name}.svg").write_text(gsvg, encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    print("Rendering Tahoe 26 Light wave (3840x2160)...")
    light_4k = render_tahoe_wave(3840, 2160, dark=False)
    light_4k.save(OUT_DIR / "tahoe-26-light-wave.png", format="PNG", optimize=True)
    light_4k.resize((1920, 1080), resample=Image.Resampling.LANCZOS).save(
        OUT_DIR / "tahoe-26-light-wave-1080p.png", format="PNG", optimize=True
    )

    print("Rendering Tahoe 26 Dark wave (3840x2160)...")
    dark_4k = render_tahoe_wave(3840, 2160, dark=True)
    dark_4k.save(OUT_DIR / "tahoe-26-dark-wave.png", format="PNG", optimize=True)
    dark_4k.resize((1920, 1080), resample=Image.Resampling.LANCZOS).save(
        OUT_DIR / "tahoe-26-dark-wave-1080p.png", format="PNG", optimize=True
    )

    print("Rendering Tahoe alpine mountain photo (1024x1024)...")
    mountain = render_mountain_photo(1024)
    mountain.save(OUT_DIR / "tahoe-photo-mountain.png", format="PNG", optimize=True)

    print("Writing crisp SVG emblems, icon tint overlays, and folder templates...")
    write_svgs()
    print("Done.")


if __name__ == "__main__":
    main()
