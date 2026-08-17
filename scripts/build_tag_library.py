# -*- coding: utf-8 -*-
"""Build the structured tag library from the existing dictionaries.

Sources:
1. src/tag_dictionary.py    (ZH_TO_EN dictionary, parsed by section comment)
2. scripts/series_seed.json     (series names for the series dimension)
3. scripts/characters_seed.json (character names for the character dimension)
4. Manual seeds below (author example tags)
"""
import ast
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

DIMENSIONS = [
    ("subject", "主体", "一个女孩 / 1girl"),
    ("character", "角色", "蕾米莉亚 / remilia scarlet"),
    ("series", "所属系列", "东方Project / touhou"),
    ("rating", "分级", "safe / sensitive / nsfw / explicit"),
    ("appearance", "外貌", "紫发 红瞳 长发 猫耳"),
    ("clothing", "服装与饰品", "和服 帽子 贝雷帽 过膝袜"),
    ("pose_action", "姿势与动作", "坐着 挥手 跑步"),
    ("expression", "表情", "微笑 生气 害羞"),
    ("background", "背景与场景", "教室 海边 夜晚"),
    ("lighting_atmosphere", "光照与氛围", "夕阳 柔光 花瓣"),
    ("composition", "构图与视角", "特写 仰视 荷兰角"),
    ("style_quality", "画风与画质", "二次元 masterpiece"),
    ("temperament", "气质与性格", "温柔 高冷 元气"),
]

SECTION_TO_DIM = {
    "主体 / Gender & count": "subject",
    "分级 / Rating": "rating",
    "发型 / Hairstyle": "appearance",
    "发色 / Hair color": "appearance",
    "眼睛 / Eyes": "appearance",
    "面部 / Face": "appearance",
    "耳朵与角 / Ears & horns": "appearance",
    "身体 / Body": "appearance",
    "上装 / Tops": "clothing",
    "下装 / Bottoms": "clothing",
    "传统服饰 / Traditional": "clothing",
    "特殊服装 / Special outfits": "clothing",
    "袜子与鞋 / Socks & shoes": "clothing",
    "配饰 / Accessories": "clothing",
    "姿势 / Pose": "pose_action",
    "动作 / Actions": "pose_action",
    "敏感内容 / Explicit content": "pose_action",
    "表情 / Expression": "expression",
    "背景 / Background": "background",
    "场景主题 / Scene themes": "background",
    "光照 / Lighting": "lighting_atmosphere",
    "氛围 / Atmosphere": "lighting_atmosphere",
    "天气 / Weather": "lighting_atmosphere",
    "艺术风格 / Art style": "style_quality",
    "质量 / Quality": "style_quality",
    "构图 / Composition": "composition",
    "常用短语 / Common phrases": "temperament",
}

CLOTHING_SECTION_CATEGORY = {
    "上装 / Tops": "top",
    "下装 / Bottoms": "bottom",
    "传统服饰 / Traditional": "full",
    "特殊服装 / Special outfits": "full",
    "袜子与鞋 / Socks & shoes": "legs",
    "配饰 / Accessories": "accessory",
}

# 按英文标签修正服装类别（全身套装 / 袜鞋 / 帽子头饰 / 配饰）
CLOTHING_OVERRIDES = {
    # 全身套装：传统服饰 / 制服 / 特殊服装
    "sailor uniform": "full", "school uniform": "full", "uniform": "full",
    "military uniform": "full", "kendo uniform": "full",
    "basketball uniform": "full", "suit": "full", "tailcoat": "full",
    "formal dress": "full", "armor": "full", "samurai armor": "full",
    "knight armor": "full", "kimono": "full", "yukata": "full",
    "furisode": "full", "miko": "full", "miko attire": "full",
    "china dress": "full", "cheongsam": "full", "hanfu": "full",
    "hanbok": "full", "sari": "full", "arabic clothes": "full",
    "chinese clothes": "full", "japanese clothes": "full",
    "traditional clothes": "full", "souka": "full", "robe": "full",
    "nun": "full", "ninja": "full",
    "swimsuit": "full", "bikini": "full", "school swimsuit": "full",
    "one-piece swimsuit": "full", "maid": "full", "maid uniform": "full",
    "bunny girl": "full", "bunny suit": "full", "gothic lolita": "full",
    "gothic lolita dress": "full", "lolita fashion": "full",
    "lace": "full", "lace dress": "full", "wedding dress": "full",
    "flight attendant": "full", "nurse": "full", "nurse uniform": "full",
    "police uniform": "full", "magical girl": "full",
    "magical girl outfit": "full", "idol": "full", "idol outfit": "full",
    "stage costume": "full", "gym uniform": "full", "sportswear": "full",
    "cheerleading uniform": "full", "pajamas": "full", "nightgown": "full",
    "underwear": "full", "lingerie": "full", "bodysuit": "full",
    "catsuit": "full", "santa suit": "full", "bathrobe": "full",
    "towel": "full", "wetsuit": "full", "spacesuit": "full",
    "halloween costume": "full", "dress": "full", "ball gown": "full",
    "backless dress": "full", "sailor dress": "full", "jumpsuit": "full",
    "sweater dress": "full", "slip dress": "full", "bodycon dress": "full",
    "princess dress": "full", "evening gown": "full", "cocktail dress": "full",
    "overalls": "full", "chef uniform": "full", "firefighter uniform": "full",
    "security guard uniform": "full", "delivery uniform": "full", "waiter uniform": "full",
    "receptionist uniform": "full", "postman uniform": "full", "traffic police uniform": "full",
    "hospital gown": "full", "scrubs": "full", "baseball uniform": "full",
    "tennis outfit": "full", "golf outfit": "full", "ski suit": "full",
    "figure skating costume": "full", "riding habit": "full", "fencing uniform": "full",
    "judo uniform": "full", "karate uniform": "full", "taekwondo uniform": "full",
    "ballet tutu": "full", "ballet outfit": "full", "latin dance dress": "full",
    "ballroom dress": "full", "stage costume": "full", "christmas dress": "full",
    "nude": "full", "topless": "full", "naked apron": "full",
    # 袜鞋：腿部 / 足部
    "boots": "legs", "thigh boots": "legs", "knee boots": "legs",
    "combat boots": "legs", "cowboy boots": "legs", "lace-up boots": "legs",
    "high heels": "legs", "ballet flats": "legs", "sandals": "legs",
    "slippers": "legs", "sneakers": "legs", "loafers": "legs",
    "mary janes": "legs", "geta": "legs", "zori": "legs",
    "flip-flops": "legs", "platform shoes": "legs",
    "pantyhose": "legs", "black pantyhose": "legs",
    "white pantyhose": "legs", "thighhighs": "legs", "kneehighs": "legs",
    "ankle socks": "legs", "socks": "legs", "loose socks": "legs",
    "fishnets": "legs", "striped stockings": "legs", "leg warmers": "legs",
    "garter straps": "legs", "zettai ryouiki": "legs", "barefoot": "legs",
    "tabi": "legs",
    # 帽子 / 头部饰物
    "hat": "head", "white hat": "head", "mob cap": "head", "beret": "head",
    "beige beret": "head", "straw hat": "head", "cap": "head",
    "baseball cap": "head", "witch hat": "head", "top hat": "head",
    "hood": "head", "bandana": "head", "headband": "head",
    "tiara": "head", "crown": "head", "flower crown": "head",
    "hair ornament": "head", "hair ribbon": "head", "hairclip": "head",
    "hair scrunchie": "head", "hair stick": "head", "hat ribbon": "head",
    "bow": "head", "eyepatch": "head", "headphones": "head",
    "beanie": "head", "bucket hat": "head", "wide-brimmed hat": "head",
    "military cap": "head", "safety helmet": "head", "helmet": "head",
    "knight helmet": "head", "halo": "head", "laurel wreath": "head",
    "chef hat": "head", "swim cap": "head", "nurse cap": "head",
    "goggles": "head", "phoenix coronet": "head", "hair comb": "head",
    # 上装拆分部件 / 配饰
    "hakama": "bottom", "haori": "top",
    "board shorts": "bottom",
    "frills": "accessory", "frilled sleeves": "accessory",
    "wide sleeves": "accessory", "sash": "accessory", "red sash": "accessory",
    "red ribbon": "accessory", "ribbon": "accessory",
}


MANUAL_TAGS = {
    "subject": [("1girl", ["一个女孩", "女孩", "少女"])],
    "rating": [
        ("safe", ["全年龄", "安全", "一般向"]),
        ("sensitive", ["敏感"]),
        ("nsfw", ["nsfw", "NSFW"]),
        ("explicit", ["显式", "露骨", "限制级", "成人向"]),
    ],
    "appearance": [
        ("bat wings", ["蝙蝠翅膀"]),
        ("hair between eyes", ["头发遮眼", "发丝遮眼"]),
        ("medium hair", ["中长发", "齐肩发"]),
        ("red eyes", ["红眼", "红色眼睛"]),
    ],
    "clothing": [
        ("frilled sleeves", ["荷叶边袖子", "花边袖"]),
        ("frills", ["花边", "荷叶边"]),
        ("hat", ["帽子"]),
        ("hat ribbon", ["帽带", "帽饰"]),
        ("mob cap", ["头巾帽", "女仆头饰"]),
        ("white hat", ["白帽", "白色帽子"]),
        ("wide sleeves", ["宽袖", "大袖子"]),
        ("sash", ["腰带", "束带"]),
        ("red sash", ["红色腰带", "红腰带"]),
        ("red ribbon", ["红色丝带", "红丝带"]),
        ("beige beret", ["米色贝雷帽"]),
        ("black thighhighs", ["黑色过膝袜"]),
    ],
    "pose_action": [
        ("solo", ["单人", "单独"]),
        ("hands up", ["举起双手", "抬手"]),
        ("looking at viewer", ["看向镜头", "看镜头"]),
        ("one eye closed", ["单眼闭着", "闭一只眼"]),
        ("looking back", ["回头", "回头看向"]),
    ],
    "expression": [
        ("open mouth", ["张嘴", "张着嘴巴"]),
        ("upper teeth only", ["只露上牙", "露上齿"]),
        ("smile", ["微笑", "笑容"]),
    ],
    "background": [
        ("indoors", ["室内", "屋内"]),
        ("window", ["窗户", "窗边"]),
    ],
    "lighting_atmosphere": [
        ("light blush", ["浅红晕", "轻红晕", "脸红"]),
        ("light particles", ["光粒子", "光点"]),
        ("sunlight", ["阳光", "日光"]),
        ("moonlight", ["月光"]),
        ("petals", ["花瓣"]),
    ],
    "composition": [("dutch angle", ["荷兰角", "倾斜构图"])],
    "style_quality": [
        ("anime coloring", ["二次元上色", "动漫上色"]),
        ("depth of field", ["景深", "背景虚化"]),
        ("masterpiece", ["大师级", "杰作"]),
        ("high score", ["高分"]),
        ("great score", ["很好评分", "好评分"]),
        ("absurdres", ["超分辨率", "超高画质"]),
    ],
}


# 内容词 → 最低评级 (1=safe, 2=sensitive, 3=nsfw, 4=explicit)。
# 匹配到这些标签时，评级不能低于对应等级，用于自动评级与冲突检测。
CONTENT_LEVELS = {
    # sensitive 底线（出现即至少 sensitive）：内衣/擦边/调情类
    "underwear": 2, "panties": 2, "bra": 2, "bra strap": 2, "cleavage": 2, "towel": 2,
    "underboob": 2, "sideboob": 2, "micro bikini": 2, "string bikini": 2,
    "bodystocking": 2, "transparent clothing": 2, "latex": 2, "straitjacket": 2,
    "blindfold": 2, "thigh strap": 2, "skirt lift": 2, "skirt down": 2,
    "caressing": 2, "french kiss": 2, "licking": 2, "sucking": 2,
    "hair pulling": 2, "flushed": 2, "ecstasy": 2, "love hotel": 2,
    # nsfw 底线：裸体/性行为/性暗示道具/情趣束缚
    "nude": 3, "topless": 3, "naked apron": 3, "lingerie": 3,
    "thong": 3, "handcuffs": 3, "chains": 3, "rope": 3, "nipples": 3,
    "areola": 3, "nipple piercing": 3, "open-crotch panties": 3,
    "tape": 3, "nipple clamps": 3, "chastity belt": 3,
    "masturbation": 3, "fellatio": 3, "deep throat": 3, "cunnilingus": 3,
    "paizuri": 3, "handjob": 3, "fingering": 3, "sex": 3, "anal sex": 3,
    "doggystyle": 3, "cowgirl position": 3, "creampie": 3, "facial": 3,
    "cum swallow": 3, "vibrator": 3, "dildo": 3, "sex toy": 3, "ball gag": 3,
    "bondage": 3, "rope bondage": 3, "wax play": 3, "exhibitionism": 3, "cum": 3,
    "spread legs": 3, "presenting": 3, "pants down": 3,
    "foreplay": 3, "fondling": 3, "spanking": 3, "thrusting": 3, "grinding": 3,
    "69 position": 3, "missionary": 3, "reverse cowgirl": 3, "facesitting": 3,
    "footjob": 3, "thighjob": 3, "squirting": 3,
    "cum in mouth": 3, "cum on chest": 3, "cum on stomach": 3, "cum on clothes": 3,
    "group sex": 3, "enema": 3, "ahegao": 3, "orgasm": 3,
    "spreadeagle": 3, "hogtie": 3, "bound wrists": 3, "bound ankles": 3,
    "rope harness": 3,
    "candle wax": 3, "paddle": 3, "shackles": 3, "leash": 3,
    # explicit 底线：性器官/体液/血腥暴力/极端情节
    "pussy": 4, "labia": 4, "penis": 4, "testicles": 4,
    "pubic hair": 4, "clitoris": 4, "vagina": 4, "anus": 4, "glans": 4, "urethra": 4,
    "double penetration": 4, "bleeding": 4,
    "blood": 4, "gore": 4, "violence": 4, "wound": 4, "bruise": 4,
    "stab wound": 4, "cut": 4, "bite wound": 4, "burn mark": 4,
    "whipping marks": 4, "scar": 4, "corpse": 4, "whip": 4, "whipping": 4,
    "cane": 4,
    "entrails": 4, "dismemberment": 4, "decapitation": 4, "slit throat": 4,
    "strangulation": 4, "hanging": 4, "torture": 4, "sadism": 4, "masochism": 4,
}
RATING_LEVEL = {"safe": 1, "sensitive": 2, "nsfw": 3, "explicit": 4}


def load_zh_to_en_entries():
    src = (ROOT / "src" / "tag_dictionary.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    entries = []
    for node in tree.body:
        if not isinstance(node, ast.Assign):
            continue
        if not any(isinstance(t, ast.Name) and t.id == "ZH_TO_EN" for t in node.targets):
            continue
        for key_node, value_node in zip(node.value.keys, node.value.values):
            zh = ast.literal_eval(key_node)
            en = ast.literal_eval(value_node)
            if isinstance(zh, str) and isinstance(en, str):
                entries.append((zh.strip().lower(), en.strip().lower(), key_node.lineno))
    lines = src.splitlines()
    result = []
    for zh, en, lineno in entries:
        section = None
        for idx in range(lineno - 1, -1, -1):
            m = re.search(r"#\s*──\s*(.+?)\s*──", lines[idx])
            if m:
                section = m.group(1).strip()
                break
        result.append((zh, en, section))
    return result


def load_series_seed():
    path = ROOT / "scripts" / "series_seed.json"
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def load_character_seed():
    path = ROOT / "scripts" / "characters_seed.json"
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def merge_tags(bucket, en, zh_list, aliases=None):
    key = en.lower()
    if key not in bucket:
        bucket[key] = {"en": en, "zh": [], "aliases": []}
    for z in zh_list:
        if z and z not in bucket[key]["zh"]:
            bucket[key]["zh"].append(z)
    for a in aliases or []:
        a = a.lower()
        if a and a not in bucket[key]["aliases"]:
            bucket[key]["aliases"].append(a)
    if en not in bucket[key]["aliases"]:
        bucket[key]["aliases"].append(en.lower())


def main():
    buckets = {dim_id: {} for dim_id, _, _ in DIMENSIONS}

    clothing_cat = {}
    for zh, en, section in load_zh_to_en_entries():
        dim_id = SECTION_TO_DIM.get(section)
        if not dim_id:
            continue
        for part in en.split(","):
            part = part.strip()
            if part:
                merge_tags(buckets[dim_id], part, [zh])
                if dim_id == "clothing":
                    key = part.lower()
                    if key not in clothing_cat:
                        clothing_cat[key] = CLOTHING_SECTION_CATEGORY.get(section, "accessory")

    for dim_id, tags in MANUAL_TAGS.items():
        for item in tags:
            if len(item) == 3:
                en, zh_list, aliases = item
            else:
                en, zh_list = item
                aliases = None
            merge_tags(buckets[dim_id], en, zh_list, aliases)

    for work in load_series_seed():
        series_en = (work.get("en") or "").strip().lower()
        series_cn = (work.get("cn") or "").strip()
        if series_en:
            merge_tags(buckets["series"], series_en, [series_cn] if series_cn else [])

    for ch in load_character_seed():
        en = (ch.get("en") or "").strip().lower()
        if not en:
            continue
        zh_list = [z for z in (ch.get("zh") or []) if z]
        aliases = [a for a in (ch.get("aliases") or []) if a]
        merge_tags(buckets["character"], en, zh_list, aliases)
        if ch.get("series"):
            buckets["character"][en]["series"] = str(ch["series"]).strip().lower()

    dimensions = []
    for order, (dim_id, name, placeholder) in enumerate(DIMENSIONS, start=1):
        tags = []
        for en in sorted(buckets[dim_id]):
            data = buckets[dim_id][en]
            level = CONTENT_LEVELS.get(data["en"].lower())
            tag = {
                "en": data["en"],
                "zh": data["zh"],
                "aliases": data["aliases"],
            }
            if level:
                tag["level"] = level
            if dim_id == "clothing":
                tag["category"] = CLOTHING_OVERRIDES.get(
                    data["en"].lower(), clothing_cat.get(data["en"].lower(), "accessory")
                )
            if dim_id == "character" and data.get("series"):
                tag["series"] = data["series"]
            tags.append(tag)
        dimensions.append({
            "id": dim_id,
            "name": name,
            "placeholder": placeholder,
            "order": order,
            "tags": tags,
        })

    out_path = ROOT / "src" / "tag_library.json"
    out_path.write_text(json.dumps({"dimensions": dimensions}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[OK] {len(dimensions)} 个维度，共 {sum(len(d['tags']) for d in dimensions)} 个标签 -> {out_path}", flush=True)


if __name__ == "__main__":
    main()
