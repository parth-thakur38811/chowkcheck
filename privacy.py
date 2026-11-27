import contextlib
import os
import tempfile

import cv2


def pixelate_regions(image, boxes, margin=0.12, blocks=10):
    out = image.copy()
    height, width = out.shape[:2]
    for x1, y1, x2, y2 in boxes:
        dx = (x2 - x1) * margin
        dy = (y2 - y1) * margin
        left, top = max(0, int(x1 - dx)), max(0, int(y1 - dy))
        right, bottom = min(width, int(x2 + dx)), min(height, int(y2 + dy))
        if right - left < 2 or bottom - top < 2:
            continue
        region = out[top:bottom, left:right]
        small = cv2.resize(region, (max(1, (right - left) // blocks), max(1, (bottom - top) // blocks)),
                           interpolation=cv2.INTER_LINEAR)
        coarse = cv2.resize(small, (right - left, bottom - top), interpolation=cv2.INTER_NEAREST)
        out[top:bottom, left:right] = cv2.GaussianBlur(coarse, (5, 5), 0)
    return out


@contextlib.contextmanager
def temporary_copy(data, suffix):
    handle, path = tempfile.mkstemp(suffix=suffix, prefix="chowkcheck_")
    try:
        with os.fdopen(handle, "wb") as file:
            file.write(data)
        yield path
    finally:
        with contextlib.suppress(FileNotFoundError, PermissionError):
            os.remove(path)
