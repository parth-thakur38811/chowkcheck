import cv2
import numpy as np

GREEN = (70, 175, 60)
RED = (60, 60, 215)
YELLOW = (0, 190, 255)
BLUE = (210, 130, 40)
ORANGE = (40, 140, 245)
WHITE = (255, 255, 255)


def to_px(point):
    return int(round(point[0])), int(round(point[1]))


def text_scale(image):
    return max(0.45, image.shape[1] / 1700)


def label(image, text, origin, colour):
    scale = text_scale(image)
    thickness = max(1, int(round(scale * 2)))
    (w, h), base = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, scale, thickness)
    x = min(max(0, origin[0]), image.shape[1] - w - 8)
    y = min(max(h + 8, origin[1]), image.shape[0] - 4)
    cv2.rectangle(image, (x, y - h - 8), (x + w + 8, y + base - 2), colour, -1)
    cv2.putText(image, text, (x + 4, y - 4), cv2.FONT_HERSHEY_SIMPLEX, scale, WHITE, thickness, cv2.LINE_AA)


def half_mask(shape, line):
    height, width = shape[:2]
    (x1, y1), (x2, y2) = line
    xs = np.arange(width)[None, :]
    ys = np.arange(height)[:, None]
    return (x2 - x1) * (ys - y1) - (y2 - y1) * (xs - x1) >= 0


def tint_halves(image, line, true_colour, false_colour, alpha=0.2):
    mask = half_mask(image.shape, line)
    layer = np.empty_like(image)
    layer[mask] = true_colour
    layer[~mask] = false_colour
    return cv2.addWeighted(layer, alpha, image, 1 - alpha, 0)


def dashed_line(image, start, end, colour, thickness, dash=18):
    (x1, y1), (x2, y2) = start, end
    length = max(1.0, float(np.hypot(x2 - x1, y2 - y1)))
    steps = int(length // dash)
    for i in range(0, steps, 2):
        a = (x1 + (x2 - x1) * i / steps, y1 + (y2 - y1) * i / steps)
        b = (x1 + (x2 - x1) * min(i + 1, steps) / steps, y1 + (y2 - y1) * min(i + 1, steps) / steps)
        cv2.line(image, to_px(a), to_px(b), colour, thickness, cv2.LINE_AA)


def label_point(line):
    (x1, y1), (x2, y2) = line
    return to_px((x1 + (x2 - x1) * 0.04, y1 + (y2 - y1) * 0.04 - 6))


def draw_scene(image, line_a, line_b, centre_line=None, names=("A", "B"), halves=None):
    out = image.copy()
    if centre_line is not None and halves:
        out = tint_halves(out, centre_line, halves[0], halves[1])
    thickness = max(2, image.shape[1] // 450)
    for line, colour, name in ((line_a, GREEN, names[0]), (line_b, RED, names[1])):
        cv2.line(out, to_px(line[0]), to_px(line[1]), colour, thickness, cv2.LINE_AA)
        label(out, name, label_point(line), colour)
    if centre_line is not None:
        dashed_line(out, centre_line[0], centre_line[1], YELLOW, thickness)
    return out


def draw_boxes(image, boxes, names):
    out = image.copy()
    thickness = max(1, image.shape[1] // 900)
    for (x1, y1, x2, y2), name in boxes:
        if name not in names:
            continue
        cv2.rectangle(out, to_px((x1, y1)), to_px((x2, y2)), WHITE, thickness, cv2.LINE_AA)
    return out
