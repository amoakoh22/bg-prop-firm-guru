"""NeuroBook-inspired causal sequence + tabular architecture and tabular baselines.

Inspired by Dmitriy Gizlyk's *Neural Networks for Algorithmic Trading with MQL5*:
CausalConv1d -> LayerNorm -> Causal Multi-Head Self-Attention -> Tabular Fusion -> Residual MLP,
trained with AdamW, Weight Decay, Dropout, Cosine LR schedule, and Early Stopping.
Uses PyTorch when available, with a complete vectorized pure-NumPy fallback.
"""

from __future__ import annotations

import copy
import math
from typing import Literal

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

try:
    import torch
    import torch.nn as nn
    import torch.nn.functional as F

    HAS_TORCH = True
except ImportError:
    torch = None  # type: ignore[assignment]
    nn = None  # type: ignore[assignment]
    F = None  # type: ignore[assignment]
    HAS_TORCH = False


def _compute_class_weights(y_idx: np.ndarray, n_classes: int, cap: float = 5.0) -> np.ndarray:
    counts = np.bincount(y_idx, minlength=n_classes).astype(np.float64)
    total = float(len(y_idx))
    weights = np.ones(n_classes, dtype=np.float64)
    for c in range(n_classes):
        if counts[c] > 0:
            weights[c] = min(total / (n_classes * counts[c]), cap)
    weights /= np.mean(weights)
    return weights


def _sinusoidal_pos_encoding(seq_len: int, d_model: int) -> np.ndarray:
    pos = np.arange(seq_len, dtype=np.float32)[:, None]
    div = np.exp(
        np.arange(0, d_model, 2, dtype=np.float32) * (-math.log(10000.0) / max(1, d_model))
    )
    pe = np.zeros((seq_len, d_model), dtype=np.float32)
    pe[:, 0::2] = np.sin(pos * div)
    if d_model > 1:
        pe[:, 1::2] = np.cos(pos * div[: d_model // 2])
    return pe


def _chronological_split(
    n: int, val_frac: float, min_val: int = 16
) -> tuple[np.ndarray, np.ndarray]:
    if n <= min_val + 8 or val_frac <= 0.0:
        idx = np.arange(n, dtype=np.int64)
        return idx, np.empty((0,), dtype=np.int64)
    n_val = max(min_val, int(round(n * val_frac)))
    n_val = min(n_val, n - 8)
    n_tr = n - n_val
    return np.arange(n_tr, dtype=np.int64), np.arange(n_tr, n, dtype=np.int64)


# ---------------------------------------------------------------------------
# PyTorch implementation
# ---------------------------------------------------------------------------
if HAS_TORCH:

    class _TorchCausalConv1d(nn.Module):
        def __init__(self, in_ch: int, out_ch: int, kernel_size: int = 3, dilation: int = 1) -> None:
            super().__init__()
            self.left_pad = (kernel_size - 1) * dilation
            self.conv = nn.Conv1d(in_ch, out_ch, kernel_size, dilation=dilation, padding=0)

        def forward(self, x: torch.Tensor) -> torch.Tensor:
            # x: (B, C, S)
            if self.left_pad > 0:
                x = F.pad(x, (self.left_pad, 0))
            return self.conv(x)

    class _TorchNeuroBookNet(nn.Module):
        def __init__(
            self,
            n_features: int,
            seq_len: int,
            n_classes: int,
            d_model: int = 64,
            n_heads: int = 4,
            dropout: float = 0.2,
        ) -> None:
            super().__init__()
            self.conv1 = _TorchCausalConv1d(n_features, d_model, kernel_size=3, dilation=1)
            self.norm_c1 = nn.LayerNorm(d_model)
            self.conv2 = _TorchCausalConv1d(d_model, d_model, kernel_size=3, dilation=2)
            self.norm_c2 = nn.LayerNorm(d_model)

            pe = torch.from_numpy(_sinusoidal_pos_encoding(seq_len, d_model))
            self.register_buffer("pos_enc", pe.unsqueeze(0))

            self.norm_attn = nn.LayerNorm(d_model)
            self.mha = nn.MultiheadAttention(
                embed_dim=d_model, num_heads=n_heads, dropout=dropout, batch_first=True
            )
            self.norm_ffn = nn.LayerNorm(d_model)
            self.ffn = nn.Sequential(
                nn.Linear(d_model, d_model * 2),
                nn.GELU(),
                nn.Dropout(dropout),
                nn.Linear(d_model * 2, d_model),
            )

            self.tab_proj = nn.Sequential(
                nn.Linear(n_features, d_model),
                nn.LayerNorm(d_model),
                nn.GELU(),
                nn.Dropout(dropout),
            )
            self.fuse = nn.Linear(d_model * 3, d_model)
            self.res_norm = nn.LayerNorm(d_model)
            self.res_mlp = nn.Sequential(
                nn.Linear(d_model, d_model),
                nn.GELU(),
                nn.Dropout(dropout),
            )
            self.out_norm = nn.LayerNorm(d_model)
            self.head = nn.Linear(d_model, n_classes)
            self.drop = nn.Dropout(dropout)

        def forward(self, x_seq: torch.Tensor, x_tab: torch.Tensor) -> torch.Tensor:
            # x_seq: (B, S, F)
            h = x_seq.transpose(1, 2)
            h = F.gelu(self.conv1(h)).transpose(1, 2)
            h = self.norm_c1(h)

            h2 = F.gelu(self.conv2(h.transpose(1, 2))).transpose(1, 2)
            h = self.norm_c2(h + self.drop(h2))

            seq_len = h.size(1)
            h = h + self.pos_enc[:, :seq_len, :]

            causal_mask = torch.triu(
                torch.ones(seq_len, seq_len, device=h.device, dtype=torch.bool), diagonal=1
            )
            h_norm = self.norm_attn(h)
            attn_out, _ = self.mha(
                h_norm, h_norm, h_norm, attn_mask=causal_mask, need_weights=False
            )
            h = h + self.drop(attn_out)
            h = h + self.drop(self.ffn(self.norm_ffn(h)))

            seq_last = h[:, -1, :]
            seq_mean = h.mean(dim=1)
            tab_feat = self.tab_proj(x_tab)

            fused = F.gelu(self.fuse(torch.cat([seq_last, seq_mean, tab_feat], dim=-1)))
            z = fused + self.res_mlp(self.res_norm(fused))
            return self.head(self.out_norm(z))


# ---------------------------------------------------------------------------
# Pure-NumPy fallback implementation (CausalConv1d + LayerNorm + MHA + Residual MLP)
# ---------------------------------------------------------------------------
def _gelu(x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Fast GELU approximation and derivative."""
    c = math.sqrt(2.0 / math.pi)
    x3 = x * x * x
    inner = c * (x + 0.044715 * x3)
    t = np.tanh(inner)
    y = 0.5 * x * (1.0 + t)
    sech2 = 1.0 - t * t
    dy = 0.5 * (1.0 + t) + 0.5 * x * sech2 * c * (1.0 + 3.0 * 0.044715 * x * x)
    return y, dy


def _softmax(x: np.ndarray, axis: int = -1) -> np.ndarray:
    m = np.max(x, axis=axis, keepdims=True)
    e = np.exp(x - m)
    return e / np.sum(e, axis=axis, keepdims=True)


class _NumpyNeuroBookEngine:
    """Vectorized pure-NumPy causal temporal-conv + attention + residual network with AdamW."""

    def __init__(
        self,
        n_features: int,
        seq_len: int,
        n_classes: int,
        d_model: int = 48,
        n_heads: int = 4,
        dropout: float = 0.2,
        seed: int = 42,
    ) -> None:
        if d_model % n_heads != 0:
            raise ValueError(f"d_model ({d_model}) must be divisible by n_heads ({n_heads})")
        self.n_features = n_features
        self.seq_len = seq_len
        self.n_classes = n_classes
        self.d_model = d_model
        self.n_heads = n_heads
        self.head_dim = d_model // n_heads
        self.dropout = dropout
        self.rng = np.random.default_rng(seed)
        self.pos_enc = _sinusoidal_pos_encoding(seq_len, d_model).astype(np.float64)

        def _xavier(in_d: int, out_d: int) -> np.ndarray:
            scale = math.sqrt(2.0 / (in_d + out_d))
            return (self.rng.standard_normal((in_d, out_d)) * scale).astype(np.float64)

        k = 3
        self.params: dict[str, np.ndarray] = {
            # CausalConv1d: (kernel, in_ch, out_ch)
            "conv_w": (self.rng.standard_normal((k, n_features, d_model)) * math.sqrt(2.0 / (k * n_features + d_model))).astype(np.float64),
            "conv_b": np.zeros(d_model, dtype=np.float64),
            "ln_c_g": np.ones(d_model, dtype=np.float64),
            "ln_c_b": np.zeros(d_model, dtype=np.float64),
            # Causal Multi-Head Attention
            "ln_a_g": np.ones(d_model, dtype=np.float64),
            "ln_a_b": np.zeros(d_model, dtype=np.float64),
            "w_q": _xavier(d_model, d_model),
            "b_q": np.zeros(d_model, dtype=np.float64),
            "w_k": _xavier(d_model, d_model),
            "b_k": np.zeros(d_model, dtype=np.float64),
            "w_v": _xavier(d_model, d_model),
            "b_v": np.zeros(d_model, dtype=np.float64),
            "w_o": _xavier(d_model, d_model),
            "b_o": np.zeros(d_model, dtype=np.float64),
            # Tabular projection + fusion + residual MLP + head
            "w_tab": _xavier(n_features, d_model),
            "b_tab": np.zeros(d_model, dtype=np.float64),
            "w_fuse": _xavier(2 * d_model, d_model),
            "b_fuse": np.zeros(d_model, dtype=np.float64),
            "ln_r_g": np.ones(d_model, dtype=np.float64),
            "ln_r_b": np.zeros(d_model, dtype=np.float64),
            "w_res": _xavier(d_model, d_model),
            "b_res": np.zeros(d_model, dtype=np.float64),
            "w_out": _xavier(d_model, n_classes),
            "b_out": np.zeros(n_classes, dtype=np.float64),
        }
        self.no_decay = {n for n in self.params if n.endswith("_b") or n.startswith("ln_") or n.startswith("b_")}

    def _ln_fwd(
        self, x: np.ndarray, gamma: np.ndarray, beta: np.ndarray, eps: float = 1e-5
    ) -> tuple[np.ndarray, tuple]:
        mu = np.mean(x, axis=-1, keepdims=True)
        xc = x - mu
        var = np.mean(xc * xc, axis=-1, keepdims=True)
        inv_std = 1.0 / np.sqrt(var + eps)
        x_hat = xc * inv_std
        out = x_hat * gamma + beta
        return out, (x_hat, inv_std, gamma)

    def _ln_bwd(
        self, dout: np.ndarray, cache: tuple
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        x_hat, inv_std, gamma = cache
        reduce_axes = tuple(range(dout.ndim - 1))
        dgamma = np.sum(dout * x_hat, axis=reduce_axes)
        dbeta = np.sum(dout, axis=reduce_axes)
        dxhat = dout * gamma
        d_feat = dout.shape[-1]
        dx = (
            inv_std
            / d_feat
            * (
                d_feat * dxhat
                - np.sum(dxhat, axis=-1, keepdims=True)
                - x_hat * np.sum(dxhat * x_hat, axis=-1, keepdims=True)
            )
        )
        return dx, dgamma, dbeta

    def forward(
        self, x_seq: np.ndarray, x_tab: np.ndarray, train: bool = False
    ) -> tuple[np.ndarray, dict]:
        p = self.params
        b_size, seq_len, _ = x_seq.shape
        k = p["conv_w"].shape[0]
        pad = k - 1

        # 1. CausalConv1d (left-pad only)
        x_pad = np.pad(x_seq.astype(np.float64), ((0, 0), (pad, 0), (0, 0)), mode="constant")
        # Build sliding windows (B, S, K, F)
        cols = np.stack([x_pad[:, j : j + seq_len, :] for j in range(k)], axis=2)
        conv_pre = np.einsum("bskf,kfd->bsd", cols, p["conv_w"]) + p["conv_b"]
        conv_act, d_conv_act = _gelu(conv_pre)
        h_conv, ln_c_cache = self._ln_fwd(conv_act, p["ln_c_g"], p["ln_c_b"])
        h_in = h_conv + self.pos_enc[:seq_len][None, :, :]

        # 2. Pre-LN Causal Multi-Head Self-Attention
        h_norm, ln_a_cache = self._ln_fwd(h_in, p["ln_a_g"], p["ln_a_b"])
        q = h_norm @ p["w_q"] + p["b_q"]
        k_mat = h_norm @ p["w_k"] + p["b_k"]
        v = h_norm @ p["w_v"] + p["b_v"]

        qh = q.reshape(b_size, seq_len, self.n_heads, self.head_dim).transpose(0, 2, 1, 3)
        kh = k_mat.reshape(b_size, seq_len, self.n_heads, self.head_dim).transpose(0, 2, 1, 3)
        vh = v.reshape(b_size, seq_len, self.n_heads, self.head_dim).transpose(0, 2, 1, 3)

        scale = 1.0 / math.sqrt(self.head_dim)
        scores = (qh @ kh.transpose(0, 1, 3, 2)) * scale
        causal_mask = np.triu(np.ones((seq_len, seq_len), dtype=bool), k=1)
        scores = np.where(causal_mask[None, None, :, :], -1e9, scores)
        attn_w = _softmax(scores, axis=-1)
        ctx = attn_w @ vh  # (B, H, S, D_h)
        ctx_flat = ctx.transpose(0, 2, 1, 3).reshape(b_size, seq_len, self.d_model)
        attn_proj = ctx_flat @ p["w_o"] + p["b_o"]

        if train and self.dropout > 0.0:
            drop_a = (self.rng.random(attn_proj.shape) >= self.dropout).astype(np.float64) / (
                1.0 - self.dropout
            )
            attn_drop = attn_proj * drop_a
        else:
            drop_a = None
            attn_drop = attn_proj

        h = h_in + attn_drop
        seq_last = h[:, -1, :]

        # 3. Tabular fusion + Residual MLP
        tab_pre = x_tab.astype(np.float64) @ p["w_tab"] + p["b_tab"]
        tab_act, d_tab_act = _gelu(tab_pre)
        concat = np.concatenate([seq_last, tab_act], axis=-1)
        fuse_pre = concat @ p["w_fuse"] + p["b_fuse"]
        fused, d_fuse = _gelu(fuse_pre)

        res_norm, ln_r_cache = self._ln_fwd(fused, p["ln_r_g"], p["ln_r_b"])
        res_pre = res_norm @ p["w_res"] + p["b_res"]
        res_act, d_res_act = _gelu(res_pre)
        if train and self.dropout > 0.0:
            drop_r = (self.rng.random(res_act.shape) >= self.dropout).astype(np.float64) / (
                1.0 - self.dropout
            )
            res_drop = res_act * drop_r
        else:
            drop_r = None
            res_drop = res_act

        z = fused + res_drop
        logits = z @ p["w_out"] + p["b_out"]

        cache = {
            "cols": cols,
            "d_conv_act": d_conv_act,
            "ln_c_cache": ln_c_cache,
            "ln_a_cache": ln_a_cache,
            "h_norm": h_norm,
            "qh": qh,
            "kh": kh,
            "vh": vh,
            "attn_w": attn_w,
            "ctx_flat": ctx_flat,
            "drop_a": drop_a,
            "scale": scale,
            "x_tab": x_tab.astype(np.float64),
            "d_tab_act": d_tab_act,
            "concat": concat,
            "d_fuse": d_fuse,
            "ln_r_cache": ln_r_cache,
            "res_norm": res_norm,
            "d_res_act": d_res_act,
            "drop_r": drop_r,
            "z": z,
            "seq_len": seq_len,
        }
        return logits, cache

    def backward(self, dlogits: np.ndarray, cache: dict) -> dict[str, np.ndarray]:
        p = self.params
        grads: dict[str, np.ndarray] = {}
        b_size = dlogits.shape[0]
        seq_len = cache["seq_len"]

        # Output head
        grads["w_out"] = cache["z"].T @ dlogits
        grads["b_out"] = np.sum(dlogits, axis=0)
        dz = dlogits @ p["w_out"].T

        # Residual MLP
        d_res_drop = dz
        d_res_act = d_res_drop * cache["drop_r"] if cache["drop_r"] is not None else d_res_drop
        d_res_pre = d_res_act * cache["d_res_act"]
        grads["w_res"] = cache["res_norm"].T @ d_res_pre
        grads["b_res"] = np.sum(d_res_pre, axis=0)
        d_res_norm = d_res_pre @ p["w_res"].T
        d_fused_res, grads["ln_r_g"], grads["ln_r_b"] = self._ln_bwd(
            d_res_norm, cache["ln_r_cache"]
        )
        d_fused = dz + d_fused_res

        # Fusion + tabular projection
        d_fuse_pre = d_fused * cache["d_fuse"]
        grads["w_fuse"] = cache["concat"].T @ d_fuse_pre
        grads["b_fuse"] = np.sum(d_fuse_pre, axis=0)
        d_concat = d_fuse_pre @ p["w_fuse"].T

        d_seq_last = d_concat[:, : self.d_model]
        d_tab_act = d_concat[:, self.d_model :]
        d_tab_pre = d_tab_act * cache["d_tab_act"]
        grads["w_tab"] = cache["x_tab"].T @ d_tab_pre
        grads["b_tab"] = np.sum(d_tab_pre, axis=0)

        # Back into sequence state h (only last timestep contributes to seq_last)
        dh = np.zeros((b_size, seq_len, self.d_model), dtype=np.float64)
        dh[:, -1, :] = d_seq_last

        d_attn_drop = dh
        d_attn_proj = d_attn_drop * cache["drop_a"] if cache["drop_a"] is not None else d_attn_drop

        grads["w_o"] = np.einsum("bsd,bse->de", cache["ctx_flat"], d_attn_proj)
        grads["b_o"] = np.sum(d_attn_proj, axis=(0, 1))
        d_ctx_flat = d_attn_proj @ p["w_o"].T
        d_ctx = d_ctx_flat.reshape(b_size, seq_len, self.n_heads, self.head_dim).transpose(0, 2, 1, 3)

        attn_w = cache["attn_w"]
        vh = cache["vh"]
        qh = cache["qh"]
        kh = cache["kh"]

        d_attn_w = d_ctx @ vh.transpose(0, 1, 3, 2)
        d_vh = attn_w.transpose(0, 1, 3, 2) @ d_ctx

        # Softmax Jacobian per row
        dot_aw = np.sum(d_attn_w * attn_w, axis=-1, keepdims=True)
        d_scores = attn_w * (d_attn_w - dot_aw) * cache["scale"]

        d_qh = d_scores @ kh
        d_kh = d_scores.transpose(0, 1, 3, 2) @ qh

        dq = d_qh.transpose(0, 2, 1, 3).reshape(b_size, seq_len, self.d_model)
        dk = d_kh.transpose(0, 2, 1, 3).reshape(b_size, seq_len, self.d_model)
        dv = d_vh.transpose(0, 2, 1, 3).reshape(b_size, seq_len, self.d_model)

        h_norm = cache["h_norm"]
        grads["w_q"] = np.einsum("bsd,bse->de", h_norm, dq)
        grads["b_q"] = np.sum(dq, axis=(0, 1))
        grads["w_k"] = np.einsum("bsd,bse->de", h_norm, dk)
        grads["b_k"] = np.sum(dk, axis=(0, 1))
        grads["w_v"] = np.einsum("bsd,bse->de", h_norm, dv)
        grads["b_v"] = np.sum(dv, axis=(0, 1))

        d_h_norm = dq @ p["w_q"].T + dk @ p["w_k"].T + dv @ p["w_v"].T
        dh_in_a, grads["ln_a_g"], grads["ln_a_b"] = self._ln_bwd(d_h_norm, cache["ln_a_cache"])
        dh_conv = dh + dh_in_a

        d_conv_act, grads["ln_c_g"], grads["ln_c_b"] = self._ln_bwd(dh_conv, cache["ln_c_cache"])
        d_conv_pre = d_conv_act * cache["d_conv_act"]
        grads["conv_w"] = np.einsum("bskf,bsd->kfd", cache["cols"], d_conv_pre)
        grads["conv_b"] = np.sum(d_conv_pre, axis=(0, 1))
        return grads

    def get_state(self) -> dict[str, np.ndarray]:
        return {k: v.copy() for k, v in self.params.items()}

    def set_state(self, state: dict[str, np.ndarray]) -> None:
        self.params = {k: v.copy() for k, v in state.items()}


# ---------------------------------------------------------------------------
# Public Classifier Interfaces
# ---------------------------------------------------------------------------
class NeuroBookClassifier:
    """Unified NeuroBook classifier with fit(X_seq, X_tab, y) / predict_proba(X_seq, X_tab).

    Uses PyTorch backend when available (or requested), otherwise clean pure-NumPy fallback.
    """

    def __init__(
        self,
        d_model: int = 48,
        n_heads: int = 4,
        dropout: float = 0.2,
        lr: float = 1e-3,
        weight_decay: float = 1e-2,
        max_epochs: int = 40,
        batch_size: int = 64,
        patience: int = 7,
        val_frac: float = 0.15,
        use_class_weights: bool = True,
        backend: Literal["auto", "torch", "numpy"] = "auto",
        seed: int = 42,
    ) -> None:
        self.d_model = d_model
        self.n_heads = n_heads
        self.dropout = dropout
        self.lr = lr
        self.weight_decay = weight_decay
        self.max_epochs = max_epochs
        self.batch_size = batch_size
        self.patience = patience
        self.val_frac = val_frac
        self.use_class_weights = use_class_weights
        self.backend = backend
        self.seed = seed

        self.active_backend_: str = ""
        self.classes_: np.ndarray = np.array([], dtype=np.int64)
        self.mean_: np.ndarray | None = None
        self.std_: np.ndarray | None = None
        self._model: object = None
        self.history_: dict[str, list[float]] = {"train_loss": [], "val_loss": []}

    def _resolve_backend(self) -> str:
        if self.backend == "torch":
            if not HAS_TORCH:
                raise RuntimeError("PyTorch backend requested, but torch is not installed.")
            return "torch"
        if self.backend == "numpy":
            return "numpy"
        return "torch" if HAS_TORCH else "numpy"

    def _fit_scaler(self, x_seq: np.ndarray, x_tab: np.ndarray) -> None:
        flat = np.concatenate([x_seq.reshape(-1, x_seq.shape[-1]), x_tab], axis=0).astype(
            np.float64
        )
        self.mean_ = np.mean(flat, axis=0)
        std = np.std(flat, axis=0)
        self.std_ = np.where(std > 1e-6, std, 1.0)

    def _transform(self, x_seq: np.ndarray, x_tab: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        assert self.mean_ is not None and self.std_ is not None
        xs = np.clip((x_seq.astype(np.float64) - self.mean_) / self.std_, -10.0, 10.0).astype(
            np.float32
        )
        xt = np.clip((x_tab.astype(np.float64) - self.mean_) / self.std_, -10.0, 10.0).astype(
            np.float32
        )
        return xs, xt

    def fit(
        self,
        X_seq: np.ndarray,
        X_tab: np.ndarray,
        y: np.ndarray,
        classes: np.ndarray | None = None,
    ) -> "NeuroBookClassifier":
        y_arr = np.asarray(y, dtype=np.int64)
        self.classes_ = (
            np.sort(np.unique(y_arr)) if classes is None else np.asarray(classes, dtype=np.int64)
        )
        class_to_idx = {int(c): i for i, c in enumerate(self.classes_)}
        y_idx = np.asarray([class_to_idx[int(v)] for v in y_arr], dtype=np.int64)
        n_classes = len(self.classes_)

        tr_idx, val_idx = _chronological_split(len(y_idx), self.val_frac)
        self._fit_scaler(X_seq[tr_idx], X_tab[tr_idx])
        xs_tr, xt_tr = self._transform(X_seq[tr_idx], X_tab[tr_idx])
        y_tr = y_idx[tr_idx]

        has_val = len(val_idx) > 0
        if has_val:
            xs_val, xt_val = self._transform(X_seq[val_idx], X_tab[val_idx])
            y_val = y_idx[val_idx]
        else:
            xs_val, xt_val, y_val = xs_tr, xt_tr, y_tr

        cw = (
            _compute_class_weights(y_tr, n_classes)
            if self.use_class_weights
            else np.ones(n_classes, dtype=np.float64)
        )

        self.active_backend_ = self._resolve_backend()
        self.history_ = {"train_loss": [], "val_loss": []}

        if self.active_backend_ == "torch":
            self._fit_torch(xs_tr, xt_tr, y_tr, xs_val, xt_val, y_val, cw, n_classes)
        else:
            self._fit_numpy(xs_tr, xt_tr, y_tr, xs_val, xt_val, y_val, cw, n_classes)
        return self

    def _fit_torch(
        self,
        xs_tr: np.ndarray,
        xt_tr: np.ndarray,
        y_tr: np.ndarray,
        xs_val: np.ndarray,
        xt_val: np.ndarray,
        y_val: np.ndarray,
        cw: np.ndarray,
        n_classes: int,
    ) -> None:
        torch.manual_seed(self.seed)
        np_rng = np.random.default_rng(self.seed)
        seq_len, n_features = xs_tr.shape[1], xs_tr.shape[2]
        model = _TorchNeuroBookNet(
            n_features=n_features,
            seq_len=seq_len,
            n_classes=n_classes,
            d_model=self.d_model,
            n_heads=self.n_heads,
            dropout=self.dropout,
        )
        optimizer = torch.optim.AdamW(
            model.parameters(), lr=self.lr, weight_decay=self.weight_decay
        )
        scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(
            optimizer, T_max=max(1, self.max_epochs), eta_min=self.lr * 0.05
        )
        criterion = nn.CrossEntropyLoss(weight=torch.tensor(cw, dtype=torch.float32))

        x_val_s = torch.from_numpy(xs_val)
        x_val_t = torch.from_numpy(xt_val)
        y_val_t = torch.from_numpy(y_val)

        best_loss = float("inf")
        best_state = copy.deepcopy(model.state_dict())
        wait = 0

        for _epoch in range(self.max_epochs):
            model.train()
            perm = np_rng.permutation(len(y_tr))
            tr_losses = []
            for start in range(0, len(perm), self.batch_size):
                b = perm[start : start + self.batch_size]
                bx_s = torch.from_numpy(xs_tr[b])
                bx_t = torch.from_numpy(xt_tr[b])
                by = torch.from_numpy(y_tr[b])

                optimizer.zero_grad()
                logits = model(bx_s, bx_t)
                loss = criterion(logits, by)
                loss.backward()
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                optimizer.step()
                tr_losses.append(float(loss.item()))
            scheduler.step()

            model.eval()
            with torch.no_grad():
                val_logits = model(x_val_s, x_val_t)
                val_loss = float(criterion(val_logits, y_val_t).item())

            self.history_["train_loss"].append(float(np.mean(tr_losses)))
            self.history_["val_loss"].append(val_loss)

            if val_loss < best_loss - 1e-5:
                best_loss = val_loss
                best_state = copy.deepcopy(model.state_dict())
                wait = 0
            else:
                wait += 1
                if wait >= self.patience:
                    break

        model.load_state_dict(best_state)
        model.eval()
        self._model = model

    def _fit_numpy(
        self,
        xs_tr: np.ndarray,
        xt_tr: np.ndarray,
        y_tr: np.ndarray,
        xs_val: np.ndarray,
        xt_val: np.ndarray,
        y_val: np.ndarray,
        cw: np.ndarray,
        n_classes: int,
    ) -> None:
        seq_len, n_features = xs_tr.shape[1], xs_tr.shape[2]
        engine = _NumpyNeuroBookEngine(
            n_features=n_features,
            seq_len=seq_len,
            n_classes=n_classes,
            d_model=self.d_model,
            n_heads=self.n_heads,
            dropout=self.dropout,
            seed=self.seed,
        )
        m = {k: np.zeros_like(v) for k, v in engine.params.items()}
        v = {k: np.zeros_like(val) for k, val in engine.params.items()}
        beta1, beta2, eps = 0.9, 0.999, 1e-8
        step = 0

        best_loss = float("inf")
        best_state = engine.get_state()
        wait = 0
        np_rng = np.random.default_rng(self.seed)

        def _ce_loss_and_grad(logits: np.ndarray, targets: np.ndarray) -> tuple[float, np.ndarray]:
            probs = _softmax(logits, axis=-1)
            sw = cw[targets]
            nll = -np.log(np.clip(probs[np.arange(len(targets)), targets], 1e-12, 1.0))
            loss_val = float(np.sum(sw * nll) / np.sum(sw))
            dlogits = probs.copy()
            dlogits[np.arange(len(targets)), targets] -= 1.0
            dlogits *= (sw[:, None] / np.sum(sw))
            return loss_val, dlogits

        for epoch in range(self.max_epochs):
            # Cosine LR schedule
            lr_t = self.lr * (
                0.05 + 0.95 * 0.5 * (1.0 + math.cos(math.pi * epoch / max(1, self.max_epochs)))
            )
            perm = np_rng.permutation(len(y_tr))
            tr_losses = []

            for start in range(0, len(perm), self.batch_size):
                b = perm[start : start + self.batch_size]
                logits, cache = engine.forward(xs_tr[b], xt_tr[b], train=True)
                loss_val, dlogits = _ce_loss_and_grad(logits, y_tr[b])
                tr_losses.append(loss_val)

                grads = engine.backward(dlogits, cache)
                # Global norm clip
                sq_norm = sum(float(np.sum(g * g)) for g in grads.values())
                norm = math.sqrt(sq_norm)
                clip_coef = min(1.0, 1.0 / (norm + 1e-12))

                step += 1
                bc1 = 1.0 - beta1**step
                bc2 = 1.0 - beta2**step
                for name, param in engine.params.items():
                    g = grads[name] * clip_coef
                    m[name] = beta1 * m[name] + (1.0 - beta1) * g
                    v[name] = beta2 * v[name] + (1.0 - beta2) * (g * g)
                    m_hat = m[name] / bc1
                    v_hat = v[name] / bc2
                    if name not in engine.no_decay:
                        param -= lr_t * self.weight_decay * param
                    param -= lr_t * m_hat / (np.sqrt(v_hat) + eps)

            val_logits, _ = engine.forward(xs_val, xt_val, train=False)
            val_loss, _ = _ce_loss_and_grad(val_logits, y_val)

            self.history_["train_loss"].append(float(np.mean(tr_losses)))
            self.history_["val_loss"].append(val_loss)

            if val_loss < best_loss - 1e-5:
                best_loss = val_loss
                best_state = engine.get_state()
                wait = 0
            else:
                wait += 1
                if wait >= self.patience:
                    break

        engine.set_state(best_state)
        self._model = engine

    def predict_proba(self, X_seq: np.ndarray, X_tab: np.ndarray) -> np.ndarray:
        if self._model is None:
            raise RuntimeError("Model has not been fitted.")
        xs, xt = self._transform(X_seq, X_tab)
        if self.active_backend_ == "torch":
            assert isinstance(self._model, _TorchNeuroBookNet)
            self._model.eval()
            probs_list = []
            with torch.no_grad():
                for start in range(0, len(xs), max(256, self.batch_size)):
                    logits = self._model(
                        torch.from_numpy(xs[start : start + 256]),
                        torch.from_numpy(xt[start : start + 256]),
                    )
                    probs_list.append(torch.softmax(logits, dim=-1).numpy())
            return np.concatenate(probs_list, axis=0) if probs_list else np.empty((0, len(self.classes_)))

        assert isinstance(self._model, _NumpyNeuroBookEngine)
        logits, _ = self._model.forward(xs, xt, train=False)
        return _softmax(logits, axis=-1)

    def predict(self, X_seq: np.ndarray, X_tab: np.ndarray) -> np.ndarray:
        probs = self.predict_proba(X_seq, X_tab)
        return self.classes_[np.argmax(probs, axis=-1)]


class TabularBaselineModel:
    """HistGradientBoostingClassifier / LogisticRegression baseline with unified (X_seq, X_tab) API."""

    def __init__(
        self,
        model_type: Literal["hgbc", "logistic"] = "hgbc",
        use_seq_summary: bool = False,
        max_iter: int = 250,
        learning_rate: float = 0.05,
        max_depth: int = 5,
        l2_regularization: float = 1.0,
        C: float = 0.5,
        seed: int = 42,
    ) -> None:
        self.model_type = model_type
        self.use_seq_summary = use_seq_summary
        self.max_iter = max_iter
        self.learning_rate = learning_rate
        self.max_depth = max_depth
        self.l2_regularization = l2_regularization
        self.C = C
        self.seed = seed

        self.scaler_ = StandardScaler()
        self.classes_: np.ndarray = np.array([], dtype=np.int64)
        self._estimator: object = None

    def _featurize(self, X_seq: np.ndarray, X_tab: np.ndarray) -> np.ndarray:
        xt = np.asarray(X_tab, dtype=np.float64)
        if not self.use_seq_summary:
            return xt
        xs = np.asarray(X_seq, dtype=np.float64)
        seq_mean = np.mean(xs, axis=1)
        seq_std = np.std(xs, axis=1)
        seq_delta = xt - xs[:, 0, :]
        return np.concatenate([xt, seq_mean, seq_std, seq_delta], axis=-1)

    def fit(
        self,
        X_seq: np.ndarray,
        X_tab: np.ndarray,
        y: np.ndarray,
        classes: np.ndarray | None = None,
    ) -> "TabularBaselineModel":
        y_arr = np.asarray(y, dtype=np.int64)
        self.classes_ = (
            np.sort(np.unique(y_arr)) if classes is None else np.asarray(classes, dtype=np.int64)
        )
        feats = self._featurize(X_seq, X_tab)
        feats_scaled = np.clip(self.scaler_.fit_transform(feats), -10.0, 10.0)

        if self.model_type == "hgbc":
            est = HistGradientBoostingClassifier(
                max_iter=self.max_iter,
                learning_rate=self.learning_rate,
                max_depth=self.max_depth,
                l2_regularization=self.l2_regularization,
                early_stopping=False,
                class_weight="balanced",
                random_state=self.seed,
            )
        elif self.model_type == "logistic":
            est = LogisticRegression(
                C=self.C,
                max_iter=1000,
                class_weight="balanced",
                random_state=self.seed,
            )
        else:
            raise ValueError(f"Unsupported model_type: {self.model_type}")

        est.fit(feats_scaled, y_arr)
        self._estimator = est
        return self

    def predict_proba(self, X_seq: np.ndarray, X_tab: np.ndarray) -> np.ndarray:
        if self._estimator is None:
            raise RuntimeError("Baseline model has not been fitted.")
        feats = self._featurize(X_seq, X_tab)
        feats_scaled = np.clip(self.scaler_.transform(feats), -10.0, 10.0)
        raw_probs = self._estimator.predict_proba(feats_scaled)  # type: ignore[attr-defined]
        est_classes = self._estimator.classes_  # type: ignore[attr-defined]
        if np.array_equal(est_classes, self.classes_):
            return raw_probs
        aligned = np.zeros((len(feats_scaled), len(self.classes_)), dtype=np.float64)
        class_pos = {int(c): i for i, c in enumerate(self.classes_)}
        for j, c in enumerate(est_classes):
            if int(c) in class_pos:
                aligned[:, class_pos[int(c)]] = raw_probs[:, j]
        row_sums = np.sum(aligned, axis=1, keepdims=True)
        return np.where(row_sums > 0, aligned / np.where(row_sums > 0, row_sums, 1.0), 1.0 / len(self.classes_))

    def predict(self, X_seq: np.ndarray, X_tab: np.ndarray) -> np.ndarray:
        probs = self.predict_proba(X_seq, X_tab)
        return self.classes_[np.argmax(probs, axis=-1)]
