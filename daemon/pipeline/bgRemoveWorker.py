#!/usr/bin/env python3
"""
KAPTURA BG STUDIO WORKER (Zero-Cloud Local Matting Engine)
Supports:
  - Images: BiRefNet 1024px ONNX, RVM MobileNetV3 ONNX
  - Videos: RVM ResNet50 CUDA FP16 (TorchScript, temporal recurrence), RVM MobileNetV3 ONNX, BiRefNet
Backdrops: transparent (PNG RGBA / WebM VP9 yuva420p), prores (ProRes 4444 alpha),
           greenscreen (#00FF00), bokeh (DSLR blur), solid (#RRGGBB), custom_image
"""
import argparse
import json
import os
import subprocess
import sys
import time
import cv2
import numpy as np


def emit(payload):
    if _CURRENT_JOB["id"] is not None:
        payload = {**payload, "jobId": _CURRENT_JOB["id"]}
    print(json.dumps(payload, ensure_ascii=True), flush=True)


# Warm-worker state: persistent model cache when running in --serve mode
_CURRENT_JOB = {"id": None}
_SERVE_MODE = {"on": False}
_MODEL_CACHE = {}


def parse_hex_rgb(hex_color):
    s = (hex_color or "#050814").strip().lstrip("#")
    if len(s) == 3:
        s = "".join(c * 2 for c in s)
    if len(s) != 6:
        return (5, 8, 20)
    try:
        return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))
    except ValueError:
        return (5, 8, 20)


def cover_resize_rgb(img_rgb, w, h):
    bh, bw = img_rgb.shape[:2]
    if bw <= 0 or bh <= 0:
        return np.zeros((h, w, 3), dtype=np.uint8)
    scale = max(w / bw, h / bh)
    nw = max(w, int(round(bw * scale)))
    nh = max(h, int(round(bh * scale)))
    interp = cv2.INTER_AREA if scale < 1.0 else cv2.INTER_CUBIC
    resized = cv2.resize(img_rgb, (nw, nh), interpolation=interp)
    x0 = max(0, (nw - w) // 2)
    y0 = max(0, (nh - h) // 2)
    return np.ascontiguousarray(resized[y0:y0 + h, x0:x0 + w])


def color_guided_filter(guide_rgb_f32, src_f32, radius=6, eps=1e-4):
    """Exact 3-channel RGB Guided Filter (He et al. 2013) with closed-form 3x3 inverse."""
    ksize = (radius * 2 + 1, radius * 2 + 1)
    r = guide_rgb_f32[:, :, 0]
    g = guide_rgb_f32[:, :, 1]
    b = guide_rgb_f32[:, :, 2]

    mean_r = cv2.boxFilter(r, cv2.CV_32F, ksize)
    mean_g = cv2.boxFilter(g, cv2.CV_32F, ksize)
    mean_b = cv2.boxFilter(b, cv2.CV_32F, ksize)
    mean_p = cv2.boxFilter(src_f32, cv2.CV_32F, ksize)

    cov_rp = cv2.boxFilter(r * src_f32, cv2.CV_32F, ksize) - mean_r * mean_p
    cov_gp = cv2.boxFilter(g * src_f32, cv2.CV_32F, ksize) - mean_g * mean_p
    cov_bp = cv2.boxFilter(b * src_f32, cv2.CV_32F, ksize) - mean_b * mean_p

    v_rr = cv2.boxFilter(r * r, cv2.CV_32F, ksize) - mean_r * mean_r + eps
    v_rg = cv2.boxFilter(r * g, cv2.CV_32F, ksize) - mean_r * mean_g
    v_rb = cv2.boxFilter(r * b, cv2.CV_32F, ksize) - mean_r * mean_b
    v_gg = cv2.boxFilter(g * g, cv2.CV_32F, ksize) - mean_g * mean_g + eps
    v_gb = cv2.boxFilter(g * b, cv2.CV_32F, ksize) - mean_g * mean_b
    v_bb = cv2.boxFilter(b * b, cv2.CV_32F, ksize) - mean_b * mean_b + eps

    c_rr = v_gg * v_bb - v_gb * v_gb
    c_rg = v_gb * v_rb - v_rg * v_bb
    c_rb = v_rg * v_gb - v_gg * v_rb
    c_gg = v_rr * v_bb - v_rb * v_rb
    c_gb = v_rb * v_rg - v_rr * v_gb
    c_bb = v_rr * v_gg - v_rg * v_rg

    det = v_rr * c_rr + v_rg * c_rg + v_rb * c_rb
    inv_det = 1.0 / np.maximum(det, 1e-12)

    a_r = (c_rr * cov_rp + c_rg * cov_gp + c_rb * cov_bp) * inv_det
    a_g = (c_rg * cov_rp + c_gg * cov_gp + c_gb * cov_bp) * inv_det
    a_b = (c_rb * cov_rp + c_gb * cov_gp + c_bb * cov_bp) * inv_det

    b_term = mean_p - a_r * mean_r - a_g * mean_g - a_b * mean_b

    mean_ar = cv2.boxFilter(a_r, cv2.CV_32F, ksize)
    mean_ag = cv2.boxFilter(a_g, cv2.CV_32F, ksize)
    mean_ab = cv2.boxFilter(a_b, cv2.CV_32F, ksize)
    mean_bt = cv2.boxFilter(b_term, cv2.CV_32F, ksize)

    return np.clip(mean_ar * r + mean_ag * g + mean_ab * b + mean_bt, 0.0, 1.0)


def refine_alpha(alpha_f32, guide_rgb_u8, edge_refine=0, guided=True):
    a = np.clip(alpha_f32, 0.0, 1.0).astype(np.float32)
    if guided:
        rgb_f = guide_rgb_u8.astype(np.float32) / 255.0
        g_out = color_guided_filter(rgb_f, a, radius=5, eps=1.5e-4)
        # Preserve interior opacity while snapping semi-transparent boundaries to RGB edges
        edge_band = ((a > 0.02) & (a < 0.98)).astype(np.float32)
        edge_band = cv2.GaussianBlur(edge_band, (5, 5), 0)
        a = a * (1.0 - edge_band * 0.72) + g_out * (edge_band * 0.72)

    er = int(round(edge_refine))
    if er != 0:
        ks = abs(er) * 2 + 1
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (ks, ks))
        a_u8 = np.clip(a * 255.0, 0, 255).astype(np.uint8)
        a_u8 = cv2.dilate(a_u8, kernel) if er > 0 else cv2.erode(a_u8, kernel)
        a = cv2.GaussianBlur(a_u8.astype(np.float32) / 255.0, (3, 3), 0)
    return np.clip(a, 0.0, 1.0)


def decontaminate_foreground(rgb_u8, alpha_f32, fgr_u8=None, fast_video=False):
    if fgr_u8 is not None:
        return fgr_u8
    band = (alpha_f32 > 0.01) & (alpha_f32 < 0.96)
    if not np.any(band):
        return rgb_u8

    if fast_video:
        solid = (alpha_f32 >= 0.94).astype(np.float32)
        rgb_f = rgb_u8.astype(np.float32)
        num = cv2.GaussianBlur(rgb_f * solid[..., None], (15, 15), 0)
        den = cv2.GaussianBlur(solid, (15, 15), 0)[..., None]
        pure_fg = np.where(den > 1e-4, num / np.maximum(den, 1e-4), rgb_f)
        out = np.where(band[..., None], pure_fg, rgb_f)
        return np.clip(out, 0, 255).astype(np.uint8)

    # Multi-Level Fast Foreground Estimation (Forte & Pitie / Germer et al.)
    img = rgb_u8.astype(np.float32) / 255.0
    alpha = np.clip(alpha_f32, 0.0, 1.0).astype(np.float32)
    h, w = alpha.shape
    min_dim = 32
    levels = []
    cw, ch = w, h
    while max(cw, ch) > min_dim:
        levels.append((cw, ch))
        cw = max(min_dim, cw // 2)
        ch = max(min_dim, ch // 2)
    levels.append((cw, ch))
    levels.reverse()

    F = None
    B = None
    eps = 1e-4
    r = 15
    for idx, (lw, lh) in enumerate(levels):
        img_l = cv2.resize(img, (lw, lh), interpolation=cv2.INTER_AREA) if (lw != w or lh != h) else img
        a_l = cv2.resize(alpha, (lw, lh), interpolation=cv2.INTER_AREA) if (lw != w or lh != h) else alpha
        if F is None:
            F = img_l.copy()
            B = img_l.copy()
        else:
            F = cv2.resize(F, (lw, lh), interpolation=cv2.INTER_LINEAR)
            B = cv2.resize(B, (lw, lh), interpolation=cv2.INTER_LINEAR)

        ksize = max(3, min(r, max(3, min(lw, lh) // 4)) | 1)
        iters = 4 if idx < len(levels) - 1 else 3
        a2 = a_l * a_l
        oma = 1.0 - a_l
        oma2 = oma * oma
        a_oma = a_l * oma
        wf = a2 + 1e-4
        wb = oma2 + 1e-4
        wf_den = np.maximum(cv2.blur(wf, (ksize, ksize)), 1e-6)[..., None]
        wb_den = np.maximum(cv2.blur(wb, (ksize, ksize)), 1e-6)[..., None]

        for _ in range(iters):
            F_bar = cv2.blur(F * wf[..., None], (ksize, ksize)) / wf_den
            B_bar = cv2.blur(B * wb[..., None], (ksize, ksize)) / wb_den
            reg = 0.05
            d00 = a2 + reg
            d11 = oma2 + reg
            d01 = a_oma
            det = np.maximum(d00 * d11 - d01 * d01, eps)
            rhs_f = a_l[..., None] * img_l + reg * F_bar
            rhs_b = oma[..., None] * img_l + reg * B_bar
            F = np.clip((d11[..., None] * rhs_f - d01[..., None] * rhs_b) / det[..., None], 0.0, 1.0)
            B = np.clip((d00[..., None] * rhs_b - d01[..., None] * rhs_f) / det[..., None], 0.0, 1.0)

    band_f = cv2.GaussianBlur(band.astype(np.float32), (3, 3), 0)[..., None]
    out = img * (1.0 - band_f) + F * band_f
    return np.clip(out * 255.0, 0, 255).astype(np.uint8)


def harmonize_foreground(fg_u8, alpha_f32, bg_u8, strength, state=None):
    """Photometric harmonization: adapt subject Lab statistics toward the destination backdrop.
    Bounded shifts keep skin tones natural; `state` caches parameters across video frames (no flicker)."""
    s = max(0.0, min(1.0, float(strength) / 100.0))
    if s <= 0.0:
        return fg_u8
    params = state.get("harm") if isinstance(state, dict) else None
    fg_lab = cv2.cvtColor(fg_u8, cv2.COLOR_RGB2LAB).astype(np.float32)
    if params is None:
        fmask = alpha_f32 > 0.85
        if int(fmask.sum()) < 64:
            return fg_u8
        bg_lab = cv2.cvtColor(bg_u8, cv2.COLOR_RGB2LAB).astype(np.float32)
        bw = np.clip(1.0 - alpha_f32, 0.0, 1.0)
        if float(bw.sum()) < 64.0:
            bw = np.ones_like(alpha_f32)
        wsum = float(bw.sum())
        mu_f = fg_lab[fmask].mean(axis=0)
        sd_f = fg_lab[fmask].std(axis=0) + 1e-3
        mu_b = (bg_lab * bw[..., None]).sum(axis=(0, 1)) / wsum
        sd_b = np.sqrt((((bg_lab - mu_b) ** 2) * bw[..., None]).sum(axis=(0, 1)) / wsum) + 1e-3
        l_ratio = float(np.clip(sd_b[0] / sd_f[0], 0.82, 1.22))
        shift = mu_b - mu_f
        shift[0] = float(np.clip(shift[0], -26.0, 26.0))
        shift[1] = float(np.clip(shift[1], -12.0, 12.0))
        shift[2] = float(np.clip(shift[2], -12.0, 12.0))
        params = {"mu_l": float(mu_f[0]), "l_ratio": l_ratio, "shift": shift.astype(np.float32)}
        if isinstance(state, dict):
            state["harm"] = params
    out = fg_lab.copy()
    out[..., 0] = (fg_lab[..., 0] - params["mu_l"]) * (1.0 + (params["l_ratio"] - 1.0) * s) + params["mu_l"] + params["shift"][0] * s * 0.6
    out[..., 1] = fg_lab[..., 1] + params["shift"][1] * s * 0.5
    out[..., 2] = fg_lab[..., 2] + params["shift"][2] * s * 0.5
    return cv2.cvtColor(np.clip(out, 0, 255).astype(np.uint8), cv2.COLOR_LAB2RGB)


def apply_light_wrap(comp_f32, alpha_f32, bg_u8, strength):
    """Optical light wrap (compositing technique used in film VFX): bleeds blurred backdrop light
    into the subject's semi-transparent rim with a screen blend so the cutout sits inside the scene."""
    s = max(0.0, min(1.0, float(strength) / 100.0))
    if s <= 0.0:
        return comp_f32
    h, w = alpha_f32.shape
    rad = max(3, int(round(min(h, w) * 0.007)))
    k = rad * 2 + 1
    inv_blur = cv2.GaussianBlur(1.0 - alpha_f32, (k, k), 0)
    wrap = np.clip(inv_blur * alpha_f32 * 1.6, 0.0, 1.0) * s
    bg_glow = cv2.GaussianBlur(bg_u8.astype(np.float32), (k * 2 + 1, k * 2 + 1), 0) / 255.0
    base = comp_f32 / 255.0
    screen = 1.0 - (1.0 - base) * (1.0 - bg_glow)
    out = base * (1.0 - wrap[..., None]) + screen * wrap[..., None]
    return np.clip(out * 255.0, 0, 255)


def render_optical_depth_bokeh(rgb_u8, alpha_f32, blur_strength, depth_f32=None):
    """Progressive 3D lens bokeh (85mm f/1.4 optical model) with gamma=2.4 specular highlight bloom."""
    max_r = max(5, int(blur_strength) | 1)
    lin = np.power(rgb_u8.astype(np.float32) / 255.0, 2.4)

    if depth_f32 is None:
        blurred = cv2.GaussianBlur(lin, (max_r, max_r), 0)
        return np.clip(np.power(np.maximum(blurred, 0.0), 1.0 / 2.4) * 255.0, 0, 255).astype(np.uint8)

    fg_mask = alpha_f32 > 0.75
    z_focus = float(np.median(depth_f32[fg_mask])) if np.any(fg_mask) else 0.75
    coc = np.clip(np.abs(depth_f32 - z_focus) / max(0.18, z_focus), 0.0, 1.0)
    coc = coc * np.clip(1.0 - alpha_f32 * 0.85, 0.0, 1.0)
    coc = cv2.GaussianBlur(coc.astype(np.float32), (7, 7), 0)

    k1 = max(3, int(round(max_r * 0.25)) | 1)
    k2 = max(5, int(round(max_r * 0.55)) | 1)
    k3 = max(7, int(round(max_r * 0.90)) | 1)
    k4 = max(9, int(round(max_r * 1.30)) | 1)

    tiers = [
        lin,
        cv2.GaussianBlur(lin, (k1, k1), 0),
        cv2.GaussianBlur(lin, (k2, k2), 0),
        cv2.GaussianBlur(lin, (k3, k3), 0),
        cv2.GaussianBlur(lin, (k4, k4), 0),
    ]
    t = coc * 4.0
    idx = np.clip(np.floor(t).astype(np.int32), 0, 3)
    frac = (t - idx)[..., None]
    out_lin = np.zeros_like(lin)
    for i in range(4):
        sel = (idx == i)[..., None]
        out_lin += np.where(sel, tiers[i] * (1.0 - frac) + tiers[i + 1] * frac, 0.0)
    return np.clip(np.power(np.maximum(out_lin, 0.0), 1.0 / 2.4) * 255.0, 0, 255).astype(np.uint8)


def apply_contact_shadow(bg_u8, alpha_f32, strength):
    """Grounded studio contact shadow anchored beneath the lowest foot of the subject."""
    s = max(0.0, min(1.0, float(strength) / 100.0))
    if s <= 0.0:
        return bg_u8
    fg = alpha_f32 > 0.35
    rows = np.where(fg.any(axis=1))[0]
    cols = np.where(fg.any(axis=0))[0]
    if len(rows) < 4 or len(cols) < 4:
        return bg_u8
    h, w = alpha_f32.shape
    y_bot = int(rows[-1])
    x_min, x_max = int(cols[0]), int(cols[-1])
    foot_band_h = max(4, int(round((rows[-1] - rows[0]) * 0.08)))
    foot_rows = alpha_f32[max(0, y_bot - foot_band_h): y_bot + 1, :]
    foot_cols = np.where((foot_rows > 0.35).any(axis=0))[0]
    cx = float(foot_cols.mean()) if len(foot_cols) > 0 else 0.5 * (x_min + x_max)
    rx = max(8.0, 0.55 * (len(foot_cols) if len(foot_cols) > 4 else (x_max - x_min)))
    ry = max(4.0, h * 0.032)
    cy = min(h - 1.0, float(y_bot) + ry * 0.25)

    yy, xx = np.ogrid[:h, :w]
    dist2 = ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2
    umbra = np.exp(-dist2 * 1.6).astype(np.float32) * (0.68 * s)
    penumbra = np.exp(-dist2 * 0.45).astype(np.float32) * (0.28 * s)
    shadow = np.clip(umbra + penumbra, 0.0, 0.82) * (1.0 - alpha_f32 * 0.85)
    return np.clip(bg_u8.astype(np.float32) * (1.0 - shadow[..., None]), 0, 255).astype(np.uint8)


def compose_output_frame(rgb_u8, alpha_f32, backdrop, bg_color_rgb, blur_strength, custom_bg_rgb=None, fgr_u8=None, decontaminate=True, light_wrap=0, harmonize=0, contact_shadow=0, depth_f32=None, state=None):
    fg = decontaminate_foreground(rgb_u8, alpha_f32, fgr_u8) if decontaminate else rgb_u8
    if backdrop in ("transparent", "prores"):
        a_u8 = np.clip(alpha_f32 * 255.0, 0, 255).astype(np.uint8)
        return np.dstack((fg, a_u8))

    if backdrop == "greenscreen":
        bg = np.empty_like(fg)
        bg[:, :] = (0, 255, 0)
    elif backdrop == "solid":
        bg = np.empty_like(fg)
        bg[:, :] = bg_color_rgb
        bg = apply_contact_shadow(bg, alpha_f32, contact_shadow)
    elif backdrop == "custom_image" and custom_bg_rgb is not None:
        bg = apply_contact_shadow(custom_bg_rgb, alpha_f32, contact_shadow)
    else:
        bg = render_optical_depth_bokeh(rgb_u8, alpha_f32, blur_strength, depth_f32=depth_f32)

    # Greenscreen plates must stay neutral for NLE keying: never harmonize or wrap them
    if backdrop != "greenscreen":
        fg = harmonize_foreground(fg, alpha_f32, bg, harmonize, state)

    a = alpha_f32[..., None]
    comp = fg.astype(np.float32) * a + bg.astype(np.float32) * (1.0 - a)
    if backdrop != "greenscreen":
        comp = apply_light_wrap(comp, alpha_f32, bg, light_wrap)
    return np.clip(comp, 0, 255).astype(np.uint8)


def create_ort_session(model_path):
    import onnxruntime as ort
    opts = ort.SessionOptions()
    opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_BASIC
    threads = min(8, os.cpu_count() or 4)
    opts.intra_op_num_threads = threads
    opts.inter_op_num_threads = 2
    return ort.InferenceSession(model_path, sess_options=opts, providers=["CPUExecutionProvider"])


def get_ort_session(model_path):
    key = ("ort", model_path)
    if key not in _MODEL_CACHE:
        _MODEL_CACHE[key] = create_ort_session(model_path)
    return _MODEL_CACHE[key]


def get_birefnet_hr(model_dir):
    key = ("birefnet_hr", model_dir)
    if key not in _MODEL_CACHE:
        _MODEL_CACHE[key] = load_birefnet_hr_cuda(model_dir)
    return _MODEL_CACHE[key]


def load_depth_anything_cuda(depth_dir):
    import torch
    from safetensors.torch import load_file
    from transformers import DepthAnythingConfig, DepthAnythingForDepthEstimation

    with open(os.path.join(depth_dir, "config.json"), "r", encoding="utf-8") as fh:
        cfg_dict = json.load(fh)
    cfg = DepthAnythingConfig(**cfg_dict)
    model = DepthAnythingForDepthEstimation(cfg)
    state = load_file(os.path.join(depth_dir, "model.safetensors"), device="cpu")
    model.load_state_dict(state, strict=False)
    model.eval().to("cuda").half()
    return torch, model


def get_depth_anything_cuda(depth_dir):
    key = ("depth_anything", depth_dir)
    if key not in _MODEL_CACHE:
        _MODEL_CACHE[key] = load_depth_anything_cuda(depth_dir)
    return _MODEL_CACHE[key]


def infer_depth_map(torch_mod, depth_model, rgb_u8):
    h, w = rgb_u8.shape[:2]
    inp = cv2.resize(rgb_u8, (518, 518), interpolation=cv2.INTER_CUBIC)
    mean = torch_mod.tensor([0.485, 0.456, 0.406], device="cuda", dtype=torch_mod.float16).view(1, 3, 1, 1)
    std = torch_mod.tensor([0.229, 0.224, 0.225], device="cuda", dtype=torch_mod.float16).view(1, 3, 1, 1)
    with torch_mod.no_grad():
        x = torch_mod.from_numpy(np.ascontiguousarray(inp)).to("cuda", dtype=torch_mod.float16).permute(2, 0, 1).unsqueeze(0) / 255.0
        x = (x - mean) / std
        pred = depth_model(x).predicted_depth[0].float().cpu().numpy()
    d_min, d_max = float(pred.min()), float(pred.max())
    norm = (pred - d_min) / max(1e-6, d_max - d_min)
    return cv2.resize(norm, (w, h), interpolation=cv2.INTER_CUBIC)


def release_model_cache():
    torch_mod = None
    for key, val in list(_MODEL_CACHE.items()):
        if key[0] in ("birefnet_hr", "depth_anything") and isinstance(val, tuple):
            torch_mod = val[0]
    _MODEL_CACHE.clear()
    if torch_mod is not None:
        try:
            torch_mod.cuda.empty_cache()
        except Exception:
            pass


def run_birefnet_frame(sess, inp_name, rgb_u8, tta=False):
    h, w = rgb_u8.shape[:2]
    resized = cv2.resize(rgb_u8, (1024, 1024), interpolation=cv2.INTER_CUBIC).astype(np.float32) / 255.0
    mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
    std = np.array([0.229, 0.224, 0.225], dtype=np.float32)

    def _infer(img_f):
        ten = ((img_f - mean) / std).transpose(2, 0, 1)[None, ...].astype(np.float32)
        out = sess.run(None, {inp_name: ten})[-1]
        p = np.squeeze(out).astype(np.float32)
        if p.max() > 1.0 or p.min() < 0.0:
            p = 1.0 / (1.0 + np.exp(-np.clip(p, -25.0, 25.0)))
        return p

    pred = _infer(resized)
    if tta:
        pred = 0.5 * (pred + _infer(np.ascontiguousarray(resized[:, ::-1]))[:, ::-1])
    return cv2.resize(pred, (w, h), interpolation=cv2.INTER_CUBIC)


def load_birefnet_hr_cuda(model_dir):
    """Load ZhengPeng7/BiRefNet_HR-matting directly from local safetensors onto CUDA FP16 (zero timm/HF cache)."""
    import importlib.machinery
    import importlib.util
    import types
    import torch
    import torch.nn as nn
    from safetensors.torch import load_file

    if "timm.layers" not in sys.modules:
        class _DropPath(nn.Module):
            def __init__(self, drop_prob=0.0, scale_by_keep=True):
                super().__init__()
                self.drop_prob = drop_prob

            def forward(self, x):
                return x

        def _to_2tuple(x):
            return x if isinstance(x, (tuple, list)) else (x, x)

        def _trunc_normal_(tensor, mean=0.0, std=1.0, a=-2.0, b=2.0):
            return nn.init.trunc_normal_(tensor, mean=mean, std=std, a=a, b=b)

        timm_mod = types.ModuleType("timm")
        timm_mod.__spec__ = importlib.machinery.ModuleSpec("timm", None)
        timm_mod.__path__ = []
        layers_mod = types.ModuleType("timm.layers")
        layers_mod.__spec__ = importlib.machinery.ModuleSpec("timm.layers", None)
        layers_mod.DropPath = _DropPath
        layers_mod.to_2tuple = _to_2tuple
        layers_mod.trunc_normal_ = _trunc_normal_
        timm_mod.layers = layers_mod
        sys.modules["timm"] = timm_mod
        sys.modules["timm.layers"] = layers_mod

    pkg_name = "kaptura_birefnet_hr_pkg"
    if pkg_name not in sys.modules:
        pkg = types.ModuleType(pkg_name)
        pkg.__path__ = [model_dir]
        pkg.__package__ = pkg_name
        pkg.__spec__ = importlib.machinery.ModuleSpec(pkg_name, None, is_package=True)
        sys.modules[pkg_name] = pkg

    cfg_spec = importlib.util.spec_from_file_location(f"{pkg_name}.BiRefNet_config", os.path.join(model_dir, "BiRefNet_config.py"))
    cfg_mod = importlib.util.module_from_spec(cfg_spec)
    cfg_mod.__package__ = pkg_name
    sys.modules[f"{pkg_name}.BiRefNet_config"] = cfg_mod
    cfg_spec.loader.exec_module(cfg_mod)

    spec = importlib.util.spec_from_file_location(f"{pkg_name}.birefnet", os.path.join(model_dir, "birefnet.py"))
    mod = importlib.util.module_from_spec(spec)
    mod.__package__ = pkg_name
    sys.modules[f"{pkg_name}.birefnet"] = mod
    spec.loader.exec_module(mod)

    with open(os.path.join(model_dir, "config.json"), "r", encoding="utf-8") as fh:
        cfg_dict = json.load(fh)
    cfg = cfg_mod.BiRefNetConfig(**{k: v for k, v in cfg_dict.items() if k in ("bb_pretrained", "is_pretrained") or not k.startswith("_")})
    cfg.bb_pretrained = False
    model = mod.BiRefNet(bb_pretrained=False, config=cfg)
    state = load_file(os.path.join(model_dir, "model.safetensors"), device="cpu")
    model.load_state_dict(state, strict=False)
    model.eval().to("cuda").half()
    return torch, model


def _hr_infer(torch_mod, model, resized_u8):
    mean = torch_mod.tensor([0.485, 0.456, 0.406], device="cuda", dtype=torch_mod.float16).view(1, 3, 1, 1)
    std = torch_mod.tensor([0.229, 0.224, 0.225], device="cuda", dtype=torch_mod.float16).view(1, 3, 1, 1)
    with torch_mod.no_grad():
        x = (
            torch_mod.from_numpy(np.ascontiguousarray(resized_u8))
            .to(device="cuda", dtype=torch_mod.float16)
            .permute(2, 0, 1)
            .unsqueeze(0)
            / 255.0
        )
        x = (x - mean) / std
        preds = model(x)
        out = preds[-1].sigmoid() if isinstance(preds, (list, tuple)) else preds.sigmoid()
        return out[0, 0].float().cpu().numpy()


def run_birefnet_hr_frame(torch_mod, model, rgb_u8, max_dim=2048, tta=False):
    """Official BiRefNet_HR-matting square inference (2048x2048 or 1536x1536) in CUDA FP16.
    tta=True runs horizontal mirror flip Test-Time Augmentation at the same native square resolution."""
    h, w = rgb_u8.shape[:2]
    sz = 2048 if max_dim >= 2048 else 1536
    interp = cv2.INTER_AREA if max(w, h) > sz else cv2.INTER_CUBIC
    resized = cv2.resize(rgb_u8, (sz, sz), interpolation=interp)
    pred = _hr_infer(torch_mod, model, resized)
    if tta:
        pred = 0.5 * (pred + _hr_infer(torch_mod, model, resized[:, ::-1])[:, ::-1])
    pred = cv2.resize(pred, (w, h), interpolation=cv2.INTER_CUBIC)
    return np.clip(pred, 0.0, 1.0)


def compute_downsample_ratio(w, h):
    max_dim = max(w, h)
    if max_dim >= 3200:
        return 0.25
    if max_dim >= 1800:
        return 0.375
    if max_dim >= 1100:
        return 0.5
    return 1.0


def run_image(args):
    emit({"stage": "BG_MODEL_LOAD", "progress": 12, "engine": args.engine})
    bgr = cv2.imread(args.input, cv2.IMREAD_UNCHANGED)
    if bgr is None:
        raise RuntimeError(f"Could not decode image: {args.input}")
    if bgr.ndim == 2:
        bgr = cv2.cvtColor(bgr, cv2.COLOR_GRAY2BGR)
    elif bgr.shape[2] == 4:
        bgr = bgr[:, :, :3]
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    h, w = rgb.shape[:2]

    custom_bg = None
    if args.backdrop == "custom_image" and args.bg_image and os.path.isfile(args.bg_image):
        cbgr = cv2.imread(args.bg_image, cv2.IMREAD_COLOR)
        if cbgr is not None:
            custom_bg = cover_resize_rgb(cv2.cvtColor(cbgr, cv2.COLOR_BGR2RGB), w, h)

    fgr_u8 = None
    use_tta = getattr(args, "precision", "max") == "max"
    if args.engine == "birefnet_hr":
        warm = ("birefnet_hr", args.model) in _MODEL_CACHE
        torch_mod, hr_model = get_birefnet_hr(args.model)
        emit({"stage": "BG_INFER", "progress": 38, "engine": args.engine, "warm": warm, "tta": use_tta})
        try:
            raw_alpha = run_birefnet_hr_frame(torch_mod, hr_model, rgb, max_dim=2048, tta=use_tta)
        finally:
            if not _SERVE_MODE["on"]:
                release_model_cache()
            try:
                torch_mod.cuda.empty_cache()
            except Exception:
                pass
    else:
        sess = get_ort_session(args.model)
        emit({"stage": "BG_INFER", "progress": 38, "engine": args.engine, "tta": use_tta and args.engine == "birefnet"})
        if args.engine == "birefnet":
            inp_name = sess.get_inputs()[0].name
            raw_alpha = run_birefnet_frame(sess, inp_name, rgb, tta=use_tta)
        else:
            src = (rgb.astype(np.float32) / 255.0).transpose(2, 0, 1)[None, ...]
            rec = [np.zeros([1, 1, 1, 1], dtype=np.float32)] * 4
            ds = np.array([compute_downsample_ratio(w, h)], dtype=np.float32)
            fgr, pha, *_ = sess.run(None, {"src": src, "r1i": rec[0], "r2i": rec[1], "r3i": rec[2], "r4i": rec[3], "downsample_ratio": ds})
            raw_alpha = np.squeeze(pha).astype(np.float32)
            fgr_u8 = np.clip(np.squeeze(fgr).transpose(1, 2, 0) * 255.0, 0, 255).astype(np.uint8)

    emit({"stage": "BG_COMPOSITE", "progress": 82, "engine": args.engine})
    alpha = refine_alpha(raw_alpha, rgb, edge_refine=args.edge_refine, guided=True)
    depth_f32 = None
    depth_dir = getattr(args, "depth_model", "") or ""
    if args.backdrop == "bokeh" and depth_dir and os.path.isdir(depth_dir):
        try:
            d_torch, d_model = get_depth_anything_cuda(depth_dir)
            depth_f32 = infer_depth_map(d_torch, d_model, rgb)
            if not _SERVE_MODE["on"]:
                release_model_cache()
        except Exception:
            depth_f32 = None
    comp = compose_output_frame(
        rgb,
        alpha,
        args.backdrop,
        parse_hex_rgb(args.bg_color),
        args.blur_strength,
        custom_bg_rgb=custom_bg,
        fgr_u8=fgr_u8,
        decontaminate=bool(args.decontaminate),
        light_wrap=getattr(args, "light_wrap", 0),
        harmonize=getattr(args, "harmonize", 0),
        contact_shadow=getattr(args, "contact_shadow", 0),
        depth_f32=depth_f32,
    )
    if comp.shape[2] == 4:
        out_cv = cv2.cvtColor(comp, cv2.COLOR_RGBA2BGRA)
    else:
        out_cv = cv2.cvtColor(comp, cv2.COLOR_RGB2BGR)
    if not cv2.imwrite(args.output, out_cv):
        raise RuntimeError(f"Failed writing output PNG: {args.output}")
    emit({"stage": "COMPLETE", "progress": 100, "width": w, "height": h, "hasAlpha": comp.shape[2] == 4})


def build_video_encode_cmd(args, out_has_alpha):
    ff = args.ffmpeg
    w, h = args.width, args.height
    fps_str = str(args.fps if args.fps > 0 else 30)
    in_pix = "rgba" if out_has_alpha else "rgb24"
    cmd = [
        ff, "-hide_banner", "-nostats", "-y",
        "-f", "rawvideo", "-pix_fmt", in_pix, "-s", f"{w}x{h}", "-r", fps_str, "-i", "pipe:0",
    ]
    if args.has_audio:
        cmd.extend(["-i", args.input, "-map", "0:v:0", "-map", "1:a?"])
    else:
        cmd.extend(["-map", "0:v:0"])

    if args.backdrop == "prores":
        cmd.extend(["-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le"])
        if args.has_audio:
            cmd.extend(["-c:a", "aac", "-b:a", "192k", "-shortest"])
    elif args.backdrop == "transparent":
        cmd.extend(["-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-auto-alt-ref", "0", "-row-mt", "1", "-deadline", "good", "-crf", "24", "-b:v", "0"])
        if args.has_audio:
            cmd.extend(["-c:a", "libopus", "-b:a", "128k", "-shortest"])
    else:
        codec = args.codec or "h264_nvenc"
        if codec == "hevc_nvenc":
            cmd.extend(["-c:v", "hevc_nvenc", "-preset", "p3", "-tune", "hq", "-tag:v", "hvc1", "-rc", "vbr", "-cq", "22", "-b:v", "0", "-pix_fmt", "yuv420p"])
        elif codec == "libx265":
            cmd.extend(["-c:v", "libx265", "-preset", "medium", "-tag:v", "hvc1", "-crf", "22", "-pix_fmt", "yuv420p"])
        elif codec == "h264_nvenc":
            cmd.extend(["-c:v", "h264_nvenc", "-preset", "p3", "-tune", "hq", "-rc", "vbr", "-cq", "20", "-b:v", "0", "-pix_fmt", "yuv420p"])
        else:
            cmd.extend(["-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p"])
        if args.has_audio:
            cmd.extend(["-c:a", "aac", "-b:a", "160k", "-shortest"])
        cmd.extend(["-movflags", "+faststart"])

    cmd.append(args.output)
    return cmd


def run_video(args):
    emit({"stage": "BG_MODEL_LOAD", "progress": 10, "engine": args.engine})
    w, h = args.width, args.height
    frame_bytes = w * h * 3
    out_has_alpha = args.backdrop in ("transparent", "prores")
    bg_color = parse_hex_rgb(args.bg_color)
    custom_bg = None
    if args.backdrop == "custom_image" and args.bg_image and os.path.isfile(args.bg_image):
        cbgr = cv2.imread(args.bg_image, cv2.IMREAD_COLOR)
        if cbgr is not None:
            custom_bg = cover_resize_rgb(cv2.cvtColor(cbgr, cv2.COLOR_BGR2RGB), w, h)

    use_cuda = args.engine == "rvm_cuda"
    use_birefnet_hr = args.engine == "birefnet_hr"
    use_birefnet = args.engine == "birefnet"
    ds_val = compute_downsample_ratio(w, h)

    torch_mod = None
    torch_model = None
    cuda_rec = [None] * 4
    ort_sess = None
    ort_inp_name = None
    onnx_rec = None
    onnx_ds = None

    if use_cuda:
        import torch
        torch_mod = torch
        device = torch.device("cuda")
        torch_model = torch.jit.load(args.model, map_location=device).eval()
    elif use_birefnet_hr:
        torch_mod, torch_model = load_birefnet_hr_cuda(args.model)
    else:
        ort_sess = create_ort_session(args.model)
        if use_birefnet:
            ort_inp_name = ort_sess.get_inputs()[0].name
        else:
            onnx_rec = [np.zeros([1, 1, 1, 1], dtype=np.float32)] * 4
            onnx_ds = np.array([ds_val], dtype=np.float32)

    depth_model = None
    depth_dir = getattr(args, "depth_model", "") or ""
    if args.backdrop == "bokeh" and depth_dir and os.path.isdir(depth_dir):
        try:
            d_torch, depth_model = load_depth_anything_cuda(depth_dir)
            if torch_mod is None:
                torch_mod = d_torch
        except Exception:
            depth_model = None

    dec_cmd = [
        args.ffmpeg, "-hide_banner", "-loglevel", "error", "-i", args.input,
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-vsync", "passthrough", "pipe:1",
    ]
    enc_cmd = build_video_encode_cmd(args, out_has_alpha)

    dec_proc = subprocess.Popen(dec_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    enc_proc = subprocess.Popen(enc_cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)

    est_total = max(1, int(args.total_frames or 1))
    frame_idx = 0
    t_start = time.time()
    last_emit = 0.0
    video_state = {}

    try:
        while True:
            raw = dec_proc.stdout.read(frame_bytes)
            if not raw or len(raw) < frame_bytes:
                break
            rgb = np.frombuffer(raw, dtype=np.uint8).reshape(h, w, 3)

            fgr_u8 = None
            if use_cuda:
                with torch_mod.no_grad():
                    src_t = (
                        torch_mod.from_numpy(rgb.copy())
                        .to(device="cuda", dtype=torch_mod.float16)
                        .permute(2, 0, 1)
                        .unsqueeze(0)
                        / 255.0
                    )
                    # Temporal pre-warmup on frame 0 so recurrent states stabilize before emitting frame 0
                    if frame_idx == 0:
                        for _ in range(3):
                            _, _, *cuda_rec = torch_model(src_t, *cuda_rec, downsample_ratio=ds_val)
                    fgr_t, pha_t, *cuda_rec = torch_model(src_t, *cuda_rec, downsample_ratio=ds_val)
                    alpha_raw = pha_t[0, 0].float().cpu().numpy()
                    fgr_u8 = (
                        fgr_t[0]
                        .clamp(0.0, 1.0)
                        .mul(255.0)
                        .permute(1, 2, 0)
                        .byte()
                        .cpu()
                        .numpy()
                    )
            elif use_birefnet_hr:
                alpha_raw = run_birefnet_hr_frame(torch_mod, torch_model, rgb, max_dim=1536, tta=False)
            elif use_birefnet:
                alpha_raw = run_birefnet_frame(ort_sess, ort_inp_name, rgb)
            else:
                src = (rgb.astype(np.float32) / 255.0).transpose(2, 0, 1)[None, ...]
                fgr, pha, *onnx_rec = ort_sess.run(
                    None,
                    {"src": src, "r1i": onnx_rec[0], "r2i": onnx_rec[1], "r3i": onnx_rec[2], "r4i": onnx_rec[3], "downsample_ratio": onnx_ds},
                )
                alpha_raw = np.squeeze(pha).astype(np.float32)
                fgr_u8 = np.clip(np.squeeze(fgr).transpose(1, 2, 0) * 255.0, 0, 255).astype(np.uint8)

            alpha = refine_alpha(alpha_raw, rgb, edge_refine=args.edge_refine, guided=True)
            depth_f32 = infer_depth_map(torch_mod, depth_model, rgb) if depth_model is not None else None
            out_frame = compose_output_frame(
                rgb,
                alpha,
                args.backdrop,
                bg_color,
                args.blur_strength,
                custom_bg_rgb=custom_bg,
                fgr_u8=fgr_u8,
                decontaminate=bool(args.decontaminate),
                light_wrap=getattr(args, "light_wrap", 0),
                harmonize=getattr(args, "harmonize", 0),
                contact_shadow=getattr(args, "contact_shadow", 0),
                depth_f32=depth_f32,
                state=video_state,
            )
            enc_proc.stdin.write(out_frame.tobytes())
            frame_idx += 1

            now = time.time()
            if frame_idx == 1 or now - last_emit >= 0.45:
                last_emit = now
                elapsed = max(0.05, now - t_start)
                fps_rate = frame_idx / elapsed
                pct = min(94, 12 + int((frame_idx / max(est_total, frame_idx)) * 82))
                eta = max(0, int((max(est_total, frame_idx) - frame_idx) / max(0.2, fps_rate)))
                emit({
                    "stage": "BG_MATTE",
                    "frame": frame_idx,
                    "totalFrames": max(est_total, frame_idx),
                    "progress": pct,
                    "secPerFrame": round(elapsed / frame_idx, 2),
                    "etaSec": eta,
                    "engine": args.engine,
                })
    finally:
        try:
            dec_proc.stdout.close()
        except Exception:
            pass
        try:
            enc_proc.stdin.close()
        except Exception:
            pass
        dec_ret = dec_proc.wait(timeout=30)
        enc_ret = enc_proc.wait(timeout=120)
        if (use_cuda or use_birefnet_hr or depth_model is not None) and torch_mod is not None:
            try:
                del torch_model, depth_model, cuda_rec
                torch_mod.cuda.empty_cache()
            except Exception:
                pass

    if enc_ret != 0 or not os.path.isfile(args.output) or os.path.getsize(args.output) == 0:
        err_tail = enc_proc.stderr.read().decode(errors="ignore")[-500:]
        raise RuntimeError(f"FFmpeg encode failed ({enc_ret}): {err_tail}")
    if dec_ret != 0 and frame_idx == 0:
        err_tail = dec_proc.stderr.read().decode(errors="ignore")[-400:]
        raise RuntimeError(f"FFmpeg decode failed ({dec_ret}): {err_tail}")
    emit({"stage": "COMPLETE", "frame": frame_idx, "totalFrames": frame_idx, "progress": 100})


def build_parser():
    p = argparse.ArgumentParser()
    p.add_argument("--mode", required=True, choices=["image", "video"])
    p.add_argument("--engine", required=True, choices=["birefnet_hr", "birefnet", "rvm_cuda", "rvm_onnx"])
    p.add_argument("--input", required=True)
    p.add_argument("--output", required=True)
    p.add_argument("--model", required=True)
    p.add_argument("--backdrop", default="transparent")
    p.add_argument("--bg-color", default="#050814")
    p.add_argument("--bg-image", default="")
    p.add_argument("--blur-strength", type=int, default=23)
    p.add_argument("--edge-refine", type=float, default=0.0)
    p.add_argument("--decontaminate", type=int, default=1)
    p.add_argument("--precision", default="max", choices=["standard", "max"])
    p.add_argument("--light-wrap", type=int, default=0)
    p.add_argument("--harmonize", type=int, default=0)
    p.add_argument("--contact-shadow", type=int, default=0)
    p.add_argument("--depth-model", default="")
    p.add_argument("--ffmpeg", default="ffmpeg")
    p.add_argument("--codec", default="h264_nvenc")
    p.add_argument("--fps", type=float, default=30.0)
    p.add_argument("--width", type=int, default=0)
    p.add_argument("--height", type=int, default=0)
    p.add_argument("--total-frames", type=int, default=0)
    p.add_argument("--has-audio", type=int, default=0)
    return p


def serve():
    """Warm GPU worker: keeps models resident (VRAM/RAM) and processes JSON-line jobs from stdin.
    Protocol: {"cmd":"run","id":"<job>","argv":[...CLI args...]} | {"cmd":"ping"} | {"cmd":"unload"} | {"cmd":"exit"}"""
    _SERVE_MODE["on"] = True
    parser = build_parser()
    emit({"stage": "WORKER_READY", "pid": os.getpid()})
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except ValueError:
            continue
        cmd = req.get("cmd", "run")
        if cmd == "ping":
            emit({"stage": "PONG", "models": [k[0] for k in _MODEL_CACHE.keys()]})
            continue
        if cmd == "unload":
            release_model_cache()
            emit({"stage": "UNLOADED"})
            continue
        if cmd == "exit":
            break
        _CURRENT_JOB["id"] = str(req.get("id") or "")
        t0 = time.time()
        try:
            args = parser.parse_args([str(a) for a in (req.get("argv") or [])])
            if args.mode == "image":
                run_image(args)
            else:
                run_video(args)
            emit({"stage": "JOB_DONE", "ok": True, "elapsedMs": int((time.time() - t0) * 1000)})
        except (Exception, SystemExit) as exc:  # noqa: BLE001 - report every failure back to the daemon
            emit({"stage": "JOB_DONE", "ok": False, "error": str(exc)[-600:] or exc.__class__.__name__})
        finally:
            _CURRENT_JOB["id"] = None
    release_model_cache()


def main():
    if "--serve" in sys.argv[1:]:
        serve()
        return
    args = build_parser().parse_args()

    if args.mode == "image":
        run_image(args)
    else:
        run_video(args)


if __name__ == "__main__":
    main()
