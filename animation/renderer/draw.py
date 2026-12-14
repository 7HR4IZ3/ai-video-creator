"""Drawing primitives and easing shared by every scene."""

import math


def clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


def progress(t, start, end):
    """0..1 position of t inside [start, end]."""
    return clamp((t - start) / (end - start))


def ease_in_out(p):
    return p * p * (3 - 2 * p)


def ease_out_back(p, s=1.9):
    p -= 1
    return p * p * ((s + 1) * p + s) + 1


def hex_rgb(value):
    value = value.lstrip("#")
    return tuple(int(value[i : i + 2], 16) / 255 for i in (0, 2, 4))


def set_color(ctx, value, alpha=1.0):
    ctx.set_source_rgba(*hex_rgb(value), alpha)


def fill_and_ink(ctx, fill, style, width=None):
    """Fill the current path, then stroke it with the style's ink outline."""
    set_color(ctx, fill)
    ctx.fill_preserve()
    set_color(ctx, style["ink"])
    ctx.set_line_width(width or style["outline_px"])
    ctx.set_line_join(1)  # round
    ctx.set_line_cap(1)
    ctx.stroke()


def ellipse(ctx, cx, cy, rx, ry):
    ctx.save()
    ctx.translate(cx, cy)
    ctx.scale(rx, ry)
    ctx.new_sub_path()
    ctx.arc(0, 0, 1, 0, 2 * math.pi)
    ctx.restore()


def rounded_rect(ctx, x, y, w, h, r):
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    ctx.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    ctx.close_path()
