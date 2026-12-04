"""Smoke and contract tests for model_neuro.py (NeuroBook PyTorch/NumPy & Tabular Baselines)."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from model_neuro import HAS_TORCH, NeuroBookClassifier, TabularBaselineModel


def _make_synthetic_seq_tab(n: int = 180, seq_len: int = 24, n_feat: int = 12, seed: int = 11):
    rng = np.random.default_rng(seed)
    x_seq = rng.normal(0.0, 1.0, size=(n, seq_len, n_feat)).astype(np.float32)
    x_tab = x_seq[:, -1, :].copy()
    score = 1.2 * x_tab[:, 0] - 0.8 * np.mean(x_seq[:, -4:, 1], axis=1)
    y = np.where(score > 0.6, 1, np.where(score < -0.6, 2, 0)).astype(np.int64)
    return x_seq, x_tab, y


def test_numpy_neurobook_fit_predict_proba() -> None:
    x_seq, x_tab, y = _make_synthetic_seq_tab()
    clf = NeuroBookClassifier(
        d_model=16,
        n_heads=4,
        dropout=0.1,
        lr=3e-3,
        max_epochs=8,
        batch_size=32,
        patience=5,
        backend="numpy",
        seed=42,
    )
    clf.fit(x_seq[:140], x_tab[:140], y[:140], classes=np.array([0, 1, 2]))
    assert clf.active_backend_ == "numpy"
    assert len(clf.history_["train_loss"]) >= 1
    assert clf.history_["train_loss"][-1] < clf.history_["train_loss"][0] + 0.2

    probs = clf.predict_proba(x_seq[140:], x_tab[140:])
    assert probs.shape == (40, 3)
    assert np.isfinite(probs).all()
    assert np.all(probs >= 0.0)
    assert np.allclose(probs.sum(axis=1), 1.0, atol=1e-6)


def test_torch_or_auto_neurobook_fit_predict_proba() -> None:
    x_seq, x_tab, y = _make_synthetic_seq_tab()
    clf = NeuroBookClassifier(
        d_model=16,
        n_heads=4,
        dropout=0.1,
        lr=3e-3,
        max_epochs=8,
        batch_size=32,
        patience=5,
        backend="auto",
        seed=42,
    )
    clf.fit(x_seq[:140], x_tab[:140], y[:140], classes=np.array([0, 1, 2]))
    expected_backend = "torch" if HAS_TORCH else "numpy"
    assert clf.active_backend_ == expected_backend

    probs = clf.predict_proba(x_seq[140:], x_tab[140:])
    assert probs.shape == (40, 3)
    assert np.isfinite(probs).all()
    assert np.all(probs >= 0.0)
    assert np.allclose(probs.sum(axis=1), 1.0, atol=1e-6)


def test_tabular_baselines_identical_interface() -> None:
    x_seq, x_tab, y = _make_synthetic_seq_tab()
    for mtype in ("hgbc", "logistic"):
        model = TabularBaselineModel(model_type=mtype, max_iter=30, seed=42)
        model.fit(x_seq[:140], x_tab[:140], y[:140], classes=np.array([0, 1, 2]))
        probs = model.predict_proba(x_seq[140:], x_tab[140:])
        assert probs.shape == (40, 3)
        assert np.isfinite(probs).all()
        assert np.all(probs >= 0.0)
        assert np.allclose(probs.sum(axis=1), 1.0, atol=1e-6)
