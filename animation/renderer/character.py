"""A bean-shaped comic character rig. Everything is parameters, so every episode draws the same character."""

import math

from .draw import ellipse, fill_and_ink, set_color


def draw_character(ctx, style, colors, x, y, scale, t, *, squash=0.0, talking=False, mood="neutral", look=0.0):
    """Draw a character standing on (x, y).

    squash: -1..1, positive flattens (landing), negative stretches (jumping).
    look: -1..1 horizontal pupil direction.
    """
    ink = style["ink"]
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(scale * (1 + 0.18 * squash), scale * (1 - 0.18 * squash))

    # Feet
    for fx in (-48, 48):
        ellipse(ctx, fx, -14, 40, 20)
        fill_and_ink(ctx, ink, style)

    # Body: a bean with a gentle idle sway
    sway = math.sin(t * 2.2) * 4
    ellipse(ctx, sway * 0.3, -170, 120, 150)
    fill_and_ink(ctx, colors["body"], style)

    # Arms
    wave = math.sin(t * 9) * 18 if talking else 0
    ctx.set_line_width(26)
    ctx.set_line_cap(1)
    for side in (-1, 1):
        ctx.move_to(side * 108, -190)
        ctx.curve_to(side * 160, -160, side * 170, -110 + (wave if side > 0 else 0), side * 150, -80 + (wave if side > 0 else 0))
        set_color(ctx, ink)
        ctx.stroke()

    # Head
    hx, hy = sway, -360
    ellipse(ctx, hx, hy, 118, 108)
    fill_and_ink(ctx, colors["head"], style)

    # Hair tuft
    ctx.move_to(hx - 60, hy - 90)
    ctx.curve_to(hx - 40, hy - 150, hx + 10, hy - 130, hx, hy - 104)
    ctx.curve_to(hx + 30, hy - 160, hx + 80, hy - 120, hx + 58, hy - 92)
    ctx.close_path()
    fill_and_ink(ctx, colors["hair"], style)

    # Cheeks
    for cx in (-70, 70):
        ellipse(ctx, hx + cx, hy + 30, 22, 13)
        set_color(ctx, colors["cheek"], 0.8)
        ctx.fill()

    # Eyes, with a blink every ~3.1 s
    blink_phase = (t % 3.1) / 3.1
    lid = 0.12 if blink_phase > 0.96 else 1.0
    for ex in (-42, 42):
        ellipse(ctx, hx + ex, hy - 10, 26, 32 * lid)
        fill_and_ink(ctx, "#ffffff", style, width=6)
        if lid > 0.5:
            ellipse(ctx, hx + ex + look * 10, hy - 6, 11, 14)
            set_color(ctx, ink)
            ctx.fill()

    # Brows carry the mood
    tilt = {"neutral": 0, "smug": -10, "worried": 14, "angry": -18}[mood]
    ctx.set_line_width(9)
    set_color(ctx, ink)
    for side in (-1, 1):
        ctx.move_to(hx + side * 22, hy - 54 + (tilt if side > 0 else -tilt) * 0)
        ctx.line_to(hx + side * 64, hy - 54 - side * tilt * -1)
        ctx.stroke()

    # Mouth: opens and closes while talking
    if talking:
        open_amount = 0.5 + 0.5 * abs(math.sin(t * 14))
        ellipse(ctx, hx, hy + 52, 26, 8 + 18 * open_amount)
        fill_and_ink(ctx, "#7a1f3d", style, width=6)
    else:
        ctx.move_to(hx - 26, hy + 48)
        ctx.curve_to(hx - 10, hy + 64, hx + 10, hy + 64, hx + 26, hy + 48)
        ctx.set_line_width(8)
        ctx.stroke()

    ctx.restore()
