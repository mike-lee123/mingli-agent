"""八字排盤核心（由 Next.js 版 lib/bazi/chart.ts、analysis.ts 改寫）。

四柱、起運、大運、流年、命宮、胎元、胎息、空亡用 lunar-python；
十神、藏干、十二長生、神煞、五行、旺度、用喜閒仇忌、刑沖剋合會害破為本檔自行計算。
用喜閒仇忌、日主旺度是簡易扶抑法粗估，僅供參考。
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from itertools import combinations

from lunar_python import Solar

GAN = "甲乙丙丁戊己庚辛壬癸"
ZHI = "子丑寅卯辰巳午未申酉戌亥"
WUXING = ["木", "火", "土", "金", "水"]

CANG_GAN = {
    "子": "癸", "丑": "己癸辛", "寅": "甲丙戊", "卯": "乙", "辰": "戊乙癸", "巳": "丙庚戊",
    "午": "丁己", "未": "己丁乙", "申": "庚壬戊", "酉": "辛", "戌": "戊辛丁", "亥": "壬甲",
}
WUXING_OF = {
    "甲": "木", "乙": "木", "丙": "火", "丁": "火", "戊": "土", "己": "土", "庚": "金", "辛": "金", "壬": "水", "癸": "水",
    "寅": "木", "卯": "木", "巳": "火", "午": "火", "辰": "土", "戌": "土", "丑": "土", "未": "土",
    "申": "金", "酉": "金", "亥": "水", "子": "水",
}
ORGAN = {"甲": "膽", "乙": "肝", "丙": "小腸", "丁": "心", "戊": "胃", "己": "脾", "庚": "大腸", "辛": "肺", "壬": "膀胱", "癸": "腎"}

# lunar-python 輸出是簡體：納音與節氣轉繁體
_S2T = str.maketrans({
    "炉": "爐", "剑": "劍", "锋": "鋒", "头": "頭", "涧": "澗", "蜡": "蠟", "杨": "楊", "雳": "靂",
    "长": "長", "灯": "燈", "驿": "驛", "钗": "釵", "钏": "釧", "惊": "驚", "蛰": "蟄", "谷": "穀",
    "满": "滿", "种": "種", "处": "處", "壁": "壁", "砂": "砂",
})


def trad(s: str) -> str:
    return (s or "").translate(_S2T)


# ─── 十神、十二長生 ───────────────────────────────────────────
def shi_shen(day_gan: str, other: str) -> str:
    d, o = GAN.index(day_gan), GAN.index(other)
    same = (d % 2) == (o % 2)
    de, oe = d // 2, o // 2
    if oe == de:
        return "比肩" if same else "劫財"
    if oe == (de + 1) % 5:
        return "食神" if same else "傷官"
    if oe == (de + 2) % 5:
        return "偏財" if same else "正財"
    if de == (oe + 2) % 5:
        return "七殺" if same else "正官"
    return "偏印" if same else "正印"


CHANG_SHENG = ["長生", "沐浴", "冠帶", "臨官", "帝旺", "衰", "病", "死", "墓", "絕", "胎", "養"]
CS_START = {"甲": "亥", "乙": "午", "丙": "寅", "丁": "酉", "戊": "寅", "己": "酉", "庚": "巳", "辛": "子", "壬": "申", "癸": "卯"}


def chang_sheng(gan: str, zhi: str) -> str:
    start, z = ZHI.index(CS_START[gan]), ZHI.index(zhi)
    step = (z - start) % 12 if GAN.index(gan) % 2 == 0 else (start - z) % 12
    return CHANG_SHENG[step]


def _wx_i(w: str) -> int:
    return WUXING.index(w)


def sheng(a: str, b: str) -> bool:  # a 生 b
    return (_wx_i(a) + 1) % 5 == _wx_i(b)


def ke(a: str, b: str) -> bool:  # a 剋 b
    return (_wx_i(a) + 2) % 5 == _wx_i(b)


def shift_wx(w: str, n: int) -> str:
    return WUXING[(_wx_i(w) + n) % 5]


# ─── 人元司令 ─────────────────────────────────────────────────
REN_YUAN = {
    "寅": [("戊", 7), ("丙", 7), ("甲", 16)], "卯": [("甲", 10), ("乙", 20)], "辰": [("乙", 9), ("癸", 3), ("戊", 18)],
    "巳": [("戊", 5), ("庚", 9), ("丙", 16)], "午": [("丙", 10), ("己", 9), ("丁", 11)], "未": [("丁", 9), ("乙", 3), ("己", 18)],
    "申": [("己", 7), ("戊", 3), ("壬", 3), ("庚", 17)], "酉": [("庚", 10), ("辛", 20)], "戌": [("辛", 9), ("丁", 3), ("戊", 18)],
    "亥": [("戊", 7), ("甲", 5), ("壬", 18)], "子": [("壬", 10), ("癸", 20)], "丑": [("癸", 9), ("辛", 3), ("己", 18)],
}

# ─── 神煞 ─────────────────────────────────────────────────────
SAN_HE_GROUP = {"申": 0, "子": 0, "辰": 0, "寅": 1, "午": 1, "戌": 1, "巳": 2, "酉": 2, "丑": 2, "亥": 3, "卯": 3, "未": 3}
BY_SAN_HE = {
    "驛馬": ["寅", "申", "亥", "巳"], "桃花": ["酉", "卯", "午", "子"], "華蓋": ["辰", "戌", "丑", "未"],
    "將星": ["子", "午", "酉", "卯"], "劫煞": ["巳", "亥", "寅", "申"], "災煞": ["午", "子", "卯", "酉"],
    "亡神": ["亥", "巳", "申", "寅"],
}
TIAN_YI = {"甲": "丑未", "戊": "丑未", "庚": "丑未", "乙": "子申", "己": "子申", "丙": "亥酉", "丁": "亥酉", "壬": "巳卯", "癸": "巳卯", "辛": "午寅"}
TAI_JI = {"甲": "子午", "乙": "子午", "丙": "卯酉", "丁": "卯酉", "戊": "辰戌丑未", "己": "辰戌丑未", "庚": "寅亥", "辛": "寅亥", "壬": "巳申", "癸": "巳申"}
WEN_CHANG = {"甲": "巳", "乙": "午", "丙": "申", "丁": "酉", "戊": "申", "己": "酉", "庚": "亥", "辛": "子", "壬": "寅", "癸": "卯"}
LU = {"甲": "寅", "乙": "卯", "丙": "巳", "丁": "午", "戊": "巳", "己": "午", "庚": "申", "辛": "酉", "壬": "亥", "癸": "子"}
YANG_REN = {"甲": "卯", "乙": "辰", "丙": "午", "丁": "未", "戊": "午", "己": "未", "庚": "酉", "辛": "戌", "壬": "子", "癸": "丑"}
HONG_YAN = {"甲": "午", "乙": "午", "丙": "寅", "丁": "未", "戊": "辰", "己": "辰", "庚": "戌", "辛": "酉", "壬": "子", "癸": "申"}
JIN_YU = {"甲": "辰", "乙": "巳", "丙": "未", "丁": "申", "戊": "未", "己": "申", "庚": "戌", "辛": "亥", "壬": "丑", "癸": "寅"}
TIAN_DE = {"寅": "丁", "卯": "申", "辰": "壬", "巳": "辛", "午": "亥", "未": "甲", "申": "癸", "酉": "寅", "戌": "丙", "亥": "乙", "子": "巳", "丑": "庚"}
TIAN_DE_HE = {"寅": "壬", "卯": "巳", "辰": "丁", "巳": "丙", "午": "寅", "未": "己", "申": "戊", "酉": "亥", "戌": "辛", "亥": "庚", "子": "申", "丑": "乙"}
YUE_DE = {0: "壬", 1: "丙", 2: "庚", 3: "甲"}
YUE_DE_HE = {0: "丁", 1: "辛", 2: "乙", 3: "己"}
GU_CHEN = {
    "亥": ("寅", "戌"), "子": ("寅", "戌"), "丑": ("寅", "戌"), "寅": ("巳", "丑"), "卯": ("巳", "丑"), "辰": ("巳", "丑"),
    "巳": ("申", "辰"), "午": ("申", "辰"), "未": ("申", "辰"), "申": ("亥", "未"), "酉": ("亥", "未"), "戌": ("亥", "未"),
}
KUI_GANG = ["庚辰", "庚戌", "壬辰", "戊戌"]


def shen_sha_of(gan: str, zhi: str, c: dict, is_day: bool = False) -> list[str]:
    out: list[str] = []

    def add(name: str, hit: bool):
        if hit and name not in out:
            out.append(name)

    add("天乙貴人", zhi in TIAN_YI[c["day_gan"]] or zhi in TIAN_YI[c["year_gan"]])
    add("太極貴人", zhi in TAI_JI[c["day_gan"]] or zhi in TAI_JI[c["year_gan"]])
    add("天德貴人", TIAN_DE[c["month_zhi"]] in (gan, zhi))
    add("天德合", TIAN_DE_HE[c["month_zhi"]] in (gan, zhi))
    add("月德貴人", YUE_DE[SAN_HE_GROUP[c["month_zhi"]]] == gan)
    add("月德合", YUE_DE_HE[SAN_HE_GROUP[c["month_zhi"]]] == gan)
    add("文昌", WEN_CHANG[c["day_gan"]] == zhi or WEN_CHANG[c["year_gan"]] == zhi)
    add("學堂", chang_sheng(c["day_gan"], zhi) == "長生")
    add("祿神", LU[c["day_gan"]] == zhi)
    add("羊刃", YANG_REN[c["day_gan"]] == zhi)
    add("飛刃", ZHI[(ZHI.index(YANG_REN[c["day_gan"]]) + 6) % 12] == zhi)
    add("金輿", JIN_YU[c["day_gan"]] == zhi)
    add("紅艷", HONG_YAN[c["day_gan"]] == zhi)
    for name, lst in BY_SAN_HE.items():
        add(name, lst[SAN_HE_GROUP[c["year_zhi"]]] == zhi or lst[SAN_HE_GROUP[c["day_zhi"]]] == zhi)
    hong_luan = ZHI[(3 - ZHI.index(c["year_zhi"])) % 12]
    add("紅鸞", hong_luan == zhi)
    add("天喜", ZHI[(ZHI.index(hong_luan) + 6) % 12] == zhi)
    add("孤辰", GU_CHEN[c["year_zhi"]][0] == zhi)
    add("寡宿", GU_CHEN[c["year_zhi"]][1] == zhi)
    if is_day:
        add("魁罡", c["day_gz"] in KUI_GANG)
    return out


# ─── 五行統計 ─────────────────────────────────────────────────
HIDDEN_WEIGHT = {1: [1.0], 2: [0.7, 0.3], 3: [0.6, 0.3, 0.1]}


def wuxing_stat(pillars: list[str]) -> dict:
    count = {k: 0 for k in WUXING}
    score = {k: 0.0 for k in WUXING}
    for gz in pillars:
        g, z = gz[0], gz[1]
        count[WUXING_OF[g]] += 1
        count[WUXING_OF[z]] += 1
        score[WUXING_OF[g]] += 1
        hidden = CANG_GAN[z]
        for i, h in enumerate(hidden):
            score[WUXING_OF[h]] += HIDDEN_WEIGHT[len(hidden)][i]
    score = {k: round(v, 1) for k, v in score.items()}
    month_wx = WUXING_OF[pillars[1][1]]
    season = {}
    for k in WUXING:
        if k == month_wx:
            season[k] = "旺"
        elif sheng(month_wx, k):
            season[k] = "相"
        elif sheng(k, month_wx):
            season[k] = "休"
        elif ke(k, month_wx):
            season[k] = "囚"
        else:
            season[k] = "死"
    missing = [k for k in WUXING if count[k] == 0 and score[k] == 0]
    return {"count": count, "score": score, "season": season, "missing": missing}


SHI_SHEN_ORDER = ["比肩", "劫財", "食神", "傷官", "偏財", "正財", "七殺", "正官", "偏印", "正印"]
SHI_SHEN_GROUP = {
    "比肩": "比劫", "劫財": "比劫", "食神": "食傷", "傷官": "食傷", "偏財": "財星", "正財": "財星",
    "七殺": "官殺", "正官": "官殺", "偏印": "印星", "正印": "印星",
}


def shi_shen_stat(pillars: list[str]) -> dict:
    day = pillars[2][0]
    tou: dict[str, int] = {}
    cang: dict[str, int] = {}
    for i, gz in enumerate(pillars):
        if i != 2:
            s = shi_shen(day, gz[0])
            tou[s] = tou.get(s, 0) + 1
        for h in CANG_GAN[gz[1]]:
            s = shi_shen(day, h)
            cang[s] = cang.get(s, 0) + 1
    return {"tou": tou, "cang": cang}


# ─── 刑沖剋合會害破 ───────────────────────────────────────────
GAN_HE = {"甲己": "土", "乙庚": "金", "丙辛": "水", "丁壬": "木", "戊癸": "火"}
GAN_CHONG = ["甲庚", "乙辛", "丙壬", "丁癸"]
ZHI_HE = {"子丑": "土", "寅亥": "木", "卯戌": "火", "辰酉": "金", "巳申": "水", "午未": "土"}
ZHI_CHONG = ["子午", "丑未", "寅申", "卯酉", "辰戌", "巳亥"]
ZHI_HAI = ["子未", "丑午", "寅巳", "卯辰", "申亥", "酉戌"]
ZHI_PO = ["子酉", "卯午", "巳申", "寅亥", "丑辰", "未戌"]
SAN_HE = [("申子辰", "水"), ("亥卯未", "木"), ("寅午戌", "火"), ("巳酉丑", "金")]
SAN_HUI = [("寅卯辰", "木"), ("巳午未", "火"), ("申酉戌", "金"), ("亥子丑", "水")]
SAN_XING = [("寅巳申", "無恩之刑"), ("丑戌未", "恃勢之刑")]
ZI_XING = "辰午酉亥"


def _pair(a: str, b: str, order: str) -> str:
    return a + b if order.index(a) <= order.index(b) else b + a


def _sort(s: str, order: str) -> str:
    return "".join(sorted(s, key=order.index))


@dataclass
class Pos:
    label: str
    gan: str
    zhi: str
    dynamic: bool = False


def find_relations(positions: list[Pos]) -> list[dict]:
    """有動態柱（大運、流年）時，只回報至少牽涉一個動態柱的關係。"""
    out: list[dict] = []
    has_dyn = any(p.dynamic for p in positions)

    def keep(ps):
        return not has_dyn or any(p.dynamic for p in ps)

    def rel(kind, ps, chars, note, tone):
        out.append({"kind": kind, "at": [p.label for p in ps], "chars": chars, "note": note, "tone": tone})

    triad_cov: set[str] = set()
    xing_cov: set[str] = set()
    for tri in combinations(positions, 3):
        if not keep(tri):
            continue
        zs = _sort("".join(p.zhi for p in tri), ZHI)
        chars = "".join(p.zhi for p in tri)
        for st, wx in SAN_HE:
            if zs == _sort(st, ZHI):
                rel("地支三合", tri, chars, f"{wx}局", "he")
                triad_cov.update(a.label + b.label for a, b in combinations(tri, 2))
        for st, wx in SAN_HUI:
            if zs == _sort(st, ZHI):
                rel("地支三會", tri, chars, f"{wx}方", "he")
                triad_cov.update(a.label + b.label for a, b in combinations(tri, 2))
        for st, name in SAN_XING:
            if zs == _sort(st, ZHI):
                rel("地支三刑", tri, chars, name, "chong")
                xing_cov.update(a.label + b.label for a, b in combinations(tri, 2))

    for a, b in combinations(positions, 2):
        if not keep([a, b]):
            continue
        ps = [a, b]
        g = _pair(a.gan, b.gan, GAN)
        z = _pair(a.zhi, b.zhi, ZHI)
        gc, zc = a.gan + b.gan, a.zhi + b.zhi
        if g in GAN_HE:
            rel("天干五合", ps, gc, f"合化{GAN_HE[g]}", "he")
        elif g in GAN_CHONG:
            rel("天干相沖", ps, gc, "", "chong")
        else:
            wa, wb = WUXING_OF[a.gan], WUXING_OF[b.gan]
            if ke(wa, wb):
                rel("天干相剋", ps, gc, f"{a.gan}剋{b.gan}", "chong")
            elif ke(wb, wa):
                rel("天干相剋", ps, gc, f"{b.gan}剋{a.gan}", "chong")

        if z in ZHI_HE:
            rel("地支六合", ps, zc, f"合{ZHI_HE[z]}", "he")
        if a.label + b.label not in triad_cov:
            for st, wx in SAN_HE:
                if a.zhi == b.zhi or a.zhi not in st or b.zhi not in st:
                    continue
                if st[1] in (a.zhi, b.zhi):
                    rel("地支半合", ps, zc, f"半合{wx}局", "he")
                else:
                    rel("地支拱合", ps, zc, f"拱{st[1]}（{wx}局）", "he")
        if z in ZHI_CHONG:
            rel("地支六沖", ps, zc, "", "chong")
        if z == "子卯":
            rel("地支相刑", ps, zc, "無禮之刑", "chong")
        for st, name in SAN_XING:
            if a.label + b.label not in xing_cov and a.zhi != b.zhi and a.zhi in st and b.zhi in st:
                rel("地支相刑", ps, zc, name, "chong")
        if a.zhi == b.zhi and a.zhi in ZI_XING:
            rel("地支自刑", ps, zc, "", "chong")
        if z in ZHI_HAI:
            rel("地支六害", ps, zc, "", "chong")
        if z in ZHI_PO:
            rel("地支相破", ps, zc, "", "chong")
    return out


# ─── 真太陽時 ─────────────────────────────────────────────────
def true_solar_offset_min(dt: datetime, longitude: float, tz_meridian: float = 120.0) -> float:
    """經度時差＋均時差（分鐘）。"""
    n = dt.timetuple().tm_yday
    b = 2 * math.pi * (n - 81) / 364
    eot = 9.87 * math.sin(2 * b) - 7.53 * math.cos(b) - 1.5 * math.sin(b)
    return (longitude - tz_meridian) * 4 + eot


# ─── 主程式 ───────────────────────────────────────────────────
@dataclass
class BaZi:
    birth: datetime
    gender: str  # "male" / "female"
    pillars: list[dict] = field(default_factory=list)
    data: dict = field(default_factory=dict)


def build_bazi(birth: datetime, gender: str, da_yun_count: int = 9) -> dict:
    """birth：用來排盤的鐘點（已做真太陽時／夏令時修正）。晚子時（23 點）按次日排日柱。"""
    solar = Solar.fromYmdHms(birth.year, birth.month, birth.day, birth.hour, birth.minute, 0)
    lunar = solar.getLunar()
    ec = lunar.getEightChar()
    ec.setSect(1)  # 23:00 後日柱換次日
    fp = [ec.getYear(), ec.getMonth(), ec.getDay(), ec.getTime()]
    day_gan = fp[2][0]
    day_wx = WUXING_OF[day_gan]
    ctx = {"year_gan": fp[0][0], "year_zhi": fp[0][1], "month_zhi": fp[1][1],
           "day_gan": day_gan, "day_zhi": fp[2][1], "day_gz": fp[2]}

    def cang_of(z):
        return [{"gan": h, "shi_shen": shi_shen(day_gan, h)} for h in CANG_GAN[z]]

    pillars = []
    for i, gz in enumerate(fp):
        pillars.append({
            "label": "年月日時"[i], "gan": gz[0], "zhi": gz[1],
            "zhu_xing": "日主" if i == 2 else shi_shen(day_gan, gz[0]),
            "cang": cang_of(gz[1]),
            "yun": chang_sheng(day_gan, gz[1]),
            "zi_zuo": chang_sheng(gz[0], gz[1]),
            "na_yin": trad(_nayin(gz)),
            "shen_sha": shen_sha_of(gz[0], gz[1], ctx, i == 2),
        })

    # 命格：月支藏干依本、中、餘氣找透干者，都不透取本氣
    others = [fp[0][0], fp[1][0], fp[3][0]]
    month_cang = CANG_GAN[fp[1][1]]
    ge_gan = next((g for g in month_cang if g in others), month_cang[0])
    ge_ss = shi_shen(day_gan, ge_gan)
    ming_ge = "建祿格" if ge_ss == "比肩" else "月刃格" if ge_ss == "劫財" else f"{ge_ss}格"

    counts: dict[str, int] = {}
    for gz in fp:
        counts[gz[0]] = counts.get(gz[0], 0) + 1
        for h in CANG_GAN[gz[1]]:
            counts[h] = counts.get(h, 0) + 1
    organs = [{"gan": g, "organ": ORGAN[g], "count": counts.get(g, 0)} for g in GAN]

    wx = wuxing_stat(fp)
    same = sum(wx["score"][k] for k in WUXING if k == day_wx or shift_wx(k, 1) == day_wx)
    total = sum(wx["score"].values())
    pct = same / total * 100 if total else 50
    strong = pct >= 50
    if abs(pct - 50) <= 5:
        label = "中和偏旺" if strong else "中和偏弱"
    else:
        label = "身旺" if strong else "身弱"
    if strong:
        yong = {"用": shift_wx(day_wx, 1), "喜": shift_wx(day_wx, 2), "閒": shift_wx(day_wx, 3), "仇": shift_wx(day_wx, 4), "忌": day_wx}
    else:
        yong = {"用": shift_wx(day_wx, 4), "喜": day_wx, "閒": shift_wx(day_wx, 3), "仇": shift_wx(day_wx, 1), "忌": shift_wx(day_wx, 2)}

    # 人元用事
    prev_jie = lunar.getPrevJie(True)
    days_after = max(0, solar.subtractMinute(prev_jie.getSolar()) // 1440)
    acc, ry_gan = 0, month_cang[0]
    for g, d in REN_YUAN[fp[1][1]]:
        acc += d
        if days_after < acc:
            ry_gan = g
            break

    # 起運、大運、流年（流派 2：按分鐘折算）
    yun = ec.getYun(1 if gender == "male" else 0, 2)
    sy, sm, sd = yun.getStartYear(), yun.getStartMonth(), yun.getStartDay()
    start_solar = yun.getStartSolar()
    jq = start_solar.getLunar().getPrevJieQi(True)
    jq_days = round(start_solar.subtractMinute(jq.getSolar()) / 1440)
    first_stem = start_solar.getLunar().getYearGan()
    stem_a, stem_b = first_stem, GAN[(GAN.index(first_stem) + 5) % 10]

    da_yun = []
    for dy in yun.getDaYun(da_yun_count + 1):
        gz = dy.getGanZhi()
        da_yun.append({
            "gz": gz, "start_age": dy.getStartAge(), "end_age": dy.getEndAge(),
            "start_year": dy.getStartYear(), "end_year": dy.getEndYear(),
            "zhu_xing": shi_shen(day_gan, gz[0]) if gz else "",
            "cang": cang_of(gz[1]) if gz else [],
            "yun": chang_sheng(day_gan, gz[1]) if gz else "",
            "na_yin": trad(_nayin(gz)) if gz else "",
            "shen_sha": shen_sha_of(gz[0], gz[1], ctx) if gz else [],
            "liu_nian": [{"year": ln.getYear(), "gz": ln.getGanZhi(), "age": ln.getAge(),
                          "shi_shen": shi_shen(day_gan, ln.getGanZhi()[0])} for ln in dy.getLiuNian()],
        })

    return {
        "birth": birth, "gender": gender, "four": fp, "pillars": pillars,
        "lunar_text": f"農曆 {trad(lunar.getYearInGanZhi())}年 {trad(lunar.getMonthInChinese())}月 {trad(lunar.getDayInChinese())}",
        "day_master": day_gan, "day_wx": day_wx,
        "ming_gong": ec.getMingGong(), "shen_gong": ec.getShenGong(),
        "tai_yuan": ec.getTaiYuan(), "tai_xi": ec.getTaiXi(),
        "year_kong": ec.getYearXunKong(), "day_kong": ec.getDayXunKong(),
        "ming_ge": ming_ge,
        "ren_yuan": {"gan": ry_gan, "shi_shen": shi_shen(day_gan, ry_gan), "days": days_after, "jie": trad(prev_jie.getName())},
        "organs": organs, "wx": wx,
        "strength": {"same": round(same * 100), "diff": round((total - same) * 100), "label": label, "pct": round(pct)},
        "yong": yong, "forward": yun.isForward(),
        "start_text": f"出生後 {sy} 年 {sm} 個月 {sd} 天上大運",
        "start_date": start_solar.toYmd(),
        "jiao_yun_text": f"每逢{stem_a}或{stem_b}年，{trad(jq.getName())}後 {jq_days} 天交大運",
        "da_yun": da_yun,
    }


def _nayin(gz: str) -> str:
    from lunar_python.util import LunarUtil
    return LunarUtil.NAYIN.get(gz, "")


def relations_for(z: dict, year: int | None = None) -> list[str]:
    natal = [Pos(f"{p['label']}柱", p["gan"], p["zhi"]) for p in z["pillars"]]

    def fmt(r):
        return f"{r['kind']} {r['chars']}（{'、'.join(r['at'])}{'，' + r['note'] if r['note'] else ''}）"

    out = [f"原局：{fmt(r)}" for r in find_relations(natal)]
    if year:
        dy, ln = locate_year(z, year)
        dyn = []
        if dy and dy["gz"]:
            dyn.append(Pos("大運", dy["gz"][0], dy["gz"][1], True))
        if ln:
            dyn.append(Pos("流年", ln["gz"][0], ln["gz"][1], True))
        if dyn:
            out += [f"運歲：{fmt(r)}" for r in find_relations(natal + dyn)]
    return out


def locate_year(z: dict, year: int):
    for dy in z["da_yun"]:
        if dy["start_year"] <= year <= dy["end_year"]:
            ln = next((l for l in dy["liu_nian"] if l["year"] == year), None)
            return dy, ln
    return None, None


def bazi_to_text(z: dict, year: int | None = None) -> str:
    b: datetime = z["birth"]
    L = ["【八字命盤資料】（已排好，請直接引用，不要重新排盤）"]
    L.append(f"性別：{'男（乾造）' if z['gender'] == 'male' else '女（坤造）'}；排盤時刻：{b:%Y-%m-%d %H:%M}；{z['lunar_text']}")
    L.append(f"四柱：{'、'.join(p['label'] + '柱 ' + p['gan'] + p['zhi'] for p in z['pillars'])}；日主 {z['day_master']}（{z['day_wx']}）")
    for p in z["pillars"]:
        cang = " ".join(f"{c['gan']}({c['shi_shen']})" for c in p["cang"])
        L.append(f"- {p['label']}柱 {p['gan']}{p['zhi']}：天干十神 {p['zhu_xing']}；藏干 {cang}；十二運 {p['yun']}；納音 {p['na_yin']}；神煞 {'、'.join(p['shen_sha']) or '無'}")
    ry = z["ren_yuan"]
    L.append(f"命格（月令取格）：{z['ming_ge']}；人元用事：{ry['gan']}（{ry['shi_shen']}，{ry['jie']}後第 {ry['days']} 天）")
    L.append(f"命宮 {z['ming_gong']}、身宮 {z['shen_gong']}、胎元 {z['tai_yuan']}、胎息 {z['tai_xi']}；年空 {z['year_kong']}、日空 {z['day_kong']}")
    wx = z["wx"]
    L.append(f"五行個數：{' '.join(k + str(wx['count'][k]) for k in WUXING)}；含藏干力量：{' '.join(k + str(wx['score'][k]) for k in WUXING)}；月令：{' '.join(k + wx['season'][k] for k in WUXING)}")
    s, y = z["strength"], z["yong"]
    L.append(f"日主旺度（程式粗估）：同類 {s['same']}、異類 {s['diff']} → {s['label']}；扶抑法建議 用{y['用']} 喜{y['喜']} 閒{y['閒']} 仇{y['仇']} 忌{y['忌']}（僅供參考）")
    L.append(f"起運：{z['start_text']}（{'順行' if z['forward'] else '逆行'}），交運日 {z['start_date']}；{z['jiao_yun_text']}")
    L.append("大運：" + "；".join(f"{d['start_age']}-{d['end_age']}歲({d['start_year']}-{d['end_year']}) {d['gz']}[{d['zhu_xing']}/{d['yun']}]" for d in z["da_yun"] if d["gz"]))
    if year:
        dy, ln = locate_year(z, year)
        if dy and ln:
            L.append(f"目前選定：{dy['gz'] or '起運前'}大運、{ln['year']} 年 {ln['gz']} 流年（虛歲 {ln['age']}，流年天干十神 {ln['shi_shen']}）")
    rels = relations_for(z, year)
    if rels:
        L.append("刑沖剋合會害破（程式已算好）：")
        L += [f"- {r}" for r in rels]
    return "\n".join(L)
