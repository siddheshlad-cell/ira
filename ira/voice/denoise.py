"""Noise suppression before STT. noisereduce (light) by default; DeepFilterNet optional."""
from __future__ import annotations

import numpy as np

from ..core.config import settings


def reduce(audio: np.ndarray) -> np.ndarray:
    """Denoise mono float32 audio at config sample rate. No-op on empty/short/silent."""
    if not settings.voice.denoise or audio.size < settings.voice.sample_rate // 2:
        return audio
    # Silent / near-silent input → denoise divides by ~0 and yields NaN. Skip it.
    if float(np.max(np.abs(audio))) < 1e-3:
        return audio
    sr = settings.voice.sample_rate

    # Prefer DeepFilterNet if installed (voice-pro), else noisereduce.
    try:
        from df.enhance import enhance, init_df  # type: ignore

        model, df_state, _ = init_df()
        import torch

        out = enhance(model, df_state, torch.from_numpy(audio).unsqueeze(0))
        return out.squeeze(0).cpu().numpy().astype(np.float32)
    except Exception:
        pass

    try:
        import noisereduce as nr

        out = nr.reduce_noise(y=audio, sr=sr, stationary=False).astype(np.float32)
        return np.nan_to_num(out)  # guard any residual NaN/inf
    except Exception:
        # Denoise unavailable — pass through rather than fail the pipeline.
        return audio
