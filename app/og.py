"""The link preview of a word page (Open Graph and Twitter cards): the word cut into its
parts, large, with each part's kind and origin form below, its intermediate forms as
pencil brackets above, and its meaning. A 1200x630 PNG; the fonts and colours are
app/card.py's.
"""

import io

from PIL import Image, ImageDraw

from app.card import BOLD, HAND, INK, INKS, ITALIC, MONO, MUTED, PAPER, PENCIL, SERIF, TEXT, W, H, _caps, _drawable, _fit, _font, _mix, _spaced
from app.etymology import WordAnalysis

MARGIN = 72
LABEL = {"es": "Etimología · español e inglés", "en": "Etymology · English & Spanish"}


def _grid(draw, z: int) -> None:
    """The dot grid over the whole picture, fading toward its edges."""
    for y in range(11 * z, H * z, 22 * z):
        for x in range(11 * z, W * z, 22 * z):
            r = (((x - W * z / 2) / (W * z * 0.7)) ** 2 + ((y - H * z / 2) / (H * z * 0.75)) ** 2) ** 0.5
            fade = max(0.0, min(1.0, (1 - r) / 0.6))
            if fade:
                draw.ellipse((x - 1.2 * z, y - 1.2 * z, x + 1.2 * z, y + 1.2 * z), fill=_mix(INK, 0.16 * fade))


def render(word: WordAnalysis, ui: str, tagline: str | None = None) -> bytes:
    """The preview of ``word``; ``tagline`` replaces its definition at the bottom (the site's own picture)."""
    lang = "es" if ui == "es" else "en"
    t = TEXT[lang]
    z = 2  # drawn at twice the size and scaled down, like the card
    image = Image.new("RGB", (W * z, H * z), PAPER)
    draw = ImageDraw.Draw(image)
    _grid(draw, z)

    draw.text((MARGIN * z, 86 * z), "Unearth", font=_font(BOLD, 34 * z), fill=INK, anchor="ls")
    _spaced(draw, (W - MARGIN) * z, 70 * z, LABEL[lang], _font(MONO, 15 * z), MUTED, 1.8 * z, "r")

    parts = [(p.segment, p.kind, p.origin_form) for p in word.parts] or [(word.word, None, "")]
    combos = [c for c in word.combinations if c.last < len(parts)] if word.parts else []
    levels: list[int] = []  # each intermediate form's height: one more than the forms inside it
    for i, c in enumerate(combos):
        levels.append(1 + max((levels[j] for j, k in enumerate(combos[:i]) if c.first <= k.first and k.last <= c.last), default=0))
    shown = [i for i, lv in enumerate(levels) if lv <= 2]  # room for two levels above the word

    whole = _font(SERIF, 1000)
    size = min(132, (W - 2 * MARGIN - 20) / max(1.0, sum(whole.getlength(s) for s, _, _ in parts)) * 1000) * z
    font = _font(SERIF, size)
    widths = [font.getlength(s) for s, _, _ in parts]
    baseline = (316 + (24 if any(levels[i] == 2 for i in shown) else 0)) * z
    x0 = (W * z - sum(widths)) / 2
    lefts = [x0 + sum(widths[:i]) for i in range(len(parts))]

    kind_font, form_font = _font(MONO, 13 * z), _font(ITALIC, 24 * z)
    rows = [0.0, 0.0]  # right edge of the last label in each row, to stagger crowded ones
    lowest = 0.0  # where the labels end, to keep them off the meaning
    for (segment, kind, form), left, width in zip(parts, lefts, widths):
        bar, color = INKS.get(kind, (INK, INK))
        draw.text((left, baseline), segment, font=font, fill=color, anchor="ls")
        if not kind or not segment:
            continue
        top = baseline + size * 0.3  # below the descenders, as on the page
        draw.rounded_rectangle((left + 3 * z, top, left + width - 3 * z, top + 14 * z), radius=7 * z, fill=bar)
        # "βίος (bíos)" shows βίος; "شيء (šayʾ)" its romanisation, or nothing the font can't draw.
        form = next((f for f in (form.split(" (")[0], form.partition(" (")[2].rstrip(")")) if f and _drawable(f, form_font)), "")
        name = t["kinds"][kind]
        lines = name.split(" ", 1) if " " in name and _caps(name, kind_font, 1.5 * z) > width else [name]  # "ELEMENTO / COMPOSITIVO"
        half = max(*(_caps(line, kind_font, 1.5 * z) for line in lines), form_font.getlength(form)) / 2
        middle = min(max(left + width / 2, MARGIN * z + half), (W - MARGIN) * z - half)  # inside the picture
        gap = 12 * z
        row = 0 if middle - half > rows[0] + gap else 1 if middle - half > rows[1] + gap else min((0, 1), key=lambda r: rows[r])
        rows[row] = middle + half
        y = top + 36 * z + row * 80 * z
        for n, line in enumerate(lines):
            _spaced(draw, middle, y + n * 18 * z, line, kind_font, color, 1.5 * z)
        draw.text((middle, y + 46 * z + (len(lines) - 1) * 18 * z), form, font=form_font, fill=INK, anchor="ms")
        lowest = max(lowest, y + 54 * z + (len(lines) - 1) * 18 * z)

    hand = _font(HAND, 25 * z)
    for i in shown:
        c = combos[i]
        left, right = lefts[c.first] + 6 * z, lefts[c.last] + widths[c.last] - 6 * z
        y = baseline - size * 0.92 - 18 * z - (levels[i] - 1) * 46 * z
        r = 6 * z
        draw.line([(left, y + 26 * z), (left, y + r)], fill=PENCIL, width=2 * z)
        draw.line([(left + r, y), (right - r, y)], fill=PENCIL, width=2 * z)
        draw.line([(right, y + r), (right, y + 26 * z)], fill=PENCIL, width=2 * z)
        draw.arc((left, y, left + 2 * r, y + 2 * r), 180, 270, fill=PENCIL, width=2 * z)
        draw.arc((right - 2 * r, y, right, y + 2 * r), 270, 360, fill=PENCIL, width=2 * z)
        if _drawable(c.form, hand):
            draw.text(((left + right) / 2, y - 10 * z), c.form, font=hand, fill=PENCIL, anchor="ms")

    _spaced(draw, (W - MARGIN) * z, (H - 76) * z, "unearth.erickdonado.com", _font(MONO, 17 * z), PENCIL, 1 * z, "r", caps=False)
    meaning = _font(ITALIC, 30 * z)
    text = tagline or word.definition or word.literal_meaning
    if lowest < (H - 62 - 36) * z:  # crowded labels win over the meaning
        draw.text((MARGIN * z, (H - 62) * z), _fit(text, meaning, (W - 2 * MARGIN - 330) * z), font=meaning, fill=INK, anchor="ls")

    out = io.BytesIO()
    image.resize((W, H), Image.LANCZOS).save(out, "PNG", optimize=True)
    return out.getvalue()
