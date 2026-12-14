"""Scenes. One function per scene; each draws a full frame at time t (seconds within the scene)."""

import math

import cairo

from .character import draw_character
from .draw import ease_in_out, ease_out_back, ellipse, fill_and_ink, progress, rounded_rect, set_color


def draw_room(ctx, style, t, *, vase_wobble=0.0):
    w, h = style["canvas"]["width"], style["canvas"]["height"]
    p = style["palette"]
    floor_y = h * 0.68

    set_color(ctx, p["wall"])
    ctx.rectangle(0, 0, w, floor_y)
    ctx.fill()

    # Halftone dots, larger toward the bottom of the wall
    set_color(ctx, p["wall_dots"])
    spacing = 30
    for row in range(int(floor_y // spacing) + 1):
        radius = 2 + 6 * (row * spacing / floor_y)
        offset = spacing / 2 if row % 2 else 0
        for col in range(int(w // spacing) + 2):
            ctx.new_sub_path()
            ctx.arc(col * spacing + offset, row * spacing, radius, 0, 2 * math.pi)
    ctx.fill()

    # Floor
    set_color(ctx, p["floor"])
    ctx.rectangle(0, floor_y, w, h - floor_y)
    ctx.fill()
    set_color(ctx, p["floor_line"])
    ctx.set_line_width(5)
    for i in range(-6, 14):
        ctx.move_to(w / 2 + i * 60, floor_y)
        ctx.line_to(w / 2 + i * 260, h)
    ctx.stroke()
    set_color(ctx, style["ink"])
    ctx.set_line_width(style["outline_px"])
    ctx.move_to(0, floor_y)
    ctx.line_to(w, floor_y)
    ctx.stroke()

    # Window showing the weather (the clue lives here in Three Witnesses)
    rounded_rect(ctx, 600, 330, 360, 420, 24)
    fill_and_ink(ctx, p["window_frame"], style)
    rounded_rect(ctx, 630, 360, 300, 360, 12)
    fill_and_ink(ctx, p["sky"], style, width=6)
    ctx.save()
    rounded_rect(ctx, 630, 360, 300, 360, 12)
    ctx.clip()
    sun_bob = math.sin(t * 1.5) * 6
    ellipse(ctx, 840, 450 + sun_bob, 58, 58)
    fill_and_ink(ctx, "#ffe14d", style, width=6)
    ctx.restore()
    set_color(ctx, style["ink"])
    ctx.set_line_width(8)
    ctx.move_to(780, 360)
    ctx.line_to(780, 720)
    ctx.move_to(630, 540)
    ctx.line_to(930, 540)
    ctx.stroke()

    # Table with a vase
    table_y = floor_y - 170
    rounded_rect(ctx, 90, table_y, 330, 40, 10)
    fill_and_ink(ctx, p["table"], style)
    for lx in (120, 370):
        ctx.rectangle(lx, table_y + 40, 26, 130)
        fill_and_ink(ctx, p["table"], style)
    ctx.save()
    ctx.translate(255, table_y)
    ctx.rotate(vase_wobble)
    ctx.move_to(-40, 0)
    ctx.curve_to(-90, -60, -60, -150, -22, -170)
    ctx.line_to(-22, -210)
    ctx.line_to(22, -210)
    ctx.line_to(22, -170)
    ctx.curve_to(60, -150, 90, -60, 40, 0)
    ctx.close_path()
    fill_and_ink(ctx, p["vase"], style)
    ctx.restore()

    return floor_y


def draw_caption(ctx, style, words, accent_index, t_in, t):
    """A comic panel caption. Words pop in one after another."""
    w = style["canvas"]["width"]
    cap = style["captions"]
    p = style["palette"]
    size = cap["size_px"]
    ctx.select_font_face(cap["font"], cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(size)
    space = ctx.text_extents(" ").x_advance
    widths = [ctx.text_extents(word).x_advance for word in words]
    text_w = sum(widths) + space * (len(words) - 1)
    box_w, box_h = text_w + 90, size + 80
    box_x, box_y = (w - box_w) / 2, cap["safe_top_px"]

    appear = ease_out_back(progress(t, t_in, t_in + 0.25))
    if appear <= 0:
        return
    ctx.save()
    ctx.translate(w / 2, box_y + box_h / 2)
    ctx.scale(appear, appear)
    ctx.translate(-w / 2, -(box_y + box_h / 2))

    rounded_rect(ctx, box_x + 14, box_y + 14, box_w, box_h, 28)
    set_color(ctx, p["shadow"])
    ctx.fill()
    rounded_rect(ctx, box_x, box_y, box_w, box_h, 28)
    fill_and_ink(ctx, p["caption_bg"], style)

    x = box_x + 45
    baseline = box_y + box_h / 2 + size * 0.36
    for i, word in enumerate(words):
        pop = ease_out_back(progress(t, t_in + 0.12 * i, t_in + 0.12 * i + 0.2))
        if pop > 0:
            ctx.save()
            ctx.translate(x + widths[i] / 2, baseline - size * 0.35)
            ctx.scale(pop, pop)
            ctx.move_to(-widths[i] / 2, size * 0.35)
            set_color(ctx, p["accent"] if i == accent_index else p["caption_text"])
            ctx.show_text(word)
            ctx.restore()
        x += widths[i] + space
    ctx.restore()


def spike_scene(ctx, style, t):
    """5 s test: character pops in, lands, talks with a caption, camera pushes in."""
    w, h = style["canvas"]["width"], style["canvas"]["height"]
    zoom = 1 + style["camera"]["push_in_per_beat"] * ease_in_out(progress(t, 3.6, 5.0))
    ctx.save()
    ctx.translate(w / 2, h * 0.6)
    ctx.scale(zoom, zoom)
    ctx.translate(-w / 2, -h * 0.6)

    wobble = math.sin(t * 20) * 0.12 * max(0.0, 1 - abs(t - 1.05) * 3)
    floor_y = draw_room(ctx, style, t, vase_wobble=wobble)

    # Drop in from above, land with a squash at 0.9 s
    drop = progress(t, 0.3, 0.9)
    y = floor_y + 130 - (1 - drop * drop) * 1400
    squash = 0.0
    if 0.9 <= t < 1.3:
        squash = math.sin(progress(t, 0.9, 1.3) * math.pi) * (1 - progress(t, 0.9, 1.3))
    elif t < 0.9:
        squash = -0.5 * drop
    talking = 1.4 <= t <= 3.4
    draw_character(ctx, style, style["characters"]["mira"], w * 0.5, y, 1.25, t,
                   squash=squash, talking=talking, mood="smug", look=0.6 if t > 3.4 else 0.0)
    ctx.restore()

    draw_caption(ctx, style, ["I", "was", "outside", "ALL", "day."], 3, 1.4, t)


SFX_CUES = [("whoosh", 0.3), ("boing", 0.9), ("pop", 1.4), ("tick", 3.6)]
