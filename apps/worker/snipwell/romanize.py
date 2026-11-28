"""Hindi speech → Hinglish (Roman letters), word for word, keeping each word's timing.

Whisper writes Hindi in Devanagari, including English words people mix in ("मीटिंग").
With FIREWORKS_API_KEY set, an LLM rewrites each word the way people actually type
Hinglish ("meeting", "yahi", "baat"). Without a key, a rule-based transliterator is used.
"""
from __future__ import annotations

import json
import logging
import re

from .config import settings

log = logging.getLogger(__name__)
DEVANAGARI = re.compile(r"[ऀ-ॿ]")
BATCH = 250

# ---------------------------------------------------------------- rule-based fallback
_V = {"अ": "a", "आ": "aa", "इ": "i", "ई": "ee", "उ": "u", "ऊ": "oo", "ऋ": "ri", "ए": "e", "ऐ": "ai",
      "ओ": "o", "औ": "au", "ऑ": "o", "ऍ": "e"}
_M = {"ा": "aa", "ि": "i", "ी": "ee", "ु": "u", "ू": "oo", "ृ": "ri", "े": "e", "ै": "ai", "ो": "o",
      "ौ": "au", "ॉ": "o", "ॅ": "e"}
_C = {"क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "n", "च": "ch", "छ": "chh", "ज": "j", "झ": "jh",
      "ञ": "n", "ट": "t", "ठ": "th", "ड": "d", "ढ": "dh", "ण": "n", "त": "t", "थ": "th", "द": "d",
      "ध": "dh", "न": "n", "प": "p", "फ": "ph", "ब": "b", "भ": "bh", "म": "m", "य": "y", "र": "r",
      "ल": "l", "व": "v", "श": "sh", "ष": "sh", "स": "s", "ह": "h", "क़": "q", "ख़": "kh", "ग़": "gh",
      "ज़": "z", "ड़": "d", "ढ़": "rh", "फ़": "f", "य़": "y"}
_NUKTA, _VIRAMA = "़", "्"
_SIGNS = {"ं": "n", "ँ": "n", "ः": "h"}
_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
# Common words where rules alone read badly.
_COMMON = {"है": "hai", "हैं": "hain", "में": "mein", "मैं": "main", "नहीं": "nahi", "और": "aur", "का": "ka",
           "की": "ki", "के": "ke", "को": "ko", "से": "se", "पर": "par", "यह": "yeh", "वह": "woh", "हम": "hum",
           "तुम": "tum", "आप": "aap", "क्या": "kya", "क्यों": "kyun", "कैसे": "kaise", "भी": "bhi", "तो": "toh",
           "था": "tha", "थी": "thi", "थे": "the", "हो": "ho", "कि": "ki", "एक": "ek", "बहुत": "bahut",
           "अच्छा": "achha", "लोग": "log", "बात": "baat", "यही": "yahi", "असली": "asli", "जो": "jo", "सब": "sab"}


def _rule(word: str) -> str:
    if word in _COMMON:
        return _COMMON[word]
    # Tokens: [consonant, vowel, inherent?]; vowel "" = no vowel (virama / word end handled below).
    toks: list[list] = []
    chars, i = list(word.translate(_DIGITS)), 0
    while i < len(chars):
        ch = chars[i]
        if i + 1 < len(chars) and chars[i + 1] == _NUKTA:
            ch += _NUKTA
            i += 1
        nxt = chars[i + 1] if i + 1 < len(chars) else ""
        if ch in _C:
            if nxt in _M:
                toks.append([_C[ch], _M[nxt], False])
                i += 1
            elif nxt == _VIRAMA:
                toks.append([_C[ch], "", False])
                i += 1
            else:
                toks.append([_C[ch], "a", True])
        elif ch in _V:
            toks.append(["", _V[ch], False])
        elif ch in _SIGNS and toks:
            toks[-1][1] += _SIGNS[ch]
        elif ch not in (_VIRAMA, _NUKTA, *_M):
            toks.append([ch, "", False])
        i += 1
    if toks and toks[-1][2]:  # Hindi drops the inherent vowel at the end of a word
        toks[-1][1] = ""
    # ...and between a vowel and a consonant that carries its own vowel: aapako -> aapko, banataa -> banta
    for k in range(1, len(toks) - 1):
        if toks[k][2] and toks[k - 1][1] and toks[k + 1][0] and toks[k + 1][1] and not toks[k + 1][2]:
            toks[k][1] = ""
    out = "".join(c + v for c, v, _ in toks)
    out = re.sub(r"aa$", "a", out)   # paisaa -> paisa
    out = re.sub(r"ee$", "i", out)   # zindagee -> zindagi
    return out


# ---------------------------------------------------------------- LLM
_PROMPT = """Convert each Hindi word to Hinglish: Hindi written in Roman letters the way Indians type it on WhatsApp and YouTube (yahi, baat, nahi, kya, accha). English words written in Devanagari go back to normal English spelling (मीटिंग -> meeting, बिज़नेस -> business). Words already in Roman letters stay as they are. Keep punctuation attached to its word.

Return JSON: {"words": [...]} with EXACTLY the same number of items, in the same order, one output per input word."""


def _llm(words: list[str]) -> list[str] | None:
    import httpx

    body = {
        "model": settings.fireworks_model,
        "messages": [{"role": "system", "content": _PROMPT},
                     {"role": "user", "content": json.dumps({"words": words}, ensure_ascii=False)}],
        "max_tokens": 6000, "temperature": 0, "response_format": {"type": "json_object"},
        "reasoning_effort": "low",  # a lookup task: thinking only adds latency
    }
    try:
        r = httpx.post("https://api.fireworks.ai/inference/v1/chat/completions", json=body, timeout=120,
                       headers={"Authorization": f"Bearer {settings.fireworks_api_key}"})
        r.raise_for_status()
        text = r.json()["choices"][0]["message"]["content"]
        out = json.loads(re.search(r"\{.*\}", text, re.S).group(0))["words"]
        if len(out) == len(words) and all(isinstance(w, str) and w.strip() for w in out):
            return [w.strip() for w in out]
        log.warning("Romanizer returned %d words for %d; using rules for this batch", len(out), len(words))
    except Exception as e:
        log.warning("Romanizer call failed (%s); using rules for this batch", e)
    return None


def romanize(transcript: dict) -> dict:
    """In place: Devanagari words become Hinglish; segment text is rebuilt from the words."""
    words = [w for s in transcript["segments"] for w in s["words"]]
    if not any(DEVANAGARI.search(w["word"]) for w in words):
        return transcript
    for start in range(0, len(words), BATCH):
        chunk = words[start:start + BATCH]
        texts = [w["word"] for w in chunk]
        out = _llm(texts) if settings.fireworks_api_key else None
        out = out or [_rule(t) if DEVANAGARI.search(t) else t for t in texts]
        for w, new in zip(chunk, out):
            w["word"] = new
    for s in transcript["segments"]:
        s["text"] = " ".join(w["word"] for w in s["words"])
    transcript["script"] = "latin"
    return transcript
