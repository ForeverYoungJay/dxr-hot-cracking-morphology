"""Small dependency-free binary image operations shared by analysis scripts."""
from __future__ import annotations

from typing import List
import numpy as np


def connected_components(mask: np.ndarray) -> List[np.ndarray]:
    """Return 8-connected component coordinates."""
    h, w = mask.shape
    seen = np.zeros_like(mask, dtype=bool)
    components = []
    offsets = [(dy, dx) for dy in (-1, 0, 1) for dx in (-1, 0, 1) if (dy, dx) != (0, 0)]
    for y, x in zip(*np.nonzero(mask)):
        if seen[y, x]:
            continue
        stack = [(int(y), int(x))]
        seen[y, x] = True
        pts = []
        while stack:
            cy, cx = stack.pop(); pts.append((cy, cx))
            for dy, dx in offsets:
                ny, nx = cy + dy, cx + dx
                if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not seen[ny, nx]:
                    seen[ny, nx] = True; stack.append((ny, nx))
        components.append(np.asarray(pts, dtype=np.int32))
    return components
