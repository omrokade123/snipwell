"""Burned-in captions + hook title as an ASS subtitle file (rendered by libass in FFmpeg).

libass is built with HarfBuzz + FriBidi, so Devanagari, Arabic (RTL), CJK and Thai shape correctly.
Fonts are chosen per script; on Linux servers install the Noto family (fonts-noto).
"""
from __future__ import annotations

import os
import re
import unicodedata

W, H = 1080, 1920
HOOK_SECONDS = 6.0  # how long the hook title stays on screen

# ASS colours are &HAABBGGRR
WHITE = "&H00FFFFFF"
BLACK = "&H00000000"

PRESETS = {
    # Snipwell default: heavy sans, active word in signal orange, thick ink outline.
    "ink": {"size": 82, "upper": True, "bold": 1, "accent": "&H004DE1FF", "outline": 7, "shadow": 0,
            "border_style": 1, "back": "&H00000000", "max_words": 3, "max_chars": 18, "pop": 112},
    # Glowing cyan words, white active word (the look most podcast clippers use).
    "glow": {"size": 80, "upper": True, "bold": 1, "fill": "&H00FFC83C", "accent": "&H00FFFFFF", "outline": 4,
             "outline_color": "&H00C07818", "tags": "\\blur4", "shadow": 0, "border_style": 1, "back": "&H00000000",
             "max_words": 3, "max_chars": 18, "pop": 108},
    # White words, red active word.
    "fire": {"size": 82, "upper": True, "bold": 1, "accent": "&H00303BFF", "outline": 7, "shadow": 0,
             "border_style": 1, "back": "&H00000000", "max_words": 3, "max_chars": 18, "pop": 112},
    # White words, toxic green active word.
    "toxic": {"size": 82, "upper": True, "bold": 1, "accent": "&H0014FF39", "outline": 7, "shadow": 0,
              "border_style": 1, "back": "&H00000000", "max_words": 3, "max_chars": 18, "pop": 112},
    # Calm sentence-case for business / education.
    "clean": {"size": 62, "upper": False, "bold": 1, "accent": "&H0000D7FF", "outline": 0, "shadow": 0,
              "border_style": 3, "back": "&H90000000", "max_words": 5, "max_chars": 30, "pop": 100},
}

_WIN = os.name == "nt"
FONTS = {  # script -> (windows font, linux font)
    "latin": ("Arial Black", "Noto Sans Black"),
    "devanagari": ("Nirmala UI", "Noto Sans Devanagari"),
    "bengali": ("Nirmala UI", "Noto Sans Bengali"),
    "tamil": ("Nirmala UI", "Noto Sans Tamil"),
    "telugu": ("Nirmala UI", "Noto Sans Telugu"),
    "gujarati": ("Nirmala UI", "Noto Sans Gujarati"),
    "arabic": ("Arial", "Noto Sans Arabic"),
    "cjk": ("Microsoft YaHei", "Noto Sans CJK SC"),
    "thai": ("Leelawadee UI", "Noto Sans Thai"),
    "cyrillic": ("Arial Black", "Noto Sans"),
}
CASED = {"latin", "cyrillic"}


def detect_script(text: str) -> str:
    counts: dict[str, int] = {}
    for ch in text:
        if not ch.isalpha():
            continue
        name = unicodedata.name(ch, "")
        for key, label in (("DEVANAGARI", "devanagari"), ("BENGALI", "bengali"), ("TAMIL", "tamil"),
                           ("TELUGU", "telugu"), ("GUJARATI", "gujarati"), ("ARABIC", "arabic"),
                           ("CJK", "cjk"), ("HIRAGANA", "cjk"), ("KATAKANA", "cjk"), ("HANGUL", "cjk"),
                           ("THAI", "thai"), ("CYRILLIC", "cyrillic")):
            if key in name:
                counts[label] = counts.get(label, 0) + 1
                break
        else:
            counts["latin"] = counts.get("latin", 0) + 1
    return max(counts, key=counts.get) if counts else "latin"


def font_for(script: str) -> str:
    win, linux = FONTS.get(script, FONTS["latin"])
    return win if _WIN else linux


def _ts(t: float) -> str:
    t = max(0.0, t)
    h, rem = divmod(t, 3600)
    m, s = divmod(rem, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"


def _esc(text: str) -> str:
    return text.replace("\\", "\\\\").replace("{", "(").replace("}", ")").replace("\n", " ")


def _chunks(words: list[dict], max_words: int, max_chars: int) -> list[list[dict]]:
    out, cur = [], []
    for w in words:
        text = " ".join(x["word"] for x in cur + [w])
        gap = w["start"] - cur[-1]["end"] if cur else 0
        if cur and (len(cur) >= max_words or len(text) > max_chars or gap > 0.45
                    or re.search(r"[.?!,।؟]$", cur[-1]["word"])):
            out.append(cur)
            cur = []
        cur.append(w)
    if cur:
        out.append(cur)
    return out


def caption_y(layout: str) -> int:
    return {"split": 960, "screen": 900}.get(layout, 1440)


def build_ass(words: list[dict], layouts: list[dict], duration: float, title: tuple[str, str] | None,
              preset: str = "ink") -> str:
    """words/layouts are in OUTPUT time (seconds from clip start)."""
    p = PRESETS.get(preset, PRESETS["ink"])
    script = detect_script(" ".join(w["word"] for w in words) + " " + " ".join(title or ()))
    font = font_for(script)
    upper = p["upper"] and script in CASED
    accent = p["accent"]
    fill = p.get("fill", WHITE)  # colour of the words not being spoken
    hook_accent = p.get("fill", accent) if "fill" in p else accent

    def layout_at(t: float) -> str:
        for seg in layouts:
            if seg["t0"] <= t < seg["t1"]:
                return seg["layout"]
        return layouts[-1]["layout"] if layouts else "crop"

    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,{font},{p['size']},{fill},{fill},{p.get('outline_color', BLACK)},{p['back']},{p['bold']},0,0,0,100,100,0,0,{p['border_style']},{p['outline']},{p['shadow']},5,60,60,0,1
Style: Title,{font},66,{WHITE},{WHITE},{BLACK},&H96000000,1,0,0,0,100,100,0,0,1,6,2,8,60,60,150,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = []
    if title and any(title):
        l1, l2 = (_esc(x.upper() if script in CASED else x) for x in title)

        def fit(line: str) -> int:
            # Exactly two lines, never wrapped: shrink a long line to fit the width instead.
            return max(40, min(66, int(940 / (0.68 * max(len(line), 1)))))

        text = f"{{\\q2\\fs{fit(l1)}}}{l1}\\N{{\\fs{fit(l2)}\\c{hook_accent}}}{l2}"
        # The hook grabs attention at the start, then gets out of the speaker's way.
        hook_end = min(duration, HOOK_SECONDS)
        fade = "\\fad(150,400)"
        # A soft dark halo underneath keeps the hook readable on bright footage; the crisp title sits on top.
        lines.append(f"Dialogue: 0,{_ts(0)},{_ts(hook_end)},Title,,0,0,0,,"
                     f"{{{fade}\\1a&HFF&\\bord18\\blur12\\3a&H70&\\shad0}}{text}")
        lines.append(f"Dialogue: 1,{_ts(0)},{_ts(hook_end)},Title,,0,0,0,,{{{fade}}}{text}")

    chunks = _chunks(words, p["max_words"], p["max_chars"])
    for ci, chunk in enumerate(chunks):
        chunk_end = chunk[-1]["end"] + 0.15
        if ci + 1 < len(chunks):
            chunk_end = min(chunk_end + 0.3, chunks[ci + 1][0]["start"])
        tokens = [_esc(w["word"].upper() if upper else w["word"]) for w in chunk]
        y = caption_y(layout_at(chunk[0]["start"]))
        for i, w in enumerate(chunk):
            start = w["start"] if i else max(0.0, w["start"] - 0.05)
            end = chunk[i + 1]["start"] if i + 1 < len(chunk) else chunk_end
            if end <= start:
                continue
            parts = []
            for j, tok in enumerate(tokens):
                if j == i:
                    pop = p["pop"]
                    # Thin spaces either side: the enlarged active word must not swallow the gap to its neighbours.
                    parts.append(f" {{\\c{accent}\\fscx{pop}\\fscy{pop}}}{tok}{{\\c{fill}\\fscx100\\fscy100}} ")
                else:
                    parts.append(tok)
            lines.append(f"Dialogue: 0,{_ts(start)},{_ts(end)},Cap,,0,0,0,,{{\\an5\\pos({W // 2},{y}){p.get('tags', '')}}}" + " ".join(parts))
    return head + "\n".join(lines) + "\n"
