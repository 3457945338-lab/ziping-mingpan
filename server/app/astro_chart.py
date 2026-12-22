# -*- coding: utf-8 -*-
"""阿布 · 占星盘层（甲案核心，2026-10-16 13:1x）

目的：给引擎补上 Codex《占星术语口径表》要的那一层「行星度数 → 宫位 → 相位」。
设计原则：**本文件独立成模块，第一版不改 skill.py**（skill.py 共 150KB、
被 2000+ 条既有规则共用，改解析器要先跑全量回归）。等本模块自测稳了，
下一轮再把 `signals()` 接进 skill.py 的 sig，并把 `match_astro()` 挂进 `_match_cond`。

口径来源（唯一）：`T1015-六维分换有出处规则/_产出-占星重蒸/占星术语口径表.md`
以及主窗口 2026-10-16 10:0x 三条裁决：
  · 括号 `( )`：括号里带 `:` / `&` / `|` / `!` 才算分组，其余仍当注释
  · 两颗星 orb 不同时：默认取小的（严格），取大的留备选键
  · 宫位制：整宫制（Whole Sign）

跑法（必须系统 Python 3.12，venv 没 ephem）：
  "C:\\Users\\Administrator\\AppData\\Local\\Programs\\Python\\Python312\\python.exe" astro_chart.py
"""

import math
import re
from datetime import datetime, timedelta

import ephem

# ---------------------------------------------------------------- 基础表

ZODIAC = ["白羊", "金牛", "双子", "巨蟹", "狮子", "处女",
          "天秤", "天蝎", "射手", "摩羯", "水瓶", "双鱼"]

# 行星名 → ephem 类名
PLANETS = [("太阳", "Sun"), ("月亮", "Moon"), ("水星", "Mercury"), ("金星", "Venus"),
           ("火星", "Mars"), ("木星", "Jupiter"), ("土星", "Saturn")]
PLANET_EN = dict(PLANETS)

# 口径表 6.3：元素（里利 line 4150–4154）
ZODIAC_ELEM = {"白羊": "火", "狮子": "火", "射手": "火",
               "金牛": "土", "处女": "土", "摩羯": "土",
               "双子": "风", "天秤": "风", "水瓶": "风",
               "巨蟹": "水", "天蝎": "水", "双鱼": "水"}

# 口径表 6.3：阴阳（里利 line 4160）
ZODIAC_POLARITY = {s: ("阳" if s in ("白羊", "双子", "狮子", "天秤", "射手", "水瓶") else "阴")
                   for s in ZODIAC}

# 口径表 6.4：三形态（里利 line 4174–4186）
ZODIAC_MODE = {}
for _s in ("白羊", "巨蟹", "天秤", "摩羯"):
    ZODIAC_MODE[_s] = "动宫"
for _s in ("金牛", "狮子", "天蝎", "水瓶"):
    ZODIAC_MODE[_s] = "固定宫"
for _s in ("双子", "处女", "射手", "双鱼"):
    ZODIAC_MODE[_s] = "双体宫"

# 口径表 6.7：其他星座分类（里利 CHAP. XVI，单源待核）
ZODIAC_CLASS = {
    "哑宫": ("巨蟹", "天蝎", "双鱼"),
    "多产": ("巨蟹", "天蝎", "双鱼"),
    "贫瘠": ("双子", "狮子", "处女"),
    "人形": ("双子", "处女", "天秤", "水瓶"),
    "兽宫": ("白羊", "金牛", "狮子", "射手", "摩羯"),
    "北方": ("白羊", "金牛", "双子", "巨蟹", "处女"),          # 原文只列 5 个，照录
    "南方": ("天秤", "天蝎", "射手", "摩羯", "水瓶", "双鱼"),
}

# 口径表 6.5：三分性组；主星＝(昼, 夜)
TRIPLICITY = {"火": ("白羊", "狮子", "射手"), "土": ("金牛", "处女", "摩羯"),
              "风": ("双子", "天秤", "水瓶"), "水": ("巨蟹", "天蝎", "双鱼")}
TRIPLICITY_RULER = {  # (昼主, 夜主)
    "火": ("太阳", "木星"), "土": ("金星", "月亮"),
    "风": ("土星", "水星"), "水": ("金星", "火星"),
}

# 口径表 3.1：四状态（degree_only=True 的格子按「第几度」判，见 3.1 分歧第 1 条）
DOMICILE = {"太阳": ("狮子",), "月亮": ("巨蟹",), "水星": ("双子", "处女"),
            "金星": ("金牛", "天秤"), "火星": ("白羊", "天蝎"),
            "木星": ("射手", "双鱼"), "土星": ("摩羯", "水瓶")}
DOMICILE_DAY = {"太阳": "狮子", "月亮": None, "水星": "双子", "金星": "金牛",
                "火星": "白羊", "木星": "射手", "土星": "水瓶"}     # 日庙（Ch XX / 里利）
DOMICILE_NIGHT = {"太阳": None, "月亮": "巨蟹", "水星": "处女", "金星": "天秤",
                  "火星": "天蝎", "木星": "双鱼", "土星": "摩羯"}   # 夜庙
EXALTATION = {"太阳": ("白羊", 19.0), "月亮": ("金牛", 3.0), "水星": ("处女", 15.0),
              "金星": ("双鱼", 27.0), "火星": ("摩羯", 28.0),
              "木星": ("巨蟹", None), "土星": ("天秤", None)}
DETRIMENT = {"太阳": ("水瓶",), "月亮": ("摩羯",), "水星": ("射手", "双鱼"),
             "金星": ("白羊", "天蝎"), "火星": ("天秤", "金牛"),
             "木星": ("双子", "处女"), "土星": ("巨蟹", "狮子")}  # 土星格＝单源待核
FALL = {"太阳": ("天秤", 19.0), "月亮": ("天蝎", 3.0), "水星": ("双鱼", None),
        "金星": ("处女", 27.0), "火星": ("巨蟹", 28.0),
        "木星": ("摩羯", None), "土星": ("白羊", None)}

# 口径表 二/三：宫主星（古典七曜制）
SIGN_RULER = {"白羊": "火星", "金牛": "金星", "双子": "水星", "巨蟹": "月亮", "狮子": "太阳",
              "处女": "水星", "天秤": "金星", "天蝎": "火星", "射手": "木星", "摩羯": "土星",
              "水瓶": "土星", "双鱼": "木星"}

# 口径表 4.2：里利逐行星 orb（托勒密不给 orb）
ORB = {"太阳": 15.0, "月亮": 12.0, "土星": 9.0, "木星": 9.0,
       "火星": 7.0, "金星": 7.0, "水星": 7.0}

# 口径表 4.1：本次只实现五个
ASPECTS = (("合", 0.0), ("六合", 60.0), ("刑", 90.0), ("三合", 120.0), ("冲", 180.0))

# 口径表 6.2：吉凶
BENEFIC = ("木星", "金星", "月亮")
MALEFIC = ("土星", "火星")

# 口径表 6.6：里利天然友／敌（单源待核）
FRIEND = {"土星": ("木星", "太阳", "水星"), "木星": ("水星", "金星", "太阳", "月亮", "土星"),
          "火星": ("金星",), "太阳": ("水星", "金星", "火星", "木星", "月亮"),
          "金星": ("水星", "火星", "木星", "太阳", "月亮"),
          "水星": ("木星", "金星", "土星")}
ENEMY = {"土星": ("火星", "金星"), "木星": ("火星",), "火星": ("土星", "木星", "太阳", "金星", "水星", "月亮"),
         "太阳": ("土星",), "金星": ("土星",), "水星": ("火星", "太阳", "月亮")}

# 口径表 3.2：dignity: 的「行星本性→元素」（**我方推导口径，非古书原句，待六叔/Codex 核**）
# 依据 6.1 寒热干湿映射到元素四分：火＝热干／土＝干寒／风＝热湿／水＝寒湿
PLANET_ELEM = {"太阳": "火", "火星": "火", "木星": "风", "水星": "土",
               "土星": "土", "金星": "水", "月亮": "水"}
ELEM_OPPOSITE = {"火": "水", "水": "火", "土": "风", "风": "土"}

HOUSE_GROUP = {"角宫": (1, 4, 7, 10), "续宫": (2, 5, 8, 11), "弱宫": (3, 6, 9, 12)}

DEFAULT_LATLON = (39.9042, 116.4074)   # 北京

# ---------------------------------------------------------------- 工具函数


def _hour_of(birth):
    """与 skill._hour_of 同口径：空串 / NaN / 非数字＝没填，返回 float 或 None。"""
    h = birth.get("h")
    if h is None or h == "":
        return None
    try:
        h = float(h)
    except (TypeError, ValueError):
        return None
    if h != h:
        return None
    return h % 24.0


def _latlon(birth):
    """出生地经纬度；能拿到 skill 的城市表就走它，拿不到按北京。"""
    loc = birth.get("地点")
    if loc:
        try:
            import skill
            return skill.resolve_location(loc)
        except Exception:
            pass
    return DEFAULT_LATLON


def _dt_local(birth):
    """出生地本地时间（北京时间）。"""
    h = _hour_of(birth)
    if h is None:
        h = 12.0
    mi = int(round((h % 1) * 60))
    hh = int(h)
    d = datetime(birth["y"], birth["m"], birth["d"]) + timedelta(hours=hh, minutes=mi)
    return d


def sign_of(lon):
    return ZODIAC[int(lon // 30) % 12]


def deg_in_sign(lon):
    return lon % 30.0


def lon_of(body_en, dt):
    body = getattr(ephem, body_en)(dt)
    return math.degrees(float(ephem.Ecliptic(body).lon)) % 360.0


def angular_diff(a, b):
    d = abs(a - b) % 360.0
    return min(d, 360.0 - d)


def _asc_lon(y, m, d, h, lat, lon, utc_offset_minutes=480.0):
    """上升点黄经，复用引擎同一套近似算法（与 skill.ascendant 同源）。"""
    obs = ephem.Observer()
    obs.lat, obs.lon = str(lat), str(lon)
    obs.date = datetime(y, m, d, int(h), int(round((h % 1) * 60)) % 60) - timedelta(
        minutes=utc_offset_minutes
    )
    ramc = math.degrees(float(obs.sidereal_time()))
    eps = math.radians(23.4393)
    r, la = math.radians(ramc), math.radians(lat)
    a = math.degrees(math.atan2(-math.cos(r),
                                math.sin(r) * math.cos(eps) + math.tan(la) * math.sin(eps)))
    return a + 360.0 if a < 0 else a


# ---------------------------------------------------------------- 盘体计算


def chart(birth, orb_mode="min", aspect_sign_mode=False):
    """算一整套本命盘。orb_mode: min(默认取小) | max | avg | self(先行星自身)。

    aspect_sign_mode=True 时切托勒密「整星座成相」口径（不分 orb，只比星座距离）——
    属备选开关，默认关。
    """
    lat, lon = _latlon(birth)
    local = _dt_local(birth)
    try:
        import skill as _skill
        utc_offset_minutes = _skill._utc_offset_minutes(birth)
    except Exception:
        utc_offset_minutes = 480.0
    ut = local - timedelta(minutes=utc_offset_minutes)
    y, m, d = birth["y"], birth["m"], birth["d"]
    hh = _hour_of(birth)
    if hh is None:
        hh = 12.0

    # 1) 黄经 / 星座 / 逆行
    lons, signs = {}, {}
    for name, en in PLANETS:
        lons[name] = lon_of(en, ut)
        signs[name] = sign_of(lons[name])
    retro = {}
    for name, en in PLANETS:
        nxt = lon_of(en, ut + timedelta(days=1))
        delta = (nxt - lons[name]) % 360.0
        retro[name] = delta > 180.0

    # 2) 上升 + 整宫制宫位
    asc = _asc_lon(y, m, d, hh, lat, lon, utc_offset_minutes)
    asc_sign = sign_of(asc)
    houses = {name: (ZODIAC.index(signs[name]) - ZODIAC.index(asc_sign)) % 12 + 1
              for name, _ in PLANETS}
    houses["上升"] = 1
    lord = {n: SIGN_RULER[ZODIAC[(ZODIAC.index(asc_sign) + n - 1) % 12]] for n in range(1, 13)}

    # 3) 四状态（度数列按里利「第几度」判）
    dignity_raw = {}
    for name, _ in PLANETS:
        s, dg = signs[name], deg_in_sign(lons[name])
        hits = []
        if s in DOMICILE[name]:
            hits.append("入庙")
        ex = EXALTATION.get(name)
        if ex and s == ex[0]:
            if ex[1] is None or dg >= ex[1]:
                hits.append("擢升")
        if s in DETRIMENT[name]:
            hits.append("落陷")
        fa = FALL.get(name)
        if fa and s == fa[0]:
            if fa[1] is None or dg >= fa[1]:
                hits.append("弱")
        dignity_raw[name] = hits

    # 4) 相位（默认里利 orb，两星冲突取小）
    aspects = []
    names = [n for n, _ in PLANETS]
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            a, b = names[i], names[j]
            diff = angular_diff(lons[a], lons[b])
            if aspect_sign_mode:
                si, sj = ZODIAC.index(signs[a]), ZODIAC.index(signs[b])
                steps = min((si - sj) % 12, (sj - si) % 12)
                if steps not in (0, 2, 3, 4, 6):
                    continue
                for an, ad in ASPECTS:
                    if abs(steps * 30 - ad) < 1e-6:
                        aspects.append({"a": a, "b": b, "aspect": an, "orb_used": 0.0,
                                        "exact_deg": round(diff, 2), "mode": "ptolemy_sign",
                                        "applying": _applying(a, b, ut, en_map=PLANET_EN)})
                        break
                continue
            for an, ad in ASPECTS:
                if orb_mode == "min":
                    orb = min(ORB[a], ORB[b])
                elif orb_mode == "max":
                    orb = max(ORB[a], ORB[b])
                elif orb_mode == "avg":
                    orb = (ORB[a] + ORB[b]) / 2.0
                else:
                    orb = ORB[a]
                if abs(diff - ad) <= orb:
                    aspects.append({"a": a, "b": b, "aspect": an, "orb_used": orb,
                                    "exact_deg": round(diff, 2), "mode": orb_mode,
                                    "applying": _applying(a, b, ut, en_map=PLANET_EN)})
                    break

    # 5) 昼夜生（太阳高度角）
    obs = ephem.Observer()
    obs.lat, obs.lon, obs.date = str(lat), str(lon), ut
    obs.pressure, obs.horizon = 0, "0"
    sun = ephem.Sun()
    sun.compute(obs)
    sect = "昼" if float(sun.alt) > 0 else "夜"

    # 6) 东出／西入（相对太阳黄经）
    orient = {}
    for name, _ in PLANETS:
        if name == "太阳":
            continue
        dd = (lons[name] - lons["太阳"]) % 360.0
        orient[name] = "东" if 0 < dd < 180 else "西"

    # 7) averse：落于与自己本性元素相反的星座（**我方口径，待核**）
    averse = [n for n, _ in PLANETS
              if ZODIAC_ELEM[signs[n]] == ELEM_OPPOSITE[PLANET_ELEM[n]]]

    # 8) dominant：入四角 / 为上升星座主星 / 与日或月成刑冲
    dom = set()
    for n, _ in PLANETS:
        if houses[n] in HOUSE_GROUP["角宫"]:
            dom.add(n)
            continue
        if SIGN_RULER[asc_sign] == n:
            dom.add(n)
            continue
        for a in aspects:
            if n in (a["a"], a["b"]) and a["aspect"] in ("刑", "冲"):
                other = a["b"] if a["a"] == n else a["a"]
                if other in ("太阳", "月亮"):
                    dom.add(n)
                    break

    # 9) 宫主星所落星座（asc_lord_sign）
    asc_lord = SIGN_RULER[asc_sign]
    asc_lord_sign = signs[asc_lord]

    return {
        "ut": ut, "local": local,
        "lons": lons, "signs": signs, "deg": {n: deg_in_sign(lons[n]) for n in names},
        "retro": retro, "asc_lon": asc, "asc": asc_sign,
        "houses": houses, "lord": lord,
        "dignity_raw": dignity_raw, "aspects": aspects,
        "sect": sect, "orient": orient, "averse": tuple(averse),
        "dominant": tuple(sorted(dom)), "asc_lord": asc_lord, "asc_lord_sign": asc_lord_sign,
        "elem": {n: ZODIAC_ELEM[signs[n]] for n in names},
        "polarity": {n: ZODIAC_POLARITY[signs[n]] for n in names},
        "mode": {n: ZODIAC_MODE[signs[n]] for n in names},
    }


def _applying(a, b, ut, en_map, step_days=1.0):
    """入相/出相：隔一天看两星距离变大（出相）还是变小（入相）。"""
    la1, lb1 = lon_of(en_map[a], ut), lon_of(en_map[b], ut)
    la2, lb2 = lon_of(en_map[a], ut + timedelta(days=step_days)), \
        lon_of(en_map[b], ut + timedelta(days=step_days))
    d1 = angular_diff(la1, lb1)
    d2 = angular_diff(la2, lb2)
    return "入相" if d2 < d1 else "出相"


def stations(planet, dt, span_days=120):
    """顺/逆转换点（留）。返回 [(datetime, '顺转逆'|'逆转顺')]。原料给不出「第二留」定义，
    本函数只给全部留点，取第几个由口径定（**待核**）。"""
    en = PLANET_EN[planet]
    out, prev = [], None
    for k in range(-span_days, span_days + 1):
        t = dt + timedelta(days=k)
        d = (lon_of(en, t + timedelta(days=0.5)) - lon_of(en, t - timedelta(days=0.5))) % 360.0
        cur = d > 180.0  # True=逆行
        if prev is not None and cur != prev:
            out.append((t, "顺转逆" if cur else "逆转顺"))
        prev = cur
    return out


# ---------------------------------------------------------------- 信号层


def signals(ch, with_caliber_notes=True):
    """把盘转成引擎可读的扁平信号集（字段名照 Codex 口径表第一节）。"""
    s = {
        "planets": {}, "sign": {}, "house": {}, "lord": {}, "aspect": {}, "phase": {},
        "retro": set(), "retro_station": set(), "sect": ch["sect"],
        "orient": dict(ch["orient"]), "averse": set(ch["averse"]),
        "dominant": set(ch["dominant"]), "triplicity": set(), "triplicity_lord": {},
        "mutual_friend": {}, "dignity": {}, "asc": ch["asc"], "asc_lord_sign": ch["asc_lord_sign"],
        "sign_class": {}, "polarity": dict(ch["polarity"]), "mode": dict(ch["mode"]),
        "element": dict(ch["elem"]), "lord_of_house": dict(ch["lord"]),
    }
    for name, _ in PLANETS:
        s["planets"][name] = set(ch["dignity_raw"][name])          # planet:<星>=入庙|擢升|落陷|弱
        s["sign"][name] = {ch["signs"][name]}
        s["house"][name] = {ch["houses"][name]}
    for a in ch["aspects"]:
        s["aspect"].setdefault((a["a"], a["b"]), set()).add(a["aspect"])
        s["phase"][(a["a"], a["b"])] = {a["applying"]}
    s["retro"] = {n for n, v in ch["retro"].items() if v}
    for n, _ in PLANETS:
        sg = ch["signs"][n]
        el = ZODIAC_ELEM[sg]
        s["triplicity"].add(el)
        day, night = TRIPLICITY_RULER[el]
        s["triplicity_lord"][n] = day if ch["sect"] == "昼" else night
        for cls, members in ZODIAC_CLASS.items():
            if sg in members:
                s["sign_class"].setdefault(n, set()).add(cls)
    for x in PLANETS:
        for y in PLANETS:
            if x[0] == y[0]:
                continue
            s["mutual_friend"][(x[0], y[0])] = (y[0] in FRIEND.get(x[0], ()))
    # dignity: 有力 / 失势（口径表 3.2，后半为**我方归并口径**）
    for name, _ in PLANETS:
        strong = bool({"入庙", "擢升"} & s["planets"][name]) \
            or ch["houses"][name] in HOUSE_GROUP["角宫"]
        weak = bool({"落陷", "弱"} & s["planets"][name]) \
            or name in s["retro"] \
            or ch["houses"][name] in HOUSE_GROUP["弱宫"] \
            or any(a["aspect"] in ("刑", "冲") and name in (a["a"], a["b"])
                   and (a["b"] if a["a"] == name else a["a"]) in MALEFIC
                   for a in ch["aspects"])
        s["dignity"][name] = "有力" if strong and not weak else ("失势" if weak else "中性")
    if with_caliber_notes:
        s["_note"] = ("averse / dignity 后半 / PLANET_ELEM 属我方推导口径，非古书原句；"
                      "reception 与 fixstar 缺料未实现；pair: 为跨盘派生层。")
    return s


# ---------------------------------------------------------------- 条件匹配（待接进 skill._match_cond）

GROUP_RE = re.compile(r"[（(]([^）)]*)[）)]")


def strip_comments(cond):
    """口径表主窗口裁决：括号里带 : & | ! 才算分组（原样保留），其余仍当注释删掉。"""
    def repl(mo):
        inner = mo.group(1)
        return mo.group(0) if any(c in inner for c in (":", "&", "|", "!")) else ""
    return GROUP_RE.sub(repl, cond)


def _orb_ok(a, b, mode="min"):
    if mode == "min":
        return min(ORB[a], ORB[b])
    if mode == "max":
        return max(ORB[a], ORB[b])
    if mode == "avg":
        return (ORB[a] + ORB[b]) / 2.0
    return ORB[a]


ASTRO_PREFIXES = {"planet", "dignity", "dominant", "house", "lord", "asc", "asc_lord_sign",
                  "aspect", "sign", "averse", "retro", "retro_station", "sect", "triplicity",
                  "orient", "phase", "mutual_friend", "fixstar", "reception", "pair",
                  "prorogation"}


def eval_astro(cond, ch, sig, orb_mode="min"):
    """只吃占星前缀；返回 True/False/None。

    None ＝「本串不该由我判」，交回 skill._match_cond 老逻辑。三种情况返回 None：
      ① 整串不含任何占星前缀；
      ② 串里混了非占星前缀（如 elem:/ss_has:/shensha:）—— 混串一律不接，避免老条件被误判；
      ③ 解析异常。
    这样接入是**纯增量**：老规则的判定结果一个都不会变。
    """
    if not cond or not cond.strip():
        return False
    raw = strip_comments(cond).strip()
    if not raw:
        return False
    if not re.search(r"[a-z_]+:", raw):
        return None
    used = set(re.findall(r"([a-z_]+):", raw))
    if not used or not used <= ASTRO_PREFIXES:
        return None
    text = raw.replace(" ", "").replace("｜", "|")

    def val_ok(actual, want):
        want = want.strip()
        if not want:
            return True
        if "|" in want:
            return any(val_ok(actual, w) for w in want.split("|"))
        if "=" in want:
            k, v = want.split("=", 1)
            return val_ok(actual.get(k, set()), v) if isinstance(actual, dict) else False
        return want in actual if isinstance(actual, (set, tuple, list, dict)) else actual == want

    def atom(a):
        if a.startswith("planet:"):
            k, v = a[7:].split("=", 1) if "=" in a[7:] else (a[7:], "")
            return val_ok(sig["planets"].get(k, set()), v)
        if a.startswith("dignity:"):
            k, v = a[8:].split("=", 1)
            return sig["dignity"].get(k) == v
        if a.startswith("dominant:"):
            return sig["dominant"] >= set(a[9:].split("|"))
        if a.startswith("house:"):
            k, v = a[6:].split("=", 1)
            return val_ok(sig["house"].get(k, set()), v)
        if a.startswith("lord:"):
            k, v = a[5:].split("=", 1)
            return sig["lord_of_house"].get(int(k)) in v.split("|")
        if a.startswith("asc_lord_sign:"):
            return sig["asc_lord_sign"] in a[14:].split("|")
        if a.startswith("asc:"):
            return sig["asc"] in a[4:].split("|")
        if a.startswith("aspect:"):
            body = a[7:]
            if "=" in body:
                pair, want = body.split("=", 1)
            else:
                pair, want = body, ""
            x, y = pair[:2] if len(pair) >= 2 else (pair, "")
            got = sig["aspect"].get((x, y), sig["aspect"].get((y, x), set()))
            return val_ok(got, want)
        if a.startswith("phase:"):
            body = a[6:]
            pair, want = body.split("=", 1) if "=" in body else (body, "")
            x, y = pair[:2]
            got = sig["phase"].get((x, y), sig["phase"].get((y, x), set()))
            return val_ok(got, want)
        if a.startswith("sign:"):
            k, v = a[5:].split("=", 1)
            return val_ok(sig["sign"].get(k, set()), v)
        if a.startswith("averse:"):
            return a[7:] in sig["averse"]
        if a.startswith("retro_station:"):
            return a[14:] in sig["retro_station"]
        if a.startswith("retro:"):
            return a[6:] in sig["retro"]
        if a.startswith("sect:"):
            return sig["sect"] == a[5:].lstrip(":")
        if a.startswith("triplicity:"):
            want = set(a[11:].split("|"))
            return want <= sig["triplicity"] or bool(want & sig["triplicity"])
        if a.startswith("orient:"):
            k, v = a[7:].split("=", 1)
            return sig["orient"].get(k) in v.split("|")
        if a.startswith("mutual_friend:"):
            body = a[14:].split("=")[0]
            pair = re.split(r"vs|VS", body)
            if len(pair) != 2:
                return False
            x, y = pair[0], pair[1]
            want = "是" if "=" not in a else a.split("=", 1)[1]
            got = sig["mutual_friend"].get((x, y), False)
            return got if want in ("是", "") else not got
        if a.startswith(("reception:", "fixstar:", "pair:", "prorogation:")):
            # 缺料 / 跨盘派生层 / 推运数据未采集：一律判假。
            # 口径表 §7/§9/§10 已逐条明标缺什么 —— 属「明标不可实现」，不是静默判假。
            return False
        return False

    # —— 解析：() > ! > & > | ——
    def top_split(expr, ops):
        depth, parts, last = 0, [], 0
        i = 0
        while i < len(expr):
            c = expr[i]
            if c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
            elif depth == 0 and c in ops:
                parts.append(expr[last:i])
                parts.append(c)
                last = i + 1
            i += 1
        parts.append(expr[last:])
        return parts

    def ev(expr):
        expr = expr.strip()
        while expr.startswith("(") and expr.endswith(")") and _balanced_inner(expr):
            expr = expr[1:-1].strip()
        parts = top_split(expr, "|")
        if len(parts) > 1:
            return any(ev(p) for p in parts if p != "|")
        parts = top_split(expr, "&")
        if len(parts) > 1:
            return all(ev(p) for p in parts if p != "&")
        if expr.startswith("!"):
            return not ev(expr[1:])
        return atom(expr)

    return ev(text)


def _balanced_inner(expr):
    depth = 0
    for i, c in enumerate(expr):
        if c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return i == len(expr) - 1
    return False


# ---------------------------------------------------------------- 自测


def _selftest():
    PASS, FAIL = [], []

    def ck(name, got, want):
        (PASS if got == want else FAIL).append(
            name if got == want else "%s → 得到 %r，应为 %r" % (name, got, want))

    b1 = {"y": 2000, "m": 6, "d": 15, "h": 14.5, "地点": "北京"}
    ch1 = chart(b1)
    # 与 _abu_astro_probe.py 已核过的结果对齐
    ck("命例A 上升星座", ch1["asc"], "白羊")
    ck("命例A 太阳落座", ch1["signs"]["太阳"], "双子")
    ck("命例A 月亮落座", ch1["signs"]["月亮"], "射手")
    ck("命例A 金星落座", ch1["signs"]["金星"], "双子")
    ck("命例A 火星落座", ch1["signs"]["火星"], "双子")
    ck("命例A 四状态(太阳双子)=无", ch1["dignity_raw"]["太阳"], [])
    ck("命例A 宫数范围", all(1 <= v <= 12 for k, v in ch1["houses"].items() if k != "上升"), True)

    b2 = {"y": 1988, "m": 11, "d": 3, "h": 6 + 10 / 60, "地点": "北京"}
    ch2 = chart(b2)
    ck("命例B 月亮落座（时区修正后）=狮子", ch2["signs"]["月亮"], "狮子")
    ck("命例B 太阳落座=天蝎", ch2["signs"]["太阳"], "天蝎")
    ck("命例B 金星落座=天秤", ch2["signs"]["金星"], "天秤")
    ck("命例B 火星落座=白羊", ch2["signs"]["火星"], "白羊")
    ck("命例B 火星在白羊=入庙", "入庙" in ch2["dignity_raw"]["火星"], True)

    # 2000-05 木星土星都在金牛（真实星象，已知事实）
    b3 = {"y": 2000, "m": 5, "d": 15, "h": 12.0, "地点": "北京"}
    ch3 = chart(b3)
    ck("2000-05 土星在金牛", ch3["signs"]["土星"], "金牛")
    ck("2000-05 木星在金牛", ch3["signs"]["木星"], "金牛")
    ck("2000-05 木土合相命中", any(a["aspect"] == "合" and {a["a"], a["b"]} == {"木星", "土星"}
                                   for a in ch3["aspects"]), True)

    # 表格完整性
    ck("四状态表 7 行星齐", len(DOMICILE), 7)
    ck("orb 表与口径表一致", (ORB["太阳"], ORB["月亮"], ORB["土星"], ORB["木星"], ORB["火星"], ORB["金星"], ORB["水星"]),
       (15.0, 12.0, 9.0, 9.0, 7.0, 7.0, 7.0))
    ck("三分性组 4 组齐", len(TRIPLICITY), 4)
    ck("角宫=1,4,7,10", HOUSE_GROUP["角宫"], (1, 4, 7, 10))

    # 括号口径
    ck("括号=注释(无冒号)被剥掉", strip_comments("火（相刑）"), "火")
    ck("括号=分组(含冒号)保留", strip_comments("(planet:火星=入庙|dignity:火星=有力)"),
       "(planet:火星=入庙|dignity:火星=有力)")
    ck("括号=分组(含&)保留", strip_comments("(aspect:火星金星=三合&sign:火星=白羊)"),
       "(aspect:火星金星=三合&sign:火星=白羊)")

    # 条件匹配
    s2 = signals(ch2)
    ck("planet:火星=入庙", eval_astro("planet:火星=入庙", ch2, s2), True)
    ck("house:火星=1|4|7|10（命例B 火1宫）", eval_astro("house:火星=1|4|7|10", ch2, s2),
       ch2["houses"]["火星"] in (1, 4, 7, 10))
    ck("!planet:火星=弱", eval_astro("!planet:火星=弱", ch2, s2), True)
    ck("括号分组+否定", eval_astro("(planet:火星=入庙&!retro:火星)", ch2, s2), True)
    ck("缺料字段 reception 判假不报错", eval_astro("reception:火星金星", ch2, s2), False)
    ck("非占星串交回原引擎(None)", eval_astro("ss_has:正财", ch2, s2), None)

    print("=" * 64)
    print("astro_chart 自测  PASS %d / FAIL %d" % (len(PASS), len(FAIL)))
    for f in FAIL:
        print("  FAIL:", f)
    return not FAIL


if __name__ == "__main__":
    if _selftest():
        print("\n--- 命例B 盘面（1988-11-03 06:10 北京）---")
        ch = chart({"y": 1988, "m": 11, "d": 3, "h": 6 + 10 / 60, "地点": "北京"})
        print("上升 %.2f° %s | %s生盘" % (ch["asc_lon"], ch["asc"], ch["sect"]))
        for n, _ in PLANETS:
            print("  %-3s %7.2f° %-3s 宫%2d  四状态=%-6s 逆行=%s %s"
                  % (n, ch["lons"][n], ch["signs"][n], ch["houses"][n],
                     "/".join(ch["dignity_raw"][n]) or "—", ch["retro"][n],
                     ch["orient"].get(n, "-")))
        print("  主导星:", "、".join(ch["dominant"]), "| 忌讳(averse):",
              "、".join(ch["averse"]) or "—")
        print("  相位:")
        for a in ch["aspects"]:
            print("    %s-%s %s 实测%.2f° orb%s(%s) %s"
                  % (a["a"], a["b"], a["aspect"], a["exact_deg"], a["orb_used"],
                     a["mode"], a["applying"]))
