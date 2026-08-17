# -*- coding: utf-8 -*-
"""Dictionary-based tag matching.

Each dimension has its own alias dictionary. The user may type Chinese or
English, with or without punctuation. Matching uses longest-prefix-first
scanning; unmatched fragments are returned so the UI can warn the user.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIB_PATH = ROOT / "src" / "tag_library.json"

_library = None
_alias_index = None
_series_index = None

# 允许手动自定义标签的维度（未命中词表的文本直接进入 prompt）
CUSTOM_DIMS = {"character", "series"}

_MODIFIER_MAP = {
    # 颜色（双字优先，单字兜底：白裙/黑袜/红帽）—— 适用于全部类别
    "白色": ("color", "white"), "黑色": ("color", "black"),
    "红色": ("color", "red"), "蓝色": ("color", "blue"),
    "粉色": ("color", "pink"), "紫色": ("color", "purple"),
    "米色": ("color", "beige"), "棕色": ("color", "brown"),
    "绿色": ("color", "green"), "灰色": ("color", "gray"),
    "金色": ("color", "gold"), "银色": ("color", "silver"),
    "橙色": ("color", "orange"), "黄色": ("color", "yellow"),
    "青色": ("color", "cyan"),
    "藏蓝色": ("color", "navy"), "藏青色": ("color", "navy"),
    "酒红色": ("color", "wine"), "卡其色": ("color", "khaki"),
    "紫罗兰色": ("color", "violet"), "浅粉色": ("color", "light pink"),
    "天蓝色": ("color", "sky blue"),
    "白": ("color", "white"), "黑": ("color", "black"),
    "红": ("color", "red"), "蓝": ("color", "blue"),
    "粉": ("color", "pink"), "紫": ("color", "purple"),
    "米": ("color", "beige"), "棕": ("color", "brown"),
    "绿": ("color", "green"), "灰": ("color", "gray"),
    "金": ("color", "gold"), "银": ("color", "silver"),
    "橙": ("color", "orange"), "黄": ("color", "yellow"),
    "青": ("color", "cyan"),
    # 长度 —— 适用于上装/下装/袜鞋/全身
    "超长": ("length", "very long"), "超短": ("length", "very short"),
    "长": ("length", "long"), "短": ("length", "short"),
    "中长": ("length", "medium"), "及膝": ("length", "knee length"),
    "过膝": ("length", "over-the-knee"), "及踝": ("length", "ankle length"),
    # 贴合 —— 适用于上装/下装/全身
    "紧身": ("fit", "tight"), "修身": ("fit", "fitted"),
    "宽松": ("fit", "loose"), "贴身": ("fit", "body-hugging"),
    # 腰位 —— 适用于下装/全身
    "高腰": ("waist", "high-waist"), "低腰": ("waist", "low-rise"),
    "中腰": ("waist", "mid-rise"),
    # 材质 —— 适用于全部类别
    "蕾丝": ("material", "lace"), "牛仔": ("material", "denim"),
    "皮草": ("material", "fur"), "皮革": ("material", "leather"),
    "皮": ("material", "leather"), "丝绸": ("material", "silk"),
    "丝质": ("material", "silk"), "棉": ("material", "cotton"),
    "棉质": ("material", "cotton"), "纯棉": ("material", "cotton"),
    "针织": ("material", "knit"), "天鹅绒": ("material", "velvet"),
    "绒": ("material", "fuzzy"), "羊毛": ("material", "wool"),
    "毛呢": ("material", "wool"), "格子": ("material", "plaid"),
    "格纹": ("material", "plaid"), "条纹": ("material", "striped"),
    "波点": ("material", "polka dot"), "圆点": ("material", "polka dot"),
    "透视": ("material", "sheer"), "纱": ("material", "sheer"),
    "亮片": ("material", "sequin"), "缎面": ("material", "satin"),
    # 英文
    "white": ("color", "white"), "black": ("color", "black"),
    "red": ("color", "red"), "blue": ("color", "blue"),
    "pink": ("color", "pink"), "purple": ("color", "purple"),
    "beige": ("color", "beige"), "brown": ("color", "brown"),
    "green": ("color", "green"), "gray": ("color", "gray"),
    "grey": ("color", "gray"), "gold": ("color", "gold"),
    "silver": ("color", "silver"), "orange": ("color", "orange"),
    "yellow": ("color", "yellow"), "cyan": ("color", "cyan"),
    "navy": ("color", "navy"), "wine": ("color", "wine"),
    "khaki": ("color", "khaki"), "violet": ("color", "violet"),
    "long": ("length", "long"), "short": ("length", "short"),
    "very long": ("length", "very long"),
    "tight": ("fit", "tight"), "loose": ("fit", "loose"),
    "fitted": ("fit", "fitted"),
    "high-waist": ("waist", "high-waist"), "low-rise": ("waist", "low-rise"),
    "over-the-knee": ("length", "over-the-knee"),
    "ankle length": ("length", "ankle length"),
    "lace": ("material", "lace"), "denim": ("material", "denim"),
    "leather": ("material", "leather"), "fur": ("material", "fur"),
    "silk": ("material", "silk"), "cotton": ("material", "cotton"),
    "knit": ("material", "knit"), "velvet": ("material", "velvet"),
    "wool": ("material", "wool"), "plaid": ("material", "plaid"),
    "striped": ("material", "striped"), "polka dot": ("material", "polka dot"),
    "sheer": ("material", "sheer"), "sequin": ("material", "sequin"),
    "satin": ("material", "satin"), "fuzzy": ("material", "fuzzy"),
}

# 修饰词类型 -> 可组合的服装类别（None 表示全部类别）
_MOD_TYPE_CATS = {
    "color": None,
    "length": {"top", "bottom", "legs", "full"},
    "fit": {"top", "bottom", "full"},
    "waist": {"bottom", "full"},
    "material": None,
}

# 标准专用词豁免：词条本身已含该维度语义，不接受对应修饰（颜色/材质仍可组合）
_MOD_EXEMPT = {
    "long skirt": {"length"}, "miniskirt": {"length"},
    "thighhighs": {"length"}, "kneehighs": {"length"},
    "ankle socks": {"length"}, "thigh boots": {"length"},
    "knee boots": {"length"}, "long sleeves": {"length"},
    "short sleeves": {"length"}, "short shorts": {"length"},
    "furisode": {"length"},
    "leggings": {"fit"},
    "high-waist skirt": {"waist"},
    "kimono": {"length", "fit", "waist"},
    "yukata": {"length", "fit"},
    "wedding dress": {"length", "fit", "waist"},
}

# 完全不参与修饰词组合（裸体类）
_MOD_NO_COMBINE = {"nude", "topless", "naked apron", "barefoot"}


_PUNCT_RE = re.compile(r"[^\w\u4e00-\u9fff\u3400-\u4dbf]+", re.UNICODE)
_WS_RE = re.compile(r"\s+")


def _normalize(text: str) -> str:
    """Lowercase, keep CJK + word chars, replace punctuation with spaces."""
    text = str(text or "").lower()
    text = _PUNCT_RE.sub(" ", text)
    return _WS_RE.sub(" ", text).strip()


# 修饰词别名按规范化文本匹配（英文连字符会被归一化为空格），显示仍用原始写法
_MODIFIER_ALIASES = sorted(
    ((_normalize(cn), cn, en, mtype) for cn, (mtype, en) in _MODIFIER_MAP.items()),
    key=lambda x: len(x[0]), reverse=True,
)


def _is_cjk(ch: str) -> bool:
    return bool(re.match(r"[\u4e00-\u9fff\u3400-\u4dbf]", ch))


def _boundary_ok(text: str, start: int, end: int, alias: str) -> bool:
    """ASCII aliases must not start/end inside an ASCII word."""
    if alias and alias[0].isascii() and alias[0].isalnum():
        if start > 0 and text[start - 1].isascii() and text[start - 1].isalnum():
            return False
    if alias and alias[-1].isascii() and alias[-1].isalnum():
        if end < len(text) and text[end].isascii() and text[end].isalnum():
            return False
    return True


def _can_combine(en: str, category, pending_mods) -> bool:
    """Whether pending modifiers may merge into the matched tag.

    Rejects when the tag is on the no-combine list, when the tag is exempt
    from a modifier type, or when the modifier type does not apply to the
    tag's clothing category.
    """
    key = en.lower()
    if key in _MOD_NO_COMBINE:
        return False
    exempt = _MOD_EXEMPT.get(key, set())
    for _, _, m_type, _ in pending_mods:
        if m_type in exempt:
            return False
        cats = _MOD_TYPE_CATS.get(m_type)
        if cats is not None and category not in cats:
            return False
    return True


def _render_unmatched(chars) -> str:
    """Join unmatched characters back into readable fragments."""
    parts = []
    cjk_buf = []
    ascii_buf = []

    def flush_cjk():
        if cjk_buf:
            parts.append("".join(cjk_buf))
            cjk_buf.clear()

    def flush_ascii():
        if ascii_buf:
            parts.append("".join(ascii_buf))
            ascii_buf.clear()

    for ch in chars:
        if _is_cjk(ch):
            flush_ascii()
            cjk_buf.append(ch)
        elif ch.isascii() and ch.isalnum():
            flush_cjk()
            ascii_buf.append(ch)
        else:
            flush_cjk()
            flush_ascii()

    flush_cjk()
    flush_ascii()
    return " ".join(parts)


def load_library():
    global _library, _alias_index, _series_index
    if _library is not None:
        return _library
    with LIB_PATH.open("r", encoding="utf-8") as f:
        _library = json.load(f)
    _alias_index = {}
    _series_index = {}
    for dim in _library["dimensions"]:
        aliases = []
        for tag in dim["tags"]:
            for alias in list(tag.get("zh", [])) + list(tag.get("aliases", [])):
                norm = _normalize(alias)
                if norm:
                    aliases.append((norm, tag))
        aliases.sort(key=lambda x: len(x[0]), reverse=True)
        _alias_index[dim["id"]] = aliases
    for dim in _library["dimensions"]:
        if dim["id"] == "series":
            for tag in dim["tags"]:
                _series_index[_normalize(tag["en"])] = tag
    return _library


def _dimension_by_id(dim_id: str):
    library = load_library()
    for dim in library["dimensions"]:
        if dim["id"] == dim_id:
            return dim
    return None


def match_dimension(dim_id: str, text: str) -> dict:
    """Match one dimension input and return matched tags + unmatched text.

    Dictionary entries always win over modifier merging. For the clothing
    dimension, modifier words (color / length / fit / waist / material)
    directly before a garment are merged into combined tags, e.g.
    "白色长裙" -> "white long skirt", "紧身连衣裙" -> "tight dress".
    Combination respects the garment's category (top/bottom/legs/head/full/
    accessory) and an exemption list that protects standard tags (e.g.
    "宽松和服" -> "loose", "kimono"; "白色和服" -> "white kimono").
    Unused or rejected modifiers are emitted on their own.
    """
    dim = _dimension_by_id(dim_id)
    if dim is None:
        return {"dimension": dim_id, "matched": [], "unmatched": ""}

    text = _normalize(text)
    aliases = _alias_index.get(dim_id, [])
    matched_order = []
    matched_map = {}
    unmatched_chars = []
    matched_ranges = []
    pos = 0
    use_mods = dim_id == "clothing"
    pending_mods = []  # list of (cn, en, end_pos)

    def emit(tag_dict):
        en = tag_dict["en"]
        if en not in matched_map:
            matched_map[en] = dict(tag_dict)
            matched_order.append(matched_map[en])

    def flush_pending():
        while pending_mods:
            m = pending_mods.pop(0)
            emit({"en": m[1], "zh": [m[0]]})

    while pos < len(text):
        hit = None
        for alias, tag in aliases:
            if text.startswith(alias, pos):
                end = pos + len(alias)
                if _boundary_ok(text, pos, end, alias):
                    hit = (alias, tag)
                    break
        if hit:
            alias, tag = hit
            end = pos + len(alias)
            matched_ranges.append((pos, end))
            en = tag["en"]
            zh = list(tag.get("zh", []))
            if use_mods and pending_mods:
                if (pos - pending_mods[-1][3]) <= 1:
                    if _can_combine(en, tag.get("category"), pending_mods):
                        mods_cn = "".join(m[0] for m in pending_mods)
                        mods_en = " ".join(m[1] for m in pending_mods)
                        en = f"{mods_en} {en}"
                        if zh:
                            zh = [f"{mods_cn}{z}" for z in zh] + zh
                            zh = list(dict.fromkeys(zh))
                        else:
                            zh = [mods_cn]
                        pending_mods = []
                    else:
                        flush_pending()
                else:
                    flush_pending()
            item = {"en": en, "zh": zh}
            if tag.get("level"):
                item["level"] = tag["level"]
            if tag.get("category"):
                item["category"] = tag["category"]
            if tag.get("series"):
                item["series"] = tag["series"]
            emit(item)
            pos = end
        else:
            if text[pos] == " ":
                pos += 1
                continue
            mod_hit = False
            if use_mods:
                for m_norm, m_cn, m_en, m_type in _MODIFIER_ALIASES:
                    if text.startswith(m_norm, pos) and _boundary_ok(text, pos, pos + len(m_norm), m_norm):
                        pending_mods.append((m_cn, m_en, m_type, pos + len(m_norm)))
                        pos += len(m_norm)
                        mod_hit = True
                        break
            if mod_hit:
                continue
            if pending_mods:
                flush_pending()
            unmatched_chars.append(text[pos])
            pos += 1
    if pending_mods:
        flush_pending()

    # 已知角色：自动补上对应的作品名（series 维度词库标签）
    if dim_id == "character":
        for item in list(matched_order):
            series_en = item.get("series")
            if not series_en:
                continue
            s_tag = _series_index.get(_normalize(series_en))
            if s_tag is None:
                continue
            s_en = s_tag["en"]
            if s_en in matched_map:
                continue
            auto_item = {
                "en": s_en,
                "zh": list(s_tag.get("zh", [])),
                "auto_series": True,
            }
            matched_map[s_en] = auto_item
            matched_order.append(auto_item)

    # 角色 / 作品维度：未命中词表的文本视为手动自定义标签，直接进入 prompt
    if dim_id in CUSTOM_DIMS and unmatched_chars:
        cursor = 0
        for start, end in sorted(matched_ranges):
            if start > cursor and text[cursor:start].strip():
                frag = text[cursor:start].strip()
                custom_item = {"en": frag.lower(), "zh": [frag], "custom": True}
                if custom_item["en"] not in matched_map:
                    matched_map[custom_item["en"]] = custom_item
                    matched_order.append(custom_item)
            cursor = max(cursor, end)
        if cursor < len(text) and text[cursor:].strip():
            frag = text[cursor:].strip()
            custom_item = {"en": frag.lower(), "zh": [frag], "custom": True}
            if custom_item["en"] not in matched_map:
                matched_map[custom_item["en"]] = custom_item
                matched_order.append(custom_item)
        unmatched_chars = []

    return {
        "dimension": dim_id,
        "matched": matched_order,
        "unmatched": _render_unmatched(unmatched_chars),
    }


RATING_LEVEL = {"safe": 1, "sensitive": 2, "nsfw": 3, "explicit": 4}
LEVEL_RATING = {1: "safe", 2: "sensitive", 3: "nsfw", 4: "explicit"}


def _infer_rating(matched) -> dict:
    """Check content level vs the user-chosen rating.

    Every matched tag may carry a minimum level (see tag_library.json "level").
    Returns the suggested rating, plus a warning when the chosen rating is too low
    or missing while the content requires one.
    """
    max_level = 1
    for item in matched:
        level = item.get("level")
        if level and level > max_level:
            max_level = level
    suggested = LEVEL_RATING[max_level]
    current = None
    for item in matched:
        en = item["en"].lower()
        if en in RATING_LEVEL:
            current = en
            break
    warning = None
    if current and RATING_LEVEL[current] < max_level:
        warning = (
            f"检测到内容等级为 {suggested} 的标签，"
            f"当前评级「{current}」偏低，建议改为「{suggested}」"
        )
    elif not current and max_level > 1:
        warning = (
            f"检测到内容等级为 {suggested} 的标签，建议填写评级「{suggested}」"
        )
    return {"current": current, "suggested": suggested, "warning": warning}


def match_all(inputs: dict) -> dict:
    """Match all dimension inputs and assemble the final prompt."""
    library = load_library()
    matched_order = []
    matched_map = {}
    unmatched = {}
    order_ids = [dim["id"] for dim in library["dimensions"]]

    for dim_id in order_ids:
        raw = inputs.get(dim_id)
        if not raw or not str(raw).strip():
            continue
        result = match_dimension(dim_id, str(raw))
        for item in result["matched"]:
            en = item["en"]
            if en not in matched_map:
                matched_map[en] = item
                matched_order.append(item)
        leftover = result.get("unmatched")
        if leftover:
            unmatched[dim_id] = leftover

    rating = _infer_rating(matched_order)

    return {
        "matched": matched_order,
        "prompt": ", ".join(item["en"] for item in matched_order),
        "unmatched": unmatched,
        "rating": rating,
    }
