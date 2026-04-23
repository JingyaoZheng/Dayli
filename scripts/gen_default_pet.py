"""Generate default pet sprites with Pillow primitives.

Produces:
    assets\\pet\\cat_idle.gif     — 4-frame animated cat (coloured idle + blink)
    assets\\pet\\dog_idle.gif     — 4-frame animated dog (coloured)
    assets\\pet\\bear_idle.gif    — 4-frame animated bear (line-art style, halo only)
    assets\\pet\\tray_icon.png    — 32x32 cat face for system tray

Cat/dog are filled coloured characters; the bear is a pure line-art character
matching the aesthetic of ``bear_tray_icon_2.png``. Both styles use a light
halo ring *outside* the dark outline so the pet reads on any desktop colour —
a pure line-drawing without a halo would disappear on any background close to
the line colour.

Re-run after any tweak. The pet window loads whichever path is in PET_SPRITE
(default: assets\\pet\\cat_idle.gif).
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets" / "pet"
ASSETS.mkdir(parents=True, exist_ok=True)

SIZE = 240
BG = (0, 0, 0, 0)

# Palette — warm, muted, readable on both light and dark desktops.
LINE = (58, 46, 38, 255)            # dark brown outline (softer than pure black)
HALO = (252, 248, 240, 255)         # warm off-white ring around outline
CAT_BODY = (244, 182, 122, 255)     # soft ginger
CAT_BELLY = (253, 232, 206, 255)    # cream belly + muzzle patch
DOG_BODY = (212, 172, 126, 255)     # warm tan
DOG_BELLY = (245, 220, 185, 255)    # light cream
NOSE = (214, 102, 108, 255)         # muted pink nose
EYE = (48, 40, 64, 255)              # deep indigo iris
BLUSH = (243, 168, 170, 180)         # translucent cheek blush

# Fluffy bear palette — warm caramel tones, no sharp dark outline so edges
# can read as furry rather than drawn.
FLUFFY_MAIN = (200, 158, 110, 255)    # warm caramel body
FLUFFY_SHADE = (164, 120, 78, 255)    # darker brown for fur stipple / shadows
FLUFFY_HL = (236, 206, 166, 255)      # lighter cream for belly / muzzle / highlights
FLUFFY_OUTLINE = (84, 58, 40, 255)    # soft dark brown for feature strokes only
FLUFFY_INNER_EAR = (236, 178, 158, 255)  # warm pink for inner ears

STROKE = 5
HALO_STROKE = 4  # halo is this many px wider than the dark outline


def _new_canvas() -> tuple[Image.Image, ImageDraw.ImageDraw]:
    img = Image.new("RGBA", (SIZE, SIZE), BG)
    return img, ImageDraw.Draw(img)


def _outlined_ellipse(d: ImageDraw.ImageDraw, box: tuple[int, int, int, int], *, fill, halo=HALO) -> None:
    """Draw a filled ellipse with a dark outline and a light halo ring outside.

    Order matters: halo (widest, behind) → fill (opaque body) → dark outline.
    The halo's extra width is pushed out beyond the fill rectangle so the ring
    never covers any of the coloured body.
    """
    x0, y0, x1, y1 = box
    pad = HALO_STROKE
    # Halo drawn as an outline ring outside the shape (slightly larger box).
    d.ellipse((x0 - pad, y0 - pad, x1 + pad, y1 + pad), outline=halo, width=HALO_STROKE)
    # Fill the body.
    d.ellipse(box, fill=fill, outline=None)
    # Dark outline on top so it sits cleanly between halo and fill.
    d.ellipse(box, outline=LINE, width=STROKE)


def _outlined_line(d: ImageDraw.ImageDraw, pts, *, width: int = STROKE, halo=HALO) -> None:
    """Draw a dark line with a light halo behind it so it reads on dark bg."""
    d.line(pts, fill=halo, width=width + HALO_STROKE, joint="curve")
    d.line(pts, fill=LINE, width=width, joint="curve")


def _haloed_ellipse(d: ImageDraw.ImageDraw, box: tuple[int, int, int, int], *, width: int = STROKE) -> None:
    """Line-art ellipse: a dark outline wrapped in a light halo, no fill.

    Used by the bear sprite. Unlike ``_outlined_ellipse``, there's no coloured
    interior — the inside of the shape stays transparent so the desktop shows
    through. The halo is achieved by first drawing the outline with a thicker
    light stroke, then overlaying the thinner dark stroke on top; the light
    stroke bleeds to both sides of the dark line, giving a ~2 px ring.
    """
    d.ellipse(box, outline=HALO, width=width + HALO_STROKE * 2)
    d.ellipse(box, outline=LINE, width=width)


def _draw_cat(d: ImageDraw.ImageDraw, *, eyes_closed: bool, tail_shift: int) -> None:
    cx, cy = SIZE // 2, SIZE // 2 + 10

    # Tail first so body overlaps its root.
    tail_pts = [
        (cx + 70, cy + 55),
        (cx + 110 + tail_shift, cy + 25),
        (cx + 105 + tail_shift, cy - 18 - abs(tail_shift)),
    ]
    _outlined_line(d, tail_pts, width=STROKE + 1)

    # Body
    _outlined_ellipse(d, (cx - 80, cy - 25, cx + 80, cy + 95), fill=CAT_BODY)

    # Belly patch — cream oval on the body, no halo/outline (interior detail).
    d.ellipse((cx - 40, cy + 10, cx + 40, cy + 80), fill=CAT_BELLY)

    # Head (overlaps body top — halo here draws a ring but body outline behind
    # it means the top half looks continuous).
    _outlined_ellipse(d, (cx - 55, cy - 75, cx + 55, cy + 25), fill=CAT_BODY)

    # Ear triangles — filled + outlined + haloed
    left_ear = [(cx - 42, cy - 60), (cx - 28, cy - 98), (cx - 10, cy - 62)]
    right_ear = [(cx + 10, cy - 62), (cx + 28, cy - 98), (cx + 42, cy - 60)]
    for tri in (left_ear, right_ear):
        # Halo stroke
        d.line(tri + [tri[0]], fill=HALO, width=STROKE + HALO_STROKE, joint="curve")
        d.polygon(tri, fill=CAT_BODY)
        d.line(tri + [tri[0]], fill=LINE, width=STROKE, joint="curve")
    # Inner ear pink
    inner_left = [(cx - 36, cy - 62), (cx - 28, cy - 84), (cx - 18, cy - 62)]
    inner_right = [(cx + 18, cy - 62), (cx + 28, cy - 84), (cx + 36, cy - 62)]
    d.polygon(inner_left, fill=BLUSH)
    d.polygon(inner_right, fill=BLUSH)

    # Muzzle patch — cream oval around nose/mouth
    d.ellipse((cx - 22, cy - 10, cx + 22, cy + 18), fill=CAT_BELLY)

    # Eyes
    if eyes_closed:
        d.line([(cx - 25, cy - 28), (cx - 10, cy - 28)], fill=LINE, width=STROKE - 1)
        d.line([(cx + 10, cy - 28), (cx + 25, cy - 28)], fill=LINE, width=STROKE - 1)
    else:
        # White of the eye
        d.ellipse((cx - 28, cy - 38, cx - 10, cy - 20), fill=HALO, outline=LINE, width=2)
        d.ellipse((cx + 10, cy - 38, cx + 28, cy - 20), fill=HALO, outline=LINE, width=2)
        # Iris
        d.ellipse((cx - 24, cy - 34, cx - 14, cy - 24), fill=EYE)
        d.ellipse((cx + 14, cy - 34, cx + 24, cy - 24), fill=EYE)
        # Sparkle
        d.ellipse((cx - 22, cy - 32, cx - 19, cy - 29), fill=HALO)
        d.ellipse((cx + 16, cy - 32, cx + 19, cy - 29), fill=HALO)

    # Cheek blush
    d.ellipse((cx - 44, cy - 2, cx - 26, cy + 10), fill=BLUSH)
    d.ellipse((cx + 26, cy - 2, cx + 44, cy + 10), fill=BLUSH)

    # Nose — small pink triangle
    d.polygon([(cx - 6, cy - 2), (cx + 6, cy - 2), (cx, cy + 6)], fill=NOSE, outline=LINE)

    # Mouth — two small arcs forming a tiny "w"
    d.arc((cx - 12, cy + 3, cx, cy + 16), start=0, end=180, fill=LINE, width=STROKE - 2)
    d.arc((cx, cy + 3, cx + 12, cy + 16), start=0, end=180, fill=LINE, width=STROKE - 2)

    # Whiskers
    for dy in (-2, 6, 14):
        _outlined_line(d, [(cx - 56, cy - 6 + dy), (cx - 24, cy - 3 + dy)], width=2)
        _outlined_line(d, [(cx + 24, cy - 3 + dy), (cx + 56, cy - 6 + dy)], width=2)


def _draw_dog(d: ImageDraw.ImageDraw, *, eyes_closed: bool, tail_shift: int) -> None:
    cx, cy = SIZE // 2, SIZE // 2 + 10

    # Tail (drawn behind body)
    tail_pts = [
        (cx + 75, cy + 45),
        (cx + 115 + tail_shift, cy + 10 - tail_shift),
        (cx + 115 + tail_shift * 2, cy - 28),
    ]
    _outlined_line(d, tail_pts, width=STROKE + 1)

    # Body
    _outlined_ellipse(d, (cx - 85, cy - 15, cx + 85, cy + 100), fill=DOG_BODY)

    # Belly / chest fluff
    d.ellipse((cx - 42, cy + 15, cx + 42, cy + 90), fill=DOG_BELLY)

    # Head
    _outlined_ellipse(d, (cx - 55, cy - 70, cx + 55, cy + 30), fill=DOG_BODY)

    # Floppy ears (filled teardrops, drawn with halo)
    _outlined_ellipse(d, (cx - 78, cy - 58, cx - 42, cy + 8), fill=DOG_BODY)
    _outlined_ellipse(d, (cx + 42, cy - 58, cx + 78, cy + 8), fill=DOG_BODY)

    # Muzzle — cream oval
    d.ellipse((cx - 28, cy - 10, cx + 28, cy + 26), fill=DOG_BELLY, outline=LINE, width=2)

    # Eyes
    if eyes_closed:
        d.line([(cx - 22, cy - 26), (cx - 6, cy - 26)], fill=LINE, width=STROKE - 1)
        d.line([(cx + 6, cy - 26), (cx + 22, cy - 26)], fill=LINE, width=STROKE - 1)
    else:
        d.ellipse((cx - 24, cy - 34, cx - 6, cy - 16), fill=HALO, outline=LINE, width=2)
        d.ellipse((cx + 6, cy - 34, cx + 24, cy - 16), fill=HALO, outline=LINE, width=2)
        d.ellipse((cx - 20, cy - 30, cx - 10, cy - 20), fill=EYE)
        d.ellipse((cx + 10, cy - 30, cx + 20, cy - 20), fill=EYE)
        d.ellipse((cx - 18, cy - 28, cx - 15, cy - 25), fill=HALO)
        d.ellipse((cx + 12, cy - 28, cx + 15, cy - 25), fill=HALO)

    # Cheek blush
    d.ellipse((cx - 46, cy - 2, cx - 30, cy + 10), fill=BLUSH)
    d.ellipse((cx + 30, cy - 2, cx + 46, cy + 10), fill=BLUSH)

    # Nose — filled oval
    d.ellipse((cx - 8, cy - 2, cx + 8, cy + 10), fill=LINE)
    d.ellipse((cx - 6, cy - 1, cx - 3, cy + 2), fill=HALO)  # highlight

    # Tongue hint / small mouth curve
    d.arc((cx - 10, cy + 8, cx + 10, cy + 24), start=0, end=180, fill=LINE, width=STROKE - 2)


def _draw_bear(d: ImageDraw.ImageDraw, *, eyes_closed: bool, tail_shift: int) -> None:
    """Line-art seated bear. ``tail_shift`` is reused as a subtle body-breathe
    offset (bears don't have wagging tails, but we keep the same kwarg shape
    as the other draw functions so ``_build_frames`` stays generic).

    Composition matches ``bear_tray_icon_2.png`` — round head + two round
    ears with inner-ear detail + triangle nose + "w" mouth + dot eyes —
    wrapped in a chunky seated body with two front paws.
    """
    cx, cy = SIZE // 2, SIZE // 2 + 10
    breathe = tail_shift  # cosmetic 1-2 px up/down body shift per frame

    # Body — chunky rounded oval, slight breathing shift
    _haloed_ellipse(d, (cx - 82, cy - 12 + breathe, cx + 82, cy + 108 + breathe))

    # Front paws — two small ovals at body front
    _haloed_ellipse(d, (cx - 50, cy + 72 + breathe, cx - 20, cy + 104 + breathe), width=STROKE - 1)
    _haloed_ellipse(d, (cx + 20, cy + 72 + breathe, cx + 50, cy + 104 + breathe), width=STROKE - 1)

    # Head — big round circle overlapping body top
    _haloed_ellipse(d, (cx - 62, cy - 78, cx + 62, cy + 28))

    # Ears — two round ears on top corners
    _haloed_ellipse(d, (cx - 70, cy - 80, cx - 32, cy - 42))
    _haloed_ellipse(d, (cx + 32, cy - 80, cx + 70, cy - 42))

    # Inner-ear detail — smaller line-only ellipses (no extra halo, they sit
    # inside the already-haloed outer ear).
    d.ellipse((cx - 62, cy - 72, cx - 40, cy - 50), outline=LINE, width=STROKE - 2)
    d.ellipse((cx + 40, cy - 72, cx + 62, cy - 50), outline=LINE, width=STROKE - 2)

    # Muzzle — oval marking the lower snout area
    d.ellipse((cx - 30, cy - 8, cx + 30, cy + 26), outline=LINE, width=STROKE - 1)
    # A halo *under* the muzzle line so it stays legible on dark bg
    d.ellipse((cx - 30, cy - 8, cx + 30, cy + 26), outline=HALO, width=STROKE + HALO_STROKE - 1)
    d.ellipse((cx - 30, cy - 8, cx + 30, cy + 26), outline=LINE, width=STROKE - 1)

    # Eyes
    if eyes_closed:
        _outlined_line(d, [(cx - 34, cy - 28), (cx - 20, cy - 28)], width=STROKE - 1)
        _outlined_line(d, [(cx + 20, cy - 28), (cx + 34, cy - 28)], width=STROKE - 1)
    else:
        # Halo circle, then solid dark dot
        d.ellipse((cx - 34, cy - 36, cx - 20, cy - 22), outline=HALO, width=HALO_STROKE)
        d.ellipse((cx + 20, cy - 36, cx + 34, cy - 22), outline=HALO, width=HALO_STROKE)
        d.ellipse((cx - 32, cy - 34, cx - 22, cy - 24), fill=LINE)
        d.ellipse((cx + 22, cy - 34, cx + 32, cy - 24), fill=LINE)

    # Nose — triangle at top of muzzle, halo'd + dark outlined + filled dark
    nose_pts = [(cx - 9, cy - 2), (cx + 9, cy - 2), (cx, cy + 10)]
    d.polygon(nose_pts, outline=HALO)
    for i in range(len(nose_pts)):
        _outlined_line(d, [nose_pts[i], nose_pts[(i + 1) % len(nose_pts)]], width=STROKE - 1)
    d.polygon(nose_pts, fill=LINE)

    # Nose-to-mouth line
    _outlined_line(d, [(cx, cy + 10), (cx, cy + 18)], width=STROKE - 2)

    # Mouth — two arcs forming a "w". Arc() doesn't easily support halo, but
    # the muzzle halo ring sits right next to it so legibility is fine.
    d.arc((cx - 14, cy + 12, cx, cy + 24), start=0, end=180, fill=LINE, width=STROKE - 1)
    d.arc((cx, cy + 12, cx + 14, cy + 24), start=0, end=180, fill=LINE, width=STROKE - 1)


def _draw_fluffy_bear(d: ImageDraw.ImageDraw, *, eyes_closed: bool, tail_shift: int) -> None:
    """Coloured seated bear — smooth ellipses, no outline, arms at sides.

    ``tail_shift`` is reused as a 1-2 px breathe offset so the same
    ``_build_frames`` driver can power this sprite too. The name still says
    "fluffy" for compatibility with the asset path the pet loads (``.env`` may
    already point at ``bear_fluffy_idle.gif``).
    """
    cx, cy = SIZE // 2, SIZE // 2 + 8
    breathe = tail_shift

    # Body
    d.ellipse(
        (cx - 78, cy + 0 + breathe, cx + 78, cy + 104 + breathe), fill=FLUFFY_MAIN
    )

    # Small paws — two little rounded nubs peeking from the mid-lower body
    # sides. Drawn AFTER the body so they sit on top of the silhouette edge;
    # kept small so they read as paws, not arms.
    d.ellipse((cx - 84, cy + 48 + breathe, cx - 58, cy + 72 + breathe), fill=FLUFFY_MAIN)
    d.ellipse((cx + 58, cy + 48 + breathe, cx + 84, cy + 72 + breathe), fill=FLUFFY_MAIN)
    # Paw pads — tiny cream ovals at paw center
    d.ellipse((cx - 80, cy + 56 + breathe, cx - 64, cy + 68 + breathe), fill=FLUFFY_HL)
    d.ellipse((cx + 64, cy + 56 + breathe, cx + 80, cy + 68 + breathe), fill=FLUFFY_HL)

    # Cream belly patch
    d.ellipse((cx - 38, cy + 26 + breathe, cx + 38, cy + 94 + breathe), fill=FLUFFY_HL)

    # Feet — small ovals at body bottom
    d.ellipse((cx - 46, cy + 86 + breathe, cx - 16, cy + 108 + breathe), fill=FLUFFY_SHADE)
    d.ellipse((cx + 16, cy + 86 + breathe, cx + 46, cy + 108 + breathe), fill=FLUFFY_SHADE)
    # Foot pads
    d.ellipse((cx - 40, cy + 92 + breathe, cx - 22, cy + 104 + breathe), fill=FLUFFY_HL)
    d.ellipse((cx + 22, cy + 92 + breathe, cx + 40, cy + 104 + breathe), fill=FLUFFY_HL)

    # Ears (outer) — drawn before head so head overlaps the ear base
    d.ellipse((cx - 62, cy - 88, cx - 30, cy - 52), fill=FLUFFY_MAIN)
    d.ellipse((cx + 30, cy - 88, cx + 62, cy - 52), fill=FLUFFY_MAIN)
    # Inner ears — warm pink
    d.ellipse((cx - 56, cy - 80, cx - 36, cy - 60), fill=FLUFFY_INNER_EAR)
    d.ellipse((cx + 36, cy - 80, cx + 56, cy - 60), fill=FLUFFY_INNER_EAR)

    # Head
    d.ellipse((cx - 66, cy - 76, cx + 66, cy + 32), fill=FLUFFY_MAIN)

    # Muzzle
    d.ellipse((cx - 30, cy - 6, cx + 30, cy + 26), fill=FLUFFY_HL)

    # Cheek blush
    d.ellipse((cx - 50, cy - 4, cx - 30, cy + 10), fill=BLUSH)
    d.ellipse((cx + 30, cy - 4, cx + 50, cy + 10), fill=BLUSH)

    # Eyes
    if eyes_closed:
        d.line([(cx - 28, cy - 24), (cx - 14, cy - 24)], fill=FLUFFY_OUTLINE, width=STROKE - 1)
        d.line([(cx + 14, cy - 24), (cx + 28, cy - 24)], fill=FLUFFY_OUTLINE, width=STROKE - 1)
    else:
        d.ellipse((cx - 30, cy - 32, cx - 14, cy - 16), fill=FLUFFY_OUTLINE)
        d.ellipse((cx + 14, cy - 32, cx + 30, cy - 16), fill=FLUFFY_OUTLINE)
        # Two-dot sparkle per eye
        d.ellipse((cx - 27, cy - 30, cx - 22, cy - 25), fill=HALO)
        d.ellipse((cx + 17, cy - 30, cx + 22, cy - 25), fill=HALO)
        d.ellipse((cx - 20, cy - 22, cx - 17, cy - 19), fill=HALO)
        d.ellipse((cx + 24, cy - 22, cx + 27, cy - 19), fill=HALO)

    # Nose
    d.ellipse((cx - 9, cy + 2, cx + 9, cy + 14), fill=FLUFFY_OUTLINE)
    d.ellipse((cx - 6, cy + 4, cx - 2, cy + 7), fill=FLUFFY_HL)  # highlight

    # Mouth — "w"
    d.arc((cx - 10, cy + 14, cx, cy + 24), start=0, end=180, fill=FLUFFY_OUTLINE, width=2)
    d.arc((cx, cy + 14, cx + 10, cy + 24), start=0, end=180, fill=FLUFFY_OUTLINE, width=2)


def _build_frames(draw_fn) -> list[Image.Image]:
    frames: list[Image.Image] = []
    # 3 idle frames with varying tail/breathe, final frame blinks
    for shift, blink in [(0, False), (4, False), (-4, False), (0, True)]:
        img, d = _new_canvas()
        draw_fn(d, eyes_closed=blink, tail_shift=shift)
        frames.append(img)
    return frames


def save_animated_gif(path: Path, frames: list[Image.Image], durations_ms: list[int]) -> None:
    """GIF doesn't support alpha; use a palette with transparent index 0.

    We quantize to a 255-colour adaptive palette and reserve palette index 0
    for transparency. Any pixel that was fully transparent in the source RGBA
    stays transparent in the output.
    """
    converted: list[Image.Image] = []
    for fr in frames:
        alpha = fr.split()[-1]
        bg = Image.new("RGBA", fr.size, (255, 255, 255, 0))
        bg.paste(fr, mask=alpha)
        p = bg.convert("P", palette=Image.ADAPTIVE, colors=255)
        p.info["transparency"] = 0
        converted.append(p)

    converted[0].save(
        path,
        save_all=True,
        append_images=converted[1:],
        duration=durations_ms,
        loop=0,
        disposal=2,
        transparency=0,
        optimize=False,
    )


def save_tray_icon(path: Path) -> None:
    """32x32 cat face — keep the same palette so tray + pet feel related."""
    img = Image.new("RGBA", (32, 32), BG)
    d = ImageDraw.Draw(img)
    # halo
    d.ellipse((3, 7, 29, 31), outline=HALO, width=2)
    # head
    d.ellipse((4, 8, 28, 30), fill=CAT_BODY, outline=LINE, width=2)
    # ears
    d.polygon([(7, 12), (10, 4), (14, 12)], fill=CAT_BODY, outline=LINE)
    d.polygon([(18, 12), (22, 4), (25, 12)], fill=CAT_BODY, outline=LINE)
    # muzzle
    d.ellipse((11, 19, 21, 26), fill=CAT_BELLY)
    # eyes
    d.ellipse((11, 15, 14, 18), fill=EYE)
    d.ellipse((18, 15, 21, 18), fill=EYE)
    # nose
    d.polygon([(15, 20), (17, 20), (16, 22)], fill=NOSE)
    img.save(path, format="PNG")


def main() -> None:
    cat_frames = _build_frames(_draw_cat)
    dog_frames = _build_frames(_draw_dog)
    bear_frames = _build_frames(_draw_bear)
    fluffy_bear_frames = _build_frames(_draw_fluffy_bear)
    # frame durations: 3 idle frames at 300ms, blink at 150ms → one loop ~1050ms
    durations = [300, 300, 300, 150]

    save_animated_gif(ASSETS / "cat_idle.gif", cat_frames, durations)
    save_animated_gif(ASSETS / "dog_idle.gif", dog_frames, durations)
    save_animated_gif(ASSETS / "bear_idle.gif", bear_frames, durations)
    save_animated_gif(ASSETS / "bear_fluffy_idle.gif", fluffy_bear_frames, durations)
    save_tray_icon(ASSETS / "tray_icon.png")

    # Static PNG fallback for when QMovie fails to load the GIF.
    cat_frames[0].save(ASSETS / "pet_idle.png", format="PNG")

    for p in ASSETS.iterdir():
        if p.is_file():
            print(f"  {p.relative_to(ROOT)}  ({p.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
