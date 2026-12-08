"""Numeric input only; mirrored by static/numbers.js and tested across runtimes."""
import math
import re
import unicodedata


# NFKC leaves Arabic-Indic digits and Arabic separators alone; read them as 0-9, ".", "," and "%".
ARABIC = {**{0x0660 + d: str(d) for d in range(10)}, **{0x06F0 + d: str(d) for d in range(10)},
          0x066B: ".", 0x066C: ",", 0x066A: "%", 0x060C: ","}


def clean(value):
    s = unicodedata.normalize("NFKC", str(value if value is not None else "")).translate(ARABIC)
    return s.replace("−", "-").strip()


def integer(value):
    if isinstance(value, bool) or not isinstance(value, (str, int, float, type(None))):
        return None
    if isinstance(value, int):
        return str(value) if abs(value) <= 2**53 - 1 else None
    if isinstance(value, float):
        return str(int(value)) if math.isfinite(value) and value == int(value) and abs(value) <= 2**53 - 1 else None
    s = re.sub(r"\s+", " ", clean(value))
    if not s or re.fullmatch(r"-?[0-9]+", s):
        return s
    if re.fullmatch(r"-?[0-9]{1,3}([., ])[0-9]{3}(?:\1[0-9]{3})*", s):
        return re.sub(r"[., ]", "", s)
    return None


def decimal(value, lang="zh"):
    if isinstance(value, bool):
        raise ValueError("Not a number")
    if isinstance(value, (int, float)):
        try:
            number = float(value)
        except OverflowError as exc:
            raise ValueError("Not finite") from exc
        if not math.isfinite(number):
            raise ValueError("Not finite")
        return number
    if not isinstance(value, str):
        raise ValueError("Not text")
    s = clean(value)
    s = (s[:-1] if s.endswith("%") else s).strip()
    if not s or re.search(r"[^0-9.,\s-]", s):
        raise ValueError("Invalid number")
    comma, dot = s.count(","), s.count(".")
    code = re.split(r"[-_]", str(lang).lower())[0]
    preferred = "," if code in ("es", "id", "in", "de", "ru", "pt") else "."
    mark = None
    if comma and dot:
        mark = "," if s.rfind(",") > s.rfind(".") else "."
        if s.count(mark) != 1:
            raise ValueError("Multiple decimal separators")
    elif comma or dot:
        only, count = (",", comma) if comma else (".", dot)
        grouped = integer(s)
        if only == preferred and count == 1:
            mark = only
        elif grouped is not None:
            return float(grouped)
        elif count == 1:
            mark = only
        else:
            raise ValueError("Invalid grouping")
    if mark is None:
        whole = integer(s)
        if whole is None:
            raise ValueError("Invalid integer")
        return float(whole)
    whole, fraction = s.split(mark)
    if not re.fullmatch(r"[0-9]+", fraction):
        raise ValueError("Invalid fractional part")
    if whole in ("", "-"):
        whole += "0"
    normalized = integer(whole)
    if normalized is None:
        raise ValueError("Invalid integer part")
    return float(normalized + "." + fraction)


def sum_number(value, lang="zh"):
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return decimal(value, lang)
    if value is not None and not isinstance(value, str):
        raise ValueError("Not text")
    s = clean(value)
    if not s:
        return ""
    parts = s.split("+")
    if any(not part.strip() for part in parts):
        raise ValueError("Empty term")
    total = sum(decimal(part, lang) for part in parts)
    if not math.isfinite(total * 10000):
        raise ValueError("Not finite")
    return math.floor(total * 10000 + 0.5) / 10000
