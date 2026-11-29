"""Languages: how a store's list is kept, and what a person asking means.

A store's list of a game's languages is kept as it came, as lowercase codes
(ISO 639-1, with a region where the store gives one: `pt-br`, `zh-hans`), in one
text column written `,de,en,ja,`. NULL is "the store has not said" and is never
the same as a list without the language.

A search names a language by its English name ("German") or its code ("de").
A code without a region matches every region of it: Portuguese finds both `pt`
and `pt-br`.
"""

import difflib
import re

# The languages the two stores name, and what they are called.
NAMES = {
    "ar": "Arabic", "bg": "Bulgarian", "cs": "Czech", "da": "Danish", "de": "German",
    "el": "Greek", "en": "English", "fa": "Persian", "es": "Spanish", "es-419": "Spanish (Latin America)",
    "fi": "Finnish", "fr": "French", "he": "Hebrew", "hi": "Hindi", "hr": "Croatian",
    "hu": "Hungarian", "id": "Indonesian", "it": "Italian", "ja": "Japanese", "ko": "Korean",
    "ms": "Malay", "nl": "Dutch", "no": "Norwegian", "pl": "Polish", "pt": "Portuguese",
    "pt-br": "Portuguese (Brazil)", "ro": "Romanian", "ru": "Russian", "sk": "Slovak",
    "sv": "Swedish", "th": "Thai", "tr": "Turkish", "uk": "Ukrainian", "vi": "Vietnamese",
    "zh": "Chinese", "zh-hans": "Chinese (Simplified)", "zh-hant": "Chinese (Traditional)",
}
# Other ways people name them.
ALSO = {
    "brazilian": "pt-br", "brazilian portuguese": "pt-br", "latin american spanish": "es-419",
    "simplified chinese": "zh-hans", "traditional chinese": "zh-hant", "mandarin": "zh",
    "norwegian bokmal": "no", "nb": "no", "farsi": "fa",
}
_CODE = re.compile(r"[a-z]{2,3}(-[a-z0-9]{2,8})?")


def resolve(value) -> str:
    """'German', 'de' or 'DE' -> 'de'. Raises ValueError naming the nearest names."""
    v = " ".join(str(value or "").strip().lower().replace("_", "-").split())
    by_name = {n.lower(): c for c, n in NAMES.items()} | ALSO
    if v in by_name:
        return by_name[v]
    if v in NAMES or _CODE.fullmatch(v):
        return v
    near = difflib.get_close_matches(v, by_name, n=4, cutoff=0.6)
    raise ValueError(f"No such language: '{value}'"
                     + (f" — nearest: {', '.join(n.title() for n in near)}" if near else "")
                     + ". Give its English name or a code such as 'de' or 'pt-br'.")


def name(code: str) -> str:
    return NAMES.get(code) or NAMES.get(code.split("-")[0], code) + ("" if "-" not in code else f" ({code})")


def pack(codes) -> str | None:
    """A store's list as it is kept: None when the store did not say."""
    if codes is None:
        return None
    found = sorted({str(c).strip().lower().replace("_", "-") for c in codes if str(c).strip()})
    return "," + "".join(c + "," for c in found)


def unpack(packed: str | None) -> list[str] | None:
    return None if packed is None else [c for c in packed.split(",") if c]


def has(packed: str | None, code: str) -> bool | None:
    """True, False, or None when the store did not say."""
    if packed is None:
        return None
    return any(c == code or ("-" not in code and c.startswith(code + "-")) for c in unpack(packed))


def sql_has(column: str, code: str) -> tuple[str, list]:
    """SQL that is 1 when `column` lists the language and 0 otherwise — 0 for unknown
    too, so a test for unknown is `column IS NULL`."""
    if "-" in code:
        return f"COALESCE({column} LIKE ?, 0)", [f"%,{code},%"]
    return f"COALESCE({column} LIKE ? OR {column} LIKE ?, 0)", [f"%,{code},%", f"%,{code}-%"]
