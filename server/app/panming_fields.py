# -*- coding: utf-8 -*-
"""判命层字段层（阿布 2026-10-17）：把判命结果暴露成可判字段，供规则表机器条件读。

用它的原因：判命层 9 条规则（R-728/982 各两次）卡的不是"不会判"，是"原文没给可量化的数"。
本模块按「原文优先、宁缺勿造」实现 7 个字段，并把每一处的量化判据写进字段里（依据字段），
供 Codex 写条件时挂回原文出处。

字段（对应《判命层字段需求表-20261017.md》第一节）：
  1. ys:用神=财|官杀|印|食伤|比劫        （取 derive_yongshen 结果，本模块只做字符串归并）
  2. ys:喜神 / ys:忌神                    （喜用同论：喜神取用神；忌神取蒸馏稿「忌神」）
  3. ys:用神落空=是|否                     （用财被劫 / 用官临绝）
  4. geju:化格=真|假|不化                  （天干五合 + 化神当令 + 日主无根）
  5. geju:两行相战 + wx_balance=相当|偏      （两行对峙；差值阈值见 THRESHOLD_BALANCE）
  6. shensha:闲神=是|否（可带字）            （旺极见财 / 衰极见同类根）
  7. gz:妻星=<地支>|无                     （男财为妻、女官为夫，透干优先）

设计纪律：
  · 一切阈值/判据均在本文件顶部常量区写明，且 signals() 里逐条带「依据」字段；
  · 原文没给数的，一律标「工程阈值·推断」，不冒充古籍口径；
  · 取不到的（如用神未命中规则）→ 该字段给 None/空，条件判 False 并记 PM_MISSING，绝不静默编值。
"""

# ============ 基础表（与 skill.py 同源，独立一份避免循环 import） ============
TEN_GAN = ["甲", "乙", "丙", "丁", "戊", "己", "庚", "辛", "壬", "癸"]
TWELVE_ZHI = ["子", "丑", "寅", "卯", "辰", "巳", "午", "未", "申", "酉", "戌", "亥"]

GAN_WX = {"甲": "木", "乙": "木", "丙": "火", "丁": "火", "戊": "土", "己": "土",
          "庚": "金", "辛": "金", "壬": "水", "癸": "水"}
ZHI_WX = {"子": "水", "丑": "土", "寅": "木", "卯": "木", "辰": "土", "巳": "火",
          "午": "火", "未": "土", "申": "金", "酉": "金", "戌": "土", "亥": "水"}
SHENG = {"木": "火", "火": "土", "土": "金", "金": "水", "水": "木"}   # 我生
KE = {"木": "土", "土": "水", "水": "火", "火": "金", "金": "木"}       # 我克

# 地支藏干（本气/中气/余气）——《渊海子平·论地支藏干》
ZHI_CANG = {
    "子": ("癸",), "丑": ("己", "癸", "辛"), "寅": ("甲", "丙", "戊"), "卯": ("乙",),
    "辰": ("戊", "乙", "癸"), "巳": ("丙", "庚", "戊"), "午": ("丁", "己"),
    "未": ("己", "丁", "乙"), "申": ("庚", "壬", "戊"), "酉": ("辛",),
    "戌": ("戊", "辛", "丁"), "亥": ("壬", "甲"),
}

# 天干五合 → 化神（《渊海子平·论化气》）
GAN_HE_HUA = {("甲", "己"): "土", ("乙", "庚"): "金", ("丙", "辛"): "水",
              ("丁", "壬"): "木", ("戊", "癸"): "火"}

# ============ 阈值（Codex 特别要求：必须写清依据） ============
# ① 两行力量「相当」的量化阈值：两行按八字 8 字本气计，字数差 ≤2 判「相当」，≥3 判「偏」。
#    依据：八字共 8 字（含日主），差 2 字即占全盘 25%，属"一方略多"的常见波动，仍可视作对峙相战；
#    差 ≥3 字（37.5% 以上）一方已成压倒之势，不再是"相当"。※ 古籍只言"力量相当"未给数，此为工程阈值·推断。
THRESHOLD_BALANCE = 2

# ② 「日主无根」判据：四柱地支藏干中无日主五行之「本气」或「中气」，且天干（除日主）无比肩/劫财。
#    依据：《渊海子平·论化格》"化之真者，必得月令旺气、日主无根"；藏干力量本气最重、中气次之、
#    余气最轻（通行分法 5/3/1），故「余气同类」只算微根、不作"有根"论；天干同类（比劫）为明帮，
#    有一个即不算无根。※ 原文只说"无根"未给尺度，此为本模块的量尺（工程口径）。
ROOT_LEVELS = (0, 1)     # 藏干位次：0=本气、1=中气；余气(2) 不算根

# ③ 「闲神」判据：旺极(wang>=9) → 见「日主所克之行」(财) 之字为闲神（破从旺）；
#    衰极(wang<=1) → 见「与日主同类之行」(比劫) 之字为闲神（破从弱）。
#    依据：从格忌"破格之物"；原文例「旺木见土」（木旺见土＝木所克之财）、「衰木见辰未」
#    （辰未藏木，同类微根）。※ 原文只给例、未给定义，此处按两例反推通式（工程口径·推断）。
WANG_JI = 9
WANG_SHOU = 1

PM_MISSING = []      # 判不了/不适用时记一笔（不静默）


# ============ 小工具 ============
def _rel(me, other):
    """日主五行 me 对 other 的十神大类。"""
    if me == other:
        return "比劫"
    if SHENG.get(me) == other:
        return "食伤"
    if KE.get(me) == other:
        return "财"
    if KE.get(other) == me:
        return "官杀"
    if SHENG.get(other) == me:
        return "印"
    return ""


def _shishen(day_gan, other_gan):
    """具体十神（阳见阳/阴见阴＝比肩·偏财·七杀·偏印，异阴阳＝劫财·正财·正官·正印）。"""
    if not day_gan or not other_gan:
        return ""
    me, ot = GAN_WX[day_gan], GAN_WX[other_gan]
    same = (TEN_GAN.index(day_gan) % 2) == (TEN_GAN.index(other_gan) % 2)
    cat = _rel(me, ot)
    if cat == "比劫":
        return "比肩" if same else "劫财"
    if cat == "食伤":
        return "食神" if same else "伤官"
    if cat == "财":
        return "偏财" if same else "正财"
    if cat == "官杀":
        return "七杀" if same else "正官"
    if cat == "印":
        return "偏印" if same else "正印"
    return ""


def _strip_paren(s):
    """去掉括号内容（含全角/半角），避免括注里的"破印/制杀"污染归并。"""
    import re
    s = re.sub(r"[（(][^）)]*[）)]", "", s or "")
    return s.strip()


CAT_WORDS = (
    ("比劫", ("比劫", "比肩", "劫财", "同类", "帮身", "禄刃", "羊刃", "建禄")),
    ("食伤", ("食伤", "食神", "伤官", "泄", "秀气")),
    ("官杀", ("官杀", "正官", "七杀", "七煞", "官星", "杀", "官")),
    ("印",   ("正印", "偏印", "枭印", "枭神", "印星", "印", "化杀")),
    ("财",   ("正财", "偏财", "财星", "妻财", "财")),
)


def norm_cats(text, day_gan):
    """把用神/忌神的自由文本归并成五类（财/官杀/印/食伤/比劫）。纯字符串归并，不做命理判断。
    先剔括号，再认十神词；文本里出现"五行字/天干字"时按与日主的关系换算。可多值。"""
    t = _strip_paren(text)
    if not t:
        return []
    out = []
    for cat, words in CAT_WORDS:
        if any(w in t for w in words) and cat not in out:
            out.append(cat)
    # 五行 / 天干字 → 按关系换算（"丙火（调候＋印）"剔括号后只剩「丙火」）
    me = GAN_WX.get(day_gan, "")
    for ch in t:
        wx = GAN_WX.get(ch) or (ch if ch in ("木", "火", "土", "金", "水") else None)
        if not wx or not me:
            continue
        cat = _rel(me, wx)
        if cat and cat not in out:
            out.append(cat)
    return out


# ============ 各字段计算 ============
def _pillars(bz):
    p = bz.get("pillars", {}) if isinstance(bz, dict) else {}
    return {k: (p.get(k) or None) for k in ("年", "月", "日", "时")}


def _zhi_list(bz):
    return [v[1] for v in _pillars(bz).values() if v and len(v) > 1]


def _wuxing_dist(bz):
    dist = {"木": 0, "火": 0, "土": 0, "金": 0, "水": 0}
    for v in _pillars(bz).values():
        if not v:
            continue
        for ch in v:
            wx = GAN_WX.get(ch) or ZHI_WX.get(ch)
            if wx:
                dist[wx] += 1
    return dist


def _day_master(bz):
    d = _pillars(bz).get("日")
    return (d[0] if d else ""), (d[1] if d and len(d) > 1 else "")


def _cang_of_zhi(zhi):
    return ZHI_CANG.get(zhi, ())


def _has_root(bz, wx, levels=ROOT_LEVELS):
    """命局地支藏干里、指定五行是否落在指定位次（0本气/1中气/2余气）。"""
    hits = []
    for z in _zhi_list(bz):
        for i, g in enumerate(_cang_of_zhi(z)):
            if i in levels and GAN_WX.get(g) == wx:
                hits.append((z, g, i))
    return hits


def _yongshen_fields(bz, ys):
    """字段 1/2/3。ys＝derive_yongshen() 的返回（可能为 None）。"""
    day_gan, _ = _day_master(bz)
    out = {"用神": [], "用神原文": "", "喜神": [], "忌神": [], "忌神原文": "",
           "用神落空": None, "用神落空依据": "", "用神来源": ""}
    if not ys:
        out["用神来源"] = "无：用神规则库未命中（宁缺勿造，不编值）"
        PM_MISSING.append("ys:用神（规则库未命中）")
        return out
    out["用神原文"] = (ys.get("yongshen") or "").strip()
    out["忌神原文"] = (ys.get("jishen") or "").strip()
    out["用神"] = norm_cats(out["用神原文"], day_gan)
    out["忌神"] = norm_cats(out["忌神原文"], day_gan)
    # 喜用同论：蒸馏稿只有「用神/忌神」两项，没有独立喜神字段；古法喜用同论，故喜神取用神值。
    out["喜神"] = list(out["用神"])
    out["用神来源"] = "derive_yongshen（Codex 蒸馏稿·有古籍出处；置信=%s）" % (ys.get("置信") or "?")
    out["用神落空"] = _yongshen_luokong(bz, out["用神"], out)
    return out


def _yongshen_luokong(bz, cats, out):
    """字段 3：用神落空。原文两路：用财被劫 / 用官临绝。"""
    day_gan, _ = _day_master(bz)
    if "财" in cats:
        # 天干只数年/月/时（日干是日主本人，不算比劫）
        bi = sum(1 for n in ("年", "月", "时") for v in [_pillars(bz).get(n)]
                 if v and _shishen(day_gan, v[0]) in ("比肩", "劫财"))
        cai = sum(1 for n in ("年", "月", "时") for v in [_pillars(bz).get(n)]
                  if v and _shishen(day_gan, v[0]) in ("正财", "偏财"))
        for z in _zhi_list(bz):     # 支藏也算（藏干计财）
            for g in _cang_of_zhi(z):
                if _shishen(day_gan, g) in ("正财", "偏财"):
                    cai += 1
        if bi >= 1 and bi > cai:
            out["用神落空依据"] = ("用财被劫：天干透比劫 %d 个、财（干+藏）%d 个，比劫多于财且透干。"
                                "依据《渊海子平·论财》财轻比劫重则财被劫；量尺取"
                                "『比劫数 > 财数 且比劫透干』（同数时财尚有根，不算被劫）。" % (bi, cai))
            return True
        out["用神落空依据"] = ("用财未落空：比劫 %d、财 %d，未构成『比劫多于财且透干』。" % (bi, cai))
        return False
    if "官杀" in cats:
        # 官杀＝克日主之五行；看地支藏干有无本气/中气之根
        guan_wx = [w for w in ("木", "火", "土", "金", "水") if KE.get(w) == GAN_WX[day_gan]]
        gw = guan_wx[0] if guan_wx else ""
        roots = _has_root(bz, gw, levels=(0, 1))
        if not roots:
            out["用神落空依据"] = ("用官临绝：官杀（%s）在四支藏干中无本气/中气之根，视为临绝。"
                                "依据《渊海子平·论官》官星无根则废；量尺取『地支藏干无本气亦无中气』，"
                                "仅有余气者算微根、不判绝（工程口径）。" % gw)
            return True
        out["用神落空依据"] = ("用官未落空：官杀（%s）在地支有根（%s）。" % (gw, roots))
        return False
    PM_MISSING.append("ys:用神落空（用神非财/官杀，原文只给这两路）")
    out["用神落空依据"] = "不适用：原文「用神落空」只讲用财被劫、用官临绝两路。"
    return None


def _huage_field(bz):
    """字段 4：化格真假。合（日干与月干/时干五合）＋化神当令＋日主无根。"""
    p = _pillars(bz)
    day_gan, _ = _day_master(bz)
    res = {"值": "不化", "合": "", "化神": "", "化神当令": None, "日主无根": None,
           "依据": "", "六合位": ""}
    if not day_gan:
        return res
    pair, hua, pos = None, "", ""
    for key, wx in GAN_HE_HUA.items():
        a, b = key
        for other_name in ("月", "时"):
            o = p.get(other_name)
            if not o:
                continue
            if day_gan == a and o[0] == b:
                pair, hua, pos = (a, b), wx, other_name
            elif day_gan == b and o[0] == a:
                pair, hua, pos = (a, b), wx, other_name
    if not pair:
        res["依据"] = "不化：日干与月干/时干不成五合（甲己/乙庚/丙辛/丁壬/戊癸）。"
        return res
    res["合"] = pair[0] + pair[1]
    res["化神"] = hua
    res["六合位"] = "日干合" + pos + "干"
    # 化神当令：月支本气五行 == 化神
    month_zhi = (p.get("月") or [None, None])[1]
    month_wx = ZHI_WX.get(month_zhi, "")
    dl = (month_wx == hua)
    res["化神当令"] = dl
    # 日主无根：地支藏干无本气/中气同类 且 天干（除日主）无比劫
    me_wx = GAN_WX[day_gan]
    roots = _has_root(bz, me_wx, levels=ROOT_LEVELS)
    gan_bang = [n for n in ("年", "月", "时")
                if p.get(n) and _shishen(day_gan, p[n][0]) in ("比肩", "劫财")]
    no_root = (not roots) and (not gan_bang)
    res["日主无根"] = no_root
    if dl and no_root:
        res["值"] = "真"
        res["依据"] = ("真化：日干与%s干成%s合，化神%s当令（月支%s属%s），"
                    "且日主无根（地支藏干无%s本气/中气、天干无比劫）。"
                    "依据《渊海子平·论化格》化之真者必得月令旺气、日主无根。" % (pos, res["合"], hua, month_zhi, month_wx, me_wx))
    else:
        why = []
        if not dl:
            why.append("化神%s不当令（月支%s属%s）" % (hua, month_zhi, month_wx))
        if not no_root:
            why.append("日主有根（藏干%s／天干比劫%s）" % (roots or "无", gan_bang or "无"))
        res["值"] = "假"
        res["依据"] = ("假化：日干与%s干成%s合，但%s。原文要『合神真＋化神当令＋日主无根』三条齐，缺一即假。"
                    % (pos, res["合"], "；".join(why)))
    return res


def _liangxing_field(bz):
    """字段 5：两行相战 + wx_balance。"""
    dist = _wuxing_dist(bz)
    strong = {w: n for w, n in dist.items() if n >= 2}
    res = {"两行相战": False, "两行": [], "力量": strong, "差": None,
           "wx_balance": None, "依据": ""}
    if len(strong) != 2:
        res["依据"] = ("非两行对峙：有力量的五行（≥2字）共 %d 行 %s。"
                    "占多数或只一行，不属于两行相战。" % (len(strong), list(strong)))
        return res
    (a, na), (b, nb) = list(strong.items())
    ke_pair = (KE.get(a) == b) or (KE.get(b) == a)
    res["两行"] = [a, b]
    res["差"] = abs(na - nb)
    if not ke_pair:
        res["依据"] = "两行%s%s相生不相克，不算相战。" % (a, b)
        return res
    res["两行相战"] = True
    res["wx_balance"] = "相当" if res["差"] <= THRESHOLD_BALANCE else "偏"
    res["依据"] = ("两行相战：%s%s（%d:%d）相克对峙；力量差 %d 字，阈值为差 ≤%d 判『相当』、≥%d 判『偏』。"
                "依据：八字 8 字，差 2 字＝25%%属常见波动仍可视对峙；差 ≥3 字（37.5%%）一方压倒，非相当。"
                "※ 古籍只言『力量相当』未给数，属工程阈值·推断。"
                % (a, b, na, nb, res["差"], THRESHOLD_BALANCE, THRESHOLD_BALANCE + 1))
    return res


def _xianshen_field(bz, wang):
    """字段 6：闲神（旺极见财 / 衰极见同类根）。"""
    day_gan, _ = _day_master(bz)
    me = GAN_WX.get(day_gan, "")
    res = {"闲神": False, "字": [], "方向": "", "依据": ""}
    if not me:
        return res
    zhis = _zhi_list(bz)
    if wang >= WANG_JI:
        target = KE.get(me, "")      # 我所克＝财行
        hits = [z for z in zhis if ZHI_WX.get(z) == target]
        hits += [g for z in zhis for g in _cang_of_zhi(z) if GAN_WX.get(g) == target]
        res["方向"] = "旺极"
        res["字"] = sorted(set(hits))
        res["闲神"] = bool(hits)
        res["依据"] = ("旺极（wang=%d≥%d）见%s（日主所克之财行）%s。依据：从旺格忌财破格，"
                    "原文例『旺木见土』即此路。" % (wang, WANG_JI, target, "、".join(res["字"]) or "无"))
        return res
    if wang <= WANG_SHOU:
        hits = [z for z in zhis if ZHI_WX.get(z) == me]
        hits += [g for z in zhis for g in _cang_of_zhi(z) if GAN_WX.get(g) == me]
        res["方向"] = "衰极"
        res["字"] = sorted(set(hits))
        res["闲神"] = bool(hits)
        res["依据"] = ("衰极（wang=%d≤%d）见%s（日主同类之根）%s。依据：从弱格忌同类微根破格，"
                    "原文例『衰木见辰未』（辰未藏木）即此路。" % (wang, WANG_SHOU, me, "、".join(res["字"]) or "无"))
        return res
    res["依据"] = "不适用：闲神只在旺极（wang≥%d）/衰极（wang≤%d）时才有意义，本盘 wang=%d。" % (WANG_JI, WANG_SHOU, wang)
    return res


def _qixing_field(bz, gender):
    """字段 7：妻星（男以财为妻、女以官杀为夫）；返回所落地支。"""
    p = _pillars(bz)
    day_gan, _ = _day_master(bz)
    res = {"妻星": "无", "星": "", "柱": "", "无": True, "依据": ""}
    if not day_gan:
        return res
    if gender == "男":
        prefer = ("正财", "偏财")
        star_desc = "男以财为妻"
    else:
        prefer = ("正官", "七杀")
        star_desc = "女以官杀为夫"
    # ① 天干透出优先（年→月→时 顺序；日干为日主不算）
    for name in ("年", "月", "时"):
        v = p.get(name)
        if v and _shishen(day_gan, v[0]) in prefer:
            res.update({"妻星": v[1], "星": _shishen(day_gan, v[0]), "柱": name + "柱", "无": False,
                        "依据": "%s，%s透%s干，落在%s%s。取『透干优先、藏干次之』，多字取年→月→日→时之先。" %
                                (star_desc, res["星"], name, name, v[1])})
            return res
    # ② 地支藏干（本气优先）
    for lvl in (0, 1, 2):
        for name in ("年", "月", "日", "时"):
            v = p.get(name)
            if not v:
                continue
            for i, g in enumerate(_cang_of_zhi(v[1])):
                if i == lvl and _shishen(day_gan, g) in prefer:
                    res.update({"妻星": v[1], "星": _shishen(day_gan, g), "柱": name + "柱", "无": False,
                                "依据": "%s，%s藏于%s支%s（藏干%s），取『透干优先、藏干次之』。" %
                                        (star_desc, res["星"], name, v[1], g)})
                    return res
    res["依据"] = "%s，但四柱天干不透、地支藏干亦无%s，判『无』（不编值）。" % (star_desc, "/".join(prefer))
    return res


# ============ 第二批字段（2026-10-17 夜，Codex 17:58 裁定后补）============
# 补 8/9/10 三个字段，正好解掉 R-304 / R-1421 / R-1677 三条待字段规则。
#
# 8) wx_chain:顺生=是|否 —— 五行顺生链（R-304「五行相生兮，为孝为忠」）
#    判据（工程口径·推断）：取「可见五行」＝四柱天干＋四支本气（不用藏干，最保守），
#    去重后看是否在相生环（木→火→土→金→水→木）上连成一段不断的弧。
#    ★ 阈值定为 5 行（＝五行俱全且顺生），依据是 300 例实测分布：3 行占 9%、4 行占 52%、5 行占 30%，
#      若只要求 3 行则 92% 命例都判顺生 → 条件恒真、零区分度（跟 R-1436 恒假同一个病）。
#      取 5 行后命中 30%，既守住"顺生有情"的原意（五行流通不缺一行），也保留区分度。
#      ※ 原文只写"五行相生"，未给行数；这是一个常量，改一行可松可紧。
WX_RING = ("木", "火", "土", "金", "水")      # 相生环
WX_CHAIN_MIN = 5

# 9) ys:病神 / ys:药神 ——（R-1421「日支去病神、生药神→夫妻宫得力」）
#    Codex 2026-10-17 19:05 改口径（原 17:58 版作废）：
#      · **药神＝能制病神者**（以"制病"为唯一标准，不再要求属喜用）；
#        原口径「必须属喜用」实测只有 7% 命例有药，根因是「喜神＝用神」这个简化本身有问题——
#        生用神者按定义必≠用神，故九成人被拒、R-1421 变死条件。
#      · 「属喜用」降为**独立标记** ys:药神属喜用，上层要加权再用，不参与"是不是药"的判定。
#      · 病神取「克用神者」为主、无克再取「泄用神者」，并在字段里写明是克还是泄（原文例走泄那一路）；
#      · 取不到的记 PM_MISSING，不静默判假。
_KE_BY = {"财": "比劫", "官杀": "食伤", "印": "财", "食伤": "印", "比劫": "官杀"}   # 克某大类者
_SHENG_BY = {"财": "食伤", "官杀": "财", "印": "官杀", "食伤": "比劫", "比劫": "印"}  # 生某大类者

# 10) gz:生克流向 ——（R-1677「妻星入手之支是否生扶夫家」）
#     Codex 17:58 裁定：只用本气、不加权（5:3:1 已是自定成分，流向再叠权重＝双重主观）。
#     值域：生我（妻星支生我）/我生/克我/我克/比和；另给 gz:妻星本气 便于核对。
LIU_CHONG = {("子", "午"), ("丑", "未"), ("寅", "申"), ("卯", "酉"), ("辰", "戌"), ("巳", "亥")}


def _chong(a, b):
    return (a, b) in LIU_CHONG or (b, a) in LIU_CHONG


def _cat_hits(bz, cat):
    """命局里出现某十神大类的字：[(字, 位置, 是否透干)]。含地支本气与藏干。"""
    day_gan, _ = _day_master(bz)
    me = GAN_WX.get(day_gan, "")
    if not me or not cat:
        return []
    p = _pillars(bz)
    hits = []
    for n in ("年", "月", "时"):
        v = p.get(n)
        if v and _rel(me, GAN_WX.get(v[0], "")) == cat:
            hits.append((v[0], n + "干", True))
    for n in ("年", "月", "日", "时"):
        v = p.get(n)
        if not v or len(v) < 2:
            continue
        for i, g in enumerate(_cang_of_zhi(v[1])):
            if _rel(me, GAN_WX.get(g, "")) == cat:
                hits.append((g, "%s%s" % (n, v[1]), i == 0))
    return hits


def _wx_chain_field(bz):
    """字段 8：五行顺生链。"""
    p = _pillars(bz)
    seen = []
    for v in p.values():
        if not v:
            continue
        for ch in v:
            wx = GAN_WX.get(ch) or ZHI_WX.get(ch)
            if wx and wx not in seen:
                seen.append(wx)
    res = {"顺生": False, "链": [], "五行": seen, "依据": ""}
    if not seen:
        return res
    # 找相生环上的起点：它的"生我者"不在集合里（全五行走满时任意起点都成环）
    best = []
    for start in [w for w in WX_RING if w in seen]:
        seq, cur, guard = [start], start, 0
        while guard < 5:
            nxt = SHENG.get(cur, "")
            if nxt in seen and nxt not in seq:
                seq.append(nxt)
                cur = nxt
            else:
                break
            guard += 1
        if len(seq) > len(best):
            best = seq
    res["链"] = best
    res["顺生"] = len(best) >= WX_CHAIN_MIN and len(best) == len(seen)
    if res["顺生"]:
        res["依据"] = ("五行顺生：可见五行 %s 在相生环上连成一段（%s），共 %d 行、无断点。"
                    "依据原文「五行相生兮，为孝为忠」；量尺取「可见五行（天干＋支本气）连续相生且≥%d 行」，"
                    "原文未给行数，属工程口径·推断。"
                    % ("、".join(seen), "→".join(best), len(best), WX_CHAIN_MIN))
    else:
        res["依据"] = ("非顺生：可见五行 %s，最长相生段 %s（%d 行），未覆盖全部五行或不足 %d 行。"
                    % ("、".join(seen), "→".join(best), len(best), WX_CHAIN_MIN))
    return res


def _bingyao_fields(bz, ys_cats, xi_cats):
    """字段 9：病神 / 药神（以及日支去病、日支生药两个合成判据，供 R-1421 直接写条件）。"""
    day_gan, day_zhi = _day_master(bz)
    res = {"病神": "", "病神关系": "", "病神字": [], "病神支": [], "药神": "",
           "药神属喜用": None, "药神候选": "", "药神候选字": [], "药神字": [],
           "日支": day_zhi, "日支去病": False, "日支生药": False, "依据": ""}
    if not ys_cats:
        PM_MISSING.append("ys:病神/药神（用神未命中，无从谈病药）")
        res["依据"] = "不适用：用神未命中规则库，病药无从谈起（宁缺勿造）。"
        return res
    ys = ys_cats[0]                      # 用神多值时取首个（主用神）
    ke_cat = _KE_BY.get(ys, "")
    # 泄用神者：用神五行所生之五行 → 对应大类
    xie_cat = _rel(GAN_WX.get(day_gan, ""), SHENG.get(_wx_of_cat(day_gan, ys), ""))
    # ① 病：先找"克用神者"，命局无则找"泄用神者"（原文例走泄路）
    for cat, rel in ((ke_cat, "克"), (xie_cat, "泄")):
        hits = _cat_hits(bz, cat) if cat else []
        if hits:
            res.update({"病神": cat, "病神关系": rel,
                        "病神字": ["%s(%s)" % (h[0], h[1]) for h in hits]})
            break
    if not res["病神"]:
        res["依据"] = "病神：用神为%s，命局既无克之者亦无泄之者 → 判无病。" % ys
    # ② 药：能制病神者（Codex 2026-10-17 19:05 裁定，以"制病"为唯一标准）
    #    · 病神为空（无病）→ 无药可言，判空并记缺；
    #    · 药神＝克病神那一大类，且命局里**真出现**该类的字才算有药（不凭空按类判有）；
    #    · 「属喜用」只作独立标记 ys:药神属喜用，不影响"是不是药"。
    #    ★ 口径变更留痕（300 例实测）：原「生用神且属喜用」严格版只有 7% 有药、81% 被拒；
    #      改为「制病」后待重测分布，数字写进当日报告，不在注释里写拍脑袋的数。
    if res["病神"]:
        res["药神候选"] = _KE_BY.get(res["病神"], "") or ""
        if res["药神候选"]:
            hits = _cat_hits(bz, res["药神候选"])
            res["药神候选字"] = ["%s(%s)" % (h[0], h[1]) for h in hits]
            if hits:
                res["药神"] = res["药神候选"]
                res["药神字"] = list(res["药神候选字"])
            else:
                PM_MISSING.append("ys:药神（病神为%s，制之者应为%s，但命局无此类字）"
                                  % (res["病神"], res["药神候选"]))
        res["药神属喜用"] = bool(res["药神"]) and (res["药神"] in (xi_cats or []))
    else:
        PM_MISSING.append("ys:药神（无病则无药）")
    # ③ 合成判据：日支去病（冲病神之支）／日支生药（日支本气生药神）
    if res["病神"]:
        sick_zhi = []
        for h in _cat_hits(bz, res["病神"]):
            pos = h[1] or ""
            if pos.endswith("干"):
                continue
            z = pos[-1]
            if z in ZHI_CANG and z not in sick_zhi:
                sick_zhi.append(z)
        res["病神支"] = sick_zhi
        res["日支去病"] = any(_chong(day_zhi, z) for z in sick_zhi)
    if res["药神"]:
        yao_wx = _wx_of_cat(day_gan, res["药神"])
        res["日支生药"] = bool(SHENG.get(ZHI_WX.get(day_zhi, "")) == yao_wx)
    res["依据"] = ("用神=%s；病神=%s（%s）%s；药神=%s%s；药神候选=%s（属喜用=%s）；日支=%s，去病=%s、生药=%s。"
                "依据：病药论「有病方为贵，无伤不是奇」，病取克用神者（无克取泄，原文例卯木泄癸水走此路），"
                "药取**能制病神者**、属喜用只作独立标记（Codex 2026-10-17 19:05 裁定）。"
                "※「病/药」二字原文未定义，属工程口径·推断。"
                % (ys, res["病神"] or "无", res["病神关系"] or "-",
                   "（%s）" % "、".join(res["病神字"]) if res["病神字"] else "",
                   res["药神"] or "无", "（%s）" % "、".join(res["药神字"]) if res["药神字"] else "",
                   res["药神候选"] or "无", "是" if res["药神属喜用"] else "否",
                   day_zhi or "-", "是" if res["日支去病"] else "否", "是" if res["日支生药"] else "否"))
    return res


def _wx_of_cat(day_gan, cat):
    """某十神大类对应的五行（相对日主）。"""
    me = GAN_WX.get(day_gan, "")
    if not me or not cat:
        return ""
    for w in WX_RING:
        if _rel(me, w) == cat:
            return w
    return ""


def _wx_of_cat_pre(day_gan, cat):
    """生用神者的五行（不是大类）：用神五行在相生环上的前一位。"""
    wx = _wx_of_cat(day_gan, cat)
    if not wx:
        return ""
    for w in WX_RING:
        if SHENG.get(w) == wx:
            return w
    return ""


def _shengke_field(bz, qixing):
    """字段 10：gz:生克流向（妻星所在支本气 → 日主），只用本气不加权。"""
    day_gan, _ = _day_master(bz)
    me = GAN_WX.get(day_gan, "")
    zhi = (qixing or {}).get("妻星") or "无"
    res = {"流向": "", "妻星本气": "", "妻星五行": "", "依据": ""}
    if not me:
        return res
    if zhi in (None, "", "无"):
        PM_MISSING.append("gz:生克流向（妻星判无，无支可看流向）")
        res["依据"] = "不适用：妻星判『无』，无宫位可看生克流向。"
        return res
    ben = _cang_of_zhi(zhi)[0] if _cang_of_zhi(zhi) else ""
    res["妻星本气"] = ben
    w = GAN_WX.get(ben, "") or ZHI_WX.get(zhi, "")
    res["妻星五行"] = w
    if w == me:
        res["流向"] = "比和"
    elif SHENG.get(w) == me:
        res["流向"] = "生我"
    elif SHENG.get(me) == w:
        res["流向"] = "我生"
    elif KE.get(w) == me:
        res["流向"] = "克我"
    elif KE.get(me) == w:
        res["流向"] = "我克"
    res["依据"] = ("妻星落%s支，本气%s（%s），对日主（%s）流向＝%s。"
                "口径：只用本气、不加权（Codex 2026-10-17 17:58 裁定）；藏干加权会与 5:3:1 双重主观。"
                % (zhi, ben, w, me, res["流向"]))
    return res


# ⑤ 「合宜不宜」判据（Codex 2026-10-17 22:19 裁定：不在规则层拼，改由引擎暴露 he_yi 字段）
#    ★ 2026-10-17 23:49 Codex 三条拍板，主判改《滴天髓》四层口径：
#      一、「中平」保留为第四值，不并入宜/不宜（规则条件只用宜/不宜/羁绊，中平不命中——这是诚实）。
#      二、「化神本属喜」的 28 条（原羁绊里化神属喜者）：算宜——原文「合来喜神＝宜」，
#         化神就是"合来的"，它属喜就该是宜，不再要求化成功（命中率从 6% 回升，非放水）。
#      三、「合去」那一路并入主判：主判＝四层结果（合来喜＝宜／合去喜＝不宜／合来忌＝不宜／
#         合去忌＝宜），detail 保留四层明细（哪层判的、为什么）。古书为准，不以简化版为准。
#    「化成功」判据（工程阈值·推断；古籍只说"化之真者必得月令旺气"，未给量化尺度）：
#      月支本气五行 == 化神五行（得令） 或 四支藏干本气属化神五行者 ≥2 支（有强根）→ 判化成功；
#      否则「合而不化」。阈值取 2 支：四支里两支同气已占一半地盘，足够托住化神；
#      仅一支属化神、月令又不助，则化神无凭，按"合而不化"论（工程口径·推断）。
THRESHOLD_HUA_ZHI = 2


def _he_yi_field(bz, xi_cats, ji_cats):
    """字段 11：he_yi:<天干合>=宜|不宜|羁绊（另给中平档，见下方说明）。"""
    p = _pillars(bz)
    day_gan, _ = _day_master(bz)
    me = GAN_WX.get(day_gan, "")
    res = {"_detail": {}, "值": "", "依据": ""}
    if not me:
        PM_MISSING.append("he_yi（日主取不到）")
        res["依据"] = "判不了：日主取不到。"
        return res
    pos = [(n, v[0]) for n, v in p.items() if v and len(v) > 1]
    zhis = _zhi_list(bz)
    yue_zhi = (p.get("月") or "")[1:2]
    yue_ben_wx = ZHI_WX.get(yue_zhi, "")
    xi = list(xi_cats or [])
    ji = list(ji_cats or [])
    for (g1, g2), hua in GAN_HE_HUA.items():
        key = g1 + g2
        hit = [(n, g) for n, g in pos if g in (g1, g2)]
        if len({g for _n, g in hit}) < 2:
            continue
        ben_cnt = 0
        for z in zhis:
            c = _cang_of_zhi(z)
            if c and GAN_WX.get(c[0]) == hua:
                ben_cnt += 1
        hua_ok = (yue_ben_wx == hua) or (ben_cnt >= THRESHOLD_HUA_ZHI)
        cat = _rel(me, hua)
        # 被合住的两个字各自是什么十神（供判「合去喜神／合去忌神」那一路取用）
        bound = [{"位": n, "干": g, "十神": _shishen(day_gan, g),
                  "大类": _rel(me, GAN_WX.get(g, ""))} for n, g in hit]
        lai_xi = cat in xi
        lai_ji = cat in ji
        qu_xi = any(b["大类"] in xi for b in bound)
        qu_ji = any(b["大类"] in ji for b in bound)
        if not hua_ok and lai_xi:
            # Codex 2026-10-17 23:49 拍板二：化神（合来的）属喜就该是宜，不要求化成功（28 条并回）
            val = "宜"
            why = ("合而不化，但化神%s＝%s（十神）属喜神——按「合来喜神＝宜」判宜"
                   "（Codex 2026-10-17 23:49 裁定：合来喜不要求化成功，原羁绊并回）。"
                   % (hua, cat))
            layer = "合来喜（不化并回）"
        elif not hua_ok:
            val = "羁绊"
            why = ("合而不化：%s 本化%s，但月支%s本气非%s、四支本气属%s者仅 %d 支（<阈值 %d），"
                   "且化神%s非喜 → 判羁绊，不入宜/不宜。"
                   % (key, hua, yue_zhi or "?", hua, hua, ben_cnt, THRESHOLD_HUA_ZHI, cat))
            layer = "羁绊（合而不化）"
        elif lai_xi:
            # 层序裁定（阿布 2026-10-18 落地时定，报 Codex 备案）：化神（合来）优先于合去层——
            # 甲己/乙庚两合的化神与被合干之一同五行，合来与合去恒同真，必须定先后；
            # 依 23:49 拍板二「化神就是合来的，它属喜就该是宜」，以化神为准。
            val = "宜"
            why = "合化%s＝%s（十神），%s在喜神（用神）之列 → 宜（合来喜）。" % (hua, cat, cat)
            layer = "合来喜"
        elif lai_ji:
            val = "不宜"
            why = "合化%s＝%s（十神），%s在忌神之列 → 不宜（合来忌）。" % (hua, cat, cat)
            layer = "合来忌"
        elif qu_xi:
            val = "不宜"
            why = ("合去喜神：被合住的字里有喜神（%s），喜被合去 → 不宜（《滴天髓》四层；"
                   "化神非喜非忌，按被合字定）。"
                   % "、".join(b["十神"] for b in bound if b["大类"] in xi))
            layer = "合去喜"
        elif qu_ji:
            val = "宜"
            why = ("合去忌神：被合住的字里有忌神（%s），忌被合去 → 宜（《滴天髓》四层；"
                   "化神非喜非忌，按被合字定）。"
                   % "、".join(b["十神"] for b in bound if b["大类"] in ji))
            layer = "合去忌"
        else:
            val = "中平"
            why = ("合化%s＝%s（十神），%s既不在喜神也不在忌神 → 中平。"
                   "※ Codex 2026-10-17 23:49 拍板：中平保留为第四值，不并入宜/不宜；"
                   "规则条件只用宜/不宜/羁绊，中平不命中（不触发），这是诚实。"
                   % (hua, cat, cat))
            layer = "中平"
        res[key] = val
        # 原文四层（《滴天髓·合局》）：保留在 detail 里备查（Codex 23:49 令：主判改四层、明细留档）
        if not hua_ok:
            y4 = "羁绊"
        elif qu_xi:
            y4 = "不宜（合去喜神）"
        elif lai_xi:
            y4 = "宜（合来喜神）"
        elif qu_ji:
            y4 = "宜（合去忌神）"
        elif lai_ji:
            y4 = "不宜（合来忌神）"
        else:
            y4 = "中平"
        res["_detail"][key] = {
            "值": val, "主判层": layer, "原文四层": y4, "化神": hua, "化神十神": cat,
            "化成立": hua_ok,
            "月支": yue_zhi, "月支本气五行": yue_ben_wx, "化神本气支数": ben_cnt,
            "合来属喜": lai_xi, "合来属忌": lai_ji, "合去含喜": qu_xi, "合去含忌": qu_ji,
            "被合": bound, "涉及日主": any(n == "日" for n, _g in hit), "依据": why,
        }
    if not res["_detail"]:
        PM_MISSING.append("he_yi（四柱天干无五合成对）")
        res["依据"] = "不适用：四柱天干（年/月/日/时）无甲己/乙庚/丙辛/丁壬/戊癸成对。"
        return res
    vals = [res[k] for k in res["_detail"]]
    res["值"] = "|".join("%s=%s" % (k, res[k]) for k in res["_detail"])
    res["依据"] = "；".join(res["_detail"][k]["依据"] for k in res["_detail"]) + \
                 "。喜神取用神（喜用同论）、忌神取蒸馏稿忌神；十神由化神五行对日主五行换算。"
    return res


# ============ 对外入口 ============
def signals(bz, yongshen_info=None, wang=None, gender="男"):
    """产出判命层信号字典。bz＝skill.bazi() 的返回；yongshen_info＝derive_yongshen() 的返回。"""
    if not isinstance(bz, dict):
        return None
    if wang is None:
        wang = bz.get("wang")
    pm = {}
    try:
        pm.update(_yongshen_fields(bz, yongshen_info))
    except Exception as e:
        pm["_err_ys"] = repr(e)
    try:
        pm["化格"] = _huage_field(bz)
    except Exception as e:
        pm["_err_hg"] = repr(e)
    try:
        pm["两行"] = _liangxing_field(bz)
    except Exception as e:
        pm["_err_lx"] = repr(e)
    try:
        pm["闲神"] = _xianshen_field(bz, int(wang) if wang is not None else -1)
    except Exception as e:
        pm["_err_xs"] = repr(e)
    try:
        pm["妻星"] = _qixing_field(bz, gender)
    except Exception as e:
        pm["_err_qx"] = repr(e)
    try:
        pm["病药"] = _bingyao_fields(bz, pm.get("用神") or [], pm.get("喜神") or [])
    except Exception as e:
        pm["_err_by"] = repr(e)
    try:
        pm["顺生"] = _wx_chain_field(bz)
    except Exception as e:
        pm["_err_sc"] = repr(e)
    try:
        pm["流向"] = _shengke_field(bz, pm.get("妻星"))
    except Exception as e:
        pm["_err_lx2"] = repr(e)
    try:
        pm["合宜"] = _he_yi_field(bz, pm.get("喜神") or [], pm.get("忌神") or [])
    except Exception as e:
        pm["_err_hy"] = repr(e)
    pm["wang"] = wang
    return pm


def _tv(v):
    """是/否 文本互认。"""
    s = str(v).strip()
    if s in ("是", "True", "true", "1", "真"):
        return True
    if s in ("否", "False", "false", "0", "假"):
        return False
    return None


def _eq_any(actual, expect_str):
    """actual 可为 str 或 list；expect_str 内半角 | 为多值。"""
    acts = actual if isinstance(actual, (list, tuple, set)) else [actual]
    acts = [str(x) for x in acts if x not in (None, "")]
    for e in str(expect_str).split("|"):
        e = e.strip()
        if e and e in acts:
            return True
    return False


def atom(a, pm):
    """判一个判命层原子条件（不含 ! 与 | 分支，那层交给 _match_cond 的老机器）。"""
    if not pm:
        return False
    a = a.strip()
    neg = False
    if "!=" in a:
        a = a.replace("!=", "=")
        neg = True
    if a.startswith("ys:"):
        body = a[3:]
        key, _, val = (body.partition("=") if "=" in body else (body, "", ""))
        key = key.strip()
        val = val.strip()
        if key == "用神落空":
            r = pm.get("用神落空")
            if r is None:
                return False
            return (not r) if neg else r
        if key in ("病神", "药神", "药神候选"):
            bing = pm.get("病药") or {}
            cur = bing.get(key) or ""
            if not val:
                hit = bool(cur)
            else:
                hit = _eq_any([cur], val)
            return (not hit) if neg else hit
        if key == "药神属喜用":
            cur = bool((pm.get("病药") or {}).get("药神属喜用"))
            tv = _tv(val) if val else True
            hit = (cur == tv)
            return (not hit) if neg else hit
        field = {"用神": "用神", "喜神": "喜神", "忌神": "忌神"}.get(key)
        if not field:
            return False
        if not val:
            return bool(pm.get(field)) if not neg else (not pm.get(field))
        hit = _eq_any(pm.get(field) or [], val)
        return (not hit) if neg else hit
    if a.startswith("geju:化格"):
        _, _, val = a.partition("=")
        cur = (pm.get("化格") or {}).get("值")
        if not val:
            return bool(cur and cur != "不化")
        hit = cur in [x.strip() for x in val.split("|")]
        return (not hit) if neg else hit
    if a.startswith("geju:两行相战"):
        _, _, val = a.partition("=")
        cur = bool((pm.get("两行") or {}).get("两行相战"))
        if not val:
            return (not cur) if neg else cur
        tv = _tv(val)
        return (not cur) if (neg ^ (tv is False)) else cur
    if a.startswith("wx_balance:"):
        val = a.split(":", 1)[1].strip()
        cur = (pm.get("两行") or {}).get("wx_balance")
        hit = bool(cur) and cur in [x.strip() for x in val.split("|")]
        return (not hit) if neg else hit
    if a.startswith("shensha:闲神"):
        _, _, val = a.partition("=")
        xs = pm.get("闲神") or {}
        cur = bool(xs.get("闲神"))
        if not val:
            return (not cur) if neg else cur
        val = val.strip()
        tv = _tv(val)
        if tv is not None:
            hit = (cur == tv)
            return (not hit) if neg else hit
        # 带字：可写干支字（辰），也可写五行（土）——五行按该字的五行比
        if val in ("木", "火", "土", "金", "水"):
            hit = cur and any((GAN_WX.get(ch) or ZHI_WX.get(ch)) == val for ch in (xs.get("字") or []))
        else:
            hit = cur and _eq_any(xs.get("字") or [], val)
        return (not hit) if neg else hit
    if a.startswith("gz:妻星"):
        _, _, val = a.partition("=")
        cur = (pm.get("妻星") or {}).get("妻星") or "无"
        if not val:
            return (cur != "无") if not neg else (cur == "无")
        hit = _eq_any([cur], val)
        return (not hit) if neg else hit
    if a.startswith("gz:生克流向"):
        _, _, val = a.partition("=")
        cur = (pm.get("流向") or {}).get("流向") or ""
        if not val:
            hit = bool(cur)
        else:
            hit = _eq_any([cur], val)
        return (not hit) if neg else hit
    if a.startswith("gz:日支去病") or a.startswith("gz:日支生药"):
        key = "日支去病" if "去病" in a else "日支生药"
        _, _, val = a.partition("=")
        cur = bool((pm.get("病药") or {}).get(key))
        tv = _tv(val) if val else True
        hit = (cur == tv)
        return (not hit) if neg else hit
    if a.startswith("he_yi:"):
        body = a[6:]
        key, _, val = body.partition("=")
        key = key.strip()
        hy = pm.get("合宜") or {}
        det = hy.get("_detail") or {}
        if key in ("", "值"):
            det = hy.get("_detail") or {}
            pool = [str(v.get("值") or "") for v in det.values()]
            pool += [str(hy.get("值") or "")]
            hit = bool(pool) and (not val or any(_eq_any([p], val) or
                                                any(p.endswith("=" + vv.strip())
                                                    for vv in str(val).split("|"))
                                                for p in pool if p))
            return (not hit) if neg else hit
        cur = hy.get(key)
        if cur is None:
            PM_MISSING.append("he_yi:%s（该合未成对，本盘无此合）" % key)
            return False
        if not val:
            hit = True
        else:
            v = cur
            if val.strip() in ("是", "有"):
                hit = v in ("宜", "不宜")
            else:
                hit = _eq_any([v], val)
        return (not hit) if neg else hit
    if a.startswith("wx_chain:"):
        body = a[9:]
        key, _, val = body.partition("=")
        key = key.strip()
        if key != "顺生":
            PM_MISSING.append("wx_chain:%s（未实现）" % key)
            return False
        cur = bool((pm.get("顺生") or {}).get("顺生"))
        tv = _tv(val) if val else True
        hit = (cur == tv)
        return (not hit) if neg else hit
    return False
