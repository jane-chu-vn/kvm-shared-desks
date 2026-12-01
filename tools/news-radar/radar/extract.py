"""Rule-based tagging for management views: category, geography and amounts mentioned.

Amounts are taken exactly as written in the headline or lead. They are "mentioned", not verified:
a company's size, a plan and a signed deal look the same in text, so every amount keeps its source.
No currency conversion is done (no invented exchange rates): VND and USD are reported separately.
"""
import re

from .analyze import keyword_hits

FOREIGN = ["Trung Quốc", "Mỹ", "Hoa Kỳ", "Hàn Quốc", "Nhật Bản", "Ấn Độ", "châu Âu", "Liên minh châu Âu", "EU", "Pháp",
           "Đức", "Anh", "Canada", "Australia", "Úc", "Malaysia", "Thái Lan", "Indonesia", "Singapore", "Philippines",
           "Nga", "thế giới", "toàn cầu", "quốc tế"]
VIETNAM = ["Việt Nam", "Vietnam", "VN", "TP.HCM", "TP HCM", "Hà Nội", "EVN", "PV Power", "Petrovietnam"]


def categorize(text, categories, default=("Khác", "🌱")):
    """Pick the category with the most keyword hits; ties go to the earlier category in the list."""
    best, best_n = None, 0
    for c in categories:
        n = len(keyword_hits(text, {t: t for t in c["terms"]}))
        if n > best_n:
            best, best_n = c, n
    return (best["name"], best["emoji"]) if best else default


def geography(title, lang="vi"):
    """From the headline: Vietnamese outlets rarely write "Việt Nam" in domestic stories (Cà Mau, Quảng Trị);
    international (English) outlets are international unless the headline names Vietnam."""
    foreign = lang == "en" or bool(keyword_hits(title, {f: f for f in FOREIGN}))
    home = bool(keyword_hits(title, {v: v for v in VIETNAM}))
    if foreign and home:
        return "Việt Nam & quốc tế"
    return "Quốc tế" if foreign else "Việt Nam"


def _num(s, decimal_comma):
    s = s.strip()
    if decimal_comma:  # Vietnamese: 40.000 = forty thousand, 3,2 = three point two
        s = s.replace(".", "").replace(",", ".")
    else:
        s = s.replace(",", "")
    try:
        return float(s)
    except ValueError:
        return None


_VND = re.compile(r"(\d[\d.,]*)\s*(triệu tỷ|nghìn tỷ|ngàn tỷ|tỷ|triệu)\s*(đồng|VND)", re.I)
_USD_VI = re.compile(r"(\d[\d.,]*)\s*(tỷ|triệu)\s*(USD|đô la)", re.I)
_USD_EN = re.compile(r"(US\$|S\$|\$)\s?(\d[\d.,]*)\s*(billion|million|bn|b|m|mn)?\b", re.I)
_MW = re.compile(r"(\d[\d.,]*)\s*(GW|MW)\b")
VND_BN = {"triệu tỷ": 1e6, "nghìn tỷ": 1e3, "ngàn tỷ": 1e3, "tỷ": 1, "triệu": 1e-3}


def amounts(text, lang="vi"):
    """Return amounts mentioned: [{"kind": "VND bn" | "USD mn" | "SGD mn" | "MW", "value", "text"}]."""
    out, dc = [], lang == "vi"
    for m in _VND.finditer(text):
        v = _num(m.group(1), dc)
        if v is not None:
            out.append({"kind": "VND bn", "value": v * VND_BN[m.group(2).lower()], "text": m.group(0)})
    for m in _USD_VI.finditer(text):
        v = _num(m.group(1), dc)
        if v is not None:
            out.append({"kind": "USD mn", "value": v * (1000 if m.group(2).lower() == "tỷ" else 1), "text": m.group(0)})
    for m in _USD_EN.finditer(text):
        v = _num(m.group(2), False)
        unit = (m.group(3) or "").lower()
        if v is None or not unit:  # a bare "$12" without million/billion is too ambiguous
            continue
        mult = 1000 if unit in ("billion", "bn", "b") else 1
        out.append({"kind": "SGD mn" if m.group(1).upper() == "S$" else "USD mn", "value": v * mult, "text": m.group(0)})
    for m in _MW.finditer(text):
        v = _num(m.group(1), dc)
        if v is not None:
            out.append({"kind": "MW", "value": v * (1000 if m.group(2) == "GW" else 1), "text": m.group(0)})
    return out
