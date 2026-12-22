"""排盤工具：直接呼叫使用者現有的三套程式，不複製、不修改。
雲端版由「打包上雲端.py」把這些程式收進 vendor 資料夾；有 vendor 就用 vendor，沒有就用桌面上的原程式。

  八字      八字預測/streamlit_bazi/bazi_core.py
  紫微斗數  紫微斗數倪/ziwei-doushu（用 node 執行同一份 generateChart，見 ziwei_ni.mjs）：安星、廟旺、雜曜、四化、大限
            流年、流月的疊宮沿用 算命/紫微斗數算命/ziwei.py 的公式，但套在倪版的盤上
  六爻      易經卜卦/index.html（用 node 執行同一份程式，見 liuyao.js）
  解讀參考  ~/.claude/skills/ziwei-reading/references

統一口徑：23:00 起算次日（晚子時換日）。原本 ziwei.py 的八字用 00:00 換日，兩套在 23 點出生時日柱會不同，
所以八字一律取 bazi_core；紫微在 23 點出生時以次日子時排盤。
"""
from __future__ import annotations

import io
import json
import os
import re
import secrets
import subprocess
import sys
from datetime import date, datetime, timedelta
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = Path(os.environ.get("MINGLI_BASE") or HERE.parent)
BAZI_DIR = BASE / "八字預測" / "streamlit_bazi"
NI_DIR = BASE / "紫微斗數倪" / "ziwei-doushu"
ZIWEI_DIR = BASE / "算命" / "紫微斗數算命"
YIJING = BASE / "易經卜卦" / "index.html"
REFS = Path.home() / ".claude" / "skills" / "ziwei-reading" / "references"
GUA_DIR = BASE / "算命" / "卜卦"
NI_CMD = ["node", "--import", "tsx", str(HERE / "ziwei_ni.mjs"), str(NI_DIR)]
VENDOR = HERE / "vendor"
PUBLIC = VENDOR.is_dir()                  # 雲端版：網站公開，擁有者的金鑰要輸入 AI 密碼才能用
if PUBLIC:
    BAZI_DIR = ZIWEI_DIR = GUA_DIR = NI_DIR = VENDOR
    YIJING, REFS = VENDOR / "yijing.js", VENDOR / "references"
    NI_CMD = ["node", str(VENDOR / "ziwei_ni.cjs")]

for _d in (BAZI_DIR, ZIWEI_DIR):
    if str(_d) not in sys.path:
        sys.path.append(str(_d))
import bazi_core  # noqa: E402
from lunar_python import LunarYear  # noqa: E402

# lunar-python 只快取最近一個農曆年，排大運流年時會反覆重算相鄰年份（有些生日要 4 秒）；多記幾年，結果不變
if not hasattr(LunarYear.fromYear, "cache_info"):
    LunarYear.fromYear = staticmethod(lru_cache(maxsize=256)(LunarYear.fromYear))

# ziwei.py 在 Windows 匯入時會換掉 sys.stdout；先給它一個假的，匯入後還原
_out = sys.stdout
sys.stdout = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
try:
    import ziwei  # noqa: E402
finally:
    sys.stdout = _out

MAIN = ziwei.MAIN_STARS
MINOR = {"文昌", "文曲", "左輔", "右弼", "天魁", "天鉞", "祿存", "天馬", "地空", "地劫", "火星", "鈴星", "擎羊", "陀羅"}
MISC = {"紅鸞", "天喜", "天姚", "天刑", "龍池", "鳳閣", "天哭", "天虛", "三台", "八座", "恩光", "天貴", "孤辰", "寡宿", "華蓋", "咸池", "天巫", "天月", "陰煞"}
PALACES = ziwei.PALACE_ORDER
TOPICS = {"門派與引用": "schools.md", "十四主星": "star-nature.md", "四化與疊宮": "sihua-theory.md",
          "十二宮現代對照": "modern-mapping.md", "八字與合參": "bazi-theory.md"}
MAX_YEARS = 12

# 台灣時鐘比標準時間快 1 小時的期間（取自 紫微斗數倪 lib/ziwei/dst-tw.ts，來源 IANA tzdata）
TW_SHIFT = [
    ((1937, 10, 1), (1945, 9, 20), "日治時期使用日本時間"),
    *[((y, a, 1), (y, b, c), "實施夏令時間") for y, a, b, c in [
        (1948, 5, 9, 30), (1949, 5, 9, 30), (1950, 5, 9, 30), (1951, 5, 9, 30), (1952, 3, 10, 31), (1953, 4, 10, 31),
        (1954, 4, 10, 31), (1955, 4, 9, 30), (1956, 4, 9, 30), (1957, 4, 9, 30), (1958, 4, 9, 30), (1959, 4, 9, 30),
        (1960, 6, 9, 30), (1961, 6, 9, 30), (1974, 4, 9, 30), (1975, 4, 9, 30), (1979, 7, 9, 30)]],
    ((1946, 5, 15), (1946, 9, 30), "實施夏令時間"), ((1947, 4, 15), (1947, 10, 31), "實施夏令時間"),
]


def taiwan_shift(d: date) -> str:
    """當天台灣時鐘快 1 小時的原因；沒有就回傳空字串。"""
    return next((why for a, b, why in TW_SHIFT if date(*a) <= d <= date(*b)), "")


class ToolError(ValueError):
    """要告訴 Claude 的錯誤。"""


@lru_cache(maxsize=32)
def bazi_chart(t: datetime, gender: str) -> dict:
    return bazi_core.build_bazi(t, "male" if gender == "男" else "female", 10)


def with_lean(z: dict, lean: str) -> dict:
    """使用者指定身強或身弱時，照扶抑法重排用喜閒仇忌（不改旺度分數）。"""
    if not lean:
        return z
    w, d = "木火土金水", z["day_wx"]; i = w.index(d)
    seq = (1, 2, 3, 4, 0) if lean == "身強" else (4, 0, 3, 1, 2)
    return {**z, "yong": {k: w[(i + n) % 5] for k, n in zip("用喜閒仇忌", seq)}, "strength": {**z["strength"], "label": f"{lean}（使用者指定）"}}


# 不可以快取：_apply_ni 會修改這個物件
def lunar_base(t: datetime, gender: str):
    """農曆日期、年干支等基本資料（不含倪版安星）。"""
    if t.hour == 23:
        t = t + timedelta(hours=1)
    return ziwei.ZiWeiChart(t.year, t.month, t.day, t.hour, t.minute, "M" if gender == "男" else "F")


def _ni(births: list[tuple[datetime, str]]) -> list[dict]:
    q = []
    for t, g in births:
        d = t + timedelta(hours=1) if t.hour == 23 else t
        q.append({"y": d.year, "m": d.month, "d": d.day, "branch": (t.hour + 1) // 2 % 12, "gender": "male" if g == "男" else "female"})
    try:
        r = subprocess.run(NI_CMD, input=json.dumps(q), cwd=NI_DIR, capture_output=True,
                           text=True, encoding="utf-8", timeout=60, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.TimeoutExpired):
        raise ToolError("紫微排盤程式無法執行：雲端請確認 packages.txt 有上傳（內容是 nodejs）" if PUBLIC else "紫微斗數倪的排盤程式無法執行（要安裝 Node.js，且桌面要有「紫微斗數倪」資料夾）") from None
    if r.returncode:
        print("[ziwei_ni]", r.stderr[-800:], file=sys.stderr)
        raise ToolError("紫微斗數倪的排盤程式執行失敗")
    return json.loads(r.stdout)


def _apply_ni(c, n: dict):
    """把倪版的盤套進 ziwei.py 的物件，讓流年、流月的疊宮公式用同一張盤。"""
    c.lunar_text = f"{c.year_gz}年{'閏' if c.is_leap_month else ''}{c.lunar_month}月{c.lunar_day}日{c.hour_branch}時"
    if c.is_leap_month and c.lunar_day > 15:              # 倪版預設「月中分界」：閏月後半算下個月
        c.lunar_month = c.lunar_month % 12 + 1
    c.ming_idx, c.shen_idx, c.ju_name, c.ming_zhu, c.shen_zhu = n["ming"], n["shen"], n["ju"], n["mingZhu"], n["shenZhu"]
    c.yinyang, c.lunar_pillars = n["yinyang"], n["lunarPillars"]
    c.star_palace, c.palace_stars, c.birth_sihua, c.light, c.dayun_of = {}, {i: [] for i in range(12)}, {}, {}, {}
    c.star_type, c.boshi = {}, {}
    for p in n["palaces"]:
        i = p["branch"]
        c.stem_of[i] = ziwei.STEMS[p["stem"]]; c.dayun_of[i] = tuple(p["decade"]); c.boshi[i] = p["boshi"]
        for s in p["stars"]:
            c.palace_stars[i].append(s["n"]); c.star_palace[s["n"]] = i; c.star_type[s["n"]] = s["type"]
            if s["hua"]:
                c.birth_sihua[s["n"]] = "化" + s["hua"]
            if s["light"]:
                c.light[s["n"]] = s["light"]
    return c


@lru_cache(maxsize=32)
def ziwei_chart(t: datetime, gender: str):
    return _apply_ni(lunar_base(t, gender), _ni([(t, gender)])[0])


def hour_edge(t: datetime) -> int:
    """離最近的時辰交界（奇數整點）幾分鐘。"""
    m = (t.hour * 60 + t.minute - 60) % 120
    return min(m, 120 - m)


def _node(payload: dict) -> dict:
    try:
        r = subprocess.run(["node", str(HERE / "liuyao.js"), str(YIJING)], input=json.dumps(payload), capture_output=True,
                           text=True, encoding="utf-8", timeout=20, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.TimeoutExpired):
        raise ToolError("六爻程式無法執行（需要 Node.js）") from None
    if r.returncode:
        raise ToolError("六爻程式排卦失敗")
    return json.loads(r.stdout)


@lru_cache(maxsize=1)
def yijing_lists() -> dict:
    return _node({"list": True})


CATS = {"self": "自身運勢", "cai": "求財生意", "guan": "工作升遷", "wen": "考試文書合約", "hunm": "感情（男問女）", "hunf": "感情（女問男）",
        "bing": "健康", "zi": "子女寵物", "fu": "父母房車", "xiong": "朋友同事", "shi": "失物", "xing": "出行", "song": "訴訟"}


def cast(vals: list[int], cat: str, when: datetime) -> dict:
    return _node({"vals": vals, "cat": cat, "when": when.strftime("%Y-%m-%dT%H:%M")})


class MingTools:
    """birth：{'time': 排盤時刻（已修正）, 'gender': '男'/'女', 'notes': [...]} 或 None。casts：這次瀏覽起過的卦。"""

    def __init__(self, birth: dict | None, casts: dict | None = None, now: datetime | None = None, lean: str = ""):
        self.lean = lean           # 使用者指定日主強弱：""（程式計算）、"身強"、"身弱"
        self.birth, self.casts, self.now = birth, casts if casts is not None else {}, now or datetime.now()
        self.new_cast = False      # 每次提問最多起一個新卦

    # ---- 共用 ----
    def _b(self) -> dict:
        if not self.birth:
            raise ToolError("還沒有出生資料。請使用者在左側填出生日期、時間、性別，再按「排盤」")
        return with_lean(bazi_chart(self.birth["time"], self.birth["gender"]), self.lean)

    def _z(self):
        self._b()
        return ziwei_chart(self.birth["time"], self.birth["gender"])

    def _year(self, year: int) -> int:
        lo = self.birth["time"].year if self.birth else 1900
        if type(year) is not int or not lo <= year <= lo + 99:
            raise ToolError(f"年份要在 {lo}–{lo + 99} 之間")
        return year

    def _notes(self) -> list[str]:
        out = list(self.birth["notes"]); s = self._b()["strength"]
        if self.lean:
            out.append(f"用喜閒仇忌依使用者指定的「{self.lean}」排列（例如照星僑等其他軟體），不是程式計算的結果；請以此為準")
        elif abs(s["pct"] - 50) <= 5:
            out.append(f"日主強弱接近中和（幫身 {s['same']}、耗身 {s['diff']}），各家計分不同，用喜閒仇忌可能完全相反，喜忌的結論要保守")
        edge = hour_edge(self.birth["time"]); z = lunar_base(self.birth["time"], self.birth["gender"])
        if edge <= 15:
            out.append(f"出生時間離時辰交界只有 {edge} 分鐘，差一點就是另一張盤，請核對出生時間，結論也要保守")
        if self.birth["time"].hour == 23:
            out.append("23 點後出生：本工具以 23:00 換日，有些門派以 00:00 換日，日柱與部分星曜會不同")
        if z.is_leap_month:
            out.append("農曆閏月出生：紫微盤照紫微斗數倪的預設，前半月算當月、十六日以後算下個月；有些門派整月算當月，命宮會不同")
        return out

    @staticmethod
    def _layers(c, r) -> list[dict]:
        out = []
        for i in range(12):
            if r["layers"][i]:
                out.append({"宮": c.palace_name(i) + "宮", "四化": [f"{lay}{s}{t}" for lay, s, t in r["layers"][i]],
                            "疊": [f"{t}×{n}" for t, n in r["overlaps"].get(i, {}).items()]})
        return out

    # ---- 工具 ----
    def bazi(self):
        return {"命盤": bazi_core.bazi_to_text(self._b()), "注意": self._notes()}

    def ziwei(self):
        c = self._z(); out = []
        for k, name in enumerate(PALACES):
            i = (c.ming_idx - k) % 12; stars = c.palace_stars[i]
            out.append({"宮": name + "宮", "干支": c.palace_gz(i), "主星": [s + (f"（{c.light[s]}）" if s in c.light else "") for s in stars if s in MAIN] or "空宮（借對宮參看）",
                        "輔星煞星": [s + (f"（{c.light[s]}）" if s in c.light else "") for s in stars if s in MINOR],
                        "雜曜": [s for s in stars if s not in MAIN and s not in MINOR], "生年四化": [s + c.birth_sihua[s] for s in stars if s in c.birth_sihua],
                        "身宮": i == c.shen_idx, "大限虛歲": list(c.dayun_of[i]), "對宮": c.palace_name((i + 6) % 12) + "宮",
                        "三合宮": [c.palace_name((i + d) % 12) + "宮" for d in (4, 8)],
                        "宮干飛化": [f"{f['star']}{f['tag']}入{f['target_name']}宮" + ("（自化）" if f["is_self"] else "") for f in c.flying_sihua(i)]})
        return {"五行局": c.ju_name, "農曆": c.lunar_text, "命主": c.ming_zhu, "身主": c.shen_zhu,
                "十二宮": out, "說明": "括號內是廟旺利陷（依《斗數全書》表）：廟、旺最強，得、利次之，平普通，不、陷最弱", "未計算": "小限", "注意": self._notes()}

    def year(self, year):
        y = self._year(year); b, c = self._b(), self._z()
        dy, ln = bazi_core.locate_year(b, y); r = c.liunian_analysis(y)
        if not ln:
            raise ToolError(f"{y} 年超出八字大運範圍")
        return {"年": y, "虛歲": r["age"],
                "八字": {"大運": dy["gz"] or "尚未起運", "大運天干十神": dy["zhu_xing"], "大運年份": [dy["start_year"], dy["end_year"]], "流年": ln["gz"],
                       "流年天干十神": ln["shi_shen"], "運歲與原局": [x[3:] for x in bazi_core.relations_for(b, y) if x.startswith("運歲")]},
                "紫微": {"大限宮": c.palace_name(r["dayun_idx"]) + "宮" if r["dayun_idx"] is not None else "尚未起運",
                       "大限虛歲": list(r["dayun_range"] or []), "流年": r["liu_stem"] + r["liu_branch"],
                       "流年命宮落在本命": c.palace_name(r["liu_palace_idx"]) + "宮", "本命大限流年四化": self._layers(c, r)},
                "說明": "八字以立春換年，紫微以農曆正月初一換年，年初出現的事兩邊可能差一年。"}

    def month(self, year, month):
        y = self._year(year)
        if not 1 <= month <= 12:
            raise ToolError("月份要 1–12")
        c = self._z(); d = datetime(y, month, 15, 12); r = c.liuyue_analysis(y, month, 15)
        ec = bazi_core.Solar.fromYmdHms(y, month, 15, 12, 0, 0).getLunar().getEightChar(); mz = ec.getMonth()
        return {"西元": f"{d:%Y-%m-15} 所在的月份", "八字流月": mz, "流月天干十神": bazi_core.shi_shen(self._b()["day_master"], mz[0]),
                "農曆月": f"{'閏' if r['is_leap_month'] else ''}{r['lunar_month']}月", "流月命宮落在本命": c.palace_name(r["yue_palace_idx"]) + "宮",
                "四層四化": self._layers(c, r)}

    def compare_years(self, start, end):
        a, z = self._year(start), self._year(end)
        if not 0 <= z - a < MAX_YEARS:
            raise ToolError(f"一次最多比較 {MAX_YEARS} 年，開始年要在前")
        out = []
        for y in range(a, z + 1):
            f = self.year(y)
            out.append({"年": y, "虛歲": f["虛歲"], "大運": f["八字"]["大運"], "流年": f["八字"]["流年"], "流年天干十神": f["八字"]["流年天干十神"],
                        "沖刑害": [x for x in f["八字"]["運歲與原局"] if "流年" in x and re.search("沖|刑|害", x)],
                        "疊化": [f"{p['宮']}{t}" for p in f["紫微"]["本命大限流年四化"] for t in p["疊"]]})
        return out

    def reference(self, topic):
        if topic not in TOPICS:
            raise ToolError("沒有這個主題")
        try:
            return (REFS / TOPICS[topic]).read_text("utf-8")
        except OSError:
            raise ToolError("找不到解讀參考資料") from None

    def cast_hexagram(self, question, category, tosses):
        q = re.sub(r"[\s，。？！、,.?!]", "", str(question))
        if not q or category not in CATS:
            raise ToolError("要有明確的問題和類別")
        old = self.casts.get(q)
        if old:
            return {**old["卦"], "提醒": f"這件事已在 {old['時間']} 起過卦，沿用原卦，不重複占問"}
        if self.new_cast:
            raise ToolError("一次提問只起一個卦。請先解這一卦，其他問題請使用者另外問")
        if tosses and (len(tosses) != 6 or any(v not in (6, 7, 8, 9) for v in tosses)):
            raise ToolError("使用者自己擲的結果要有六個數字，由初爻到上爻，每個是 6、7、8、9")
        # 三枚銅錢：背 3、字 2，和原網頁相同
        vals = list(tosses) or [sum(3 if secrets.randbits(1) else 2 for _ in range(3)) for _ in range(6)]
        g = {"所問": str(question).strip()[:200], "類別": CATS[category], "六爻由初到上": vals,
             "來源": "使用者自己擲的" if tosses else "程式隨機擲三枚銅錢六次", **cast(vals, category, self.now)}
        self.casts[q] = {"卦": g, "時間": self.now.strftime("%m/%d %H:%M")}; self.new_cast = True
        return g

    def run(self, name: str, args: dict) -> tuple[str, bool]:
        from agent import LABELS
        if name not in LABELS:
            return f"沒有這個工具：{name}", True
        try:
            out = getattr(self, name)(**args)
            return out if isinstance(out, str) else json.dumps(out, ensure_ascii=False), False
        except ToolError as e:
            return str(e), True
        except Exception as e:  # noqa: BLE001
            print(f"[agent] 工具 {name} 失敗：{e!r}", file=sys.stderr)
            return "這項計算失敗，請說明查不到，不要自行推算", True


# ---------- 事後核對：AI 說的內容真的在盤上嗎 ----------
_STAR = "|".join(sorted(MAIN | MINOR | MISC))
_PAL = "|".join(p for p in PALACES)
_ALIAS = {"交友": "僕役", "事業": "官祿"}
_PALX = _PAL + "|" + "|".join(_ALIAS)
_STAR_IN = re.compile(rf"({_STAR})星?(?:化[祿權科忌])?(?:就|都|也|正)?(?:飛入|坐守|坐落|落在|落入|位於|守在|坐在|坐|在|入|落|守|居)(?:你的|本命的?|命盤的?)?({_PALX})宮")
_PAL_HAS = re.compile(rf"(?<!流年)(?<!大限)(?<!流月)(?:^|(?<=[^\u4e00-\u9fff])|(?<=你的)|(?<=本命))({_PALX})宮(?:裡|內)?(?:的?主星)?(?:是|為|有|坐)((?:{_STAR})(?:[、和與及]?(?:{_STAR}))*)")
_GZ = re.compile("[甲乙丙丁戊己庚辛壬癸][子丑寅卯辰巳午未申酉戌亥]")


def verify(reply: str, evidence: str, tools: MingTools) -> list[str]:
    """回傳對不上的說法。只檢查能由程式判定的事實，不評論解讀好壞。"""
    text = reply.replace("**", ""); bad = []
    known = set(_GZ.findall(evidence))
    for gz in dict.fromkeys(_GZ.findall(text)):
        if "甲乙丙丁戊己庚辛壬癸".index(gz[0]) % 2 == "子丑寅卯辰巳午未申酉戌亥".index(gz[1]) % 2 and gz not in known:
            bad.append(f"干支「{gz}」不在查到的盤上")
    if tools.birth:
        c = tools._z(); at = {s: c.palace_name(i) for s, i in c.star_palace.items()}
        claims = [(s, p) for s, p in _STAR_IN.findall(text)]
        for p, stars in _PAL_HAS.findall(text):
            claims += [(s, p) for s in re.findall(_STAR, stars)]
        for s, p in dict.fromkeys(claims):
            if at.get(s) != _ALIAS.get(p, p):
                bad.append(f"「{s}在{p}宮」不對，盤上{s}在{at.get(s)}宮")
    if tools.casts:
        for n in yijing_lists()["names"]:
            if n in text and n not in evidence:
                bad.append(f"卦名「{n}」不是這次起的卦")
    for m in re.finditer(r"「([^」]{8,})」", text):
        around = text[max(0, m.start() - 25):m.start()]
        plain = re.sub(r"[\s，。；：、！？]", "", m.group(1))
        if ("《" in around or re.search("原文|古籍|爻辭|卦辭|云|曰", around)) and plain not in re.sub(r"[\s，。；：、！？]", "", evidence):
            bad.append(f"引文「{m.group(1)[:16]}…」在資料裡找不到原文，請當成待查")
    return bad
