"""A picture of a word's card as the page draws it (the tree of its parts, its intermediate
forms and meaning, then how it came to mean it and its history), with the site's name and
address: a PNG for the card's Download image button, 1920x1080 or 1080x1920 for stories
(Instagram, WhatsApp, TikTok), the same drawing stacked inside their safe area.

The fonts in app/fonts are fixed instances of the page's fonts (SIL Open Font License,
licences in app/static/fonts), and a subset of Noto Serif for the letters they lack
(Middle English ȝ, Proto-Germanic ʀ, Cyrillic…; licence in app/fonts).
"""

import io
import unicodedata
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from app.etymology import WordAnalysis

W, H = 1200, 630  # the link preview's size (app/og.py)
UNIT = 1.6  # pixels per drawing unit: the card is laid out at 1200x675 units, drawn at 1920x1080
# Per shape, in units: the page, its margins (left, top, right, bottom) and the name's baseline and the address's top.
# Portrait is for stories (Instagram, WhatsApp, TikTok) and keeps clear of what they lay over a 1080x1920
# picture: the progress and account bar at the top (250 px), the reply bar at the bottom (340 px), 64 px a side.
# Its drawing sits on a sheet of paper (its box in units) over a darker ground, so the covered bands read as a frame.
SHAPES = {
    "landscape": {"size": (1200, 675), "margins": (48, 92, 48, 54), "name": 52, "address": 621},
    "portrait": {"size": (675, 1200), "margins": (40, 210, 40, 262), "name": 186, "address": 962, "sheet": (22, 128, 653, 1072)},
}
FONTS = Path(__file__).parent / "fonts"
PAPER, INK, MUTED, PENCIL = (244, 241, 222), (31, 33, 51), (95, 95, 102), (107, 102, 93)
INKS = {  # each kind's colour (bars, tints) and text shade, as in styles.css
    "prefix": ((61, 64, 91), (61, 64, 91)), "root": ((224, 122, 95), (175, 64, 34)),
    "suffix": ((129, 178, 154), (68, 111, 90)), "ending": ((242, 204, 143), (144, 95, 17)),
    "combining_form": ((95, 121, 123), (81, 103, 104)),
    "infix": ((142, 93, 93), (131, 86, 86)), "interfix": ((142, 93, 93), (131, 86, 86)),
}
TEXT = {
    "es": {"literally": "literalmente", "explanation": "Cómo llegó a significarlo", "history": "Historia",
           "kinds": {"prefix": "Prefijo", "root": "Raíz", "suffix": "Sufijo", "ending": "Terminación",
                     "infix": "Infijo", "interfix": "Interfijo", "combining_form": "Elemento compositivo"}},
    "en": {"literally": "literally", "explanation": "How it came to mean this", "history": "History",
           "kinds": {"prefix": "Prefix", "root": "Root", "suffix": "Suffix", "ending": "Ending",
                     "infix": "Infix", "interfix": "Interfix", "combining_form": "Combining form"}},
}
SERIF, BOLD, ITALIC = "piazzolla-400.ttf", "piazzolla-600.ttf", "piazzolla-italic-400.ttf"
MONO, HAND = "azeretmono-500.ttf", "mynerve-400.ttf"
FALLBACK = "notoserif-400.ttf"  # Latin, IPA, Greek and Cyrillic, for letters the others lack


@lru_cache(maxsize=256)
def _font(name: str, size: float) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / name), max(8, round(size)))  # sizes are at the drawing's double scale


def _mix(color: tuple, amount: float) -> tuple:
    """``color`` laid over the paper at ``amount`` opacity."""
    return tuple(round(p + (c - p) * amount) for c, p in zip(color, PAPER))


BONE = _mix(INK, 0.05)


def _glyph(c: str, font) -> bytes:
    canvas = Image.new("L", (font.size * 2, font.size * 2))
    ImageDraw.Draw(canvas).text((font.size // 2, font.size // 2), c, font=font, fill=255)
    return canvas.tobytes()


@lru_cache(maxsize=8)
def _box(name: str) -> bytes:
    return _glyph("", _font(name, 48))


@lru_cache(maxsize=8192)
def _missing(name: str, c: str) -> bool:
    """Whether font ``name`` lacks ``c``, at one size: a font has a letter at every size or none."""
    return not c.isspace() and _glyph(c, _font(name, 48)) == _box(name)


def _has(font, c: str) -> bool:
    return not _missing(Path(font.path).name, c)


def _runs(text: str, font) -> list[tuple[str, object]]:
    """``text`` cut into runs of one font each: ``font`` where it has the letter, else the
    fallback at the same size. A letter neither has (Arabic, Gothic…) is left out, not drawn as a box."""
    runs: list[tuple[str, object]] = []
    for c in text:
        f = font if _has(font, c) else _font(FALLBACK, font.size)  # loaded only for a size that needs it
        f = f if f is font or _has(f, c) else None
        if f is None:
            continue
        if f is not font and unicodedata.combining(c) and runs and runs[-1][1] is font and _has(f, runs[-1][0][-1]):
            # a mark from the fallback takes its letter along, so the two are placed together
            base, runs[-1] = runs[-1][0][-1], (runs[-1][0][:-1], font)
            runs = [r for r in runs if r[0]]
            c = base + c
        if runs and runs[-1][1] is f:
            runs[-1] = (runs[-1][0] + c, f)
        else:
            runs.append((c, f))
    return runs


def _length(text: str, font) -> float:
    return sum(f.getlength(run) for run, f in _runs(text, font))


def _text(draw, xy: tuple, text: str, font, fill, anchor: str = "la") -> None:
    """``draw.text`` with the fallback font for missing letters. ``anchor``: l, m or r, then a (top) or s (baseline)."""
    x, y = xy
    x -= {"l": 0, "m": _length(text, font) / 2, "r": _length(text, font)}[anchor[0]]
    if anchor[1] == "a":
        y += font.getmetrics()[0]  # every run on the main font's baseline
    for run, f in _runs(text, font):
        draw.text((x, y), run, font=f, fill=fill, anchor="ls")
        x += f.getlength(run)


def _drawable(text: str, font) -> bool:
    """Whether every character of ``text`` can be drawn, in ``font`` or the fallback: a missing
    one draws the same box as a private-use character (Arabic, Devanagari, Gothic… are in neither)."""
    return all(_has(font, c) or _has(_font(FALLBACK, font.size), c) for c in text)


def _caps(text: str, font, spacing: float, caps: bool = True) -> float:
    return sum(_length(c, font) for c in (text.upper() if caps else text)) + spacing * max(0, len(text) - 1)


def _spaced(draw, x: float, y: float, text: str, font, fill, spacing: float, align: str = "m", caps: bool = True) -> None:
    """Text with letter-spacing (Pillow has none), in capitals unless ``caps`` is off, placed by its top and left, middle or right."""
    text = text.upper() if caps else text
    x -= {"l": 0, "m": _caps(text, font, spacing, caps) / 2, "r": _caps(text, font, spacing, caps)}[align]
    for c in text:
        _text(draw, (x, y), c, font, fill)
        x += _length(c, font) + spacing


def _fit(text: str, font, width: float) -> str:
    """``text`` cut with an ellipsis to fit ``width``, at a word when it can."""
    if _length(text, font) <= width:
        return text
    while text and _length(text + "…", font) > width:
        text = text.rsplit(" ", 1)[0] if " " in text.strip() else text[:-1]
    return text.rstrip(" ,;.") + "…"


def _wrap(text: str, font, width: float, most: int) -> list[str]:
    """``text`` in lines of ``width``, at most ``most`` of them, the last cut with an ellipsis."""
    lines: list[str] = []
    for word in text.split():
        if lines and _length(f"{lines[-1]} {word}", font) <= width:
            lines[-1] += f" {word}"
        else:
            lines.append(word)
    if len(lines) > most:
        lines = lines[:most - 1] + [_fit(" ".join(lines[most - 1:]), font, width)]
    return [_fit(line, font, width) for line in lines]


def _form(form: str, font) -> str:
    """"βίος (bíos)" as it is, "شيء (šayʾ)" as its romanisation, or nothing the font can't draw."""
    return next((f for f in (form, form.partition(" (")[2].rstrip(")"), form.split(" (")[0]) if f and _drawable(f, font)), "")


def _grid(draw, box: tuple, z: int) -> None:
    """The dot grid behind the tree, fading toward its edges, as on the page."""
    x0, y0, x1, y1 = box
    cx, cy, rx, ry = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2
    step = round(18 * z)
    for y in range(int(y0) // step * step + step // 2, int(y1), step):
        for x in range(int(x0) // step * step + step // 2, int(x1), step):
            r = (((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2) ** 0.5
            fade = max(0.0, min(1.0, (1 - r) / 0.5))
            if fade:
                draw.ellipse((x - z, y - z, x + z, y + z), fill=_mix(INK, 0.16 * fade))


def _wire(draw, a: tuple, b: tuple, width: float) -> None:
    """A pencil S-curve from ``a`` down to ``b``, with a dot at each end."""
    (x1, y1), (x2, y2) = a, b
    mid = (y1 + y2) / 2
    points = []
    for i in range(25):
        t = i / 24
        u = 1 - t
        points.append((u**3 * x1 + 3 * u * u * t * x1 + 3 * u * t * t * x2 + t**3 * x2,
                       u**3 * y1 + 3 * u * u * t * mid + 3 * u * t * t * mid + t**3 * y2))
    draw.line(points, fill=PENCIL, width=max(1, round(width)), joint="curve")
    for x, y in (a, b):
        r = width * 1.6
        draw.ellipse((x - r, y - r, x + r, y + r), fill=PENCIL)


class Box:
    """A filled, rounded box of centred lines: (text, font, colour, letter-spacing or None)."""

    def __init__(self, lines: list, fill: tuple, pad: tuple[float, float], radius: float, width: float | None = None):
        self.lines, self.fill, self.pad, self.radius = lines, fill, pad, radius
        inner = max((_caps(t, f, sp) if sp is not None else _length(t, f)) for t, f, _, sp in lines) if lines else 0
        self.w = max(width or 0, inner + 2 * pad[0])
        self.h = sum(f.size * (1.3 if sp is None else 1.55) for _, f, _, sp in lines) + 2 * pad[1]
        self.x = self.y = 0.0

    @property
    def top(self) -> tuple:
        return self.x + self.w / 2, self.y

    @property
    def bottom(self) -> tuple:
        return self.x + self.w / 2, self.y + self.h

    def draw(self, draw) -> None:
        draw.rounded_rectangle((self.x, self.y, self.x + self.w, self.y + self.h), radius=self.radius, fill=self.fill)
        y, middle = self.y + self.pad[1], self.x + self.w / 2
        for text, font, color, spacing in self.lines:
            if spacing is None:
                _text(draw, (middle, y + font.size * 0.12), text, font, color, "ma")
            else:
                _spaced(draw, middle, y + font.size * 0.35, text, font, color, spacing)
            y += font.size * (1.3 if spacing is None else 1.55)  # labels get air above and below


def _outer(units, u) -> bool:
    """Whether unit ``u`` (first, last) lies inside no other unit."""
    return not any(o != u and o[0] <= u[0] and u[1] <= o[1] for o in units)


def _tree(word: WordAnalysis, t: dict, s: float, left: float, width: float, bare: bool = False):
    """The tree at scale ``s`` in a column ``width`` wide: (height, drawing), or None if it doesn't fit.
    ``bare`` leaves out the part and intermediate-form boxes: the word wired to its meaning."""
    parts = word.parts
    label, kind_space = _font(MONO, 10 * s), 1.4 * s
    glosses = []
    for p in [] if bare else parts:
        bar, ink = INKS.get(p.kind, (INK, INK))
        form_font, meaning_font = _font(BOLD, 19 * s), _font(SERIF, 14 * s)
        lines = [(t["kinds"].get(p.kind, p.kind), label, ink, kind_space),
                 (_fit(_form(p.origin_form, form_font), form_font, 150 * s), form_font, ink, None),
                 (_fit(p.origin_language, label, 120 * s), label, MUTED, kind_space)]
        lines = [line for line in lines if line[0]]
        lines += [(line, meaning_font, INK, None) for line in _wrap(p.meaning, meaning_font, 150 * s, 3)]
        glosses.append(Box(lines, _mix(bar, 0.1), (13 * s, 9 * s), 11 * s))
    gap = 16 * s
    if sum(g.w for g in glosses) + gap * max(0, len(glosses) - 1) > width:
        return None

    segments = [(p.segment, INKS.get(p.kind, (INK, INK))) for p in parts] or [(word.word, None)]
    whole = _font(SERIF, 100)
    size = min(64 * s, width / max(1.0, sum(_length(seg, whole) for seg, _ in segments)) * 100)
    word_font = _font(SERIF, size)
    widths = [_length(seg, word_font) for seg, _ in segments]
    word_h = size * 1.15 + size * 0.14

    # Intermediate forms in rows, innermost first; each wired from the units right inside it.
    combos = [] if bare else [c for c in word.combinations if c.last < len(parts)]
    level: list[int] = []
    for i, c in enumerate(combos):
        level.append(1 + max((level[j] for j, k in enumerate(combos[:i]) if c.first <= k.first and k.last <= c.last), default=0))
    combo_boxes = []
    for c in combos:
        form_font, meaning_font = _font(BOLD, 17 * s), _font(SERIF, 13 * s)
        lines = [(_fit(c.form, form_font, width - 30 * s), form_font, INK, None)] + [(line, meaning_font, MUTED, None) for line in _wrap(c.meaning, meaning_font, 190 * s, 2)]
        combo_boxes.append(Box(lines, BONE, (15 * s, 7 * s), 11 * s))

    hand, body = _font(HAND, 15 * s), _font(SERIF, 15 * s)
    text_w = min(width, 470 * s) - 40 * s
    node_lines = [(word.word, _font(BOLD, 21 * s), INK, None)]
    if word.literal_meaning:
        node_lines += [(line, hand, PENCIL, None) for line in _wrap(f"{t['literally']} «{word.literal_meaning}»", hand, text_w, 2)]
    node_lines += [(line, body, INK, None) for line in _wrap(word.definition, body, text_w, 3)]
    node = Box(node_lines, BONE, (20 * s, 11 * s), 13 * s, width=min(width, 300 * s))

    rows = max(level, default=0)
    row_h = [max(b.h for b, lv in zip(combo_boxes, level) if lv == r) for r in range(1, rows + 1)]
    step = 32 * s
    height = word_h + (step + max(g.h for g in glosses) if glosses else 0) + sum(step + h for h in row_h) + step + node.h

    def drawing(draw, top: float) -> None:
        x = left + (width - sum(widths)) / 2
        baseline = top + size * 0.92
        bars = []
        for (segment, colors), w in zip(segments, widths):
            _text(draw, (x, baseline), segment, word_font, colors[1] if colors else INK, "ls")
            if colors:
                y = baseline + size * 0.22
                draw.rounded_rectangle((x + size * 0.06, y, x + w - size * 0.06, y + size * 0.12), radius=size * 0.06, fill=colors[0])
                bars.append((x + w / 2, y + size * 0.12))
            x += w
        y = top + word_h
        units: dict[tuple, Box] = {}
        if glosses:
            y += step
            x = left + (width - sum(g.w for g in glosses) - gap * (len(glosses) - 1)) / 2
            for i, (g, bar) in enumerate(zip(glosses, bars)):
                g.x, g.y = x, y
                x += g.w + gap
                _wire(draw, (bar[0], bar[1] + 4 * s), (g.top[0], g.y - 4 * s), 1.2 * s)
                units[(i, i)] = g
            y += max(g.h for g in glosses)
        for r in range(1, rows + 1):
            y += step
            for c, b, lv in zip(combos, combo_boxes, level):
                if lv != r:
                    continue
                inside = [u for u in units if c.first <= u[0] and u[1] <= c.last]
                direct = sorted(u for u in inside if _outer(inside, u))
                centre = sum(units[u].top[0] for u in direct) / len(direct) if direct else left + width / 2
                b.x, b.y = min(max(centre - b.w / 2, left), left + width - b.w), y
                for n, u in enumerate(direct):
                    target = b.top[0] + (n - (len(direct) - 1) / 2) * 10 * s
                    _wire(draw, (units[u].bottom[0], units[u].bottom[1] + 4 * s), (target, b.y - 4 * s), 1.2 * s)
                units[(c.first, c.last)] = b
            y += row_h[r - 1]
        y += step
        node.x, node.y = left + (width - node.w) / 2, y
        outer = [units[u].bottom for u in sorted(units) if _outer(units, u)] or bars  # bare: from the bars
        for n, (x, y) in enumerate(outer):
            target = node.top[0] + (n - (len(outer) - 1) / 2) * 10 * s
            _wire(draw, (x, y + 4 * s), (target, node.y - 4 * s), 1.2 * s)
        for box in [*units.values(), node]:
            box.draw(draw)

    return height, drawing


def _story(word: WordAnalysis, t: dict, s: float, left: float, width: float):
    """How it came to mean it and its history, at scale ``s``: (height, drawing), or None when it has neither."""
    label, space = _font(MONO, 11 * s), 1.6 * s
    body = _font(SERIF, 16 * s)
    lines = _wrap(word.explanation, body, width, 9) if word.explanation else []
    chips = []
    lang, form, gloss = _font(MONO, 10 * s), _font(ITALIC, 16 * s), _font(SERIF, 12 * s)
    for step in word.history:
        chip_lines = [(step.language, lang, MUTED, 1.2 * s), (_fit(_form(step.form, form), form, 190 * s), form, INK, None)]
        if step.gloss:
            chip_lines.append((_fit(step.gloss, gloss, 190 * s), gloss, MUTED, None))
        chips.append(Box([line for line in chip_lines if line[0]], BONE, (10 * s, 6 * s), 9 * s))
    if not lines and not chips:
        return None
    arrow = _font(SERIF, 16 * s)
    arrow_w = arrow.getlength("→") + 16 * s
    rows: list[list[Box]] = []
    x = width + 1
    for chip in chips:
        if x + chip.w > width:
            rows.append([])
            x = 0
        rows[-1].append(chip)
        x += chip.w + arrow_w
    rows = rows[:2]  # two rows of history at most
    head = label.size * 1.3 + 8 * s
    height = (head + len(lines) * body.size * 1.5 if lines else 0) + (18 * s if lines and rows else 0)
    height += (head + sum(max(c.h for c in row) + 10 * s for row in rows)) if rows else 0

    def drawing(draw, top: float) -> None:
        y = top
        if lines:
            _spaced(draw, left, y, t["explanation"], label, MUTED, space, "l")
            y += head
            for line in lines:
                _text(draw, (left, y), line, body, INK)
                y += body.size * 1.5
            y += 18 * s if rows else 0
        if rows:
            _spaced(draw, left, y, t["history"], label, MUTED, space, "l")
            y += head
            for r, row in enumerate(rows):
                x, row_h = left, max(c.h for c in row)
                for n, chip in enumerate(row):
                    if n:
                        draw.text((x - arrow_w / 2, y + row_h / 2), "→", font=arrow, fill=MUTED, anchor="mm")
                    chip.x, chip.y = x, y
                    chip.draw(draw)
                    x += chip.w + arrow_w
                y += row_h + 10 * s

    return height, drawing


def render(word: WordAnalysis, ui: str, shape: str = "landscape") -> bytes:
    t = TEXT["es" if ui == "es" else "en"]
    spec = SHAPES.get(shape, SHAPES["landscape"])
    (w, h), (ml, mt, mr, mb) = spec["size"], spec["margins"]
    z = 2 * UNIT  # drawn at twice the size and scaled down: smooth wires and even letter-spacing
    image = Image.new("RGB", (round(w * z), round(h * z)), _mix(INK, 0.09) if "sheet" in spec else PAPER)
    draw = ImageDraw.Draw(image)
    if "sheet" in spec:
        draw.rounded_rectangle(tuple(v * z for v in spec["sheet"]), radius=18 * z, fill=PAPER)

    has_story = bool(word.explanation.strip() or word.history)
    top_edge, room = mt * z, (h - mt - mb) * z
    tree = story = None
    if shape == "portrait":  # the tree above its story, both the safe area's width, shrunk together until they fit
        tree_left = story_left = ml * z
        tree_width = story_width = (w - ml - mr) * z
        gap = 40 * z
        scales = (2.2, 2.0, 1.85, 1.7, 1.6, 1.5, 1.4, 1.3, 1.2, 1.1, 1.0, 0.94, 0.88, 0.82, 0.76, 0.7, 0.64, 0.58, 0.52, 0.46)
        for s in scales:  # a short word grows to fill the page
            tree = _tree(word, t, s * z, tree_left, tree_width) or tree
            story = _story(word, t, min(1.7, s + 0.1) * z, story_left, story_width) if has_story else None
            if tree and tree[0] + (gap + story[0] if story else 0) <= room:
                break  # shortcut: a very long story can still run past the safe area at the smallest scale; it stays on the picture
        if tree is None:
            tree = _tree(word, t, z, tree_left, tree_width, bare=True)
        # What room is left is shared out above, between and below the two, so neither floats in a gap.
        spare = max(0, room - (tree[0] if tree else 0) - (gap + story[0] if story else 0)) / (3 if story else 2)
        tree_top = top_edge + spare
        story_top = tree_top + (tree[0] if tree else 0) + gap + spare
    else:
        tree_left, tree_width = (40 * z, 680 * z) if has_story else (60 * z, (w - 120) * z)
        story_left, story_width = 760 * z, (w - 760 - mr) * z
        for s in (1.0, 0.94, 0.88, 0.82, 0.76, 0.7, 0.64, 0.58, 0.52, 0.46):  # shrink until it fits
            tree = _tree(word, t, s * z, tree_left, tree_width) or tree
            if tree and tree[0] <= room:
                break
        if tree is None:  # too many parts for one row even small: the word wired to its meaning
            tree = _tree(word, t, z, tree_left, tree_width, bare=True)
        if has_story:
            for s in (1.0, 0.92, 0.84, 0.76, 0.68):
                story = _story(word, t, s * z, story_left, story_width)
                if story is None or story[0] <= room:
                    break
        tree_top = top_edge + max(0, (room - tree[0]) / 2) if tree else 0
        story_top = top_edge + max(0, (room - story[0]) / 2) if story else 0

    if tree:
        bleed = 0 if shape == "portrait" else 30 * z  # portrait keeps even the dots out of the apps' overlays
        _grid(draw, (tree_left - bleed, tree_top - 30 * z, tree_left + tree_width + bleed, tree_top + tree[0] + 30 * z), z)
        tree[1](draw, tree_top)
    if story:
        story[1](draw, story_top)

    draw.text((ml * z, spec["name"] * z), "Unearth", font=_font(BOLD, 26 * z), fill=INK, anchor="ls")
    _spaced(draw, (w - mr) * z, spec["address"] * z, "unearth.erickdonado.com", _font(MONO, 15 * z), MUTED, 0.8 * z, "r", caps=False)

    out = io.BytesIO()
    image.resize((round(w * UNIT), round(h * UNIT)), Image.LANCZOS).save(out, "PNG", optimize=True)
    return out.getvalue()
