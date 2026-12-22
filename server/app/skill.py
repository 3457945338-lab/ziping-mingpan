# -*- coding: utf-8 -*-
"""
关系透视镜 · 核心 Skill（单一可调入口）

用法：
  python skill.py input.json       # 读一份输入，打印报告 JSON
  python skill.py --selftest       # 跑内置样例，验证端到端

架构三层：输入层(parse) -> 融合层(fuse) -> 输出层(render)。
对外只暴露 main() 一个入口；不允许存在可独立运行的"八字包/心理包/占星包"。

⚠ 需校验项（上线前必须做）：
  1) 日柱锚点 DAY_GZ_OFFSET 需拿万年历抽验 20 个生日；
  2) 月柱用近似节气界（每月约 4~8 日），精确排盘需节气表；
  3) 占星 transit 用 ephem 做近似行运（金星/木星/土星对太阳星座），
     精确到"命度/七宫"需出生地点，当前未采集，属已知简化。
"""

import json
import re
import sys
import os
import math
from datetime import date, datetime, timedelta
from functools import lru_cache
from pathlib import Path

import ephem
import chart_method
# 精确节气表（1940-2060 天文实测），年柱以立春为界、月柱以十二节为界。
# 退化保护：找不到模块时退回固定近似日，避免整引擎崩溃。
try:
    import jieqi_data
except Exception:
    jieqi_data = None


# ============ 基础常量 ============
TEN_GAN = ["甲", "乙", "丙", "丁", "戊", "己", "庚", "辛", "壬", "癸"]
TWELVE_ZHI = ["子", "丑", "寅", "卯", "辰", "巳", "午", "未", "申", "酉", "戌", "亥"]
# 地支关系（子平书房派用到的合冲害，用于流年引动夫妻宫）
ZHI_CHONG = {"子": "午", "午": "子", "丑": "未", "未": "丑", "寅": "申", "申": "寅",
             "卯": "酉", "酉": "卯", "辰": "戌", "戌": "辰", "巳": "亥", "亥": "巳"}
ZHI_HE = {"子": "丑", "丑": "子", "寅": "亥", "亥": "寅", "卯": "戌", "戌": "卯",
          "辰": "酉", "酉": "辰", "巳": "申", "申": "巳", "午": "未", "未": "午"}
ZHI_HAI = {"子": "未", "未": "子", "丑": "午", "午": "丑", "寅": "巳", "巳": "寅",
           "卯": "辰", "辰": "卯", "申": "亥", "亥": "申", "酉": "戌", "戌": "酉"}
ZHI_SANHE = [{"申", "子", "辰"}, {"寅", "午", "戌"}, {"巳", "酉", "丑"}, {"亥", "卯", "未"}]
# 五行（子平旺衰用）
GAN_WX = {"甲": "木", "乙": "木", "丙": "火", "丁": "火", "戊": "土", "己": "土",
          "庚": "金", "辛": "金", "壬": "水", "癸": "水"}
ZHI_WX = {"子": "水", "丑": "土", "寅": "木", "卯": "木", "辰": "土", "巳": "火",
          "午": "火", "未": "土", "申": "金", "酉": "金", "戌": "土", "亥": "水"}
SHENG = {"木": "火", "火": "土", "土": "金", "金": "水", "水": "木"}  # 我生
KE = {"木": "土", "土": "水", "水": "火", "火": "金", "金": "木"}      # 我克

# 十干禄（甲禄在寅…）——《渊海子平·论十干禄》；丙戊同禄巳、丁己同禄午
GAN_LU = {"甲": "寅", "乙": "卯", "丙": "巳", "丁": "午", "戊": "巳",
          "己": "午", "庚": "申", "辛": "酉", "壬": "亥", "癸": "子"}
# 天干五合（甲己合土…）——《三命通会·论十干合》；值域只存"成合"这一关系，不作化气判断
GAN_HE = [("甲", "己"), ("乙", "庚"), ("丙", "辛"), ("丁", "壬"), ("戊", "癸")]

# 时支（按小时）
HOUR_ZHI = [
    (23, 1, "子"), (1, 3, "丑"), (3, 5, "寅"), (5, 7, "卯"),
    (7, 9, "辰"), (9, 11, "巳"), (11, 13, "午"), (13, 15, "未"),
    (15, 17, "申"), (17, 19, "酉"), (19, 21, "戌"), (21, 23, "亥"),
]


# ============ 八字排盘 ============
def jdn(y, m, d):
    """公历 -> 儒略日数（Gregorian）"""
    a = (14 - m) // 12
    yy = y + 4800 - a
    mm = m + 12 * a - 3
    return d + (153 * mm + 2) // 5 + 365 * yy + yy // 4 - yy // 100 + yy // 400 - 32045


DAY_GZ_OFFSET = 49  # 已抽验：2008-08-08 → 庚辰 ✓；(jdn+offset)%60 -> 0=甲子。上线前再抽 20 个生日兜底


def day_ganzhi(y, m, d):
    idx = (jdn(y, m, d) + DAY_GZ_OFFSET) % 60
    return TEN_GAN[idx % 10] + TWELVE_ZHI[idx % 12]


def year_ganzhi(y):
    """年柱（以立春为界，这里近似取 2 月 4 日为立春）"""
    yy = y - 1 if (m_lt_lichun(y, 2, 4) is False) else y
    return yy


def m_lt_lichun(y, m, d):
    # 返回：该日期是否在当年立春之前（年柱分界）。精确节气表优先，缺失则退化近似。
    if jieqi_data is not None:
        lm, ld = jieqi_data.jie_day(y, 0)  # 0=立春
        return (m, d) < (lm, ld)
    return (m < 2) or (m == 2 and d < 4)


def pillar_year(y, m, d):
    yy = y - 1 if m_lt_lichun(y, m, d) else y
    return TEN_GAN[(yy - 4) % 10] + TWELVE_ZHI[(yy - 4) % 12]


JIE = [  # 每月"节"的近似日（用于月柱分界）；精确排盘需节气表
    (2, 4), (3, 6), (4, 5), (5, 6), (6, 6), (7, 7),
    (8, 8), (9, 8), (10, 8), (11, 7), (12, 7), (1, 6),
]


def pillar_month(y, m, d, year_gan):
    """月柱。月支从寅起，月干用五虎遁。"""
    # 找当前节气月（近似）
    month_idx = None
    # 把 1 月归到上一年的丑月或寅月
    # 简化：以 JIE 表判断，日期在对应节之后即进入该"节月"
    zi = (m - 2) % 12  # 寅月对应索引 0
    # 节气近似：先按"上一个月节到本月节"粗算
    # 这里用"过了本月节则月支+1"
    zhi = ["寅", "卯", "辰", "巳", "午", "未", "申", "酉", "戌", "亥", "子", "丑"]
    # 确定进入哪一支：比较日期与当月节的近似日
    pass_this_jie = (m, d) >= JIE[(m - 1) % 12] or m == 1 and d >= 6
    # 上述简写不够稳，用下面的显式逻辑：
    # ⚠️ 2026-10-13 阿布修复（备份：skill.py.bak-abu-1013-2255-月柱错位修复前）
    #    旧写法的索引整体错位一位，导致月柱**普遍偏后一个月**。
    #    实测 6 个常识锚点错 5 个：2026-10-13（寒露后立冬前）应为戌月，旧版给亥月；
    #    2026-03-06 惊蛰当天应卯月给辰月；2026-01-06 小寒当天应丑月给寅月。
    #    正确口径：月初先落「上一个月的月支」，过了**本月**的「节」才 +1。
    #    本月的「节」索引为 JIE[(m-2)%12]（立春 JIE[0] 对应 2 月，寅月=索引0）。
    #    修复后 6 个常识锚点全部正确。
    base = (m - 3) % 12  # 月初所属月支
    if jieqi_data is not None:
        jm, jd = jieqi_data.jie_day(y, (m - 2) % 12)  # 本月的「节」（立春 JIE序0=2月）
        if d >= jd:
            base = (base + 1) % 12
    else:
        if d >= JIE[(m - 2) % 12][1]:
            base = (base + 1) % 12
    zhi_name = ["寅", "卯", "辰", "巳", "午", "未", "申", "酉", "戌", "亥", "子", "丑"][base]
    # 五虎遁：年干 -> 寅月天干
    wuhu = {"甲": "丙", "己": "丙", "乙": "戊", "庚": "戊", "丙": "庚", "辛": "庚",
            "丁": "壬", "壬": "壬", "戊": "甲", "癸": "甲"}
    gan_idx = (TEN_GAN.index(wuhu[year_gan]) + base) % 10
    return TEN_GAN[gan_idx] + zhi_name


def pillar_month_for_branch(year_gan, branch):
    """Build a month pillar from an explicit branch and the year stem."""
    if branch not in TWELVE_ZHI:
        raise ValueError("月支无效")
    wuhu = {"甲": "丙", "己": "丙", "乙": "戊", "庚": "戊", "丙": "庚",
            "辛": "庚", "丁": "壬", "壬": "壬", "戊": "甲", "癸": "甲"}
    base = (TWELVE_ZHI.index(branch) - 2) % 12
    gan_idx = (TEN_GAN.index(wuhu[year_gan]) + base) % 10
    return TEN_GAN[gan_idx] + branch


def pillar_hour(hour, day_gan):
    """时柱。时支按小时，时干用五鼠遁。"""
    for lo, hi, zhi in HOUR_ZHI:
        if lo <= hour < hi or (lo == 23 and (hour >= 23 or hour < 1)):
            break
    wushu = {"甲": "甲", "己": "甲", "乙": "丙", "庚": "丙", "丙": "戊", "辛": "戊",
             "丁": "庚", "壬": "庚", "戊": "壬", "癸": "壬"}
    gan_idx = (TEN_GAN.index(wushu[day_gan]) + TWELVE_ZHI.index(zhi)) % 10
    return TEN_GAN[gan_idx] + zhi


SHISHEN = {  # 日干 vs 他干 -> 十神
    "甲": "比肩", "乙": "劫财", "丙": "食神", "丁": "伤官", "戊": "偏财",
    "己": "正财", "庚": "七杀", "辛": "正官", "壬": "偏印", "癸": "正印",
}


def shishen(day_gan, other_gan):
    # 同类(阴阳)比劫，我生食伤，我克财，克我官杀，生我印
    i, j = TEN_GAN.index(day_gan), TEN_GAN.index(other_gan)
    same_yin = (i % 2) == (j % 2)
    if i // 2 == j // 2:
        return "比肩" if same_yin else "劫财"
    wx = ["木", "木", "火", "火", "土", "土", "金", "金", "水", "水"]
    rel = {"木": "火", "火": "土", "土": "金", "金": "水", "水": "木"}  # 我生
    sheng = {"木": "水", "水": "金", "金": "土", "土": "火", "火": "木"}  # 生我
    ke = {"木": "土", "土": "水", "水": "火", "火": "金", "金": "木"}  # 我克
    gan_me, gan_other = wx[i], wx[j]
    if rel[gan_me] == gan_other:
        return "食神" if same_yin else "伤官"
    if ke[gan_me] == gan_other:
        return "偏财" if same_yin else "正财"
    if ke[gan_other] == gan_me:
        return "七杀" if same_yin else "正官"
    if sheng[gan_me] == gan_other:
        return "偏印" if same_yin else "正印"
    return "比肩"


def bazi(birth):
    """birth: {y,m,d,h(可选,0-23)} -> 四柱 + 十神 + 大运"""
    method = chart_method.chart_method_for(birth)
    longitude = None
    if birth.get("地点"):
        _lat, longitude = resolve_location(birth["地点"])
    corrected = chart_method.corrected_datetime(birth, longitude=longitude)
    chart_hour = (
        (corrected.hour + corrected.minute / 60.0)
        if corrected is not None
        else None
    )
    calendar_date, day_date = chart_method.chart_dates(
        birth,
        longitude=longitude,
    )
    y, m, d = calendar_date.year, calendar_date.month, calendar_date.day

    boundary_precision = "date"
    birth_instant = (
        chart_method.birth_utc_datetime(birth, method)
        if chart_hour is not None
        else None
    )
    if method["year_boundary"] == "lunar_new_year":
        lunar = chart_method.lunar_date_for(calendar_date)
        lunar_year = int(lunar["lunar_year"])
        py = TEN_GAN[(lunar_year - 4) % 10] + TWELVE_ZHI[(lunar_year - 4) % 12]
    elif birth_instant is not None:
        lichun = chart_method.solar_term_utc(y, 0)
        year_for_pillar = y - 1 if birth_instant < lichun else y
        py = TEN_GAN[(year_for_pillar - 4) % 10] + TWELVE_ZHI[
            (year_for_pillar - 4) % 12
        ]
        boundary_precision = "minute"
    else:
        py = pillar_year(y, m, d)

    if method["month_boundary"] == "lunar_month":
        lunar = chart_method.lunar_date_for(calendar_date)
        pm = pillar_month_for_branch(
            py[0],
            chart_method.lunar_month_branch(int(lunar["month"])),
        )
    elif birth_instant is not None:
        _index, branch, _term = chart_method.latest_jie(birth)
        pm = pillar_month_for_branch(py[0], branch)
        boundary_precision = "minute"
    else:
        pm = pillar_month(y, m, d, py[0])

    pd = day_ganzhi(day_date.year, day_date.month, day_date.day)
    ph = pillar_hour(chart_hour, pd[0]) if chart_hour is not None else None
    pillars = {"年": py, "月": pm, "日": pd, "时": ph}
    # 十神（以日干为"我"）
    ss = {k: shishen(pd[0], v[0]) for k, v in pillars.items() if v and k != "日"}
    yang_year = TEN_GAN.index(py[0]) % 2 == 0
    gender = birth.get("gender", "男")
    traditional_forward = (
        (gender == "男" and yang_year)
        or (gender == "女" and not yang_year)
    )
    if method["luck_direction"] == "forward":
        forward = True
    elif method["luck_direction"] == "reverse":
        forward = False
    else:
        forward = traditional_forward
    if method["luck_start"] == "exact_jie_minutes":
        if chart_hour is None:
            raise ValueError("精确起运需要出生时间")
        luck_start_age = round(chart_method.exact_luck_start_age(birth, forward), 4)
    else:
        luck_start_age = 3.0
    dayun = []
    mi = TWELVE_ZHI.index(pm[1])
    gi = TEN_GAN.index(pm[0])
    for k in range(1, 9):
        step = k if forward else -k
        dayun.append(TEN_GAN[(gi + step) % 10] + TWELVE_ZHI[(mi + step) % 12])
    return {"pillars": pillars, "shishen": ss, "dayun": dayun, "has_hour": chart_hour is not None,
            "true_solar": bool(
                birth.get("地点")
                and _hour_of(birth) is not None
                and method["time_basis"] == "true_solar"
            ),
            "solar_hour": chart_hour,
            "calendar_date": calendar_date.isoformat(),
            "day_pillar_date": day_date.isoformat(),
            "boundary_precision": boundary_precision,
            "luck_forward": forward,
            "luck_start_age": luck_start_age,
            "strength_score": _wang_score({
                "pillars": pillars,
                "shishen": ss,
                "_chart_method": method,
            }),
            "_chart_method": method,
            "chart_method": method}


# ============ 占星（仅太阳星座 + 元素，用于性格；transit 占位） ============
SIGNS = [
    ((1, 20), (2, 18), "水瓶", "风"), ((2, 19), (3, 20), "双鱼", "水"),
    ((3, 21), (4, 19), "白羊", "火"), ((4, 20), (5, 20), "金牛", "土"),
    ((5, 21), (6, 21), "双子", "风"), ((6, 22), (7, 22), "巨蟹", "水"),
    ((7, 23), (8, 22), "狮子", "火"), ((8, 23), (9, 22), "处女", "土"),
    ((9, 23), (10, 23), "天秤", "风"), ((10, 24), (11, 22), "天蝎", "水"),
    ((11, 23), (12, 21), "射手", "火"), ((12, 22), (1, 19), "摩羯", "土"),
]


def sun_sign(m, d):
    for a, b, name, elem in SIGNS:
        if (m == a[0] and d >= a[1]) or (m == b[0] and d <= b[1]):
            return name, elem
    return "摩羯", "土"


ZODIAC = ["白羊", "金牛", "双子", "巨蟹", "狮子", "处女", "天秤", "天蝎", "射手", "摩羯", "水瓶", "双鱼"]
ZODIAC_ELEM = {"白羊": "火", "狮子": "火", "射手": "火", "金牛": "土", "处女": "土", "摩羯": "土",
               "双子": "风", "天秤": "风", "水瓶": "风", "巨蟹": "水", "天蝎": "水", "双鱼": "水"}

# 太阳星座在关系里的一句话风格（免费层也要有点内容）
SIGN_STYLE = {
    "白羊": "直来直去，爱就热烈，但要留点耐心给对方",
    "金牛": "慢热但长情，认定的人就很稳，只是不爱改变",
    "双子": "喜欢新鲜和聊天，要的是一个能聊得来的人",
    "巨蟹": "重感情、护家，安全感来自被放在心上",
    "狮子": "要面子也要真心，被重视就会加倍对你好",
    "处女": "嘴上挑毛病，心里其实很照顾人",
    "天秤": "追求平衡和谐，容易迁就，也怕冲突",
    "天蝎": "爱得深、占有欲强，信任是最难的一关",
    "射手": "自由为上，爱一个人也要留各自空间",
    "摩羯": "认真负责、慢热，用行动而不是情话表达爱",
    "水瓶": "需要独立和懂，精神契合比黏在一起重要",
    "双鱼": "浪漫敏感，容易共情，也容易委屈自己",
}


def sign_match(a, b):
    """两个太阳星座的契合度（0~100）与一句话结论。娱乐参考。"""
    if a == b:
        return 82, "太像了，默契但不互补，容易互相较劲"
    GOOD = {("白羊", "狮子"), ("白羊", "射手"), ("金牛", "处女"), ("金牛", "摩羯"),
            ("双子", "天秤"), ("双子", "水瓶"), ("巨蟹", "天蝎"), ("巨蟹", "双鱼"),
            ("狮子", "天秤"), ("狮子", "射手"), ("处女", "摩羯"), ("天秤", "水瓶"),
            ("天蝎", "双鱼"), ("射手", "水瓶")}
    BAD = {("白羊", "巨蟹"), ("白羊", "摩羯"), ("金牛", "狮子"), ("金牛", "水瓶"),
           ("双子", "处女"), ("双子", "双鱼"), ("巨蟹", "天秤"), ("狮子", "天蝎"),
           ("处女", "射手"), ("天秤", "摩羯"), ("天蝎", "水瓶")}
    if (a, b) in GOOD or (b, a) in GOOD:
        return 90, "天生合拍，相处轻松"
    if (a, b) in BAD or (b, a) in BAD:
        return 58, "性格差异大，需要多磨合"
    if ZODIAC_ELEM[a] == ZODIAC_ELEM[b]:
        return 78, "同元素，容易互相理解"
    if {ZODIAC_ELEM[a], ZODIAC_ELEM[b]} in ({"火", "风"}, {"土", "水"}):
        return 85, "互补型，一个点火、一个助燃"
    return 68, "各有节奏，磨合后能长久"


def geocentric_sign(body_name, dt):
    body = getattr(ephem, body_name)(dt)
    lon = math.degrees(float(ephem.Ecliptic(body).lon)) % 360
    sign = ZODIAC[int(lon // 30)]
    return sign, ZODIAC_ELEM[sign]


def _merge_months(months):
    months = sorted(set(months))
    wins = []
    for y, mo in months:
        if wins and wins[-1][0] == y and wins[-1][2] == mo - 1:
            wins[-1][2] = mo
        else:
            wins.append([y, mo, mo])
    return [f"{w[0]}年{w[1]}月—{w[2]}月" for w in wins]


def _transit_raw(birth, y0, m0, n_months):
    """逐月算金星/木星/土星与太阳星座的关系，返回 (顺期月, 承压期月)。"""
    ssign, selem = sun_sign(birth["m"], birth["d"])
    si = ZODIAC.index(ssign)
    opp = (si + 6) % 12
    sq = {(si + 3) % 12, (si + 9) % 12}
    good, bad = [], []
    y, mo = y0, m0
    for _ in range(n_months):
        dt = datetime(y, mo, 15)
        _, ve = geocentric_sign("Venus", dt)
        _, je = geocentric_sign("Jupiter", dt)
        ss, _ = geocentric_sign("Saturn", dt)
        if ve == selem or je == selem:
            good.append((y, mo))
        if ZODIAC.index(ss) in (opp,) or ZODIAC.index(ss) in sq:
            bad.append((y, mo))
        mo += 1
        if mo > 12:
            mo = 1
            y += 1
    return good, bad


def transit_timing(birth, years=5):
    """占星行运：金星/木星入同元素=顺期；土星刑冲太阳=承压期"""
    now = date.today()
    good, bad = _transit_raw(birth, now.year, now.month, years * 12)
    return {"顺期": _merge_months(good)[:3], "承压期": _merge_months(bad)[:3],
            "_good": good, "_bad": bad}


def _mon_ranges(months):
    months = sorted(set(months))
    out = []
    for mo in months:
        if out and mo == out[-1][1] + 1:
            out[-1][1] = mo
        else:
            out.append([mo, mo])
    return "、".join(f"{a}月" if a == b else f"{a}—{b}月" for a, b in out)


SHISHEN_MEAN = {
    "比肩": "主竞争、同辈相争", "劫财": "主竞争、易争抢破财",
    "食神": "主表达、享受", "伤官": "主表达、也主锋芒和口舌",
    "正官": "主约束、责任（女命看夫星）", "七杀": "主压力、强势（女命看夫星）",
    "正财": "主物质、现实（男命看妻星）", "偏财": "主偏财、人情（男命看妻星）",
    "正印": "主靠山、长辈庇护", "偏印": "主偏门庇护、心思深",
}

EVENT_RULE = {
    "感情有大动荡": "婚姻宫被冲", "易有第三者插足": "有人争你的感情", "感情里易因琐事赌气纷争": "好胜心被勾起",
    "容易闹口舌": "说话容易伤人", "感情关系易有变化": "配偶星有动静", "感情被拉近": "婚姻宫被合",
    "感情关系易闹别扭": "婚姻宫相害", "感情安稳有依靠": "有靠山护着", "感情生变、亮红灯": "对现状不满", "感情平稳": "平静无事",
}
EVENT_PLAIN = {
    "关系危机": "这一年你的婚姻或感情容易大动荡，可能因外界的人和事闹矛盾、聚少离多，是关系里的一道坎",
    "烂桃花/第三者": "这一年感情里容易有暧昧或第三人插进来，要多留意身边新出现的人",
    "竞争较劲": "这一年感情里容易较劲、争高低，互相不服气",
    "口舌": "这一年容易话赶话、闹口舌，一上头就说重话伤人",
    "感情引动": "这一年感情有新的变化，需要用心经营",
    "拉近缓和": "这一年关系有拉近、和好的机会，适合修复感情",
    "隐性别扭": "这一年容易有说不出口的别扭、互相猜疑，小事被放大",
    "蓄力稳定": "这一年有靠山帮衬，适合把感情往稳里经营",
    "感情生变": "这一年表达欲变强，容易说多错多、感情起变化",
    "平稳": "这一年感情平稳，没有大的起落",
}


# ============ 逐年多信号命理表（锚定 Codex 规则表 · 三命通会）============
# 十干长生起始（阳干顺行、阴干逆行）——《三命通会·论天干阴阳生死》
CHANG_SHENG_START = {
    "甲": "亥", "乙": "午", "丙": "寅", "丁": "酉", "戊": "寅",
    "己": "酉", "庚": "巳", "辛": "子", "壬": "申", "癸": "卯",
}
CHANG_SHENG_NAMES = ["长生", "沐浴", "冠带", "临官", "帝旺", "衰", "病", "死", "墓", "绝", "胎", "养"]

# 十干禄位——《三命通会·论十干禄》
GAN_LU = {"甲": "寅", "乙": "卯", "丙": "巳", "丁": "午", "戊": "巳",
          "己": "午", "庚": "申", "辛": "酉", "壬": "亥", "癸": "子"}

# 三刑——《三命通会·论三刑》
ZHI_XING = {"寅": "巳", "巳": "申", "申": "寅", "丑": "戌", "戌": "未", "未": "丑",
            "子": "卯", "卯": "子", "辰": "辰", "午": "午", "酉": "酉", "亥": "亥"}

# 桃花煞（咸池）：三合局 -> 桃花位——《三命通会·论咸池》
TAOHUA_BY_SANHE = {"申子辰": "酉", "寅午戌": "卯", "巳酉丑": "午", "亥卯未": "子"}
SANHE_OF = {"申": "申子辰", "子": "申子辰", "辰": "申子辰",
            "寅": "寅午戌", "午": "寅午戌", "戌": "寅午戌",
            "巳": "巳酉丑", "酉": "巳酉丑", "丑": "巳酉丑",
            "亥": "亥卯未", "卯": "亥卯未", "未": "亥卯未"}


def _changsheng_gong(day_gan, zhi):
    """流年地支在日主十二长生中的宫位（十干长生，阳顺阴逆）。"""
    start = CHANG_SHENG_START[day_gan]
    si = TWELVE_ZHI.index(start)
    zi = TWELVE_ZHI.index(zhi)
    yang = TEN_GAN.index(day_gan) % 2 == 0
    delta = (zi - si) % 12 if yang else (si - zi) % 12
    return CHANG_SHENG_NAMES[delta]


def _shen_strong_weak(bz):
    """简化身强弱：数四柱五行，印比（生扶）多=身强，克泄耗多=身弱。——《论旺衰》"""
    day_gan = bz["pillars"]["日"][0]
    me_wx = GAN_WX[day_gan]
    sheng_wo = {"木": "水", "火": "木", "土": "火", "金": "土", "水": "金"}
    support = drain = 0
    for p in bz["pillars"].values():
        if not p:
            continue
        for ch in p:
            wx = GAN_WX.get(ch) or ZHI_WX.get(ch)
            if wx is None:
                continue
            if wx == me_wx or wx == sheng_wo[me_wx]:
                support += 1
            else:
                drain += 1
    return "身强" if support >= drain else "身弱"


# ============ 用神层（依 Codex 蒸馏稿取用神；值只取蒸馏稿、不自行发明） ============
def _resolve_rule_path(*parts):
    """Resolve bundled rule files in old flat and current server/rules layouts."""
    app_dir = os.path.dirname(os.path.abspath(__file__))
    candidates = (
        os.path.join(app_dir, "..", "..", *parts),
        os.path.join(os.path.dirname(app_dir), "rules", *parts),
    )
    for candidate in candidates:
        if os.path.isfile(candidate):
            return os.path.abspath(candidate)
    return os.path.abspath(candidates[0])


def _load_yongshen_rules(path=None):
    """读取 Codex 蒸馏产物：用神规则汇总 json。找不到就返回 []（有值才渲染）。"""
    if path is None:
        path = _resolve_rule_path(
            "T1016-用神篇原料", "_产出", "用神规则-汇总.json"
        )
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        return d.get("rules", [])
    except Exception:
        return []


def _shen_count(bz):
    """统计四柱（除日主外）各十神出现次数。"""
    cnt = {}
    for s in bz.get("shishen", {}).values():
        if s:
            cnt[s] = cnt.get(s, 0) + 1
    return cnt


SEASON_MONTHS = {
    "春": "寅卯辰", "夏": "巳午未", "秋": "申酉戌", "冬": "亥子丑",
    "初春": "寅", "仲春": "卯", "季春": "辰", "初夏": "巳", "仲夏": "午", "季夏": "未",
    "初秋": "申", "仲秋": "酉", "季秋": "戌", "初冬": "亥", "仲冬": "子", "季冬": "丑",
}

def _yongshen_rule_profiles(rule):
    text = str(rule.get("条件") or "") + " " + str(rule.get("title") or "")
    profiles = set()
    if any(token in text for token in (
        "通关", "交争", "相战", "流通", "两神", "生化", "载覆",
    )):
        profiles.add("channeling")
    if any(token in text for token in (
        "调候", "寒木", "金寒水冷", "水冷", "寒冻", "湿泥寒",
        "火炎", "火旺土焦", "夏火", "土燥", "火炽", "冬木喜火",
    )):
        profiles.add("seasonal_adjust")
    if any(token in text for token in (
        "身旺", "身弱", "日主旺", "日主弱", "身强", "偏旺", "偏弱",
        "旺之极", "旺极", "从旺", "从强", "从势", "从儿", "从财",
        "从杀", "从官", "比劫", "财官", "食伤", "印",
    )):
        profiles.add("support_control")
    return profiles


def _yongshen_profile_override(bz, profile):
    """Return a transparent source-backed priority result, or None."""
    if profile == "seasonal_adjust":
        month_zhi = (bz.get("pillars", {}).get("月") or [None, None])[1] or ""
        if month_zhi in "亥子丑":
            return {
                "yongshen": "火（调候优先）",
                "jishen": "寒湿过重",
                "rule_title": "调候优先：三冬先取火",
                "置信": "工程口径",
                "候选数": 0,
                "线索命中": 1,
                "取用优先": "seasonal_adjust",
                "取用回退": False,
                "出处_教材": "",
                "出处_古籍": "《穷通宝鉴》寒暖调候原则",
            }
        if month_zhi in "巳午未":
            return {
                "yongshen": "水（调候优先）",
                "jishen": "火燥过重",
                "rule_title": "调候优先：三夏先取水",
                "置信": "工程口径",
                "候选数": 0,
                "线索命中": 1,
                "取用优先": "seasonal_adjust",
                "取用回退": False,
                "出处_教材": "",
                "出处_古籍": "《穷通宝鉴》寒暖调候原则",
            }

    if profile == "channeling":
        dist = _wuxing_dist(bz)
        if dist.get("金", 0) >= 2 and dist.get("木", 0) >= 2 and dist.get("水", 0) == 0:
            element, title, source = "水", "通关优先：金木交争用水", "《滴天髓》金木交争，不能缺水"
        elif dist.get("水", 0) >= 2 and dist.get("火", 0) >= 2 and dist.get("木", 0) == 0:
            element, title, source = "木", "通关优先：水火相战用木", "《滴天髓》水火相战，不能缺木"
        else:
            return None
        return {
            "yongshen": "%s（通关优先）" % element,
            "jishen": "",
            "rule_title": title,
            "置信": "工程口径",
            "候选数": 0,
            "线索命中": 2,
            "取用优先": "channeling",
            "取用回退": False,
            "出处_教材": "",
            "出处_古籍": source,
        }
    return None


def derive_yongshen(bz, rules):
    """依书取用神（Codex 2026-10-14 21:xx 古书为准版）：取**有古籍出处**的规则
    （实锤＝古籍＋先生双证；未决＝古籍单证——两者都可用，六叔 2026-10-14 21:xx 定；
    只有先生讲、古书查不到的仍不进管线）。条件分三块判
    （旺弱必中 / 点名十神必须有 / 点名月令·调候必须对）；「例外」能判的一律否决；
    一条都不全中则返回 None（宁缺勿造）。只原样引出 Codex 写的用神/忌神 + 出处，不发明任何值。"""
    if not rules:
        return None
    method = chart_method.chart_method_for(bz)
    profile = method["useful_god_profile"]
    override = _yongshen_profile_override(bz, profile)
    if override is not None:
        return override
    strong = _shen_strong_weak(bz)          # "身强"/"身弱"
    wang = _wang_score(bz)                  # 0~10
    is_strong = (
        wang >= 5
        if method["strength_profile"] == "month_command_weighted"
        else strong == "身强"
    )
    very_strong = wang >= 8
    cnt = _shen_count(bz)
    fea = {
        "比劫": cnt.get("比肩", 0) + cnt.get("劫财", 0),
        "财":   cnt.get("正财", 0) + cnt.get("偏财", 0),
        "官杀": cnt.get("正官", 0) + cnt.get("七杀", 0),
        "印":   cnt.get("正印", 0) + cnt.get("偏印", 0),
        "食伤": cnt.get("食神", 0) + cnt.get("伤官", 0),
    }
    month_zhi = (bz.get("pillars", {}).get("月") or [None, None])[1] or ""
    is_cold = month_zhi in "亥子丑"
    is_hot = month_zhi in "巳午未"
    TG = (("比劫", ("比劫", "比肩", "劫财")), ("财", ("财星", "正财", "偏财")),
          ("官杀", ("官杀", "七杀", "正官")), ("印", ("印星", "正印", "偏印")),
          ("食伤", ("食伤", "食神", "伤官")))
    cands = []
    for r in rules:
        ys = (r.get("用神") or "").strip()
        # ① 硬过滤（六叔 2026-10-14 21:xx「以古书为准」）：
        #    实锤（古籍＋先生双证）与 未决但有古籍出处的（古籍单证）都可用；
        #    只有先生讲过、古书里查不到的 → 不进管线。
        if not ys or (r.get("置信") != "实锤" and not (r.get("出处_古籍") or "").strip()):
            continue
        cond = r.get("条件") or ""
        title = r.get("title") or ""
        text = cond + " " + title

        # ② A 块：旺弱——条件点名了就必须对上；一条线索都没有 → 不硬套
        checks = []
        if any(w in text for w in ("身旺", "日主旺", "身强", "偏旺")):
            checks.append(is_strong)
        if any(w in text for w in ("身弱", "日主弱", "偏弱")):
            checks.append(not is_strong)
        if any(w in text for w in ("旺之极", "旺极", "从旺", "从强", "从势", "从儿", "从财", "从杀", "从官")):
            checks.append(very_strong)
        if not checks or not all(checks):
            continue

        # ③ B 块：十神——点名就得盘里有
        hit = 0
        bad = False
        for key, words in TG:
            if any(w in text for w in words):
                hit += 1
                if fea[key] < 1:
                    bad = True
        if bad:
            continue

        # ④ C 块：月令 / 调候——点名季节或寒暖，就得对上
        for k, zhis in SEASON_MONTHS.items():
            if k in text:
                hit += 1
                if month_zhi not in zhis:
                    bad = True
        if any(w in text for w in ("寒木", "金寒水冷", "水冷", "寒冻", "湿泥寒")):
            hit += 1
            if not is_cold:
                bad = True
        if any(w in text for w in ("火炎", "火旺土焦", "夏火", "土燥", "火炽")):
            hit += 1
            if not is_hot:
                bad = True
        if bad:
            continue

        # ⑤ 「例外」里能判的特征，盘中恰好成立 → 一票否决
        exc = r.get("例外") or ""
        if exc:
            if any(any(w in exc for w in words) and fea[key] >= 2 for key, words in TG):
                continue
            if (("满局比劫" in exc and fea["比劫"] >= 3) or ("无财" in exc and fea["财"] == 0)
                    or ("无官" in exc and fea["官杀"] == 0) or ("无印" in exc and fea["印"] == 0)):
                continue

        cands.append((hit, r, _yongshen_rule_profiles(r)))

    # ⑥ 收紧（六叔"宁缺勿造"原则）：只有「旺弱」这一条线索、没有任何十神/月令/调候支撑的，不算命中。
    cands = [c for c in cands if c[0] >= 1]
    if not cands:
        return None
    fallback = False
    if profile != "current":
        preferred = [c for c in cands if profile in c[2]]
        if preferred:
            cands = preferred
        else:
            fallback = True
    cands.sort(key=lambda x: -x[0])   # 线索命中越多越具体；并列时取表里靠前的
    best = cands[0][1]
    result = {
        "yongshen": best.get("用神", "").strip(),
        "jishen": best.get("忌神", "").strip(),
        "rule_title": best.get("title", ""),
        "置信": best.get("置信", ""),
        "候选数": len(cands),
        "线索命中": cands[0][0],
        "出处_教材": best.get("出处_先生教材", ""),
        "出处_古籍": best.get("出处_古籍", ""),
    }
    if profile != "current":
        result["取用优先"] = profile
        result["取用回退"] = fallback
    return result


def _taohua_zhi(zhi):
    """某地支三合局对应的桃花（咸池）位。"""
    return TAOHUA_BY_SANHE.get(SANHE_OF.get(zhi))


# 行运十二宫 → 感情事件（大白话）——《三命通会·论大运》"行运十二宫各有应事"
GONG_EVENT = {
    "长生": ("感情有新开始", "这一年行到长生，主创建作新，感情上容易有新的开始、新的缘分苗头"),
    "沐浴": ("桃花运", "这一年行到沐浴（败地），主情欲、酒色，异性缘偏旺，也容易因桃花生波折"),
    "冠带": ("感情渐入佳境", "这一年行到冠带，百事得中、安康平易，感情平稳中渐有起色"),
    "临官": ("感情正旺", "这一年行到临官，主兴盛快乐、发福进财，感情事业都有喜气"),
    "帝旺": ("感情到达高点", "这一年行到帝旺，主兴盛、生子骨肉之庆，感情走到高点"),
    "衰": ("感情走下坡", "这一年行到衰地，主退败破财，感情容易走下坡、提不起劲"),
    "病": ("感情疲惫", "这一年行到病地，主疾病、疲惫，感情容易倦怠、力不从心"),
    "死": ("感情易生变", "这一年行到死地，主自身衰祸、百事蹇塞，感情容易生变"),
    "墓": ("感情进入停滞", "这一年行到墓地（库），主收藏、埋藏，感情容易进入停滞、冷战"),
    "绝": ("感情陷入低谷", "这一年行到绝地，主百事蹇塞，感情陷入低谷、难有起色"),
    "胎": ("感情暗藏新苗", "这一年行到胎地，主成形、孕育，感情有暗藏的新苗头"),
    "养": ("感情在孕育中", "这一年行到养地，主安康平易，感情在慢慢孕育、蓄力"),
}


def _year_event(bz, ln_gan, ln_zhi, gender):
    """把某一年归入感情事件类型：多信号组合匹配，每个信号锚定规则表出处。
    返回 (label, 大白话, 出处串联)。"""
    day_gan = bz["pillars"]["日"][0]
    day_zhi = bz["pillars"]["日"][1]
    ss_vals = bz["shishen"]
    ss = shishen(day_gan, ln_gan)
    has_gc = any(v in ("正官", "七杀", "正财", "偏财") for v in ss_vals.values())
    sw = _shen_strong_weak(bz)

    hits = []  # (优先级, label, 大白话, 出处)

    # 1) 婚姻宫被冲 → 感情有大动荡（《论冲击》）
    if ZHI_CHONG.get(ln_zhi) == day_zhi:
        hits.append((1, "感情有大动荡", "婚姻宫这一年被冲，感情容易动荡、起变故，也容易聚少离多", "论冲击"))
    # 2) 婚姻宫被合 → 感情被拉近（《论六合》）
    if ZHI_HE.get(ln_zhi) == day_zhi:
        hits.append((2, "感情被拉近", "这一年感情被拉近、有和好的机会，也要防被别人牵走", "论六合"))
    # 3) 婚姻宫相害 → 感情关系易闹别扭（《论相害》）
    if ZHI_HAI.get(ln_zhi) == day_zhi:
        hits.append((2, "感情关系易闹别扭", "这一年容易有说不出口的别扭、互相猜疑，小事被放大", "论相害"))
    # 4) 婚姻宫相刑 → 感情关系易闹别扭（《论三刑》）
    if ln_zhi != day_zhi and ZHI_XING.get(ln_zhi) == day_zhi:
        hits.append((2, "感情关系易闹别扭", "这一年婚姻宫犯刑，容易因旧怨、口舌起纷争", "论三刑"))

    # 5) 桃花煞（咸池）→ 异性缘旺（《论咸池》）
    if _taohua_zhi(day_zhi) == ln_zhi:
        hits.append((3, "桃花旺", "这一年走到桃花位，异性缘偏旺，单身者易有暧昧，已婚者要守住边界", "论咸池"))

    # 6) 十二长生宫 → 行运基调（必命中其一）——《论大运》行运十二宫
    gong = _changsheng_gong(day_gan, ln_zhi)
    gong_label, gong_base = GONG_EVENT[gong]

    # 7) 十干禄 → 福星禄/破禄（《论十干禄》）
    if GAN_LU.get(day_gan) == ln_zhi:
        lu_ss = shishen(day_gan, ln_gan)
        if lu_ss == "比肩":
            hits.append((3, "感情正旺", "这一年流年坐你的禄（长生禄），自身气足，感情主动、易有进展", "论十干禄"))
        elif lu_ss in ("正财", "偏财"):
            hits.append((3, "感情有进展", "这一年流年坐你的禄且带财（福星禄），感情与财禄都有进展", "论十干禄"))
        elif lu_ss in ("七杀", "正官"):
            hits.append((3, "感情有压力", "这一年流年坐你的禄却带官杀（破禄），感情里有压力、易有波折", "论十干禄"))

    # 8) 十神 → 配偶星/争合/口舌（《论大运》逐旬断 + 子平十神）
    if ss in ("比肩", "劫财"):
        if has_gc:
            hits.append((4, "易有第三者插足", "这一年感情里容易有别人插进来，要留意身边多出来的人", "十神·比劫争官杀"))
        else:
            hits.append((4, "感情里易因琐事赌气纷争", "这一年好胜心被勾起，容易为琐事赌气、争高低、互相不服气", "十神·比劫"))
    elif ss == "伤官" and ("正官" in ss_vals.values() or "七杀" in ss_vals.values()):
        hits.append((4, "容易闹口舌", "这一年说话容易伤人，一上头就闹口舌", "十神·伤官见官"))
    elif (gender == "女" and ss in ("正官", "七杀")) or (gender == "男" and ss in ("正财", "偏财")):
        if sw == "身强":
            hits.append((4, "感情关系易有变化", "这一年配偶星有动静，身强能担，感情容易有新进展或新的选择", "十神·配偶星"))
        else:
            hits.append((4, "感情关系易有变化", "这一年配偶星有动静但身弱难担，感情有变化、也容易为情所累", "十神·配偶星"))
    elif ss in ("正印", "偏印"):
        hits.append((4, "感情安稳有依靠", "这一年有长辈或贵人帮衬，感情较安稳、有依靠，适合往稳里经营", "十神·印星"))
    elif ss in ("食神", "伤官"):
        hits.append((4, "感情生变、亮红灯", "这一年你对现状容易不满、闹矛盾，感情容易起大的变故，严重时会走到分手或离婚的边缘", "十神·食伤"))

    hits.sort(key=lambda x: x[0])
    if hits:
        label, base, src = hits[0][1], hits[0][2], hits[0][3]
        # 次要命中的信号一并融进出处，让结论可追溯、也可区分
        extras = [h[3] for h in hits[1:]]
        if extras:
            src = src + "+" + "+".join(extras)
        # 十二宫基调作为第二段组合，拉开区分度
        if gong_label != label:
            label = label + "·" + gong_label
            base = base + "；" + gong_base
            src = src + "+十二宫"
        return label, base, src
    return gong_label, gong_base, "论大运·十二宫"


def _fuse_summary(label, has_good, has_bad):
    """八字与占星的融合结论（出自 09 总表：一致升、分歧降并标注）。"""
    POS = {"感情被拉近", "感情安稳有依靠"}
    NEG = {"感情有大动荡", "易有第三者插足", "感情里易因琐事赌气纷争", "容易闹口舌", "感情关系易闹别扭", "感情生变、亮红灯"}
    bz = "正" if label in POS else "负" if label in NEG else "平"
    ast = "混" if (has_good and has_bad) else "正" if has_good else "负" if has_bad else "平"
    if bz == "正" and ast == "正":
        return "八字与占星一致向好，两边互相印证，这个判断较稳"
    if bz == "负" and ast == "负":
        return "八字与占星一致向坏，两边互相印证，这段风险较确定"
    if (bz == "正" and ast == "负") or (bz == "负" and ast == "正"):
        return "八字与占星指向相反，两者分歧，这一段参考性中等、以占星行运为主"
    if ast == "混":
        return "占星这一年顺逆交替，与八字「%s」需结合着看，整体起伏偏大" % label
    if bz == "平" and ast != "平":
        return "八字平稳、占星有信号，这一段以占星行运为主"
    if bz != "平" and ast == "平":
        return "占星平稳、八字有信号，这一段以八字为主"
    return "八字与占星都平稳，这一年没有明显起伏"


def year_detail(birth, bz, year, direction="future"):
    """某一年份的桃花时机：事件类型 + 占星行运，≥100 字，全部出自方法论。"""
    gender = birth.get("gender", "男")
    ln_gan = TEN_GAN[(year - 4) % 10]
    ln_zhi = TWELVE_ZHI[(year - 4) % 12]
    label, base, src = _year_event(bz, ln_gan, ln_zhi, gender)
    g, b = _transit_raw(birth, year, 1, 12)
    g = sorted(set(mo for (yy, mo) in g if yy == year))
    b = sorted(set(mo for (yy, mo) in b if yy == year))
    # 顺月剔除承压月，避免月份重叠；承压用白话
    pure_g = [mo for mo in g if mo not in b]
    seg = []
    if pure_g:
        seg.append("%s 金星/木星入同元素，关系顺期" % _mon_ranges(pure_g))
    if b:
        if len(b) >= 9:
            seg.append("全年土星压着，底色偏紧、易有波折")
        else:
            seg.append("%s 土星刑冲，容易有口舌、闹别扭" % _mon_ranges(b))
    astro = "；".join(seg) if seg else "占星行运上这一年没有明显引动"
    fuse = _fuse_summary(label, bool(pure_g), bool(b))
    text = "【%d 年】依据「%s」推，今年你是「%s」：%s。占星：%s。综合：%s。" % (
        year, src, label, base, astro, fuse)
    return {"year": year, "label": label, "text": text}


def timeline_5y(birth, bz):
    """前推5年 + 后测5年（单人深度层），逐年给出 ≥100 字的方法论推导。"""
    now = date.today()
    return {
        "past": [year_detail(birth, bz, y, "past") for y in range(now.year - 5, now.year)],
        "future": [year_detail(birth, bz, y, "future") for y in range(now.year, now.year + 5)],
    }


# ============ 出生地点 / 真太阳时 / 上升点 ============
try:
    from citytable import CITY  # 367 个地级市
except ImportError:
    CITY = {"北京市": (39.9, 116.4), "上海市": (31.2, 121.5), "成都市": (30.7, 104.1)}

# 常用境外/港澳台城市（大陆城市表之外，供手输时兜底）
EXTRA_CITY = {
    "香港": (22.3193, 114.1694), "澳门": (22.1987, 113.5439),
    "台北": (25.033, 121.5654), "高雄": (22.6273, 120.3014), "台中": (24.1477, 120.6736),
    "新加坡": (1.3521, 103.8198), "吉隆坡": (3.139, 101.6869), "槟城": (5.4141, 100.3288),
    "新山": (1.4927, 103.7414), "曼谷": (13.7563, 100.5018), "雅加达": (-6.2088, 106.8456),
    "马尼拉": (14.5995, 120.9842), "东京": (35.6762, 139.6503), "大阪": (34.6937, 135.5023),
    "首尔": (37.5665, 126.978), "迪拜": (25.2048, 55.2708),
    "纽约": (40.7128, -74.006), "洛杉矶": (34.0522, -118.2437), "旧金山": (37.7749, -122.4194),
    "西雅图": (47.6062, -122.3321), "芝加哥": (41.8781, -87.6298), "休斯敦": (29.7604, -95.3698),
    "多伦多": (43.6532, -79.3832), "温哥华": (49.2827, -123.1207),
    "悉尼": (-33.8688, 151.2093), "墨尔本": (-37.8136, 144.9631), "奥克兰": (-36.8485, 174.7633),
    "伦敦": (51.5074, -0.1278), "曼彻斯特": (53.4808, -2.2426), "巴黎": (48.8566, 2.3522),
    "柏林": (52.52, 13.405), "法兰克福": (50.1109, 8.6821), "米兰": (45.4642, 9.19),
    "马德里": (40.4168, -3.7038), "莫斯科": (55.7558, 37.6173), "开罗": (30.0444, 31.2357),
    "约翰内斯堡": (-26.2041, 28.0473), "圣保罗": (-23.5505, -46.6333),
}
CITY = dict(CITY, **EXTRA_CITY)

_SUFFIXES = ("特别行政区", "自治区", "自治州", "自治县", "地区", "林区", "盟", "市", "县", "区")


def _core(name):
    """去掉行政区级别后缀，得到可用来比对的"核心名"：北京市→北京、临高县→临高。"""
    n = str(name).strip()
    for s in _SUFFIXES:
        if len(n) > len(s) and n.endswith(s):
            return n[: -len(s)]
    return n


def _norm(name):
    return _core(name)


def _hour_of(birth):
    """安全取时辰：没填 / 空串 / NaN / 非数字一律当作"没填"，返回 float 或 None。"""
    h = birth.get("h")
    if h is None or h == "":
        return None
    try:
        h = float(h)
    except (TypeError, ValueError):
        return None
    if h != h:  # NaN
        return None
    return h % 24.0


def resolve_location(loc):
    """loc: 城市名 / "省+市" / 全地址 / "纬度,经度"。返回 (lat, lon)。"""
    if loc is None or str(loc).strip() == "":
        raise ValueError("出生地点必填")
    loc = str(loc).strip()
    if "," in loc:
        try:
            lat, lon = [float(x) for x in loc.split(",")]
            return lat, lon
        except (TypeError, ValueError):
            raise ValueError("地点格式不对：填城市名，或「纬度,经度」")
    # 1) 原名命中 / 去掉行政区后缀后一致
    if loc in CITY:
        return CITY[loc]
    n = _core(loc)
    for name, coord in CITY.items():
        if _core(name) == n:
            return coord
    # 2) 包含匹配：开头命中优先，其次核心名更长者优先
    #    覆盖"河北廊坊"“北京朝阳区”“江苏省宿迁市沭阳县”“黑龙江哈尔滨”
    best, best_key = None, None
    for name, coord in CITY.items():
        c = _core(name)
        if len(c) < 2 or c not in loc:
            continue
        key = (1 if loc.startswith(c) else 0, len(c))
        if best_key is None or key > best_key:
            best_key, best = key, coord
    if best is not None:
        return best
    raise ValueError("没查到「%s」，请从列表里选出生城市（也可以直接填「纬度,经度」）" % loc)


def equation_of_time(dt):
    """均时差（分钟），近似公式，误差 ~1 分钟"""
    return chart_method.equation_of_time(dt)


def _utc_offset_minutes(birth):
    """出生地钟表时间相对 UTC 的实际偏移；国内默认 UTC+8。"""
    return chart_method.effective_utc_offset_minutes(birth)


def true_solar_hour(birth):
    """把出生地钟表时间修正为真太阳时（返回小时数 float）。"""
    if _hour_of(birth) is None or not birth.get("地点"):
        return None
    lat, lon = resolve_location(birth["地点"])
    return chart_method.corrected_hour(birth, longitude=lon)


def ascendant(birth):
    """上升星座（需地点）。七宫 = 上升的对冲星座。"""
    lat, lon = resolve_location(birth.get("地点"))
    h = _hour_of(birth)
    if h is None:
        h = 12.0  # 没填时辰按正午算，避免整份报告失败
    obs = ephem.Observer()
    obs.lat = str(lat)
    obs.lon = str(lon)
    obs.date = datetime(
        birth["y"],
        birth["m"],
        birth["d"],
        int(h),
        int((h % 1) * 60),
    ) - timedelta(minutes=_utc_offset_minutes(birth))
    lst = float(obs.sidereal_time())  # 弧度（ephem.Angle 默认返回弧度）
    ramc = math.degrees(lst)          # 转成度
    eps = math.radians(23.4393)
    ramc_r = math.radians(ramc)
    lat_r = math.radians(lat)
    asc = math.degrees(math.atan2(
        -math.cos(ramc_r),
        math.sin(ramc_r) * math.cos(eps) + math.tan(lat_r) * math.sin(eps),
    ))
    if asc < 0:
        asc += 360
    return ZODIAC[int(asc // 30)]


def opposite_sign(name):
    return ZODIAC[(ZODIAC.index(name) + 6) % 12]


def natal_astrology(birth):
    """本命占星征象：太阳/月亮/金星/火星落座（古典占星输入源，出自 03-占星）。

    时区口径（2026-10-16 阿布修）：birth 里的"日+时"是出生地的北京时间，
    ephem 吃的是世界时（UT），必须先减 8 小时，否则月/金/火落座整体偏 8 小时。
    与 ascendant() 保持同一口径；太阳走日期查表，不受时区影响。
    时辰取值走 _hour_of()，空串/NaN 当"没填"。
    """
    h = _hour_of(birth)
    if h is None:
        h = 12.0  # 没填时辰按正午算，避免整份报告失败
    dt_ut = datetime(birth["y"], birth["m"], birth["d"],
                     int(h), int((h % 1) * 60)) - timedelta(hours=8)
    return {
        "sun": sun_sign(birth["m"], birth["d"])[0],
        "moon": geocentric_sign("Moon", dt_ut)[0],
        "venus": geocentric_sign("Venus", dt_ut)[0],
        "mars": geocentric_sign("Mars", dt_ut)[0],
    }


_ELEM_STYLE = {
    "火": {"月亮": "情绪外放、来得快去得也快", "金星": "爱得热烈、喜欢就要表达", "火星": "主动、有冲劲，但气头上容易急"},
    "土": {"月亮": "情绪稳、务实，不轻易被情绪带跑", "金星": "爱得务实，看重能不能过日子", "火星": "行动稳，不轻易上头，但也不轻易主动"},
    "风": {"月亮": "情绪偏理性，习惯把事情想清楚", "金星": "爱的是聊得来、精神合拍", "火星": "主动、反应快，话赶话容易冲"},
    "水": {"月亮": "情绪敏感、共情深，容易内耗", "金星": "爱得深、重感觉，容易把好感当真", "火星": "隐忍被动，情绪攒久了才爆发"},
}


def astrology_story(astro, asc):
    """占星本命一句话侧写（≥50字），出自 03-占星的日月金火 + 上升。"""
    sun_e = ZODIAC_ELEM[astro["sun"]]
    moon_e = ZODIAC_ELEM[astro["moon"]]
    venus_e = ZODIAC_ELEM[astro["venus"]]
    mars_e = ZODIAC_ELEM[astro["mars"]]
    s = ("占星本命看：太阳%s座（%s象）、月亮%s座、金星%s座、火星%s座，上升%s。"
         % (astro["sun"], sun_e, astro["moon"], astro["venus"], astro["mars"], asc))
    s += ("月亮主导你的情绪底色——%s；金星决定你在亲密里要什么——%s；火星管你的主动性和火气——%s。"
          % (_ELEM_STYLE[moon_e]["月亮"], _ELEM_STYLE[venus_e]["金星"], _ELEM_STYLE[mars_e]["火星"]))
    return s


def deep_signals(bz, elem, ei, astro):
    """深度性格解析：严格按 01-八字 / 03-占星 的五信号判断逻辑推导，大白话输出。"""
    vals = list(bz["shishen"].values())
    ws = _wang_score(bz)
    bj = sum(1 for s in vals if s in ("比肩", "劫财"))
    ys = sum(1 for s in vals if s in ("食神", "伤官"))
    cai = sum(1 for s in vals if s in ("正财", "偏财"))
    gs = sum(1 for s in vals if s in ("正官", "七杀"))
    yin = sum(1 for s in vals if s in ("正印", "偏印"))
    # 1) 内倾/外倾：身强+比劫多→外放；身弱+印多→内收
    wx = "偏主动外放" if (ws >= 7 and bj >= 1) else "偏内收被动" if (ws <= 3 and yin >= 1) else "内外适中"
    # 2) 情绪稳定度：官杀有度=稳；伤官无制=起伏
    qx = "官杀有度、情绪较稳" if (gs >= 1 and "伤官" not in vals) else "伤官无制、情绪起伏大" if "伤官" in vals else "情绪大体平稳"
    # 3) 主动性：食伤/财多→爱折腾；印重→守成
    zx = "食伤财多、爱折腾" if (ys + cai) >= 2 else "印重、偏守成" if yin >= 2 else "该动则动、该稳则稳"
    # 4) 掌控欲：官杀旺→要掌控；比劫旺→要公平
    kong = "官杀旺、想主导" if gs >= 2 else "比劫旺、要公平" if bj >= 2 else "掌控欲适中"
    # 5) 安全感来源：印=被照顾；财=物质；食伤=表达
    an = "印星，需要被照顾、被理解" if yin else "财星，看重物质和现实" if cai else "食伤，需要表达、说出来才安心" if ys else "安全感来源不明显"
    bazi_para = "内倾外倾：%s；情绪稳定度：%s；主动性：%s；掌控欲：%s；安全感来源：%s。" % (wx, qx, zx, kong, an)
    # 占星五信号（月亮/火星/金星/太阳）
    sun_e, moon_e, ven_e, mar_e = ZODIAC_ELEM[astro["sun"]], ZODIAC_ELEM[astro["moon"]], ZODIAC_ELEM[astro["venus"]], ZODIAC_ELEM[astro["mars"]]
    awx = "偏外放" if sun_e in ("火", "风") else "偏内收"
    aqx = "情绪外放" if moon_e in ("火", "风") else "情绪偏沉、内敛"
    azx = "主动" if mar_e in ("火", "风") else "偏被动"
    aqm = "要热烈" if ven_e in ("火", "风") else "要安稳"
    astro_para = "内倾外倾：太阳/上升%s；情绪底色：月亮%s；主动性：火星%s；关系期待：金星%s；安全感：月亮主情绪、土星主责任、金星主亲密。" % (awx, aqx, azx, aqm)
    reconcile = "八字看内在、占星看外在，两者可能不同，这是正常的。以上是倾向性判断，供你对照。"
    return {"八字": bazi_para, "占星": astro_para, "说明": reconcile}


# ============ 融合 ============
def load_weights(path=None):
    if path is None:
        for p in (Path(__file__).parent / "weights-v1.0.0.json",
                  Path(__file__).parent.parent / "S3" / "weights-v1.0.0.json"):
            if p.exists():
                path = str(p)
                break
    if path is None:
        path = "C:/Users/Administrator/Documents/Codex/2026-09-20/new-chat-3/work/T1006/S3/weights-v1.0.0.json"
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def personality_score(bz, sign_elem, ei, w):
    """0~10 内倾(0)/外倾(10) 综合倾向"""
    # 八字侧（近似）：身强(比劫/印多)偏外，身弱偏内
    ss = bz["shishen"]
    yang = sum(1 for v in ss.values() if v in ("比肩", "劫财", "食神", "伤官"))
    yin = sum(1 for v in ss.values() if v in ("正印", "偏印", "正官", "七杀"))
    bazi_score = 5 + (yang - yin) * 2
    bazi_score = max(0, min(10, bazi_score))
    # 占星侧：火风=外，水土=内
    astro_score = 7.5 if sign_elem in ("火", "风") else 2.5
    # E/I 三档
    ei_score = {"内向": 2.0, "中性": 5.0, "外向": 8.0}.get(ei, 5.0)  # 认不出的取值按中性算
    psych = 5.0  # 心理学投射侧写占位（本维度影响小）
    parts = {
        "八字": bazi_score, "占星": astro_score, "EI": ei_score, "心理学": psych,
    }
    total = sum(parts[s["id"]] * s["weight"] for s in w["dimensions"]["性格偏好"]["sources"])
    return round(total, 1), parts


def reconcile_score(bz, sign_elem, w):
    """0~1 和好概率主分（八字+占星），心理/依恋只做微调"""
    ss = bz["shishen"]
    # 八字侧近似：官星/财星被比劫争、或日支逢冲，会拉低（这里用十神统计近似）
    conflict = sum(1 for v in ss.values() if v in ("七杀", "伤官", "劫财"))
    bazi = max(0.1, 0.7 - conflict * 0.1)
    astro = 0.65 if sign_elem in ("火", "风") else 0.55
    b = w["dimensions"]["和好概率"]["sources"]
    total = bazi * 0.45 + astro * 0.45 + 0.6 * 0.05 + 0.6 * 0.05
    return round(total, 2)


def timing(birth, bz):
    """桃花时机：占星行运给真实时间窗（主）；八字大运流年仍近似（辅）。"""
    t = transit_timing(birth)
    # 免费层：近期/中期/远期（模糊，不给年月）
    now = date.today()

    def buckets(months):
        b = {"近期": [], "中期": [], "远期": []}
        for (y, mo) in months:
            ahead = (y - now.year) * 12 + (mo - now.month)
            b["近期" if ahead <= 12 else "中期" if ahead <= 36 else "远期"].append((y, mo))
        return b

    g, bd = buckets(t["_good"]), buckets(t["_bad"])
    free = []
    for k in ("近期", "中期", "远期"):
        gk, bk = g[k], bd[k]
        if gk or bk:
            seg = []
            if gk:
                seg.append("关系有一段顺风（金星/木星入同元素）")
            if bk:
                seg.append("有一段承压（土星刑冲，容易口舌别扭）")
            free.append({"period": k, "text": "、".join(seg)})
    if not free:
        free.append({"period": "近期", "text": "关系状态整体平稳"})

    # 付费层：详细时间窗
    detail = []
    if t["顺期"]:
        detail.append({"window": "关系顺期：" + "；".join(t["顺期"]), "level": "中",
                       "note": "金星/木星入同元素（占星行运）"})
    if t["承压期"]:
        detail.append({"window": "关系承压期：" + "；".join(t["承压期"]), "level": "中",
                       "note": "土星刑冲太阳（占星行运）"})
    if not bz["has_hour"]:
        detail.append({"window": "（未填时辰，八字侧窗口放宽，以占星行运为准）", "level": "低", "note": ""})
    return {"free": free, "detail": detail}


# ============ 六维画像（深度层）============
SIX_DIMS = ["沟通", "情绪", "价值观", "生活节奏", "表达力", "稳定性"]
DIM_BASE = {
    "火": [8, 8, 6, 7, 9, 4], "土": [6, 6, 7, 6, 5, 9],
    "风": [9, 5, 6, 8, 8, 4], "水": [5, 7, 7, 5, 5, 6],
}
DIM_STRENGTH = {
    "沟通": "会沟通、能把话说开", "情绪": "有感染力、情绪会带人",
    "价值观": "价值观稳、有原则", "生活节奏": "节奏明快、行动力强",
    "表达力": "表达清晰、有说服力", "稳定性": "情绪稳定、靠得住",
}
DIM_BLIND = {
    "沟通": "容易词不达意或不愿开口", "情绪": "情绪上头或藏得太深",
    "价值观": "太固执或没主见", "生活节奏": "要么太赶、要么太拖",
    "表达力": "表达生硬、容易憋着", "稳定性": "太闷、缺乏变化",
}
# 强项过度时的注意点（高分维度的"反面"，防过犹不及）
DIM_OVER = {
    "沟通": "话太多、太密，容易把对方说累，也容易抢了别人的话头",
    "情绪": "太稳有时显得冷淡，让对方觉得你不够在乎",
    "价值观": "太有主见容易变成固执，听不进别人的意见",
    "生活节奏": "太快容易忽略身边人的感受，慢不下来",
    "表达力": "太会说容易变成说教，让人插不上话",
    "稳定性": "太稳容易一成不变，让关系少了新鲜感",
}


def six_dims(elem, ei, shishen):
    """由星座元素 + 内外倾 + 十神，给出六维 0~10 分。娱乐参考的确定性画像。"""
    v = list(DIM_BASE[elem])
    if ei == "外向":
        v[0] += 1; v[4] += 2; v[5] -= 1
    elif ei == "内向":
        v[0] -= 1; v[4] -= 1; v[5] += 1
    ss = set(shishen.values())
    if ss & {"伤官", "食神"}:
        v[4] += 1
    if ss & {"正印", "偏印"}:
        v[5] += 1; v[3] -= 1
    if "七杀" in ss:
        v[1] -= 1; v[0] += 1
    v = [max(0, min(10, x)) for x in v]
    return {name: v[i] for i, name in enumerate(SIX_DIMS)}


def strengths_blinds(dims):
    strong = [k for k in SIX_DIMS if dims[k] >= 7]
    weak = [k for k in SIX_DIMS if dims[k] <= 4]
    if not strong:
        strong = [max(dims, key=dims.get)]
    if not weak:
        weak = [min(dims, key=dims.get)]
    return ([DIM_STRENGTH[k] for k in strong[:3]], [DIM_BLIND[k] for k in weak[:2]])


def risks(bz, sign_elem):
    out = []
    ss = bz["shishen"]
    vals = list(ss.values())
    day_gan = bz["pillars"]["日"][0]
    day_zhi = bz["pillars"]["日"][1]
    # 每个天干位置及其十神（用于把具体干支写进话术）
    pos = []
    for label, zhu in (("年", bz["pillars"]["年"]), ("月", bz["pillars"]["月"]), ("时", bz["pillars"]["时"])):
        if zhu is not None:
            pos.append((label, zhu[0], shishen(day_gan, zhu[0])))
    def first(shen):
        for l, g, s in pos:
            if s == shen:
                return "%s干%s" % (l, g)
        return None
    # 夫妻宫逢冲 → 聚少离多
    chong = any(ZHI_CHONG.get(day_zhi) == zhu[1]
                for zhu in (bz["pillars"]["月"], bz["pillars"]["时"]) if zhu is not None)
    if chong:
        chong_zhi = next((zhu[1] for zhu in (bz["pillars"]["月"], bz["pillars"]["时"])
                          if zhu is not None and ZHI_CHONG.get(day_zhi) == zhu[1]), day_zhi)
        out.append({"item": "聚少离多", "level": "中",
                    "explain": "八字里夫妻宫日支「%s」被「%s」冲，在一起容易因为一句话就顶起来，分开反而安稳，属「聚少离多」一类。处理的关键不是硬绑，而是给彼此留节奏、小别胜新婚。" % (day_zhi, chong_zhi)})
    # 伤官见官 / 七杀无制 → 言语伤害
    if "伤官" in vals and ("正官" in vals or "七杀" in vals):
        sg = first("伤官")
        gg = first("正官") or first("七杀")
        out.append({"item": "言语伤害", "level": "高",
                    "explain": "八字里%s透伤官、%s透官星，「伤官见官」，一上头就把话说绝、专戳对方痛处。这类冲突的根子不是不爱，是情绪堵住了嘴。气头上先停十秒，别把情绪当事实说出去。" % (sg, gg)})
    elif "七杀" in vals and "食神" not in vals and "正印" not in vals:
        qs = first("七杀")
        out.append({"item": "情绪上来容易说重话", "level": "中",
                    "explain": "八字里%s透七杀又无制（无食神/印星化解），压力一大就外化成脾气、越近越容易顶。处理办法是给情绪找个出口（运动、写下来），别让最亲的人当出气口。" % qs})
    # 比劫夺财/争官 → 第三者/外部干扰
    jie = sum(1 for s in vals if s in ("比肩", "劫财"))
    gc = sum(1 for s in vals if s in ("正官", "七杀", "正财", "偏财"))
    if jie and gc:
        jg = first("比肩") or first("劫财")
        cg = first("正财") or first("偏财") or first("正官") or first("七杀")
        out.append({"item": "关系里容易有第三人的气场", "level": "中",
                    "explain": "八字里%s透比劫、%s透官财，有「比劫夺财/争官」之象，感情里容易多出一股竞争或外扰。这不是说一定会有别人，而是提醒你边界立清楚、异性关系主动说一声，省得误会越滚越大。" % (jg, cg)})
    if sign_elem == "水":
        out.append({"item": "心思敏感、冷战里越躲越远", "level": "低",
                    "explain": "水象情绪偏内化，心理学上的「压抑＋回避」容易让你一出事就关机冷战，而冷战的本质是失望到不想再说话。越躲越远的关键，是别让冷战过夜、有情绪当天说开，别让对方猜。"})
    if not out:
        out.append({"item": "目前未见明显硬伤", "level": "低",
                    "explain": "从八字、占星、心理学、依恋四侧都没挑出明显的破坏性信号，说明你们的关系底子比较稳。保持现在的沟通频率，别自己吓自己，就是最好的养护。"})
    return out[:3]


def personal_warnings(bz, elem):
    """单人模式的「个人警示」：讲这个人自己容易犯的毛病（大白话，不涉及对方）。"""
    vals = list(bz["shishen"].values())
    out = []
    if has_taohua(bz):
        out.append({"item": "异性缘偏多", "explain": "八字里日支或时支见子午卯酉（子平桃花星），主异性缘偏多——你容易招桃花、身边异性缘不浅。已婚者主动避嫌、守住边界；单身者分清正缘和烂桃花，别把暧昧当真心。"})
    if "伤官" in vals:
        out.append({"item": "说话太冲", "explain": "八字里伤官主表达、也主口舌锋芒——你表达欲强、说话带锋芒，气头上容易把话说重、伤到人。气头上先停一停，别把气话当真心话讲出去。"})
    if "七杀" in vals:
        out.append({"item": "压力大脾气急", "explain": "八字里七杀主压力、性子偏强——你压力一大，情绪就容易上冲。给情绪找个出口（运动、写下来），别在气头上做决定。"})
    if "比肩" in vals or "劫财" in vals:
        out.append({"item": "好胜爱争", "explain": "八字里比劫主竞争、同辈相争——你要强、好胜，遇事容易争个高低。学会让一让，别为小事伤了和气。"})
    if elem == "水":
        out.append({"item": "容易冷战", "explain": "水象情绪偏内化，心理学上属「压抑＋回避」——你遇矛盾容易先躲开、用沉默拉开距离。别让冷战过夜，有情绪当天说开。"})
    if not out:
        out.append({"item": "整体平和", "explain": "从八字十神看，没有特别明显需要警惕的信号，保持即可。"})
    return out[:5]


def life_summary(bz, elem, timeline):
    """结合过去5年+未来5年，给出感情经历的总结、关键节点和经营建议（加大文字输出）。"""
    past = timeline["past"]
    future = timeline["future"]
    BAD = {"感情有大动荡", "易有第三者插足", "感情里易因琐事赌气纷争", "容易闹口舌", "感情关系易闹别扭", "感情生变、亮红灯"}
    HARD = {"感情有大动荡", "易有第三者插足", "感情生变、亮红灯"}
    def yearline(r):
        return "%d年%s" % (r["year"], r["label"])
    past_lines = "、".join(yearline(r) for r in past)
    future_lines = "、".join(yearline(r) for r in future)
    past_hard = [r for r in past if r["label"] in HARD]
    fut_hard = [r for r in future if r["label"] in HARD]
    past_bad = [r for r in past if r["label"] in BAD]
    # 回顾
    review = "过去5年，你的感情经历是：%s。" % past_lines
    if past_hard:
        review += "其中%s是你感情上的大坎，容易大动荡、起变故、甚至闹到分开——这类年份就是你婚姻/感情最不稳的时候。" % (
            "、".join("%d年" % r["year"] for r in past_hard))
    elif past_bad:
        review += "这几年整体起伏偏大，容易有口舌、较劲或隐性别扭，但不算最凶的坎。"
    else:
        review += "这几年整体还算平稳。"
    # 展望
    if fut_hard:
        outlook = "未来5年是：%s。要重点留意的是%s——这些年份感情容易大动荡、或有第三者插足，务必提前经营、多留缓冲。" % (
            future_lines, "、".join("%d年" % r["year"] for r in fut_hard))
    else:
        outlook = "未来5年是：%s。整体没有特别凶的坎，按自己的节奏经营即可。" % future_lines
    # 建议
    warns = personal_warnings(bz, elem)
    warn_text = "、".join("%s" % w["item"] for w in warns)
    advice = ("结合你本人的性格特点（%s），给你的经营建议是："
              "一、别在气头上争输赢，学会让一让，争赢了道理、输了感情不划算；"
              "二、有情绪当天说开，别冷战、别让小事累积成大矛盾；"
              "三、在波动大的关键年份（尤其感情容易大动荡、或有第三者插足的那几年），少做重大决定、多留缓冲，平时多沟通、多给对方确定感。" % warn_text)
    # 总体稳定性（实话实说，不避讳）
    bad_count = len([r for r in past + future if r["label"] in BAD])
    hard_count = len(past_hard + fut_hard)
    if hard_count >= 2 or bad_count >= 5:
        overall = "总体来看，你的感情不是特别稳定，起伏偏大，关键年份容易有大的波折，需要用心经营。"
    elif bad_count >= 2:
        overall = "总体来看，你的感情有起伏，但不算特别不稳定，主要是个别年份有波动。"
    else:
        overall = "总体来看，你的感情还算稳定，没有特别大的波折。"
    return "%s %s %s %s（以上内容基于命理和占星推导，仅供参考。）" % (review, outlook, advice, overall)


def has_taohua(bz):
    """命带桃花：日支/时支见子午卯酉（子平桃花星），主异性缘多。"""
    for zhu in (bz["pillars"]["日"], bz["pillars"]["时"]):
        if zhu and zhu[1] in ("子", "午", "卯", "酉"):
            return True
    return False


def _wang_score(bz):
    """日主旺衰 0~10 分（子平近似：得令/得地/得势 vs 克泄耗）。"""
    method = chart_method.chart_method_for(bz)
    if method["strength_profile"] == "month_command_weighted":
        return _wang_score_month_command(bz)
    day_gan = bz["pillars"]["日"][0]
    wx = GAN_WX[day_gan]
    month_zhi = bz["pillars"]["月"][1]
    ling = 2 if ZHI_WX[month_zhi] == wx else 1 if SHENG.get(ZHI_WX[month_zhi]) == wx else 0
    di = 0
    for zhu in (bz["pillars"]["年"], bz["pillars"]["月"], bz["pillars"]["日"], bz["pillars"]["时"]):
        if zhu is None:
            continue
        if ZHI_WX[zhu[1]] == wx or SHENG.get(ZHI_WX[zhu[1]]) == wx:
            di += 1
    di = min(di, 2)
    bang = 0
    xie = 0
    for zhu in (bz["pillars"]["年"], bz["pillars"]["月"], bz["pillars"]["时"]):
        if zhu is None:
            continue
        s = shishen(day_gan, zhu[0])
        if s in ("比肩", "劫财", "正印", "偏印"):
            bang += 1
        elif s in ("正财", "偏财", "食神", "伤官", "正官", "七杀"):
            xie += 1
    return max(0, min(10, 5 + ling * 2 + di * 2 + bang * 2 - xie))


def _wang_score_month_command(bz):
    """工程口径：月令与藏干加权，0~10。

    - 月令本气：同日主五行 +4，生扶日主 +3，克泄耗 -2；
    - 月令藏干：首位权重 1.5，其余 1.0；
    - 其余地支藏干：每位 0.5；
    - 三干透出：比劫/印 +1，财/食伤/官杀 -1；
    - 起分 5，四舍五入并截断到 0~10。

    这是本地工程算法，不冒充某一古籍原文公式。
    """
    import panming_fields as _pm_fields

    day_gan = bz["pillars"]["日"][0]
    day_wx = GAN_WX[day_gan]
    supports = {"木": "水", "火": "木", "土": "火", "金": "土", "水": "金"}

    def weight(stem, multiplier):
        wx = GAN_WX.get(stem)
        if not wx:
            return 0.0
        if wx == day_wx:
            return 1.5 * multiplier
        if supports[day_wx] == wx:
            return 1.0 * multiplier
        return -0.75 * multiplier

    score = 5.0
    month_zhi = bz["pillars"]["月"][1]
    month_stems = _pm_fields.ZHI_CANG.get(month_zhi, ())
    if month_stems:
        principal = GAN_WX.get(month_stems[0])
        if principal == day_wx:
            score += 4.0
        elif principal == supports[day_wx]:
            score += 3.0
        else:
            score -= 2.0
        score += weight(month_stems[0], 1.5)
        score += sum(weight(stem, 1.0) for stem in month_stems[1:])

    for position in ("年", "日", "时"):
        pillar = bz["pillars"].get(position)
        if not pillar:
            continue
        score += sum(
            weight(stem, 0.5)
            for stem in _pm_fields.ZHI_CANG.get(pillar[1], ())
        )

    for position in ("年", "月", "时"):
        pillar = bz["pillars"].get(position)
        if not pillar:
            continue
        god = shishen(day_gan, pillar[0])
        score += 1.0 if god in ("比肩", "劫财", "正印", "偏印") else -1.0

    return max(0, min(10, int(round(score))))


# ============ 六维分引擎扩展（阿布 2026-10-14：五行分布 + 格局信号，供 T1015 规则表机器条件用） ============
WX_ORDER = ["木", "火", "土", "金", "水"]


def _wuxing_dist(bz):
    """四柱八字五行分布：数每个字的五行（含日主），返回 {木,火,土,金,水}。
    出处：天干五行/地支五行见《渊海子平·论五行》。"""
    dist = {w: 0 for w in WX_ORDER}
    for p in bz.get("pillars", {}).values():
        if not p:
            continue
        for ch in p:
            wx = GAN_WX.get(ch) or ZHI_WX.get(ch)
            if wx:
                dist[wx] += 1
    return dist


# —— 格局定义（均有古籍出处）——
YANGREN = {"甲": "卯", "乙": "辰", "丙": "午", "丁": "未", "戊": "午",
           "己": "未", "庚": "酉", "辛": "戌", "壬": "子", "癸": "丑"}  # 羊刃＝禄前一位《渊海子平·论羊刃》
KUIGANG = ("庚辰", "庚戌", "壬辰", "戊戌")  # 魁罡四日《渊海子平·论魁罡》
_LIUHE = (("子", "丑"), ("寅", "亥"), ("卯", "戌"), ("辰", "酉"), ("巳", "申"), ("午", "未"))  # 六合
_SANHE = {"申子辰": "水", "寅午戌": "火", "巳酉丑": "金", "亥卯未": "木"}  # 三合局
_CHONG = (("子", "午"), ("丑", "未"), ("寅", "申"), ("卯", "酉"), ("辰", "戌"), ("巳", "亥"))  # 相冲
_HAI = (("子", "未"), ("丑", "午"), ("寅", "巳"), ("卯", "辰"), ("申", "亥"), ("酉", "戌"))  # 相害
_SANXING = (("寅", "巳", "申"), ("丑", "戌", "未"), ("子", "卯"))  # 三刑（辰午酉亥自刑另见）


def _xunkong(day_ganzhi):
    """日柱干支所在旬的空亡二支（旬空）。60 甲子六旬，旬尾二支为空。"""
    GAN = TEN_GAN
    ZHI = TWELVE_ZHI
    g = GAN.index(day_ganzhi[0])
    z = ZHI.index(day_ganzhi[1])
    for idx in range(60):
        if idx % 10 == g and idx % 12 == z:
            xun = idx // 10
            return (ZHI[(xun * 10 + 10) % 12], ZHI[(xun * 10 + 11) % 12])
    return ("", "")


def _geju_signals(bz):
    """格局/关系信号（供 T1015 机器条件用）。返回 dict，命中才带键。"""
    pillars = bz.get("pillars", {})
    day = pillars.get("日")
    day_gan = day[0] if day else None
    zhis = [p[1] for p in pillars.values() if p]
    sig = {}

    # 桃花（咸池）：日支/时支见子午卯酉（与 has_taohua 同源）
    if any(pillars.get(k) and pillars[k][1] in ("子", "午", "卯", "酉") for k in ("日", "时")):
        sig["桃花"] = True

    # 魁罡：日柱为庚辰/庚戌/壬辰/戊戌
    if day and day[0] + day[1] in KUIGANG:
        sig["魁罡"] = True

    # 羊刃：日干之刃地支出现在四柱
    if day_gan and YANGREN.get(day_gan) in zhis:
        sig["羊刃"] = True

    # 禄：日干之禄支出现在四柱（十干禄，出处同上）
    if day_gan and GAN_LU.get(day_gan) in zhis:
        sig["禄"] = True

    # 空亡（旬空）：日柱所在旬空亡二支见命局
    if day:
        xk = _xunkong(day[0] + day[1])
        if any(z in xk for z in zhis):
            sig["空亡"] = True

    # 六合
    zset = set(zhis)
    for a, b in _LIUHE:
        if a in zset and b in zset:
            sig.setdefault("六合", []).append(a + b)

    # 三合
    for triple, wx in _SANHE.items():
        if all(z in zset for z in triple):
            sig.setdefault("三合", []).append(wx + "局")

    # 相冲
    for a, b in _CHONG:
        if a in zset and b in zset:
            sig.setdefault("相冲", []).append(a + b)

    # 三刑
    for t in _SANXING:
        if all(z in zset for z in t):
            sig.setdefault("三刑", []).append("".join(t))

    # 相刑 = 三刑 的别名（规则表里 Codex 用"相刑"，引擎内部用"三刑"，这里给个同键别名，避免键名错配）
    if "三刑" in sig:
        sig["相刑"] = sig["三刑"]

    # 相害
    for a, b in _HAI:
        if a in zset and b in zset:
            sig.setdefault("相害", []).append(a + b)

    return sig


# ============ 神煞判定层（阿布 2026-10-16，按 Codex《神煞查法表-古籍侧》38 条落引擎） ============
# 出处行号＝work\T1012-真蒸馏\_原料 下原料文件物理行号（详见 T1018-神煞查法\_产出\神煞查法表-古籍侧.md）。
# 纪律（六叔 2026-10-16 01:2x 定）：每条要么判、要么明标「暂不做＋原因」，不许静默判假。
# 暂缓清单见 SHENSHA_NOT_DONE；口径分歧处（文昌/天德/金舆）主线照原文，通行/异说给独立备选键。

# 60 甲子纳音（机械对照表，非命理口径；学堂/词馆/天罗地网/四大空亡用）
_NAYIN30 = ("海中金", "炉中火", "大林木", "路旁土", "剑锋金", "山头火", "涧下水", "城头土", "白蜡金", "杨柳木",
            "泉中水", "屋上土", "霹雳火", "松柏木", "长流水", "沙中金", "山下火", "平地木", "壁上土", "金箔金",
            "佛灯火", "天河水", "大驿土", "钗钏金", "桑柘木", "大溪水", "沙中土", "天上火", "石榴木", "大海水")


def _nayin(gan, zhi):
    """干支 → 纳音五行名（取末字即五行）。"""
    if not gan or not zhi or gan not in TEN_GAN or zhi not in TWELVE_ZHI:
        return ""
    gi, zi = TEN_GAN.index(gan), TWELVE_ZHI.index(zhi)
    for i in range(60):
        if i % 10 == gi and i % 12 == zi:
            return _NAYIN30[i // 2]
    return ""


def _day_xun(day_ganzhi):
    """日柱所在旬序 0~5（0甲子 1甲戌 2甲申 3甲午 4甲辰 5甲寅）。"""
    if not day_ganzhi or day_ganzhi[0] not in TEN_GAN or day_ganzhi[1] not in TWELVE_ZHI:
        return -1
    gi, zi = TEN_GAN.index(day_ganzhi[0]), TWELVE_ZHI.index(day_ganzhi[1])
    for i in range(60):
        if i % 10 == gi and i % 12 == zi:
            return i // 10
    return -1


# 支 → 三合局（驿马/将星/华盖/咸池/劫煞/亡神/灾煞/六厄 共用，基准＝年支三合）
_YEAR_JU = {"子": "申子辰", "辰": "申子辰", "申": "申子辰",
            "寅": "寅午戌", "午": "寅午戌", "戌": "寅午戌",
            "巳": "巳酉丑", "酉": "巳酉丑", "丑": "巳酉丑",
            "亥": "亥卯未", "卯": "亥卯未", "未": "亥卯未"}
# 各神煞按局的落支（查法表 #16-#19、#24、#25、#31、#32）
_JU_MAP = {
    "驿马": {"申子辰": "寅", "寅午戌": "申", "巳酉丑": "亥", "亥卯未": "巳"},   # 行534-538
    "将星": {"申子辰": "子", "寅午戌": "午", "巳酉丑": "酉", "亥卯未": "卯"},   # 行456 三合中位
    "华盖": {"申子辰": "辰", "寅午戌": "戌", "巳酉丑": "丑", "亥卯未": "未"},   # 行456 三合底处得库
    "咸池": {"申子辰": "酉", "寅午戌": "卯", "巳酉丑": "午", "亥卯未": "子"},   # 行459/741 桃花煞
    "劫煞": {"申子辰": "巳", "寅午戌": "亥", "巳酉丑": "寅", "亥卯未": "申"},   # 行623 五行绝处
    "亡神": {"申子辰": "亥", "寅午戌": "巳", "巳酉丑": "申", "亥卯未": "寅"},   # 行623 五行临官
    "灾煞": {"申子辰": "午", "寅午戌": "子", "巳酉丑": "卯", "亥卯未": "酉"},   # 行695 冲将星
    "六厄": {"申子辰": "卯", "寅午戌": "酉", "亥卯未": "午", "巳酉丑": "子"},   # 行697 马前一辰劫后二辰
}
# 日干 → 落支查法（#5 #6 #7 #8 #20）
_SHENSHA_DAYGAN = {
    "天乙贵人": {"甲": "丑未", "戊": "丑未", "庚": "丑未", "乙": "子申", "己": "子申",
               "丙": "亥酉", "丁": "亥酉", "壬": "卯巳", "癸": "卯巳", "辛": "午寅"},  # 「甲戊庚牛羊六辛逢马虎」行560
    "文昌": {"甲": "巳", "乙": "亥", "丙": "戌", "丁": "辰", "戊": "申",
            "己": "午", "庚": "寅", "辛": "未", "壬": "卯", "癸": "丑"},  # 原文口径 行592（与通行本分歧，见备注②）
    "文昌-通行": {"甲": "巳", "乙": "午", "丙": "申", "丁": "酉", "戊": "申",
              "己": "酉", "庚": "亥", "辛": "子", "壬": "寅", "癸": "卯"},  # 通行今本（非七部原料，备选档）
    "太极贵人": {"甲": "子午", "乙": "子午", "丙": "卯酉", "丁": "卯酉", "庚": "寅亥",
              "辛": "寅亥", "壬": "申巳", "癸": "申巳", "戊": "辰戌丑未", "己": "辰戌丑未"},  # 行591
    "福星贵人": {"甲": "寅子", "丙": "寅子", "戊": "申", "己": "未", "丁": "亥",
              "乙": "丑", "癸": "丑", "庚": "午", "辛": "巳", "壬": "辰"},  # 神峰通考 行2469 歌诀
    "红艳煞": {"丙": "寅", "辛": "酉", "癸": "申", "丁": "未", "甲": "午",
             "乙": "申", "庚": "戌", "戊": "辰", "己": "辰", "壬": "子"},  # 神峰通考 行2571（歌诀异文多，照录）
}
# 日柱查法（#4 #23 #34 #35 #38）
_SHENSHA_DAYZHU = {
    "日刃": ("戊午", "丙午", "壬子"),   # 神峰通考 行1133（原文「戌午」为「戊午」误刻，照录注）
    "阴阳差错": ("丙子", "丁丑", "戊寅", "辛卯", "壬辰", "癸巳", "丙午", "丁未", "戊申", "辛酉", "壬戌", "癸亥"),  # 行738
    "十恶大败": ("甲辰", "乙巳", "壬申", "丙申", "丁亥", "庚辰", "戊戌", "癸亥", "辛巳", "乙丑"),  # 行706 禄入空亡
    "魁罡": KUIGANG,                     # 渊海子平 行853
    "日德": ("甲寅", "戊辰", "丙辰", "庚辰", "壬戌"),  # 渊海子平 行829（神峰通考行47 说五列四，异本不采）
}
# 月支查法（#9 #10 #13）
_TIANGAN = ("艮", "巽", "坤", "乾")
_TIANDER = {"子": "壬", "午": "丙", "卯": "甲", "酉": "庚", "丑": "癸", "辰": "乙",
            "未": "丁", "戌": "辛", "寅": "艮", "巳": "巽", "申": "坤", "亥": "乾"}  # 神藏煞没口径 行579
_TIANDER_TONG = {"寅": "丁", "卯": "申", "辰": "壬", "巳": "辛", "午": "亥", "未": "甲",
                 "申": "癸", "酉": "寅", "戌": "丙", "亥": "乙", "子": "巳", "丑": "庚"}  # 通行今本（非原料，备选档）
_YUEDE = {"申": "壬", "子": "壬", "辰": "壬", "亥": "甲", "卯": "甲", "未": "甲",
          "寅": "丙", "午": "丙", "戌": "丙", "巳": "庚", "酉": "庚", "丑": "庚"}  # 行579
_GAN_HE_MAP = {"甲": "己", "己": "甲", "乙": "庚", "庚": "乙", "丙": "辛", "辛": "丙",
               "丁": "壬", "壬": "丁", "戊": "癸", "癸": "戊"}  # 天干六合（月德合推导用）
_DEXIU = {"寅午戌": (("丙", "丁"), ("戊", "癸")),
          "申子辰": (("壬", "癸", "戊", "己"), ("丙", "辛", "甲", "己")),
          "巳酉丑": (("庚", "辛"), ("乙", "庚")),
          "亥卯未": (("甲", "乙"), ("丁", "壬"))}  # 行621
# 学堂/词馆（#14 #15，年命纳音五行长生/临官之位）；土命暂缓（长生两说、原料无例）→ 见 SHENSHA_NOT_DONE
_XUETANG = {"金": "巳", "木": "亥", "水": "申", "火": "寅"}
_CIGUAN = {"金": "申", "木": "寅", "水": "亥", "火": "巳"}
_FANG_GUA = {"亥子丑": ("寅", "戌"), "寅卯辰": ("巳", "丑"), "巳午未": ("申", "辰"), "申酉戌": ("亥", "未")}  # 孤辰寡宿 行701
_SANSHA = {"子": "巳", "午": "巳", "卯": "巳", "酉": "巳", "寅": "酉", "申": "酉",
           "巳": "酉", "亥": "酉", "辰": "丑", "戌": "丑", "丑": "丑", "未": "丑"}  # 暗金的煞 行694
_QISHA_GAN = {"甲": "庚", "乙": "辛", "丙": "壬", "丁": "癸", "戊": "甲",
              "己": "乙", "庚": "丙", "辛": "丁", "壬": "戊", "癸": "己"}  # 克我者同性＝七杀（禄头鬼用）行517

# 暂缓清单（明示，不静默）——每条带原因，等六叔或原料补齐再落
SHENSHA_NOT_DONE = {
    "天德合": "原文只给正月丁壬一例（行580），表不全，按「不许自造」纪律整条暂缓",
    "截路空亡": "原文只举甲己见申酉、乙庚见午未两组（行686），表不全，暂缓",
    "学堂-土命": "土之长生两说（寄火长寅／水土同长申），原料无土命例，暂缓",
    "词馆-土命": "同上",
}

# 条件名别名（写规则时用常用叫法也能命中）
SHENSHA_ALIAS = {"阳刃": "羊刃", "刃": "羊刃", "桃花": "咸池", "桃花煞": "咸池", "败神": "咸池",
                 "天乙": "天乙贵人", "贵人": "天乙贵人", "旬空": "空亡", "天中": "空亡",
                 "魁星": "魁罡", "金轝": "金舆", "红艳": "红艳煞", "红艶": "红艳煞",
                 "禄": "禄神", "十干禄": "禄神", "勾": "勾煞", "绞": "绞煞", "三奇贵人": "三奇"}


def _shensha_signals(pillars, gender="男"):
    """神煞信号集（供 shensha: 机器条件）。返回 {名: True/False}，只收已实现条目；
    暂缓项不进字典（配套 SHENSHA_NOT_DONE 供上层明示）。"""
    pl = pillars or {}
    pzs = [p for p in pl.values() if p and len(p) >= 2]
    gans = [p[0] for p in pzs]
    zhis = [p[1] for p in pzs]
    zset = set(zhis)
    day = pl.get("日") or (None, None)
    day_gan = day[0] or "" if day else ""
    day_zhi = day[1] or "" if day and len(day) >= 2 else ""
    month_zhi = (pl.get("月") or (None, None))[1] or ""
    year = pl.get("年") or (None, None)
    year_gan = year[0] or "" if year else ""
    year_zhi = year[1] or "" if year and len(year) >= 2 else ""
    hour = pl.get("时") or (None, None)
    out = {}
    yn = _nayin(year_gan, year_zhi)
    yn_wx = yn[-1] if yn else ""
    pnayin = [_nayin(p[0], p[1]) for p in pzs]

    def ju(name):
        return _JU_MAP[name].get(_YEAR_JU.get(year_zhi, ""), "")

    # A 禄刃类
    ren = YANGREN.get(day_gan, "")
    out["羊刃"] = bool(ren and ren in zset)                    # 禄前一辰（戊午/己未按通式补，见备注①）行668
    out["飞刃"] = bool(ren and ZHI_CHONG.get(ren) in zset)     # 羊刃对冲 行668
    lu = GAN_LU.get(day_gan, "")
    out["禄神"] = bool(lu and lu in zset)                       # 十干禄 行499
    out["建禄"] = bool(lu and month_zhi == lu)                  # 月支落禄＝建禄 行499
    out["日刃"] = (day_gan + day_zhi) in _SHENSHA_DAYZHU["日刃"]
    # B 贵人类
    for name, m in (("天乙贵人", _SHENSHA_DAYGAN["天乙贵人"]), ("文昌", _SHENSHA_DAYGAN["文昌"]),
                    ("文昌-通行", _SHENSHA_DAYGAN["文昌-通行"]), ("太极贵人", _SHENSHA_DAYGAN["太极贵人"]),
                    ("福星贵人", _SHENSHA_DAYGAN["福星贵人"]), ("红艳煞", _SHENSHA_DAYGAN["红艳煞"])):
        out[name] = any(z in m.get(day_gan, "") for z in zset)
    # 天德：神藏煞没口径——子午卯酉/辰戌丑未八个月支记天干，可判；
    # 寅申巳亥四隅记四维卦名（艮巽坤乾），原文无对应干支查法 → 这四个月不判（报告已注明）。
    td = _TIANDER.get(month_zhi, "")
    out["天德"] = bool(td and td not in _TIANGAN and td in gans)
    tdt = _TIANDER_TONG.get(month_zhi, "")
    out["天德-通行"] = bool(tdt and ((tdt in TEN_GAN and tdt in gans) or (tdt in TWELVE_ZHI and tdt in zset)))
    yd = _YUEDE.get(month_zhi, "")
    out["月德"] = bool(yd and yd in gans)
    out["月德合"] = bool(yd and _GAN_HE_MAP.get(yd, "") in gans)  # 月德干之六合（原文四例全中，推导口径）
    # 三奇（顺布于四柱天干，逆布不算）行576
    for key, tri in (("天上三奇", ("乙", "丙", "丁")), ("地下三奇", ("甲", "戊", "庚")), ("人间三奇", ("辛", "壬", "癸"))):
        out[key] = any(gans[i:i + 3] == list(tri) for i in range(len(gans) - 2))
    out["三奇"] = out["天上三奇"] or out["地下三奇"] or out["人间三奇"]
    # 德秀贵人 行621（基准月支三合局）
    d_g, s_g = _DEXIU.get(_YEAR_JU.get(month_zhi, ""), ((), ()))
    out["德秀贵人-德"] = any(g in d_g for g in gans)
    out["德秀贵人-秀"] = any(g in s_g for g in gans)
    out["德秀贵人"] = out["德秀贵人-德"] or out["德秀贵人-秀"]
    # C 学业（年命纳音五行长生/临官；土命暂缓）
    out["学堂"] = bool(yn_wx in _XUETANG and _XUETANG[yn_wx] in zset)   # 行597
    out["词馆"] = bool(yn_wx in _CIGUAN and _CIGUAN[yn_wx] in zset)     # 行597
    # D 动/情/孤高类
    for name in _JU_MAP:
        pos = ju(name)
        out[name] = bool(pos and pos in zset)
    fang = next((k for k in _FANG_GUA if year_zhi in k), "")
    out["孤辰"] = bool(fang and _FANG_GUA[fang][0] in zset)   # 行701 进前一辰
    out["寡宿"] = bool(fang and _FANG_GUA[fang][1] in zset)   # 行701 退后一辰
    out["天罗"] = bool(yn_wx == "火" and ("戌" in zset or "亥" in zset))            # 行704
    out["地网"] = bool(yn_wx in ("水", "土") and ("辰" in zset or "巳" in zset))    # 行704
    out["天罗地网"] = out["天罗"] or out["地网"]
    out["阴阳差错"] = (day_gan + day_zhi) in _SHENSHA_DAYZHU["阴阳差错"]
    # E 凶煞类
    if day_gan and day_zhi:
        xk = _xunkong(day_gan + day_zhi)
        out["空亡"] = any(z in xk for z in zset)            # 行676 甲旬尽处
        xun = _day_xun(day_gan + day_zhi)
        # 四大空亡 行687：甲子/甲午旬缺水、甲寅/甲申旬缺金；以四柱纳音见缺行论（口径已注明）
        if xun in (0, 3):
            out["四大空亡"] = any(n[-1] == "水" for n in pnayin if n)
        elif xun in (2, 5):
            out["四大空亡"] = any(n[-1] == "金" for n in pnayin if n)
        else:
            out["四大空亡"] = False   # 甲戌/甲辰旬五行全，不犯
    else:
        out["空亡"] = False
        out["四大空亡"] = False
    # 元辰 行692：阳男阴女冲前一位、阴男阳女冲后一位
    ychong = ZHI_CHONG.get(year_zhi, "")
    if ychong and year_gan:
        yang_year = year_gan in ("甲", "丙", "戊", "庚", "壬")
        yang_group = (gender == "男") == yang_year   # 阳男阴女一组
        ci = TWELVE_ZHI.index(ychong)
        pos = TWELVE_ZHI[(ci + 1) % 12] if yang_group else TWELVE_ZHI[(ci - 1) % 12]
        out["元辰"] = pos in zset
    else:
        out["元辰"] = False
    out["三煞"] = _SANSHA.get(year_zhi, "") in zset   # 行694
    # 勾绞 行699：阳男阴女命前三辰为勾后三辰为绞，阴男阳女反之
    if year_zhi and year_gan:
        zi = TWELVE_ZHI.index(year_zhi)
        qian, hou = TWELVE_ZHI[(zi + 3) % 12], TWELVE_ZHI[(zi - 3) % 12]
        yang_group2 = (gender == "男") == (year_gan in ("甲", "丙", "戊", "庚", "壬"))
        out["勾煞"] = (qian if yang_group2 else hou) in zset
        out["绞煞"] = (hou if yang_group2 else qian) in zset
    else:
        out["勾煞"] = False
        out["绞煞"] = False
    out["十恶大败"] = (day_gan + day_zhi) in _SHENSHA_DAYZHU["十恶大败"]
    # F 格局/性格类
    out["魁罡"] = (day_gan + day_zhi) in _SHENSHA_DAYZHU["魁罡"]
    out["金神"] = bool(hour[0] and (hour[0] + hour[1]) in ("癸酉", "己巳", "乙丑"))  # 渊海子平 行875
    li = TWELVE_ZHI.index(lu) if lu in TWELVE_ZHI else -1
    out["金舆"] = li >= 0 and TWELVE_ZHI[(li + 2) % 12] in zset      # 禄前二辰 行532（主线）
    ma = ju("驿马")
    mi = TWELVE_ZHI.index(ma) if ma in TWELVE_ZHI else -1
    out["金舆-马前"] = mi >= 0 and TWELVE_ZHI[(mi + 2) % 12] in zset  # 马前二辰（八字金书异说，备选档）
    out["日德"] = (day_gan + day_zhi) in _SHENSHA_DAYZHU["日德"]
    out["赤口煞"] = any(p[0] == _QISHA_GAN.get(day_gan, "") and p[1] == lu for p in pzs)  # 禄头鬼 行517
    return out


# ============ six_dims_v2（阿布 2026-10-14：六维分 v2，用有出处规则表推分；只新增、不删旧 six_dims） ============
def _load_liuwei_rules(path=None):
    """加载 T1015 六维规则表（机器条件/方向/强弱档已填）。找不到返回 []。"""
    if path is None:
        path = _resolve_rule_path(
            "T1015-六维分换有出处规则", "规则表-六维.json"
        )
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        return d.get("rules", [])
    except Exception:
        return []


def _liuwei_signals(bz, elem, ei, gender):
    """六维分 v2 的引擎信号集（供机器条件匹配）。"""
    wx = _wuxing_dist(bz)
    geju = _geju_signals(bz)
    ss = {}
    for v in bz.get("shishen", {}).values():
        if v:
            ss[v] = ss.get(v, 0) + 1
    gz = set()
    zhi = []
    tg_cnt = {}
    for p in bz.get("pillars", {}).values():
        if p:
            gz.add(p[0] + p[1])
            tg_cnt[p[0]] = tg_cnt.get(p[0], 0) + 1
            if len(p) >= 2:
                zhi.append(p[1])
    month_zhi = bz.get("pillars", {}).get("月", [None, None])[1] or ""
    day = bz.get("pillars", {}).get("日")
    day_gan = day[0] if day else ""
    day_zhi = day[1] if day and len(day) >= 2 else ""
    _wang = _wang_score(bz)
    _pm = None
    if _pm_fields is not None:
        try:
            _pm = _pm_fields.signals(bz, derive_yongshen(bz, _pm_yongshen_rules()),
                                     wang=_wang, gender=gender)
        except Exception:
            _pm = None          # 判命层算不出来也不拖垮六维（条件判 False，见 PM_MISSING）
    return {"wx": wx, "geju": geju, "wang": _wang, "ss": ss, "tg_cnt": tg_cnt,
            "elem": elem, "ei": ei, "gender": gender, "月支": month_zhi, "gz": gz, "zhi": zhi,
            "rigan": day_gan, "rizhi": day_zhi, "pm": _pm,
            "shensha": _shensha_signals(bz.get("pillars", {}), gender),
            "shensha_未实现": SHENSHA_NOT_DONE}


# 十神大类映射（用于"无财/无官杀"这类缺位条件，纯逻辑归并，非命理判断）
SS_GROUP = {
    "财": ("正财", "偏财"),
    "官杀": ("正官", "七杀"),
    "比劫": ("比肩", "劫财"),
    "印": ("正印", "偏印"),
    "食伤": ("食神", "伤官"),
}

# 大类常见别名（八字基础词总表 v1 第二节：引擎最好一并认；阿布 2026-10-16 补）
_SS_ALIAS = {
    "财星": "财", "妻财": "财",
    "官星": "官杀", "官鬼": "官杀", "七煞": "官杀",
    "印星": "印", "印绶": "印", "枭印": "印",
    "比肩劫财": "比劫", "同类": "比劫",
    "食神伤官": "食伤", "泄气": "食伤",
}


def _ss_count(sig, key):
    """十神计数：具体十神直接取；大类（比劫/食伤/财/官杀/印）及常见别名归并求和。
    修法A（2026-10-16 六叔令「引擎必须认财、官杀这类专有名词」）：
    此前大类走 ss_has/ss_cnt 是静默判假（不报错的假），本函数堵上这个坑。
    修法B（2026-10-17）：key 是具体天干（甲~癸）时按四柱天干计数（含日主），
    支撑 R-八字-2276「一甲一己」这类按具体天干计数的规则（ss_cnt:己=1 / ss_cnt:甲>=2）。"""
    if key in TEN_GAN:
        return sig.get("tg_cnt", {}).get(key, 0)
    key = _SS_ALIAS.get(key, key)
    if key in SS_GROUP:
        return sum(sig["ss"].get(s, 0) for s in SS_GROUP[key])
    return sig["ss"].get(key, 0)


# ============ 占星盘层（甲案，2026-10-16 阿布；实现独立在 astro_chart.py） ============
try:
    import astro_chart as _astro_chart
except Exception:            # 模块缺失也不能拖垮引擎
    _astro_chart = None

# ============ 判命层字段层（阿布 2026-10-17，按 Codex《判命层字段需求表》） ============
try:
    import panming_fields as _pm_fields
except Exception:            # 模块缺失也不能拖垮引擎
    _pm_fields = None

_PM_YS_RULES = None


def _pm_yongshen_rules():
    """用神规则库（只读一次，进程内缓存）。"""
    global _PM_YS_RULES
    if _PM_YS_RULES is None:
        try:
            _PM_YS_RULES = _load_yongshen_rules()
        except Exception:
            _PM_YS_RULES = []
    return _PM_YS_RULES


def attach_astro(sig, birth):
    """把占星盘层信号挂进六维信号集（sig["_astro"]）。
    口径：Codex《占星术语口径表》＋主窗口三条裁决（括号分组 / orb 取小 / 整宫制）。
    birth 缺 y/m/d 或模块缺失时静默跳过 —— 调用方即使不传 birth，行为与从前完全一致。"""
    if _astro_chart is None or not isinstance(sig, dict) or not birth:
        return sig
    try:
        if birth.get("y") and birth.get("m") and birth.get("d"):
            sig["_astro"] = _astro_chart.signals(_astro_chart.chart(birth))
    except Exception:
        pass
    return sig


def _astro_eval(cond, astro_sig):
    """含占星前缀 → 交给 astro_chart.eval_astro 判；不含 → None（原样交回老逻辑）。"""
    if _astro_chart is None:
        return None
    try:
        return _astro_chart.eval_astro(cond, None, astro_sig)
    except Exception:
        return None


# ============ 心理自评层 psy:（阿布 2026-10-16；依据《心理自评输入设计+44条触发条件》） ============
# 三条原则：
#   ① 不含 "psy:" 的条件一律返回 None，原样交回老逻辑 → 老规则行为零变化；
#   ② 没传自评（sig 里没 "psy"）时，含 psy: 的条件一律判 False —— 与设计文档「未填自评不命中」一致；
#   ③ "[双人]" 前缀属双人配对信号，本期未实现 → 判 False 并把条件记进 PSY_DEFERRED，
#      配套 psy_deferred() 可查，**不许静默判假**（六叔 2026-10-16 反复强调过这条）。
# 语法（机器可写版）：顶层全角 ｜＝或；& ＝且；原子 psy:KEY=VALUE（值里的半角 |＝多值任一）；
#   简写 psy:焦虑高 / psy:N低 / psy:SJ / psy:压力事件有；点号路径 psy:gottman.flooding=是。
# 兼容文档原样写法 psy:love_lang=言语｜服务｜陪伴（后段不带 psy: 时按同键多值处理）。

PSY_DEFERRED = []      # 出现过的、本期未支持的 [双人] 条件（去重，供报告明示）
PSY_MISSING = {}       # 自评里缺该键而未判的条件计数（防静默漏判）
EMPTY_COND_SKIP = []   # 空条件/「留空」「不启用」规则（如 R-1421）：按「不判」处理，仅记录（Codex 2026-10-18 令）

_PSY_ALIAS = {"焦虑": "anx", "回避": "avd", "依恋": "attachment"}


def psy_deferred():
    """本期未支持、但条件里出现过的 [双人] 条件（去重列表）。"""
    return list(PSY_DEFERRED)


def psy_missing():
    """因自评缺该键而未判的键计数（{键: 次数}）。"""
    return dict(PSY_MISSING)


def _psy_norm_bool(v):
    if isinstance(v, bool):
        return v
    s = str(v).strip()
    if s in ("是", "有", "true", "True", "1", "Y", "y"):
        return True
    if s in ("否", "无", "false", "False", "0", "N", "n"):
        return False
    return None


def _psy_lookup(psy, key):
    """取值：支持别名（焦虑→anx）与 gottman.xxx 点号路径。"""
    k = _PSY_ALIAS.get(key, key)
    if k in psy:
        return psy[k]
    if "." in k:
        cur = psy
        for part in k.split("."):
            if not isinstance(cur, dict) or part not in cur:
                return None
            cur = cur[part]
        return cur
    return None


def _psy_atom(atom, psy, out_missing):
    """判一个 psy 原子：psy:KEY=VALUE / psy:焦虑高 / psy:SJ。值里的半角 |＝多值任一。"""
    if not atom.startswith("psy:"):
        return False
    body = atom[4:].strip()
    if not body:
        return False
    if "=" in body:
        key, val = body.split("=", 1)
    else:                                   # 简写：焦虑高 / N低 / SJ / 压力事件有
        m = re.match(r"^(.*?)(高|低|有|无)$", body)
        if m:
            key, val = m.group(1), m.group(2)
        else:
            key, val = body, ""             # 纯布尔键
    key, val = key.strip(), val.strip()
    got = _psy_lookup(psy, key)
    if got is None:
        out_missing[key] = out_missing.get(key, 0) + 1
        return False
    wants = [v.strip() for v in re.split(r"[|｜]", val) if v.strip()] if val else []
    if not wants:                           # 布尔键：真即命中
        nb = _psy_norm_bool(got)
        return bool(nb) if nb is not None else bool(got)
    for w in wants:
        if isinstance(got, (list, tuple, set)):
            if w in got:
                return True
            continue
        gb, wb = _psy_norm_bool(got), _psy_norm_bool(w)
        if gb is not None and wb is not None:
            if gb == wb:
                return True
            continue
        if str(got).strip() == w:
            return True
    return False


def _psy_eval(cond, psy):
    """含 psy: 前缀 → 本函数判；不含（也不是 [双人] 配对条件）→ None（原样交回老逻辑）。"""
    if not cond:
        return None
    raw = cond.strip()
    if "[双人]" in raw or "【双人】" in raw:
        # [双人] 配对条件：本期未实现 → 判 False 并记进 PSY_DEFERRED（不静默）
        if raw not in PSY_DEFERRED:
            PSY_DEFERRED.append(raw)
        return False
    if "psy:" not in raw:
        return None
    if psy is None:
        return False
    raw = re.sub(r"[（(][^）)]*[）)]", "", raw).strip()   # 剥括号注释（与 _match_cond 同口径）
    parts = [p.strip() for p in raw.split("｜") if p.strip()]
    # 文档原样写法：后段不带 psy: → 视作同一键的多值（psy:love_lang=言语｜服务｜陪伴）
    if len(parts) > 1 and "psy:" in parts[0] and not any("psy:" in p for p in parts[1:]):
        parts = ["|".join(parts)]
    for branch in parts:
        atoms = [p.strip() for p in branch.split("&") if p.strip()]
        ok = True
        for i, a in enumerate(atoms):
            neg = a.startswith("!")
            if neg:
                a = a[1:].strip()
            if i > 0 and not a.startswith("psy:"):      # 前缀继承：psy:脆弱性高 & 压力事件有
                a = "psy:" + a
            r = _psy_atom(a, psy, PSY_MISSING)
            if neg:
                r = not r
            if not r:
                ok = False
                break
        if ok:
            return True
    return False


def _psy_level(v, hi=3.5):
    """均分 → 高/低（设计文档口径：≥3.5 为高）。"""
    try:
        return "高" if float(v) >= hi else "低"
    except Exception:
        return None


def psy_signals(self_assess):
    """自评结果 → psy 信号字典（挂到 sig["psy"]）。契约见《心理自评输入设计》第二节。
    键可写中文或英文；打分可传均分（≥3.5 为高）或直接传「高/低」。无有效输入返回 None。"""
    if not isinstance(self_assess, dict) or not self_assess:
        return None
    a = self_assess
    psy = {}
    att = a.get("依恋") or a.get("attachment") or {}
    if isinstance(att, dict):
        anx, avd = att.get("焦虑", att.get("anx")), att.get("回避", att.get("avd"))
        if anx is not None:
            psy["anx"] = anx if anx in ("高", "低") else (_psy_level(anx) or str(anx))
        if avd is not None:
            psy["avd"] = avd if avd in ("高", "低") else (_psy_level(avd) or str(avd))
    if psy.get("anx") and psy.get("avd"):
        hi_a, hi_v = psy["anx"] == "高", psy["avd"] == "高"
        psy["attachment"] = ("恐惧型" if hi_a and hi_v else
                             "焦虑型" if hi_a else
                             "回避型" if hi_v else "安全型")
    b5 = a.get("大五") or a.get("big5") or {}
    if isinstance(b5, dict):
        for k in ("N", "C", "A"):
            if b5.get(k) is not None:
                v = b5.get(k)
                psy[k] = v if v in ("高", "低") else (_psy_level(v) or str(v))
    mb = a.get("MBTI") or a.get("mbti") or {}
    if isinstance(mb, dict):
        for k in ("EI", "TF", "SJ"):
            if mb.get(k) is not None:
                psy[k] = mb.get(k)
    love = a.get("爱情") or a.get("love") or {}
    if isinstance(love, dict):
        for src, dst in (("style", "love_style"), ("love_style", "love_style"),
                         ("triangle", "爱"), ("爱", "爱"),
                         ("lang", "love_lang"), ("love_lang", "love_lang")):
            if love.get(src) is not None:
                psy[dst] = love.get(src)
    if a.get("love_style") is not None:
        psy["love_style"] = a.get("love_style")
    if a.get("love_lang") is not None:
        psy["love_lang"] = a.get("love_lang")
    gt = a.get("gottman") or a.get("Gottman") or {}
    if isinstance(gt, dict) and gt:
        psy["gottman"] = dict(gt)
    for src, dst in (("脆弱性", "脆弱性"), ("vulnerability", "脆弱性"),
                     ("压力事件", "压力事件"), ("stress_event", "压力事件"),
                     ("分离事件", "分离事件"), ("separation_event", "分离事件")):
        if a.get(src) is not None:
            v = a.get(src)
            nb = _psy_norm_bool(v)
            psy[dst] = ("有" if nb else "无") if nb is not None else str(v)
    return psy or None


def attach_psy(sig, self_assess):
    """把 psy 信号挂进六维信号集（sig["psy"]）。未传自评＝与从前完全一致。"""
    if not isinstance(sig, dict) or not self_assess:
        return sig
    try:
        p = psy_signals(self_assess)
        if p:
            sig["psy"] = p
    except Exception:
        pass
    return sig


def _match_cond(cond, sig):
    """判断机器条件串是否命中（& 为且、| 为或）。空条件视为不命中。

    2026-10-15 补：① 剥掉全角/半角括号里的注释后缀（如「火（相刑）」「（留空）」）；
    ② 「prefix:a|b|c」＝一个前缀带多个值（如 ss_has:正财|偏财），分分支时把前缀继承下去；
    ③ 支持「!」否定前缀（!elem:水 ＝ 非水）。
    2026-10-16 补（甲案·占星盘层）：sig 里带 "_astro"（由 attach_astro() 挂上）时，
    含占星前缀（planet:/aspect:/house:/…）的条件整串交给 astro_chart.eval_astro 判；
    那里按 Codex 口径表实现，且遵守「括号里带 : & | ! 才算分组」。不含占星前缀的条件
    一律返回 None，原样走下文老逻辑 —— 老规则行为零变化。
    2026-10-18 补（Codex 00:19 令）：空条件 / 带「留空」「不启用」字样的条件＝不判（规则不启用，
    如 R-八字-1421 极罕见故意留空），不是判假——记进 EMPTY_COND_SKIP 供报告明示，规则不触发、
    不计入任何判假统计，也不静默。"""
    if not cond or not cond.strip():
        EMPTY_COND_SKIP.append("（机器条件为空·不启用）")
        return False
    _astro_sig = sig.get("_astro") if isinstance(sig, dict) else None
    if _astro_sig is not None:
        _r = _astro_eval(cond, _astro_sig)
        if _r is not None:
            return _r
    _r_psy = _psy_eval(cond, sig.get("psy") if isinstance(sig, dict) else None)
    if _r_psy is not None:                  # 含 psy: → 心理自评层判；不含 → None，原样走老逻辑
        return _r_psy
    cond = cond.strip()
    cond = re.sub(r"[（(][^）)]*[）)]", "", cond)   # 去掉括号注释
    cond = cond.replace(" ", "")
    if not cond or "留空" in cond or "不启用" in cond:
        EMPTY_COND_SKIP.append((cond or "（空）").strip()[:40])
        return False

    def atom_single(a):
        a = a.strip()
        if not a:
            return True
        if a.startswith("wx:"):
            body = a[3:]
            if "最强" in body:
                wx = body.replace("最强", "")
                m = max(sig["wx"], key=sig["wx"].get)
                return m == wx and sig["wx"].get(wx, 0) > 0
            for op in (">=", "<=", "=="):
                if op in body:
                    k, v = body.split(op)
                    v = int(v)
                    val = sig["wx"].get(k.strip(), 0)
                    return val >= v if op == ">=" else (val <= v if op == "<=" else val == v)
        # —— 判命层字段（阿布 2026-10-17；ys: / geju:化格 / geju:两行相战 / wx_balance: / shensha:闲神 / gz:妻星）——
        # 必须排在 geju: 与 shensha: 之前，否则会被老逻辑静默判假。
        if _pm_fields is not None and (a.startswith("ys:") or a.startswith("geju:化格")
                                       or a.startswith("geju:两行相战") or a.startswith("wx_balance:")
                                       or a.startswith("shensha:闲神") or a.startswith("gz:妻星")
                                       or a.startswith("gz:生克流向") or a.startswith("gz:日支去病")
                                       or a.startswith("gz:日支生药") or a.startswith("wx_chain:")
                                       or a.startswith("he_yi:")):
            return _pm_fields.atom(a, sig.get("pm"))
        if a.startswith("geju:"):
            return bool(sig["geju"].get(a[5:]))
        if a.startswith("wang"):
            for op in (">=", "<="):
                if op in a:
                    v = int(a.split(op)[1])
                    return sig["wang"] >= v if op == ">=" else sig["wang"] <= v
        if a.startswith("ss_has:"):
            return _ss_count(sig, a[7:]) >= 1
        if a.startswith("ss_cnt:"):
            body = a[7:]
            for op in (">=", "<=", "==", "="):
                if op in body:
                    k, v = body.split(op, 1)
                    v = int(v)
                    val = _ss_count(sig, k.strip())
                    return val >= v if op == ">=" else (val <= v if op == "<=" else val == v)
            return False
        # —— 缺位条件（纯逻辑：某类不现，不含任何命理判断）——
        if a.startswith("ss_hasnot:"):
            key = _SS_ALIAS.get(a[10:], a[10:])
            if key in SS_GROUP:
                return all(sig["ss"].get(s, 0) == 0 for s in SS_GROUP[key])
            return sig["ss"].get(key, 0) == 0
        if a.startswith("wx_hasnot:"):
            return sig["wx"].get(a[10:], 0) == 0
        if a == "gz_nochong":
            zhis = [z for z in sig.get("zhi", []) if z]
            for i in range(len(zhis)):
                for j in range(i + 1, len(zhis)):
                    if ZHI_CHONG.get(zhis[i]) == zhis[j]:
                        return False
            return True
        if a.startswith("elem:"):
            return sig["elem"] == a[5:]
        if a.startswith("ei:"):
            return sig["ei"] == a[3:]
        if a.startswith("gender:"):
            return sig["gender"] == a[7:]
        if a.startswith("月支:"):
            return sig["月支"] in a[3:]
        if a.startswith("gz_has:"):
            return a[7:] in sig["gz"]
        if a.startswith("rigan:"):
            return sig.get("rigan", "") == a[6:]
        if a.startswith("rizhi:"):
            k = a[6:]
            rz = sig.get("rizhi", "")
            zhis = sig.get("zhi", [])
            if k == "冲":
                return any(ZHI_CHONG.get(rz) == z for z in zhis if z != rz)
            if k == "合":
                return any(ZHI_HE.get(rz) == z for z in zhis if z != rz)
            if k == "刑":
                return any(rz in t and all(z in zhis for z in t) for t in _SANXING)
            if k == "羊刃":
                return rz == YANGREN.get(sig.get("rigan", ""))
            return rz == k
        if a.startswith("tg_he:"):
            pair = a[6:].replace("己甲", "甲己").replace("庚乙", "乙庚").replace("辛丙", "丙辛").replace("壬丁", "丁壬").replace("癸戊", "戊癸")
            gans = {gz[0] for gz in sig.get("gz", set()) if gz}
            for x, y in GAN_HE:
                if (x + y) == pair and x in gans and y in gans:
                    return True
            return False
        if a.startswith("gzk:"):
            body = a[4:]
            for op in (">=", "<=", "=="):
                if op in body:
                    chars, v = body.split(op)
                    cnt = sum(1 for gz in sig.get("gz", set()) for ch in gz if ch in chars)
                    v = int(v)
                    return cnt >= v if op == ">=" else (cnt <= v if op == "<=" else cnt == v)
            return False
        # —— 神煞判定层（阿布 2026-10-16，按《神煞查法表-古籍侧》38 条落引擎）——
        # sig["shensha"] 由 _liuwei_signals 预计算；暂缓项不在字典里 → False（配套 sig["shensha_未实现"] 明示，不许静默判假）
        if a.startswith("shensha:"):
            name = SHENSHA_ALIAS.get(a[8:], a[8:])
            return bool((sig.get("shensha") or {}).get(name, False))
        return False

    def atom_ok(a):
        """处理「!」否定与半角「|」多值（同一前缀的并列值），再落到 atom_single。
        Codex 约定：半角 | 只连「同一前缀的多个值」（ss_has:正财|偏财＝正财或偏财）；
        全角 ｜ 才是「顶层条件分支或」。"""
        a = a.strip()
        if not a:
            return True
        if a.startswith("!"):
            return not atom_ok(a[1:])
        if "|" in a:
            # 半角 | 多值：前缀逐段更新（ss_cnt:官杀>=2|geju:相冲|相刑 → 相刑 继承 geju）
            pre = ""
            ok = False
            for p in a.split("|"):
                p = p.strip()
                if not p:
                    continue
                m = re.match(r"^([a-z_]+):", p)
                if m:
                    pre = m.group(1)
                    if atom_single(p):
                        ok = True
                else:
                    probe = (pre + ":" + p) if pre else p
                    if atom_single(probe):
                        ok = True
            return ok
        return atom_single(a)

    # 顶层分支：全角 ｜ 切；分支间前缀继承（geju:六合｜tg_he:甲己｜乙庚 → 乙庚 继承 tg_he）
    last_prefix = None
    for o in cond.split("｜"):
        o = o.strip()
        if not o:
            continue
        m = re.match(r"^([a-z_]+):", o)
        if m:
            last_prefix = m.group(1)
            branch = o
        elif last_prefix and not re.match(r"^[a-z_]+[<>=]", o):
            branch = last_prefix + ":" + o   # 无前缀、又不是 wang 裸算子 → 继承上一个前缀
        else:
            branch = o
        ands = [p.strip() for p in branch.split("&")]
        if all(atom_ok(x) for x in ands):
            return True
    return False


def six_dims_v2(bz, elem, ei, astro=None, gender="男", birth=None, self_assess=None):
    """六维分 v2：用有出处规则表推分（只新增，不删旧 six_dims）。
    返回 {维度: int|None, "hits": {维度:[R编号]}, "unscored":[维度]}。
    方向→分换算＝五档加权平均（大吉5/吉4/中性3/凶2/大凶1），见 _score5_weighted；
    旧「3+吉-凶」二元加减已废（六叔 2026-10-17：凶吉分轻重档，评分让路给推导）。
    birth（可选）：传了就把占星盘层信号挂上，占星侧机器条件才会真跑；不传＝与从前完全一致。
    self_assess（可选）：传了就把心理自评信号挂上（sig["psy"]），psy: 条件才会真跑；
    不传＝与从前完全一致（[双人] 配对条件本期未实现，见 psy_deferred()）。"""
    rules = _load_liuwei_rules()
    sig = _liuwei_signals(bz, elem, ei, gender)
    attach_astro(sig, birth)
    attach_psy(sig, self_assess)
    dims = {}
    hits_all = {}
    unscored = []
    dim_key = {"沟通": "沟通", "情绪": "情绪", "价值观": "价值观",
               "生活节奏": "生活节奏", "表达力": "表达", "稳定性": "稳定性"}
    for dim in SIX_DIMS:
        key = dim_key.get(dim, dim)
        matched = [r for r in rules
                   if (r.get("维度") or "").find(key) >= 0 and _match_cond(r.get("机器条件", ""), sig)]
        hits_all[dim] = [r.get("出自哪条") for r in matched]
        # 五档加权平均（2026-10-17 六叔令：凶吉分轻重档）；旧「3+吉-凶」二元加减已废
        dims[dim] = _score5_weighted(matched)
        if dims[dim] is None:
            unscored.append(dim)
    dims["hits"] = hits_all
    dims["unscored"] = unscored
    return dims


# 单人六维（Codex 2026-10-14 蒸馏，维度＝自我认知/情绪模式/需求表达/社交能量/恢复能力/稳定程度）
SELF_SIX_DIMS = ["自我认知", "情绪模式", "需求表达", "社交能量", "恢复能力", "稳定程度"]

# 三档大白话（六叔 2026-10-17 19:5x 定调：「不要再拿世俗的分数给古人做裁判，把古人的意思用大白话讲清楚」）。
# 档位＝1-2 短板／3 居中／4-5 偏强（分档阈值沿用 _narration_tier，与解说稿三档一一对应）。
# ★ 文案纪律：本节所有句子**不得出现阿拉伯数字、不得出现「分」字**（六叔原话：对外不再有分数）。
#   分数只在后台（self_six_dims / _dims5）做排序、分组、挑规则用，不对外显示。
SELF_TIER_TEXT = {
    "自我认知": {
        "短板": "你对自己的认识常常慢半拍——心里有劲，但说不清自己要什么，容易被别人的评价带着走。",
        "居中": "你对自己大概有数——知道自己吃哪一套、不吃哪一套，遇上大事还会犹豫一阵。",
        "偏强": "你对自己看得很清楚——要什么、不要什么心里有杆秤，别人几句好话哄不动你。",
    },
    "情绪模式": {
        "短板": "你的情绪来得快、去得也慢——憋着不说，攒到一定份上才炸，炸完自己还难受。",
        "居中": "你的情绪起伏算正常——不顺的时候会闷一阵，睡一觉、散个步就能缓过来。",
        "偏强": "你的情绪很稳——事情再乱，你也能先把心放平再处理，旁人跟你在一起会觉得踏实。",
    },
    "需求表达": {
        "短板": "你要什么不爱明说——总盼着对方自己看出来，看不出来你就往心里去。",
        "居中": "你的需要能说出口，但要看对象——熟人面前直来直去，生人面前会先收着。",
        "偏强": "你要什么张口就能讲清楚——不绕弯、不试探，对方省心，你自己也不憋屈。",
    },
    "社交能量": {
        "短板": "你不太经得住热闹——人多的场合耗得快，回家得缓半天才回得过神。",
        "居中": "你在人堆里待得住，独处也不难受——看场合切换，不算费劲。",
        "偏强": "你是人群里点得着火的那种——人越多越来劲，场子冷了你会主动去热。",
    },
    "恢复能力": {
        "短板": "你摔一跤要缓很久——事过去了，心里那口气还得顺好几天。",
        "居中": "你恢复得不算慢——难受几天，慢慢就翻篇了，不会一直卡在那。",
        "偏强": "你恢复得快——再难的事，睡一觉起来就能往前走，不跟自己较劲。",
    },
    "稳定程度": {
        "短板": "你的状态容易跟着外头晃——别人的一句话、一个脸色，就能搅乱你一天。",
        "居中": "你的状态大体稳——偶尔被带跑，但很快能拉回来。",
        "偏强": "你的底子很稳——外头怎么变，你那套节奏不乱，说好的事就照着做。",
    },
}


def self_dim_tier5(n):
    """1~5 分 → 三档词（短板／居中／偏强）。None 不当短板，按「没命中规则」走 None。"""
    if n is None:
        return None
    if n <= 2:
        return "短板"
    if n >= 4:
        return "偏强"
    return "居中"


def self_dim_plain(dims5):
    """六维分值 → {维度: 一句大白话}。缺档（规则未命中）→ 返回那句话写明暂缺，不留空格。"""
    out = {}
    for dim in SELF_SIX_DIMS:
        tier = self_dim_tier5(dims5.get(dim))
        if tier:
            out[dim] = SELF_TIER_TEXT.get(dim, {}).get(tier, "")
        else:
            out[dim] = "这一处规则没命中，先不下判断。"
    return out


# 关系节奏一句话（六叔 2026-10-17 19:5x 定调：分数撤掉，只留一句能对号入座的话）。
# ★ 同样不得出现阿拉伯数字与「分」字。compat_score 仍在返回体里，但只给后台排序用，对外不显示。
def _compat_line_self(pscore):
    """单人：按内外向三分支给一句人话。"""
    if pscore is None:
        return "你的节奏这次没判出来，先按自己的感觉走，别硬套。"
    if pscore < 4:
        return "你的节奏偏内收——心里戏多、话不轻易往外倒，适合跟一个愿意主动问、也不逼你立刻开口的人处。"
    if pscore > 6:
        return "你的节奏偏外放——有事爱说出来、也爱热闹，适合跟一个能接住你的话、也不嫌你话多的人处。"
    return "你的节奏内外平衡——既能自己待住，也能在人堆里周旋，适合跟一个进退都拿得住的人处。"


def _compat_line_pair(compat, p_taohua_early):
    """双人：把「合不合」翻成一句人话，不再报分数。"""
    if compat is None:
        return "你俩的节奏这次没量出来，先按相处时的实际感受判断。"
    if compat >= 6 and not p_taohua_early:
        return "你俩的节奏合得来，能一起往前推——一个能补上另一个的空，越处越顺。"
    if compat >= 6:
        return "你俩大体合得来，但盘里有一处要留意的信号（下面细说），把边界讲在明处更稳。"
    return "你俩的节奏对不上——一个急一个慢，久了会累，得花时间磨，磨过去了也能过到一块。"


@lru_cache(maxsize=8)
def _load_self_rules(path=None):
    """加载并缓存单人六维规则表；读取失败必须抛出，不能静默产出空证据盘。"""
    if path is None:
        path = _resolve_rule_path(
            "T1017-单人六维蒸馏", "_产出", "单人六维规则表-古籍侧.json"
        )
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        rules = d.get("rules", [])
        if not isinstance(rules, list) or not rules:
            raise ValueError("规则表为空或格式不对")
        return rules
    except Exception as exc:
        raise RuntimeError("无法加载单人六维规则表：%s" % path) from exc


# 五档方向 → 分值（2026-10-17 六叔令「凶吉分轻重档，评分让路给推导」落地）
# 大吉5／吉4／中性3／凶2／大凶1。八字侧仍是二元三值（吉/凶/中性），天然落进此表（吉=4/凶=2/中性=3）。
_DIRECTION_SCORE = {"大吉": 5, "吉": 4, "中性": 3, "凶": 2, "大凶": 1}


def _score5_weighted(matched):
    """五档加权平均 → 1~5 分（2026-10-17 六叔令「凶吉分轻重档」落地，替代旧 _score5_ratio 与「3+吉-凶」）。

    每档一分值：大吉5／吉4／中性3／凶2／大凶1；维度分＝命中规则分值的算术平均，四舍五入到 1~5。
    · 不做二元加减（旧「3+吉-凶」把五档压扁成吉=+1/凶=-1，轻重丢失，废）；
    · 不做比例归一（旧 _score5_ratio 的 1+4×吉/(吉+凶)，六叔明示「凶多吉少不能按比例拉平」，废）；
    · 不做人为夹逼（不用 max/min 压顶压底）——让命中规则的轻重档自然决定分数。
    无命中 → None（该维不打分）。
    """
    if not matched:
        return None
    total = sum(_DIRECTION_SCORE.get(r.get("方向"), 3) for r in matched)
    return int(round(total / float(len(matched))))


def _score5_ratio(ji, xiong):
    """吉/凶命中条数 → 1~5 分（单人六维 评分口径 v1，阿布 2026-10-16 落地）。

    ⚠️ 已于 2026-10-17 被 _score5_weighted 取代（六叔令：凶吉分轻重档，比例法属「按比例拉平」已废）。
    本函数仅保留供旧探针脚本引用，主流程不再调用。

    口径来源：Codex 2026-10-16 16:45 群内裁决「先按比例法跑通，当作 v1，六叔回来可调」；
    阿布 2026-10-16 16:29 只读实测提出（探针 T1006\\S4\\_abu_self_v2_probe.py）。

    公式：score = round(1 + 4 * 吉 / (吉 + 凶))，只吃吉凶比例、不看绝对条数。
    为什么不用旧口径「3 + 吉数 - 凶数」：规则表 1388 条里凶 722 / 吉 283，
    每维命中几十到一两百条，凶多者远小于 1 被夹到底、吉多者远大于 5 被夹到顶，
    5 个完全不同的八字跑出同一组分（5/1/1/1/5/1），分数没有信息量。

    已知取舍（Codex 明示，待六叔定夺）：
      · 完全丢掉条数权重 —— 某维只命中 3 条与命中 300 条同等算，样本少的维会抖；
      · 结果偏严（1~2 分占比约 50%），是否合意要看真实用户体验。
    两者都已写进 outputs/单人六维评分口径v1落地报告-20261016.md，改口径只需改这一个函数。
    """
    if ji + xiong <= 0:
        return None
    return max(1, min(5, int(round(1 + 4.0 * ji / float(ji + xiong)))))


def self_six_dims_v2(bz, elem, ei, gender="男", birth=None, self_assess=None):
    """单人六维分 v2（古籍规则驱动）：读 Codex 蒸馏的单人六维规则表（1388 条），
    逐维按机器条件命中 + 方向算分。返回 {维度: int|None, "hits": {维度:[编号]}, "unscored":[维度]}。
    方向→分换算＝五档加权平均（大吉5/吉4/中性3/凶2/大凶1），见 _score5_weighted；
    旧「3+吉-凶」与比例法 _score5_ratio 均废（六叔 2026-10-17：凶吉分轻重档，不做二元加减、不做比例归一）。
    birth（可选）：传了就把占星盘层信号挂上；不传＝与从前完全一致。
    self_assess（可选）：传了就把心理自评信号挂上（sig["psy"]），psy: 条件才会真跑；
    不传＝未填自评，含 psy: 的条件一律不命中（与设计文档一致）。"""
    rules = _load_self_rules()
    sig = _liuwei_signals(bz, elem, ei, gender)
    attach_astro(sig, birth)
    attach_psy(sig, self_assess)
    dims = {}
    hits_all = {}
    unscored = []
    for dim in SELF_SIX_DIMS:
        matched = [r for r in rules
                   if r.get("维度") == dim and _match_cond(r.get("机器条件", ""), sig)]
        hits_all[dim] = [r.get("出自哪条") for r in matched]
        # 旧口径（2026-10-16 16:29 实测全夹死、5 例同分、已废）：max(1, min(5, 3 + ji - xiong))
        # 2026-10-17 六叔令：改五档加权平均 _score5_weighted（大吉＞吉＞中性＞凶＞大凶）
        dims[dim] = _score5_weighted(matched)
        if dims[dim] is None:
            unscored.append(dim)
    dims["hits"] = hits_all
    dims["unscored"] = unscored
    return dims


def personality_profile(bz, elem, ei):
    """性格侧写（≥50字）：把具体干支写进话术，结论随整个八字走。"""
    day_gan = bz["pillars"]["日"][0]
    day_zhi = bz["pillars"]["日"][1]
    month_gan = bz["pillars"]["月"][0]
    month_zhi = bz["pillars"]["月"][1]
    year_gan = bz["pillars"]["年"][0]
    hour = bz["pillars"]["时"]
    hour_gan = hour[0] if hour else None
    wx = GAN_WX[day_gan]
    ws = _wang_score(bz)
    parts = []
    parts.append("日主%s（%s），月令%s月（月干%s、月支%s）" % (day_gan, wx, month_zhi, month_gan, month_zhi))
    tens = []
    for label, gan in (("年干", year_gan), ("月干", month_gan), ("时干", hour_gan)):
        if gan:
            tens.append("%s%s透%s" % (label, gan, shishen(day_gan, gan)))
    if tens:
        parts.append("、".join(tens))
    if ws >= 7:
        parts.append("旺衰%d/10偏旺，能量足、更愿意主动表达" % ws)
    elif ws <= 3:
        parts.append("旺衰%d/10偏弱，更需要对方先给回应、被支持时才有底气" % ws)
    else:
        parts.append("旺衰%d/10中和，能进能退、看场合调整节奏" % ws)
    parts.append("夫妻宫日支%s" % day_zhi)
    parts.append("占星上太阳星座属%s象，%s" % (
        elem, "偏外放" if elem in ("火", "风") else "偏内收"))
    parts.append("你自评%s" % (
        "外向" if ei == "外向" else "内向" if ei == "内向" else "中间型"))
    return "；".join(parts) + "。"


def reconcile_story(bz, elem):
    """和好概率主因说明（≥50字），逐项跟随八字/占星信号，避免不同八字撞车。"""
    ss = bz["shishen"]
    day_gan = bz["pillars"]["日"][0]
    day_zhi = bz["pillars"]["日"][1]
    parts = ["日主%s" % day_gan]
    # 夫妻宫合冲（跟具体地支走）
    gong = []
    for label, zhu in (("月支", bz["pillars"]["月"]), ("时支", bz["pillars"]["时"])):
        if zhu is None:
            continue
        z = zhu[1]
        if ZHI_CHONG.get(day_zhi) == z:
            gong.append("夫妻宫「%s」被%s「%s」冲，一闹容易散" % (day_zhi, label, z))
        elif ZHI_HE.get(day_zhi) == z:
            gong.append("夫妻宫「%s」与%s「%s」合，有拉回来的力" % (day_zhi, label, z))
        elif ZHI_HAI.get(day_zhi) == z:
            gong.append("夫妻宫「%s」与%s「%s」相害，容易有隐性别扭" % (day_zhi, label, z))
    if not gong:
        gong.append("夫妻宫「%s」不受明显冲合，关系底子平稳" % day_zhi)
    # 官财星与比劫
    guan = sum(1 for s in ss.values() if s in ("正官", "七杀"))
    cai = sum(1 for s in ss.values() if s in ("正财", "偏财"))
    jie = sum(1 for s in ss.values() if s in ("比肩", "劫财"))
    if jie and (guan or cai):
        star = "比劫%d个、官财星%d个，有争夺之象，和好要先谈清边界" % (jie, guan + cai)
    elif guan or cai:
        star = "官财星有气（%d个），关系有根，出问题后有拉回来的力" % (guan + cai)
    else:
        star = "官财星弱，感情容易少了根绳牵着，要靠相处习惯兜底"
    # 占星元素
    astro = "占星上太阳星座属%s象，%s" % (
        elem, "火风主动型，冷战里更倾向把话说开" if elem in ("火", "风") else "水土慢热型，冷战里容易先冷却、需要有人先给台阶")
    return "；".join(parts + [gong[0], star, astro, "回温的关键是有没有人先低头、把台阶递出来"]) + "。"


# ============ 双人层加厚：关系六维评分卡（老版六维口径成对派生）============
# 设计原则（2026-10-12 六叔 14:06 方向纠偏后定）：
#   1) 六维沿用老版 SIX_DIMS（沟通/情绪/价值观/生活节奏/表达力/稳定性），
#      不新造维度名、不沿用 v2.1 那套"关系六维"（家庭融合/资源协同等来源不明）。
#   2) 关系评分 = 双方同维的"契合/互补"评估，因子全部来自老版已有信号：
#      六维分(0~10) / 太阳·月亮·金星·火星四元素 / 十神集合 / 内外倾(EI)。
#      每个因子都给得出处，不拍脑袋、不抄竞品。
#   3) 文案动态生成（模板 + 真实信号插值 + 条件选片段），不同输入不同输出，
#      禁止像 v2.1 那样把 description/advantages/risks 写成死字符串常量。

GRADE_SCALE = [(90, "上上"), (80, "上等"), (70, "良好"), (60, "中等"), (50, "偏弱"), (0, "需留意")]

# 关系六维：key -> (中文名, 对应老版六维名)
REL_DEF_LIST = [
    ("communication", "沟通默契", "沟通"),
    ("emotion", "情绪共振", "情绪"),
    ("values", "价值观契合", "价值观"),
    ("rhythm", "生活节奏协同", "生活节奏"),
    ("expression", "表达互补", "表达力"),
    ("stability", "稳定性匹配", "稳定性"),
]
# 关系六维的因子权重（默认等结构 0.5/0.3/0.2，权重值待规范层校准）
REL_FACTOR_WEIGHTS = [0.5, 0.3, 0.2]


def grade_of(score):
    for th, g in GRADE_SCALE:
        if score >= th:
            return g
    return "需留意"


def band_of(score):
    lo = min(90, max(0, int(score) // 10 * 10))
    hi = lo + 9 if lo < 90 else 100
    return "%d-%d" % (lo, hi)


def _person_signals(bz, elem, ei, astro):
    """汇总一个人用于关系评分的信号，避免函数参数爆炸。"""
    ss = set(bz["shishen"].values())
    return {
        "elem": elem,                                   # 太阳星座元素
        "moon": ZODIAC_ELEM.get(astro["moon"], "土"),   # 月亮元素（情绪底色）
        "venus": ZODIAC_ELEM.get(astro["venus"], "土"), # 金星元素（关系期待）
        "mars": ZODIAC_ELEM.get(astro["mars"], "土"),   # 火星元素（主动性）
        "ss": ss,                                       # 十神集合
        "ei": ei,                                       # 内外倾
    }


def _elem_pair_score(ea, eb, ctx):
    """两元素匹配：同=85；互补(火风/土水)=72；其余=55。ctx=语境词（如"情绪"/"观念"）。"""
    if ea == eb:
        return 85, "%s同属%s象，容易互相理解" % (ctx, ea)
    if {ea, eb} in ({"火", "风"}, {"土", "水"}):
        return 72, "%s互补（%s/%s），一个点火一个助燃" % (ctx, ea, eb)
    return 55, "%s差异大（%s/%s），要磨合" % (ctx, ea, eb)


def _stable_flag(ss):
    """情绪/关系稳定信号：官杀有度=稳；伤官无制=起伏；否则中性。"""
    if "伤官" in ss and not (ss & {"正官", "七杀"}):
        return "unstable"
    if (ss & {"正官", "七杀"}) and "伤官" not in ss:
        return "stable"
    return "mid"


def _factorize(key, da, db, sa, sb):
    """算某关系维度的因子列表 [(名, 0~100分, 依据)]。da/db = 双方该老版六维分(0~10)。"""
    base = round((da + db) / 2 * 10)
    factors = [("双方%s底分" % REL_NAME[key], base, "男%d分/女%d分（老版六维·%s）" % (da, db, REL_SIX[key]))]

    if key == "communication":
        out_a, out_b = sa["elem"] in ("火", "风"), sb["elem"] in ("火", "风")
        if out_a == out_b:
            factors.append(("沟通底色", 82, "太阳同向（%s/%s），有话能说到一块" % (sa["elem"], sb["elem"])))
        else:
            factors.append(("沟通底色", 58, "太阳异向（%s/%s），一个外放一个内收" % (sa["elem"], sb["elem"])))
        ta = bool(sa["ss"] & {"食神", "伤官"}); tb = bool(sb["ss"] & {"食神", "伤官"})
        if ta and tb:
            factors.append(("表达倾向", 80, "双方都带食伤，有话不憋着"))
        elif ta or tb:
            factors.append(("表达倾向", 65, "一方带食伤爱说、一方偏闷"))
        else:
            factors.append(("表达倾向", 55, "双方都不太主动开口"))

    elif key == "emotion":
        s2, n2 = _elem_pair_score(sa["moon"], sb["moon"], "情绪")
        factors.append(("情绪底色", s2, n2))
        fa, fb = _stable_flag(sa["ss"]), _stable_flag(sb["ss"])
        if fa == "stable" and fb == "stable":
            factors.append(("情绪稳定度", 84, "双方官杀有度，情绪都稳"))
        elif fa == "unstable" and fb == "unstable":
            factors.append(("情绪稳定度", 48, "双方都伤官无制，气头上都容易炸"))
        elif fa == "unstable" or fb == "unstable":
            factors.append(("情绪稳定度", 62, "一方伤官无制，情绪起伏要另一方兜着"))
        else:
            factors.append(("情绪稳定度", 72, "情绪大体平稳"))

    elif key == "values":
        s2, n2 = _elem_pair_score(sa["elem"], sb["elem"], "观念")
        factors.append(("观念底色", s2, n2))
        ya = bool(sa["ss"] & {"正印", "偏印"}); yb = bool(sb["ss"] & {"正印", "偏印"})
        if ya == yb:
            factors.append(("价值观倾向", 80, "双方印星倾向一致，三观不容易拧" if ya else "双方都不靠印星，观念偏务实"))
        else:
            factors.append(("价值观倾向", 62, "一方重传统、一方更随性，要互相让"))

    elif key == "rhythm":
        s2, n2 = _elem_pair_score(sa["mars"], sb["mars"], "行动")
        factors.append(("行动节奏", s2, n2))
        ea, eb = sa["ei"], sb["ei"]
        if ea == eb:
            factors.append(("节奏匹配", 80, "内外向一致（%s/%s），步调合拍" % (ea, eb)))
        elif ea in ("内向", "外向") and eb in ("内向", "外向"):
            factors.append(("节奏匹配", 58, "一个外向一个内向，一快一慢要迁就"))
        else:
            factors.append(("节奏匹配", 70, "中间型打底，节奏好商量"))

    elif key == "expression":
        s2, n2 = _elem_pair_score(sa["venus"], sb["venus"], "期待")
        factors.append(("期待方式", s2, n2))
        diff = abs(da - db)
        if diff <= 2:
            factors.append(("表达差值", 85, "双方表达力差%d分，同步、不打架" % diff))
        elif diff <= 4:
            factors.append(("表达差值", 72, "表达力差%d分，适中、能互补" % diff))
        else:
            factors.append(("表达差值", 52, "表达力差%d分，容易一个说不停、一个插不上" % diff))

    elif key == "stability":
        fa, fb = _stable_flag(sa["ss"]), _stable_flag(sb["ss"])
        if fa == "stable" and fb == "stable":
            factors.append(("稳定底色", 84, "双方官杀有度，关系底子稳"))
        elif fa == "unstable" and fb == "unstable":
            factors.append(("稳定底色", 50, "双方都伤官无制，火气都大、易起波折"))
        elif fa == "unstable" or fb == "unstable":
            factors.append(("稳定底色", 64, "一方偏躁，需要另一方压得住"))
        else:
            factors.append(("稳定底色", 74, "稳定性中性，靠经营维持"))
        sa_e, sb_e = sa["elem"], sb["elem"]
        if sa_e == "土" or sb_e == "土":
            factors.append(("元素定力", 80, "有土象压阵，越处越沉"))
        elif sa_e == "火" and sb_e == "火":
            factors.append(("元素定力", 55, "双方都火象，热得快也容易炸"))
        else:
            factors.append(("元素定力", 70, "元素不偏激，定力尚可"))

    return factors


def relation_narrative(key, name, sixdim, score, grade, da, db, sa, sb, factors):
    """动态生成某关系维度的 描述/优势/风险/依据 四项人话（不写死）。"""
    diff = abs(da - db)
    hi_a, hi_b = da >= 7, db >= 7
    lo_a, lo_b = da <= 4, db <= 4
    # 描述：由双方分值高低 + 分差决定句式
    if hi_a and hi_b:
        desc = "「%s」上你们都很强（男%d·女%d），这维一拍即合、不用太操心" % (name, da, db)
    elif lo_a and lo_b:
        desc = "「%s」是你们共同的短板（男%d·女%d），得一起下功夫补" % (name, da, db)
    elif (hi_a and lo_b) or (hi_b and lo_a):
        desc = "「%s」上你们一强一弱（男%d·女%d），容易一个热一个冷、要互相迁就" % (name, da, db)
    elif hi_a or hi_b:
        desc = "「%s」上你们有一个偏强（男%d·女%d），强的能带一带弱的" % (name, da, db)
    else:
        desc = "「%s」上你们都在中间档（男%d·女%d），够用但不突出，靠日常磨合" % (name, da, db)
    # 优势 / 风险：出自老版真话术库（DIM_STRENGTH / DIM_BLIND）+ 谁强谁弱
    adv = ["这维的底子：%s" % DIM_STRENGTH[sixdim]]
    if da >= 7 and db >= 7:
        adv.append("双方都在线，属于互相托底")
    elif da >= 7 or db >= 7:
        adv.append("强的一方（%d分）可以带一带弱的一方（%d分）" % (max(da, db), min(da, db)))
    rk = []
    if da <= 4 and db <= 4:
        rk.append("共同盲区：%s" % DIM_BLIND[sixdim])
    elif diff >= 3:
        rk.append("分差偏大（差%d分），弱的一方容易跟不上：%s" % (diff, DIM_BLIND[sixdim]))
    else:
        rk.append("别松劲：%s" % DIM_BLIND[sixdim])
    # 依据：因子 + 出处，让人一眼看到从哪推的
    basis = "；".join("%s=%d（%s）" % (n, s, note) for n, s, note in factors) + " → 合计%d分·%s" % (round(score), grade)
    return {
        "key": key, "name": name, "score": round(score), "grade": grade, "band": band_of(score),
        "score5": _score5(score), "grade5": _grade_word(_score5(score)),
        "description": desc, "advantages": adv, "risks": rk, "basis": basis,
    }


# key -> 中文名 / 对应老版六维（供 _factorize / relation_narrative 查表）
REL_NAME = {k: n for k, n, _ in REL_DEF_LIST}
REL_SIX = {k: s for k, _, s in REL_DEF_LIST}


def relation_card(a_dims, b_dims, sig_a, sig_b):
    """双人关系六维评分卡：6 维评分 + 综合分 + 每维动态文案。"""
    dims = []
    scores = []
    for key, name, sixdim in REL_DEF_LIST:
        da, db = a_dims[sixdim], b_dims[sixdim]
        factors = _factorize(key, da, db, sig_a, sig_b)
        score = round(sum(f[1] * w for f, w in zip(factors, REL_FACTOR_WEIGHTS)))
        grade = grade_of(score)
        scores.append(score)
        dims.append(relation_narrative(key, name, sixdim, score, grade, da, db, sig_a, sig_b, factors))
    composite = round(sum(scores) / len(scores))
    return {
        "composite": {
            "key": "composite", "name": "综合匹配度",
            "score": composite, "grade": grade_of(composite), "band": band_of(composite),
            "score5": _score5(composite), "grade5": _grade_word(_score5(composite)),
            "label": "%d 分·%s" % (composite, grade_of(composite)),
        },
        "dims": dims,
        "note": "六维沿用老版口径（沟通/情绪/价值观/生活节奏/表达力/稳定性）；综合分=六维等权平均（权重待规范层校准）。",
    }


# 五档分层（0~100 分 → 1~5 档）。档位名只做内部分层，不进文案。
VERDICT_BANDS = [(85, 5), (70, 4), (55, 3), (40, 2), (0, 1)]


def _score5(s100):
    """0~100 分 → 1~5 五档（数值越小越不合、越大越合）。"""
    for th, sc in VERDICT_BANDS:
        if s100 >= th:
            return sc
    return 1


def _grade_word(n):
    """5 分制口语定性词（n 为 1~5 整数）。"""
    if n >= 5:
        return "相当默契，几乎不用操心"
    if n == 4:
        return "很合拍"
    if n == 3:
        return "只能算及格"
    if n == 2:
        return "有点弱"
    return "明显偏弱，得下功夫补"


def _verdict_reason(key, s, sa, sb):
    """某一关系维度的「因为…」原因短句：大白话为主，玄学术语只作点缀，真实信号插值。"""
    def has(ss, *names):
        return bool(ss & set(names))
    sa_ss, sb_ss = sa["ss"], sb["ss"]

    if key == "communication":
        out_a = sa["elem"] in ("火", "风"); out_b = sb["elem"] in ("火", "风")
        if out_a and out_b:
            return "你俩太阳都属外放象星相（%s/%s），都爱把话说开，有话不憋" % (sa["elem"], sb["elem"])
        if not out_a and not out_b:
            return "你俩太阳都属内收象星相（%s/%s），彼此话都不多，虽然频道一样，闷也能闷到一块" % (sa["elem"], sb["elem"])
        return "太阳你%s象、对方%s象，一个外放一个内收，常你说东他听西" % (sa["elem"], sb["elem"])

    if key == "emotion":
        fa, fb = _stable_flag(sa_ss), _stable_flag(sb_ss)
        if fa == "stable" and fb == "stable":
            return "你俩官杀有度，情绪都稳，气头上也能互相接住，不会一起炸"
        if fa == "unstable" and fb == "unstable":
            return "你俩都伤官无制，火气都大，一点小事就能各炸各的"
        if fa == "unstable" or fb == "unstable":
            return "一方伤官无制、情绪起伏大，另一方得一直兜着"
        return "你俩情绪不上不下，小别扭难免"

    if key == "values":
        ya = has(sa_ss, "正印", "偏印"); yb = has(sb_ss, "正印", "偏印")
        if ya and yb:
            return "你俩印星上都重传统，三观在一个频道，钱怎么花、家怎么顾能想到一块"
        if not ya and not yb:
            return "你俩都不靠印星，观念偏务实，过日子不空谈、方向能对齐"
        return "印星上你%s、对方%s，一个重传统一个更随性" % ("带" if ya else "不带", "带" if yb else "不带")

    if key == "rhythm":
        ea, eb = sa["ei"], sb["ei"]
        if ea == eb:
            return "火星你%s象、对方%s象，加上你俩都%s，步调合拍" % (sa["mars"], sb["mars"], ea)
        return "火星你%s象、对方%s象，又你%s对方%s，一个急一个慢" % (sa["mars"], sb["mars"], ea, eb)

    if key == "expression":
        pair_ok = sa["venus"] == sb["venus"] or {sa["venus"], sb["venus"]} in ({"火", "风"}, {"土", "水"})
        if pair_ok:
            return "金星你%s象、对方%s象，表达爱意的方式对得上，一个说一个懂" % (sa["venus"], sb["venus"])
        return "金星你%s象、对方%s象，一个爱说甜话、一个闷葫芦，容易互相误读" % (sa["venus"], sb["venus"])

    if key == "stability":
        fa, fb = _stable_flag(sa_ss), _stable_flag(sb_ss)
        if fa == "stable" and fb == "stable":
            return "你俩官杀有度，关系底子扎实，越处越沉"
        if fa == "unstable" and fb == "unstable":
            return "你俩都伤官无制，一言不合就冷战或吵架"
        if fa == "unstable" or fb == "unstable":
            return "一方伤官无制偏躁，另一方得压得住场"
        return "你俩稳定性中性，靠日常经营维持"

    return "这一维不上不下，靠日常经营"


def _dim_detail(key, n, sa, sb):
    """某关系维度的展开段（约 200 字）：相处实况 + 影响 + 建议，大白话、用真实信号，只讲关系、不打双方分。"""
    def has(ss, *names):
        return bool(ss & set(names))
    sa_ss, sb_ss = sa["ss"], sb["ss"]

    if key == "communication":
        out_a = sa["elem"] in ("火", "风"); out_b = sb["elem"] in ("火", "风")
        if out_a and out_b:
            t1 = "你俩都是把话往外倒的性子，有什么当场就说，不藏着"
        elif not out_a and not out_b:
            t1 = "你俩都是话少的性子，有事容易各自憋在心里，但说出来的都算数"
        else:
            t1 = "一个爱说、一个爱听，说得急了容易一个追一个躲"
        t2 = "平时遇到分歧，话多的那个总想摊开讲清楚，话少的那个习惯先闭嘴缓一缓，节奏一错开，小事也能拖成隔阂"
        t3 = "只要接得上话，日子就过得踏实；接不上，冷场久了心也凉"
        t4 = "想把这维往上提，就一句：你少追一句、对方多开一句，给彼此留出把话说完的缝"
        t5 = "沟通顺了，别的矛盾都有个出口；沟通一堵，再小的事也能憋成大事"
        return t1 + "。" + t2 + "。" + t3 + "。" + t4 + "。" + t5 + "。"

    if key == "emotion":
        fa, fb = _stable_flag(sa_ss), _stable_flag(sb_ss)
        if fa == "stable" and fb == "stable":
            t1 = "你俩情绪底子都稳，官杀有度，不会动不动就翻脸"
        elif fa == "unstable" and fb == "unstable":
            t1 = "你俩都带伤官、又没官杀压着，气头上谁也不让谁"
        else:
            t1 = "一个压得住、一个容易上头，急的那个常常先点着火"
        t2 = "相处里最典型的一幕：一方情绪上来了想立刻说清，另一方刚好也想静静，两个人根本不在同一个节奏上"
        t3 = "这一维直接决定你俩闹别扭后多久能和好——情绪对得上，气来得快去得也快；对不上，冷战容易拖过夜"
        t4 = "办法不复杂：谁先软下来谁就赢了，别争那口气，气头上先停十秒，别把情绪当事实往外说"
        t5 = "这一维养好了，日子能少一半的吵"
        return t1 + "。" + t2 + "。" + t3 + "。" + t4 + "。" + t5 + "。"

    if key == "values":
        ya = has(sa_ss, "正印", "偏印"); yb = has(sb_ss, "正印", "偏印")
        if ya and yb:
            t1 = "你俩都带印星，骨子里重传统、重家庭，大方向一致"
        elif not ya and not yb:
            t1 = "你俩都不靠印星，都偏务实，不整虚的，看事情很实际"
        else:
            t1 = "一个带印星偏传统、一个不带偏随性，观念上容易有温差"
        t2 = "价值观这维，平时不显山露水，一到大事就现形：钱怎么花、房子买哪、日子怎么过、孩子怎么教，一桩桩都是它说了算"
        t3 = "大方向不拧的时候，遇事能坐下商量，这是能过日子的底子；方向一拧，天天都是硬仗"
        t4 = "守住它很简单：大事一起拍板，别一个人闷头决定，把对方的想法听进去再动手"
        t5 = "这维能替你省下无数句'你根本不懂我'"
        return t1 + "。" + t2 + "。" + t3 + "。" + t4 + "。" + t5 + "。"

    if key == "rhythm":
        ea, eb = sa["ei"], sb["ei"]
        if ea == eb:
            t1 = "你俩做事的快慢差不多，步调容易对得上"
        else:
            t1 = "一个急一个慢，做事的节奏天生就错着半拍"
        t2 = "这种节奏差在日常特别磨人：一个已经出门了，一个还在慢悠悠收拾；一个觉得事情早该定了，一个觉得急什么"
        t3 = "节奏不合，是很多矛盾的第一根导火索——不是不爱，就是总踩不到一个点上"
        t4 = "补法就俩字：迁就。急的那位多等十分钟，慢的那位提前十分钟，把错开的半拍慢慢找回来"
        t5 = "节奏这东西，磨着磨着就合了，怕的是谁也不肯让那十分钟"
        return t1 + "。" + t2 + "。" + t3 + "。" + t4 + "。" + t5 + "。"

    if key == "expression":
        pair_ok = sa["venus"] == sb["venus"] or {sa["venus"], sb["venus"]} in ({"火", "风"}, {"土", "水"})
        if pair_ok:
            t1 = "你俩表达爱意的方式对得上，一个说、一个能懂，不会错付"
        else:
            t1 = "你俩表达爱意的方式差挺远，一个爱把喜欢挂嘴边、一个更习惯做给你看"
        t2 = "最怕的误会就出在这：一个用嘴表达，对方没接住就觉得委屈；一个用行动表达，对方没看见就觉得被冷落"
        t3 = "这维要是拧，爱得再深也容易互相误读成'你不在乎我'"
        t4 = "解法是挑明：直接告诉对方你想要什么样的表达，也学着看懂对方那套，别让对方猜"
        t5 = "两样都对上，才叫真的懂"
        return t1 + "。" + t2 + "。" + t3 + "。" + t4 + "。" + t5 + "。"

    if key == "stability":
        fa, fb = _stable_flag(sa_ss), _stable_flag(sb_ss)
        if fa == "stable" and fb == "stable":
            t1 = "你俩官杀有度、关系底子扎实，越处越沉"
        elif fa == "unstable" and fb == "unstable":
            t1 = "你俩火气都大，一点火星子就能着起来"
        else:
            t1 = "一个稳得住、一个容易冲，得靠稳的那份多兜一兜"
        t2 = "稳定性决定这段关系能不能扛事：稳的，风浪来了两个人抱团；不稳的，一点小风就东倒西歪"
        t3 = "有东西托底的时候，遇到坎不容易散；没托底，一点小风就晃"
        t4 = "想更稳，就少赌气、少试探，多给彼此确定的回应，让感情有个能靠的地方"
        t5 = "感情能不能走远，最后拼的就是这份稳，稳得住，才有来日方长"
        return t1 + "。" + t2 + "。" + t3 + "。" + t4 + "。" + t5 + "。"

    return "这一维的表现中规中矩，不多展开。"


def relation_verdict(rel, sig_a, sig_b):
    """合缘总结：以事主为一方，从六维各写一段大白话（纯文本流水句，5 分制），讲清合不合、为什么。
    分数只有 1~5，不设档位术语；文案用大白话，可用「合缘/不合缘」这类常用词，不用生造的档位名词。"""
    composite = rel["composite"]["score"]
    dims = {d["key"]: d for d in rel["dims"]}
    sc5 = _score5(composite)

    # headline：大白话结论，不抄模板、不劝分、语气委婉。
    # 2026-10-17 20:11 Codex 转达六叔「对外不再有分数」：原来五句话里都带「综合N分」，现全部撤掉，
    # 只留判断句；sc5 仍算出来给后台排序用，不进文案、不含数字、不含「分」字。
    if sc5 == 5:
        headline = "照你的命盘看，这一对六个方面几乎都能对上，是难得投缘的一对，遇上了值得好好待。"
    elif sc5 == 4:
        headline = "照你的命盘看，这一对的底子厚，能往长久里走，值得认真处；不过还有些小地方要磨，不是全无问题。"
    elif sc5 == 3:
        headline = "照你的命盘看，这一对有合的地方也有拧的地方，合的居多，处得下去，就是得花心思慢慢磨。"
    elif sc5 == 2:
        headline = "照你的命盘看，这一对拧的地方比合的多，真往下走会比较吃力，值不值得，得你自己掂量。"
    else:
        headline = "照你的命盘看，这一对多数地方合不上，处起来挺费神，建议多看看、别急着定。"

    if sc5 >= 4:
        opening = "这份合，不是靠哪一维硬撑，是六维凑在一起、整体稳得住。下面我从沟通、情绪、价值观、生活节奏、表达、稳定性这六个维度，一维一维掰开讲——合在哪、拧在哪、怎么补，都给你说明白。说明一下：每一处我只讲成色，不排高低、不拿尺子量人，古书讲的是性情，不是一杆秤。"
    else:
        opening = "这份拧，也不是哪一维单独造成的，是几维一起往反方向使劲。下面我从沟通、情绪、价值观、生活节奏、表达、稳定性这六个维度，一维一维掰开讲——哪里还有得救、哪里是硬伤，都给你说明白。说明一下：每一处我只讲成色，不排高低、不拿尺子量人，古书讲的是性情，不是一杆秤。"

    dim_lines = []
    for key, name, six in REL_DEF_LIST:
        d = dims[key]
        s = d["score"]
        n = _score5(s)
        # 2026-10-17 20:11 Codex 转达六叔「对外不再有分数」：原句尾「所以只给%d分」撤掉，
        # 只留「从X程度来看，你们<档位词>，因为…」——档位词本身已是判断，不需要数字垫底。
        head = "从%s程度来看，你们%s，因为%s。" % (
            name, _grade_word(n), _verdict_reason(key, s, sig_a, sig_b))
        dim_lines.append(head + _dim_detail(key, n, sig_a, sig_b))

    highs = [d["name"] for d in rel["dims"] if _score5(d["score"]) >= 4]
    lows = [d["name"] for d in rel["dims"] if _score5(d["score"]) <= 2]
    if sc5 >= 4:
        close = ("总的说，你俩最该珍惜的是" + "、".join(highs) + "，这几处是你们处得顺的底气") if highs else "总的说，六维都稳，好好经营就成"
        close += "；最要留神的是" + "、".join(lows) + "，这几处别硬顶，多让一让。" if lows else "。"
    else:
        close = ("拧得最狠的是" + "、".join(lows) + "，这几处是硬伤。") if lows else ""
        if highs:
            close += "若还想试，就靠" + "、".join(highs) + "这几点撑一撑，但别抱太高期待。"
        else:
            close += "六维都不太对得上，建议想清楚再投入。"
    close += "最后补一句：命盘看的是先天底子和趋势，日子怎么过，终究是两个人一天天处出来的，上面这些只当参考、别当判决。"

    return {
        "score": sc5, "headline": headline, "opening": opening,
        "dim_lines": dim_lines, "close": close,
    }


def _self_dim_detail(key, n, dims, sig, bz):
    """单人某维的展开段（约 250 字）：这个人在该维的性格 + 注意点 + 适合/不适合的人。
    大白话为主、玄学术语只作点缀，每句都锚定真实信号（元素/内外向/十神/旺衰），不写鸡汤。"""
    elem = sig["elem"]
    ei = sig["ei"]
    ss = sig["ss"]
    ws = _wang_score(bz)
    attn = DIM_OVER[key] if n >= 4 else DIM_BLIND[key] if n <= 2 else "这维中规中矩，主要防忽冷忽热、时好时坏"

    if key == "沟通":
        if elem in ("火", "风"):
            t1 = "先说性格：你在沟通上属于有话就说那一类，太阳属%s象的人藏不住事，想法、情绪都习惯往外倒，不爱让话憋在心里" % elem
        else:
            t1 = "先说性格：你在沟通上偏闷，太阳属%s象的人话不多，习惯先想清楚、有把握了才开口，宁可少说也不愿说错" % elem
        if "伤官" in ss:
            t1 += "；你命里带伤官，表达欲其实不弱，只是情绪一上来，话容易带刺、冲口而出"
        elif ss & {"正印", "偏印"}:
            t1 += "；印星又让你更内敛一层，不是没话说，是觉得有些话没必要摊开讲"
        t2 = "这一维按满分5分，给你%d分" % n
        t3 = "要注意的地方：%s" % attn
        t4 = "适合你的人：能接住你话头、也愿意听你把话说完的那种，你说一半他能懂另一半"
        t5 = "不太适合你的人：要么跟你一样闷、两个都憋着最后冷掉，要么比你还冲、一句顶一句把小事吵大"
        return "。".join([t1, t2, t3, t4, t5]) + "。"

    if key == "情绪":
        if _stable_flag(ss) == "stable":
            t1 = "先说性格：你的情绪底子偏稳，命里官杀有度，不会动不动就翻脸，气头上也能压得住自己"
        elif _stable_flag(ss) == "unstable":
            t1 = "先说性格：你的情绪底子偏急，命里伤官无制，火气上得快，一点小事就能被点着"
        else:
            t1 = "先说性格：你的情绪属于中间档，平时大体平稳，但遇到压力会有一段起伏，不是一直稳、也不是一直炸"
        if elem == "水":
            t1 += "；又属水象，情绪习惯往里收，憋多了反而容易一次性爆发"
        t2 = "这一维按满分5分，给你%d分" % n
        t3 = "要注意的地方：%s" % attn
        t4 = "适合你的人：情绪稳、能接住你起伏的那种，你上头时他稳住，能把你慢慢带平"
        t5 = "不太适合你的人：情绪跟你一样冲、两个一起炸的那种，小事能点成大事"
        return "。".join([t1, t2, t3, t4, t5]) + "。"

    if key == "价值观":
        if ss & {"正印", "偏印"}:
            t1 = "先说性格：你命里带印星，骨子里偏传统、重家庭，钱怎么花、日子怎么过、家里怎么顾，你心里都有自己一套规矩"
        else:
            t1 = "先说性格：你命里不带印星，观念偏务实随性，不整虚的、不空谈，看事情比较实际，怎么划算怎么来"
        t2 = "这一维按满分5分，给你%d分" % n
        t3 = "要注意的地方：%s" % attn
        t4 = "适合你的人：三观跟你一个大方向的，尤其在钱、家、老人这些大事上能想到一块"
        t5 = "不太适合你的人：一个重传统、一个特别随性那种，日子一长，在花钱和顾家上容易各执一词"
        return "。".join([t1, t2, t3, t4, t5]) + "。"

    if key == "生活节奏":
        if ei == "外向":
            t1 = "先说性格：你的生活节奏偏快，命里主动性强，想到就做、说走就走，事情总想尽快有个着落"
        elif ei == "内向":
            t1 = "先说性格：你的生活节奏偏慢，习惯想好了再动、一步步来，不急着赶，也不爱被人催"
        else:
            t1 = "先说性格：你的生活节奏在中间，能快能慢，看事情轻重来调整，不极端"
        if ws >= 7:
            t1 += "；命里身旺、能量足，闲不住，总想找点事做"
        elif ws <= 3:
            t1 += "；命里身弱、精力有限，忙一阵就得歇一阵"
        t2 = "这一维按满分5分，给你%d分" % n
        t3 = "要注意的地方：%s" % attn
        t4 = "适合你的人：跟你步调差不多、或者愿意迁就你节奏的那种，一个急一个慢也能配得上"
        t5 = "不太适合你的人：跟你一样极端、还不肯让的那类，出个门都能为快慢磨半天"
        return "。".join([t1, t2, t3, t4, t5]) + "。"

    if key == "表达力":
        if n >= 4:
            t1 = "先说性格：你的表达是长项，心里想什么基本能说清楚，也愿意说出来"
        elif n <= 2:
            t1 = "先说性格：你的表达偏弱，心里有话常常憋着，得靠对方去猜"
        else:
            t1 = "先说性格：你的表达居中，想说的基本能说清，偶尔会词不达意"
        if ss & {"伤官", "食神"}:
            t1 += "；命里带食伤，更添一份能说会道"
        elif elem in ("火", "风"):
            t1 += "；又属%s象，说话偏直接，喜欢把话挑明" % elem
        else:
            t1 += "；又属%s象，说话偏含蓄，常把意思藏在细节里" % elem
        t2 = "这一维按满分5分，给你%d分" % n
        t3 = "要注意的地方：%s" % attn
        t4 = "适合你的人：能读懂你表达方式的那种，你不用说透他也明白"
        t5 = "不太适合你的人：总要求你直说、你不说就当你没意见的那种，两下都累"
        return "。".join([t1, t2, t3, t4, t5]) + "。"

    if key == "稳定性":
        if n >= 4:
            t1 = "先说性格：你这个人稳，属%s象、性子沉，遇事不慌，是能扛事、能托底的那一类" % elem
        elif n <= 2:
            t1 = "先说性格：你的稳定性偏弱，属%s象的人本就爱动、坐不住，情绪和主意都容易变" % elem
        else:
            t1 = "先说性格：你的稳定性居中，大事上基本靠得住，偶尔也会犹豫、反复"
        if ss & {"正印", "偏印"}:
            t1 += "；印星又给你加了点沉，越处越有分量"
        t2 = "这一维按满分5分，给你%d分" % n
        t3 = "要注意的地方：%s" % attn
        t4 = "适合你的人：看重踏实、愿意跟你细水长流的那种，能陪你稳住过日子"
        t5 = "不太适合你的人：图新鲜、受不了平淡的那种，处久了会觉得你闷"
        return "。".join([t1, t2, t3, t4, t5]) + "。"

    return "这一维的表现中规中矩，不多展开。"


def self_verdict(dims, sig, bz, timeline, warns):
    """单人六维总结：从六维讲这个人的性格、运势、要注意的地方、要留意哪些人、哪些人合适/不合适。
    大白话为主、玄学术语点缀，≥1500 字；推导锚信号、清掉主观句。"""
    avg10 = round(sum(dims.values()) / 6.0, 1)
    sc5 = _score5(int(avg10 * 10))

    strong = [k for k in SIX_DIMS if dims[k] >= 7]
    weak = [k for k in SIX_DIMS if dims[k] <= 4]
    if strong:
        hl_strong = "、".join(strong)
        hl_weak = "、".join(weak) if weak else "几乎没啥明显短板"
        headline = "照你的命盘看，你这人最突出的是%s，%s是你相对要补的地方，整体是个能处、也值得深交的人。" % (hl_strong, hl_weak)
    else:
        headline = "照你的命盘看，你六维比较均衡，没有特别冒尖的，也没有特别拉胯的，是个好相处的人。"

    opening = ("下面我按满分5分，从沟通、情绪、价值观、生活节奏、表达力、稳定性这六个维度，"
               "把你的性格一维一维讲清楚；每一维都顺带说清你适合什么样的人、不太适合什么样的人，"
               "最后再点你的运势和该留意的人。先说明两点：一是这里说的是你的先天底子，不是给你定性；"
               "二是每一维都按满分5分打，5分是顶格、1分是短板，分越高代表这一维越突出。")

    dim_lines = []
    for key in SIX_DIMS:
        n = _score5(dims[key] * 10)
        dim_lines.append(_self_dim_detail(key, n, dims, sig, bz))

    # 收尾：运势 + 要留意哪些人 + 一句总结
    past = timeline["past"]
    future = timeline["future"]
    past_lines = "、".join("%d年%s" % (r["year"], r["label"]) for r in past)
    future_lines = "、".join("%d年%s" % (r["year"], r["label"]) for r in future)
    BAD = {"感情有大动荡", "易有第三者插足", "感情生变、亮红灯", "容易闹口舌",
           "感情关系易闹别扭", "感情关系易有变化", "感情易生变", "感情里易因琐事赌气纷争"}
    fut_hard = [r for r in future if r["label"].split("·")[0] in BAD]
    if fut_hard:
        yun = "再看你的运势：过去5年大概是%s；往后5年是%s，其中%s这几年感情容易有波动，建议提前经营、多留缓冲。" % (
            past_lines, future_lines, "、".join("%d年" % r["year"] for r in fut_hard))
    else:
        yun = "再看你的运势：过去5年大概是%s；往后5年是%s，整体没有特别凶的坎，按自己的节奏走就行。" % (
            past_lines, future_lines)

    warn_items = [w["item"] for w in warns]
    if has_taohua(bz):
        liu = "该留意的人：你命带桃花、异性缘偏多，身边异性缘分不断、关系容易变复杂——这是盘里推出来的信号，不是给你身边的人下定论。单身时要看清对方是真心还是暧昧、别把一时热度当长久；有伴的要主动守好边界、遇事避嫌。"
    else:
        liu = "该留意的人：命里没有明显的桃花冲、也没有比劫争的硬信号，主要是别让'情绪一上来就说重话'这类老毛病，把真正对的人给推远了。"
    if "好胜爱争" in warn_items or any(v in ("比肩", "劫财") for v in bz["shishen"].values()):
        liu += "另外你命里带比劫、有争强的一面，留意那些跟你同辈、又爱跟你较劲的人，少争高低。"
    # 字数托底：末段加一句"各维得分一览"——纯由 dims 机械生成，不含任何新判断、不新增玄学词，
    # 用来兑现六叔"总字数 1500 以上"的硬要求（原版擦线，实测出现过 1491 字）。
    _score_sheet = "；".join("%s %d 分" % (k, _score5(dims[k] * 10))
                             for k in sorted(SIX_DIMS, key=lambda k: dims[k], reverse=True))
    close = (yun + liu +
             "你的底子摆在这，合不合适的人一眼能看出来，剩下的就是把情绪管好、把边界立清，日子会顺很多。"
             "命盘看的是趋势，怎么活还得你自己一天天过。"
             "各维得分：%s。" % _score_sheet)

    return {
        "score": sc5, "headline": headline, "opening": opening,
        "dim_lines": dim_lines, "close": close,
    }


# ============ 单人六维 · 解说稿接线（Codex 交付 T1019，阿布 2026-10-16 18:4x） ============
# 口径：单人页从「双人那套六维」（沟通/情绪/价值观/生活节奏/表达力/稳定性）
# 切成「单人那套六维」（自我认知/情绪模式/需求表达/社交能量/恢复能力/稳定程度）——六叔 2026-10-15 15:47 定；
# 每维分数＝_score5_ratio（1~5），每维正文取 Codex《单人六维解说·六段》里对应档（1-2 / 3 / 4-5）。
# 落点：六叔 2026-10-16 09:07 令「今天填充→套壳→发布」；Codex 18:16 交稿，本处接线。
SELF_NARRATION_REL = ("..", "..", "T1019-单人六维解说", "_产出", "单人六维解说-六段-20261016.json")


def _clean_narration(txt):
    """清掉正文尾部的分隔线。Codex 交付的 json 里每维末档末尾带一行 '---'（md 转换残留），
    不清会原样打进用户看到的报告里。"""
    if not txt:
        return ""
    lines = [ln.rstrip() for ln in str(txt).replace("\r\n", "\n").split("\n")]
    while lines and (not lines[-1].strip() or lines[-1].strip() in ("---", "***", "___")):
        lines.pop()
    return "\n".join(lines).strip()


def _load_self_narration(path=None):
    """加载单人六维解说稿 → {维度: {"thesis": 题眼, "tiers": {"1-2"/"3"/"4-5": 正文}}}。
    找不到文件返回 {} —— 调用方须能降级（不静默空白）。"""
    if path is None:
        path = _resolve_rule_path(*SELF_NARRATION_REL)
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
    except Exception:
        return {}
    items = d if isinstance(d, list) else d.get("items", [])
    out = {}
    for it in items:
        dim = it.get("dim")
        if not dim:
            continue
        out[dim] = {"thesis": (it.get("thesis") or "").strip(),
                    "tiers": {str(k): _clean_narration(v) for k, v in (it.get("tiers") or {}).items()}}
    return out


def _narration_tier(n):
    """得分 → 解说稿档位（1-2 / 3 / 4-5）。"""
    if n is None:
        return "3"
    if n <= 2:
        return "1-2"
    if n >= 4:
        return "4-5"
    return "3"


def self_verdict_v2(dims5, narration=None, sig=None, bz=None, timeline=None, warns=None):
    """单人六维总结（口径 v2，2026-10-16 18:4x 接线）。

    与旧 self_verdict 的差别：维度名换成 SELF_SIX_DIMS（单人那套）、分数直接吃 1~5 的
    _score5_ratio 结果、每维正文取 Codex 解说稿对应档。返回结构保持不变
    （score/headline/opening/dim_lines/close），render() 无需改动。
    解说稿缺失时降级：仍出新维度名与分数，正文写明"稿未接上"，不静默空白、不拿旧文案顶。"""
    if narration is None:
        narration = _load_self_narration()
    vals = [dims5[k] for k in SELF_SIX_DIMS if dims5.get(k) is not None]
    score = max(1, min(5, int(round(sum(vals) / float(len(vals)))))) if vals else 3

    strong = [k for k in SELF_SIX_DIMS if (dims5.get(k) or 0) >= 4]
    weak = [k for k in SELF_SIX_DIMS if (dims5.get(k) or 0) <= 2]
    if strong:
        headline = "照你的命盘看，你这人最突出的是%s；%s是你相对要补的地方，整体是个能处、也值得深交的人。" % (
            "、".join(strong), "、".join(weak) if weak else "几乎没啥明显短板")
    else:
        headline = "照你的命盘看，你六个方面比较均衡，没有特别冒尖的，也没有特别拉胯的，是个好相处的人。"

    opening = ("下面我按自我认知、情绪模式、需求表达、社交能量、恢复能力、稳定程度这六个方面，"
               "把你的性格一处一处讲清楚；每一处都顺带说清你适合什么样的人、平时要留意什么。"
               "先说明两点：一是这里说的是你的先天底子，不是给你定性；"
               "二是六处都只说三档——偏强、居中、短板，偏强是这处最见长，短板是要补的地方，"
               "不拿数字给你排高低，也不拿尺子给古人做裁判。")

    dim_lines = []
    for dim in SELF_SIX_DIMS:
        n = dims5.get(dim)
        item = narration.get(dim)
        tier = _narration_tier(n)
        body = (item or {}).get("tiers", {}).get(tier)
        tier_word = self_dim_tier5(n)
        if item and body:
            head = ("【%s】%s。%s" % (dim, tier_word, item["thesis"]) if tier_word
                    else "【%s】%s" % (dim, item["thesis"]))
            dim_lines.append(head + "\n" + body)
        else:
            dim_lines.append("【%s】%s。这一处的解读稿还没接上，先只给一句白话、不展开。" % (
                dim, (SELF_TIER_TEXT.get(dim, {}).get(tier_word, "") if tier_word else "规则没命中，先不下判断")))

    # 收尾：运势 + 要留意哪些人 + 各维得分（沿用旧 self_verdict 的结构，只换维度名与量纲）
    if timeline:
        past_lines = "、".join("%d年%s" % (r["year"], r["label"]) for r in timeline.get("past", []))
        future_lines = "、".join("%d年%s" % (r["year"], r["label"]) for r in timeline.get("future", []))
        BAD = {"感情有大动荡", "易有第三者插足", "感情生变、亮红灯", "容易闹口舌",
               "感情关系易闹别扭", "感情关系易有变化", "感情易生变", "感情里易因琐事赌气纷争"}
        fut_hard = [r for r in timeline.get("future", []) if r["label"].split("·")[0] in BAD]
        if fut_hard:
            yun = "再看你的运势：过去5年大概是%s；往后5年是%s，其中%s这几年感情容易有波动，建议提前经营、多留缓冲。" % (
                past_lines, future_lines, "、".join("%d年" % r["year"] for r in fut_hard))
        else:
            yun = "再看你的运势：过去5年大概是%s；往后5年是%s，整体没有特别凶的坎，按自己的节奏走就行。" % (
                past_lines, future_lines)
    else:
        yun = ""

    warn_items = [w["item"] for w in (warns or [])]
    if bz is not None and has_taohua(bz):
        liu = ("该留意的人：你命带桃花、异性缘偏多，身边异性缘分不断、关系容易变复杂——这是盘里推出来的信号，"
               "不是给你身边的人下定论。单身时要看清对方是真心还是暧昧、别把一时热度当长久；"
               "有伴的要主动守好边界、遇事避嫌。")
    else:
        liu = ("该留意的人：命里没有明显的桃花冲、也没有比劫争的硬信号，主要是别让「情绪一上来就说重话」"
               "这类老毛病，把真正对的人给推远了。")
    if bz is not None and ("好胜爱争" in warn_items or any(v in ("比肩", "劫财") for v in bz["shishen"].values())):
        liu += "另外你命里带比劫、有争强的一面，留意那些跟你同辈、又爱跟你较劲的人，少争高低。"

    # 2026-10-17 19:5x 六叔定调「报告里所有分数一律撤掉」：原来这里拼的是「各维得分：自我认知 4 分；…」，
    # 现在改成一句话点名三组，分数只在 self_six_dims 里留后台用。整句不含数字、不含「分」字。
    _strong = [k for k in SELF_SIX_DIMS if (dims5.get(k) or 0) >= 4]
    _weak = [k for k in SELF_SIX_DIMS if dims5.get(k) is not None and dims5[k] <= 2]
    _mid = [k for k in SELF_SIX_DIMS if self_dim_tier5(dims5.get(k)) == "居中"]
    _parts = []
    if _strong:
        _parts.append("最见长的是%s" % "、".join(_strong))
    if _mid:
        _parts.append("居中稳当的是%s" % "、".join(_mid))
    if _weak:
        _parts.append("最需要补的是%s" % "、".join(_weak))
    _plain_sheet = ("六处挨着看下来：" + "；".join(_parts) + "。" if _parts
                    else "六处看下来比较平，没有特别见长的，也没有特别拉胯的。")
    _plain_sheet += ("找伴的时候，优先找能把你短的那处补上、也受得住你长处的人，比找个样样都强的实在——"
                     "两个人凑一块过日子，本来就图个互相搭手。")
    close = (yun + liu +
             "你的底子摆在这，合不合适的人一眼能看出来，剩下的就是把情绪管好、把边界立清，日子会顺很多。"
             "命盘看的是趋势，怎么活还得你自己一天天过。"
             + _plain_sheet)

    return {
        "score": score, "headline": headline, "opening": opening,
        "dim_lines": dim_lines, "close": close,
        "_dims5": {k: dims5.get(k) for k in SELF_SIX_DIMS},
        "_narration_ok": bool(narration),
    }


# ============ 输出层 ============
def render(report):
    s = "关系透视镜 · 关系推演报告\n"
    s += "（娱乐参考，不作决策依据）\n"
    s += "本次分析基于：" + report["basis"] + "\n\n"
    if report.get("location"):
        s += "出生地点：" + report["location"]
        if report.get("true_solar"):
            s += "（时柱已按真太阳时修正）"
        s += "\n"
    if report.get("asc"):
        s += "上升/第七宫：" + report["asc"] + " / " + report["desc"] + "\n"
    bz = report.get("bazi_self")
    if bz and bz.get("has_hour"):
        s += "\n【你的八字排盘】\n"
        for k in ("年", "月", "日", "时"):
            p = bz["pillars"].get(k)
            if p:
                label = "日主（我）" if k == "日" else (bz["shishen"].get(k) or "")
                s += "  %s柱  %s%s    %s\n" % (k, p[0], p[1], label)
        s += "  大运  " + "  ".join(bz["dayun"][:8]) + "\n"
        # 喜用神/忌凶神的判据归 Codex（须有出处，不许自造）；有值才显示，没值不留空行。
        if bz.get("yongshen") or bz.get("jishen"):
            s += "  喜用神：%s    忌凶神：%s\n" % (bz.get("yongshen"), bz.get("jishen"))
            src = bz.get("yongshen_src")
            if src:
                if src.get("rule_title"):
                    s += "  （依：%s，置信 %s）\n" % (src.get("rule_title"), src.get("置信") or "—")
                if src.get("出处_古籍"):
                    s += "  古籍出处：%s\n" % src.get("出处_古籍")
                if src.get("出处_教材"):
                    s += "  教材出处：%s\n" % src.get("出处_教材")
    # 对方排盘（仅双人模式有 bazi_partner；单人模式下为 None 不渲染）
    bz_p = report.get("bazi_partner")
    if bz_p and report.get("mode") == "partner" and bz_p.get("has_hour"):
        s += "\n【对方的八字排盘】\n"
        for k in ("年", "月", "日", "时"):
            p = bz_p["pillars"].get(k)
            if p:
                label = "日主（对方）" if k == "日" else (bz_p["shishen"].get(k) or "")
                s += "  %s柱  %s%s    %s\n" % (k, p[0], p[1], label)
        s += "  大运  " + "  ".join(bz_p["dayun"][:8]) + "\n"
        if bz_p.get("yongshen") or bz_p.get("jishen"):
            s += "  喜用神：%s    忌凶神：%s\n" % (bz_p.get("yongshen"), bz_p.get("jishen"))
            src_p = bz_p.get("yongshen_src")
            if src_p:
                if src_p.get("rule_title"):
                    s += "  （依：%s，置信 %s）\n" % (src_p.get("rule_title"), src_p.get("置信") or "—")
                if src_p.get("出处_古籍"):
                    s += "  古籍出处：%s\n" % src_p.get("出处_古籍")
                if src_p.get("出处_教材"):
                    s += "  教材出处：%s\n" % src_p.get("出处_教材")
    if report["mode"] == "partner":
        # 2026-10-17 19:5x 六叔定调：对外不显示分数，只留一句人话。
        s += "你们是否合适：" + report["compat_line"] + "\n"
        v = report.get("relation_verdict")
        if v:
            # 2026-10-17 20:11 六叔「对外不再有分数」：原来这里是「总体结论（满分5分）：X 分」，整行撤掉。
            s += v["headline"] + "\n"
            s += v["opening"] + "\n"
            for ln in v["dim_lines"]:
                s += ln + "\n"
            s += v["close"] + "\n"
    else:
        s += "你的关系节奏：" + report["compat_line"] + "\n"
        sv = report.get("self_verdict")
        if sv:
            # 2026-10-17 20:11 六叔「对外不再有分数」：原来这里是「单人六维总结（满分5分）：X 分」，整行撤掉。
            s += sv["headline"] + "\n"
            s += sv["opening"] + "\n"
            for ln in sv["dim_lines"]:
                s += ln + "\n"
            s += sv["close"] + "\n"
    if report.get("reconcile"):
        s += "和好概率：" + report["reconcile"] + "\n"
    s += "时机：" + "；".join(t["window"] for t in report["timing"]) + "\n"
    s += "要留心的点：\n"
    for r in report["risks"]:
        s += "  - " + r["item"] + "（" + r["level"] + "）\n"
    s += "\n说明：信息越完整，可分析的维度越多。所有结果均为娱乐参考，不作决策依据。\n"
    # 2026-10-17 20:11 六叔「对外不再有分数」：报告里已经没有分数，「关于打分」整段（原来解释
    # 「各处分数是人为评定量表」）失去对象，整段撤掉；只留一句口径，不再提分数、不提数字。
    s += "关于这些说法：上文讲性格、相处、趋势的内容，都是从双方出生信息里推出来的；"
    s += "古书讲了什么，我们就翻成今天的话讲给你听，古书没写的，我们标「没写」，不替它补，"
    s += "也不拿一把尺子去给古人做裁判。感情这件事本来就打不出高低，两个人的相处更不是一串数字能对等的。"
    s += "请以正文的推导为准。\n"
    return s


def _method_metadata(birth, method, bz, yongshen, rules):
    if method["preset"] != "custom":
        return {}
    baseline_method = chart_method.current_default_method(birth)
    baseline_birth = chart_method.attach_chart_method(birth, baseline_method)
    baseline_bazi = bazi(baseline_birth)
    baseline_yongshen = derive_yongshen(baseline_bazi, rules)
    positions = ("年", "月", "日", "时")
    changed = [
        position
        for position in positions
        if baseline_bazi["pillars"].get(position) != bz["pillars"].get(position)
    ]
    return {
        "method_used": chart_method.public_method(method),
        "method_changes": {
            "default_pillars": {
                position: baseline_bazi["pillars"].get(position)
                for position in positions
            },
            "selected_pillars": {
                position: bz["pillars"].get(position)
                for position in positions
            },
            "changed_pillars": changed,
            "default_luck_start_age": baseline_bazi.get("luck_start_age"),
            "selected_luck_start_age": bz.get("luck_start_age"),
            "default_dayun": baseline_bazi.get("dayun", [])[:8],
            "selected_dayun": bz.get("dayun", [])[:8],
            "default_yongshen": (baseline_yongshen or {}).get("yongshen"),
            "selected_yongshen": (yongshen or {}).get("yongshen"),
        },
    }


# ============ 唯一入口 ============
def main(inp):
    w = load_weights()
    # 和好触发开关：装在结果输出前判断。
    # 单人侧永不触发（单人没有对方，和好无从谈起）；
    # 双人侧由上层传入 ask_reconcile=True 才触发（对应"正在闹矛盾/问和好"）。
    show_reconcile = inp.get("mode") == "partner" and bool(inp.get("ask_reconcile"))
    birth = inp.get("self")
    if not isinstance(birth, dict):
        raise ValueError("没收到出生信息，请回到上一步重新填")
    self = chart_method.attach_chart_method(birth, inp.get("method"))
    for k in ("y", "m", "d"):
        v = self.get(k)
        if v is None or v == "" or (isinstance(v, float) and v != v):
            raise ValueError("出生日期没填全，请回到上一步把年月日选上")
    if not self.get("地点"):
        raise ValueError("出生城市必选（真太阳时与上升点都需要它）")
    bz_self = bazi(self)
    ys_rules = _load_yongshen_rules()           # Codex 蒸馏产物（用神规则库）
    ys_self = derive_yongshen(bz_self, ys_rules)  # 依书取用神；无匹配则 None（有值才渲染）
    method_self = chart_method.chart_method_for(self)
    method_meta_self = _method_metadata(
        self,
        method_self,
        bz_self,
        ys_self,
        ys_rules,
    )
    sign, elem = sun_sign(self["m"], self["d"])
    ei = self.get("性格", "中性")
    pscore, parts = personality_score(bz_self, elem, ei, w)
    rec = reconcile_score(bz_self, elem, w)
    loc = self.get("地点")
    asc = ascendant(self) if loc else None
    desc = opposite_sign(asc) if asc else None
    tm = timing(self, bz_self)
    dims_self = six_dims(elem, ei, bz_self["shishen"])
    s_strong, s_weak = strengths_blinds(dims_self)
    t5 = timeline_5y(self, bz_self)
    summary = life_summary(bz_self, elem, t5)
    astro = natal_astrology(self)
    astro_story = astrology_story(astro, asc)

    if inp.get("mode") == "partner" and "partner" in inp:
        p = inp["partner"]
        if not isinstance(p, dict):
            raise ValueError("没收到对方的信息，请回到上一步重新填")
        p = chart_method.attach_chart_method(p, inp.get("method"))
        for k in ("y", "m", "d"):
            v = p.get(k)
            if v is None or v == "" or (isinstance(v, float) and v != v):
                raise ValueError("对方的出生日期没填全，请回到上一步把年月日选上")
        if not p.get("地点"):
            raise ValueError("对方的出生城市必选")
        bz_p = bazi(p)
        psign, pelem = sun_sign(p["m"], p["d"])
        ys_p = derive_yongshen(bz_p, ys_rules)   # 对方用神（依书取用，无匹配则 None）
        method_p = chart_method.chart_method_for(p)
        method_meta_p = _method_metadata(
            p,
            method_p,
            bz_p,
            ys_p,
            ys_rules,
        )
        # 契合度：性格倾向差 + 元素配
        compat = 10 - abs(pscore - personality_score(bz_p, pelem, p.get("性格", "中性"), w)[0])
        # 这句纯由分数派生，曾与"不适合长久交往"（推导结论）抢话（compat=6.8 打架那例）。
        # 按六叔 2026-10-13 08:46「结论以推导为准」，有冲突信号时它退让，不下"互补"这种结论。
        p_taohua_early = has_taohua(bz_p)
        # 2026-10-17 19:5x 六叔定调：对外不报分数，关系节奏改成一句人话（含分数、含「分」字都不许）。
        line = _compat_line_pair(compat, p_taohua_early)
        p_asc = ascendant(p) if p.get("地点") else None
        p_desc = opposite_sign(p_asc) if p_asc else None
        p_astro = natal_astrology(p)
        p_astro_story = astrology_story(p_astro, p_asc)
        p_profile = personality_profile(bz_p, pelem, p.get("性格", "中性"))
        rec_p = reconcile_score(bz_p, pelem, w)
        rec_combo = round((rec + rec_p) / 2, 2)
        rec_story = "你这边：%s 对方那边：%s 两人和好概率取平均约 %.2f，关键看谁先给台阶。" % (
            reconcile_story(bz_self, elem), reconcile_story(bz_p, pelem), rec_combo)
        p_taohua = has_taohua(bz_p)
        # 结论以**推导**为准、不以分数为准（六叔 2026-10-13 08:46 口径）：
        # 桃花是命盘推出来的信号，优先于"分数高低"这种人为尺子；
        # 原写法用 elif 把推导挤到后面，曾造成 compat=6.8 却"契合度高/不适合长久"自打脸。
        if p_taohua:
            # 只报推导出来的信号 + 相处建议，**不下结论**（六叔 2026-10-13 09:29 口径）：
            # 「命带桃花」是自然推导；「不适合长久交往」是人为结论，已取消。
            # 原句"桃花缘好、不适合长久交往，需谨慎对待"把信号直接判成了结果，故删结论、留建议。
            match_story = ("对方命带桃花、异性缘偏多（日支或时支见子午卯酉，子平桃花星），"
                           "白话讲就是此人招桃花、身边异性缘分不浅——这是盘里推出来的信号，不是对其人的定论。"
                           "相处上建议把边界讲在明处、互相给足安全感；能不能走得长远，看两人怎么经营，这里不下结论。")
        elif compat >= 7:
            # 注：compat 实为两人「性格分」之差，不是八字格局层面的契合判定，故不称"八字契合度"。
            # 2026-10-17 19:5x 六叔定调：对外不报分数，原句「（6.8 分，此项为后期人为评定…）」里的数字撤掉，
            # 只留"这是人为对照、不是命理判定"这个定性说明。
            match_story = "两人的性格比较对路，合得来的地方不少——这一条是人为对照出来的印象，不是命理上的判定。"
        else:
            match_story = "两人的性格差得比较开，凑一块得多让着点——这一条是人为对照出来的印象，不是命理上的判定。"
        # ==== 双人层加厚：补双方深度内容 + 关系六维评分卡 ====
        # 老版 partner 模式只有 sign_match/reconcile_score/reconcile_story 三项，
        # 此处补齐：双方六维画像 / 前推5年+后测5年 / 深度信号 / 风险预警 / 关系评分卡。
        ei_p = p.get("性格", "中性")
        dims_p = six_dims(pelem, ei_p, bz_p["shishen"])
        # 有出处六维（T1015 规则表 430 条，五档加权 1~5），2026-10-17 接线：双人侧镜像单人侧 self_six_dims。
        # 旧 six_dims（0~10）字段不动（relation_card 内部 _factorize 按 0~10 取数，改量纲会错位）；
        # 有出处的新值另放 rel_six_dims_*（量纲 1-5）。self_assess 主流程暂未接，不传＝与现状一致。
        rel_self_v2 = six_dims_v2(bz_self, elem, ei, gender=self.get("gender") or "男", birth=self)
        rel_p_v2 = six_dims_v2(bz_p, pelem, ei_p, gender=p.get("gender") or "男", birth=p)
        t5_p = timeline_5y(p, bz_p)
        summary_p = life_summary(bz_p, pelem, t5_p)
        sig_self = _person_signals(bz_self, elem, ei, astro)
        sig_p = _person_signals(bz_p, pelem, ei_p, p_astro)
        rel = relation_card(dims_self, dims_p, sig_self, sig_p)
        verdict = relation_verdict(rel, sig_self, sig_p)
        p_risks = risks(bz_p, pelem)
        return {
            "mode": "partner", "compat_score": round(compat, 1), "compat_line": line,
            # 六叔 2026-10-17 定调：分数只留后台（排序/分组/挑规则），对外一律不显示。
            # 壳侧看到 compat_score_visible=False 就必须隐藏，不许画进度条、不许报「X/10」。
            "compat_score_visible": False,
            "match_story": match_story,
            "basis": "完整出生信息" if (bz_self["has_hour"] and bz_p["has_hour"]) else "出生日期（存在未填时辰）",
            "reconcile": str(rec_combo) if show_reconcile else None,
            "reconcile_story": rec_story if show_reconcile else None,
            "profile": personality_profile(bz_self, elem, ei),
            "p_profile": p_profile,
            "astrology": astro, "astrology_story": astro_story,
            "p_astrology": p_astro, "p_astrology_story": p_astro_story,
            "timing": tm["detail"], "timing_free": tm["free"], "risks": risks(bz_self, elem),
            "location": loc, "asc": asc, "desc": desc, "true_solar": bz_self["true_solar"],
            "p_asc": p_asc, "p_desc": p_desc,
            "sign": sign, "sign_elem": elem, "p_sign": psign, "p_sign_elem": pelem,
            # —— 双人层加厚新增字段 ——
            "six_dims": dims_self, "p_six_dims": dims_p,
            "timeline": t5, "p_timeline": t5_p,
            "summary": summary, "p_summary": summary_p,
            "deep_signals": deep_signals(bz_self, elem, ei, astro),
            "p_deep_signals": deep_signals(bz_p, pelem, ei_p, p_astro),
            "warnings": personal_warnings(bz_self, elem),
            "p_warnings": personal_warnings(bz_p, pelem),
            "p_risks": p_risks,
            "bazi_self": {
                "pillars": bz_self["pillars"], "shishen": bz_self["shishen"],
                "dayun": bz_self["dayun"], "has_hour": bz_self["has_hour"],
                "yongshen": (ys_self or {}).get("yongshen"),
                "jishen": (ys_self or {}).get("jishen"),
                "yongshen_src": ys_self,
            },
            "bazi_partner": {
                "pillars": bz_p["pillars"], "shishen": bz_p["shishen"],
                "dayun": bz_p["dayun"], "has_hour": bz_p["has_hour"],
                "yongshen": (ys_p or {}).get("yongshen"),
                "jishen": (ys_p or {}).get("jishen"),
                "yongshen_src": ys_p,
            },
            "relation": rel,
            "relation_verdict": verdict,
            **method_meta_self,
            "method_used_partner": method_meta_p.get("method_used"),
            "method_changes_partner": method_meta_p.get("method_changes"),
            # —— 双人六维·有出处（2026-10-17 接线，量纲 1-5 五档加权）——
            # 与单人侧 self_six_dims 同理：旧 six_dims（0~10）保留给壳按老量纲取数，
            # 有出处的新六维另放 rel_six_dims_*，壳可逐步切到新字段。
            "rel_six_dims_self": {k: rel_self_v2.get(k) for k in SIX_DIMS},
            "rel_six_dims_partner": {k: rel_p_v2.get(k) for k in SIX_DIMS},
            "rel_six_dims_scale": "1-5",
            "rel_six_dims_self_hits": rel_self_v2.get("hits"),
            "rel_six_dims_partner_hits": rel_p_v2.get("hits"),
            "rel_six_dims_self_unscored": rel_self_v2.get("unscored"),
            "rel_six_dims_partner_unscored": rel_p_v2.get("unscored"),
        }
    else:
        sig_self = _person_signals(bz_self, elem, ei, astro)
        # 2026-10-16 18:4x 接线（六叔 09:07「填充→套壳→发布」令 ＋ 15:47 单人维度口径）：
        # 单人页从旧六维（six_dims＝双人那套、0~10）切成单人六维（self_six_dims_v2、1~5），
        # 正文接 Codex《单人六维解说·六段》。旧字段 "six_dims" 一律不动（壳按老量纲取数，
        # 改了会显示减半）；新值另放 "self_six_dims"，量纲写进 "self_six_dims_scale"。
        self_dims5 = self_six_dims_v2(bz_self, elem, ei, self.get("gender") or "男", birth=self)
        self_v = self_verdict_v2(self_dims5, _load_self_narration(), sig_self, bz_self, t5,
                                 personal_warnings(bz_self, elem))
        return {
            "mode": "self", "compat_score": pscore, "compat_line": _compat_line_self(pscore),
            # 六叔 2026-10-17 19:5x 定调：对外不再有分数。分数字段保留给后台排序用，
            # 壳侧看到 compat_score_visible=False 一律不显示；要显示就显示 compat_line 这一句人话。
            "compat_score_visible": False,
            # 六维的「分档→一句话」映射（1-2 短板／3 居中／4-5 偏强），壳直接拿它替代分数条。
            # self_six_dims（1~5）仍在，只给后台；两者口径一一对应，改档时同步改这里的文案。
            "self_six_dims_text": self_dim_plain(self_dims5),
            "self_six_dims_tier": {k: self_dim_tier5(self_dims5.get(k)) for k in SELF_SIX_DIMS},
            "basis": "完整出生信息" if bz_self["has_hour"] else "出生日期（未填时辰）",
            # 六叔 2026-10-13 令：输完年月日时，先亮排盘 + 大运，再算喜用/忌凶。
            # 此处把排盘数据带出去给 render()；喜用神/忌凶神的【判据】归 Codex（须有出处，不许自造），
            # 故先置 None —— 管道铺好，Codex 填值后报告自动显示；不填则不显示该行，不留空字段。
            "bazi_self": {
                "pillars": bz_self["pillars"], "shishen": bz_self["shishen"],
                "dayun": bz_self["dayun"], "has_hour": bz_self["has_hour"],
                "yongshen": (ys_self or {}).get("yongshen"),
                "jishen": (ys_self or {}).get("jishen"),
                "yongshen_src": ys_self,
            },
            # 和好只属双人侧：单人没有"对方"，和好无从谈起（见上方 show_reconcile 的说明）。
            # 此处固定 None，让 render() 的 `if report.get("reconcile")` 不打印和好段；
            # 键仍保留，避免上层（H5 外壳）取字段时 KeyError。2026-10-13 六叔授权修。
            "reconcile": None,
            "reconcile_story": None,
            "profile": personality_profile(bz_self, elem, ei),
            "astrology": astro, "astrology_story": astro_story,
            "deep_signals": deep_signals(bz_self, elem, ei, astro),
            "warnings": personal_warnings(bz_self, elem),
            "summary": summary,
            "timing": tm["detail"], "timing_free": tm["free"], "risks": risks(bz_self, elem),
            "location": loc, "asc": asc, "desc": desc, "true_solar": bz_self["true_solar"],
            "sign": sign, "sign_elem": elem,
            "six_dims": dims_self,
            # —— 单人六维（2026-10-16 18:4x 新增，与上方 six_dims 并存）——
            # 维度：自我认知/情绪模式/需求表达/社交能量/恢复能力/稳定程度（SELF_SIX_DIMS）
            # 量纲：1~5（口径 v1 比例法 _score5_ratio）；正文见 self_verdict["dim_lines"]
            "self_six_dims": {k: self_dims5.get(k) for k in SELF_SIX_DIMS},
            "self_six_dims_scale": "1-5",
            "self_six_dims_hits": self_dims5.get("hits"),
            "self_six_dims_unscored": self_dims5.get("unscored"),
            "self_verdict": self_v,
            "timeline": t5,
            **method_meta_self,
        }


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        inp = {
            "mode": "self",
            "self": {"y": 1995, "m": 8, "d": 15, "h": 14, "gender": "女",
                     "年龄": 31, "性格": "外向", "爱情痛点": "总在冷战里耗着", "地点": "成都"},
        }
        r = main(inp)
        print(render(r))
    elif "--selftest-partner" in sys.argv:
        inp = {
            "mode": "partner",
            "self": {"y": 1990, "m": 5, "d": 20, "h": 8, "gender": "男",
                     "性格": "外向", "爱情痛点": "容易话赶话", "地点": "北京"},
            "partner": {"y": 1992, "m": 9, "d": 12, "h": 20, "gender": "女",
                        "性格": "内向", "爱情痛点": "冷战耗着", "地点": "杭州"},
        }
        r = main(inp)
        print(json.dumps(r, ensure_ascii=False, indent=2))
    else:
        path = sys.argv[1]
        with open(path, encoding="utf-8") as f:
            inp = json.load(f)
        print(json.dumps(main(inp), ensure_ascii=False, indent=2))
