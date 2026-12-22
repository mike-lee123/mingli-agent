"""八字命盤：版面仿星僑 NCC 手機版的出生八字盤；流年、流月另外一張。

四柱、十神、藏干、大運、旺度用 bazi_core；納音與交節時刻用 算命/卜卦/xuangua.py。
"""
from __future__ import annotations

import sys
from datetime import date, datetime
from html import escape

import mingli
from bazi_core import WUXING_OF, shi_shen

_DIR = str(mingli.GUA_DIR)
if _DIR not in sys.path:
    sys.path.append(_DIR)
import xuangua as xg  # noqa: E402

TG, DZ = xg.TG, xg.DZ
ZOO = "鼠牛虎兔龍蛇馬羊猴雞狗豬"
HELP = {"比肩", "劫財", "正印", "偏印"}                      # 幫身：藍；耗身：紅
GUA = {1: ("坎", "☵"), 2: ("坤", "☷"), 3: ("震", "☳"), 4: ("巽", "☴"), 6: ("乾", "☰"), 7: ("兌", "☱"), 8: ("艮", "☶"), 9: ("離", "☲")}
CSS = """<style>
.bn{overflow-x:auto}.bn .w{min-width:680px;max-width:900px;margin:0 auto;border:2px solid #808080;background:#fff;color:#111;font-family:"Noto Sans TC","Microsoft JhengHei",sans-serif}
.bn .r{border-bottom:1px solid #808080;padding:8px 14px;font-size:20px;line-height:1.6}.bn .r b{font-weight:400;color:#1414e0}.bn .r i{font-style:normal;color:#b02020}.bn .r u{text-decoration:none;color:#0a7d0a}
.bn .g{display:grid;border-bottom:1px solid #808080}.bn .g>div{border-right:1px solid #808080;text-align:center}.bn .g>div:last-child{border-right:0}
.bn .p5{grid-template-columns:repeat(5,1fr)}.bn .p10{grid-template-columns:repeat(10,1fr);background:#effbfc}.bn .p12{grid-template-columns:repeat(12,1fr);background:#fdf3ee}
.bn .hd{background:#eefbe9;color:#0a7d0a;font-size:26px;padding:4px 0}
.bn .k{display:flex;justify-content:center;gap:6px;align-items:flex-end}.bn .k .z{display:flex;flex-direction:column;font-weight:700;line-height:1.12}
.bn .k .n{writing-mode:vertical-rl;text-orientation:upright;color:#8a8a8a;line-height:1.05}
.bn .big{padding:10px 0 6px}.bn .big .z{font-size:54px}.bn .big .n{font-size:17px}.bn .mid{padding:5px 0}.bn .mid .z{font-size:25px;font-weight:500}.bn .mid .n{font-size:11px}
.bn .sm{font-size:14px;color:#555;line-height:1.45;padding:4px 2px}.bn .yr{font-size:17px;color:#b02020;border-bottom:1px solid #808080}.bn .yr.o{color:#f0643c}
.bn .j{font-size:13px;color:#0a7d0a;border-bottom:1px solid #c9b8ae;padding:2px 0}.bn .d{font-size:14px;color:#1414e0;border-bottom:1px solid #c9b8ae}
.bn .on{background:#fff6b0}.bn .h{background:#f1f1f1;font-size:14px;color:#444;padding:3px 10px;border-bottom:1px solid #808080}.bn .w>div:last-child{border-bottom:0}
.bn .p4{grid-template-columns:repeat(4,1fr)}.bn .bl{color:#1414f0}.bn .rd{color:#f01414}.bn .gr{color:#0a7d0a}.bn .pu{color:#8a1a9a}.bn .og{color:#f08a14}.bn .gy{color:#8a8a8a}
.bn .up{display:inline-flex;flex-direction:column;line-height:1.15}.bn .god{font-size:28px;padding:14px 0;min-height:64px}.bn .gan{font-size:54px;font-weight:700;line-height:1.25;padding:10px 0}
.bn .hid{display:flex;flex-direction:row-reverse;justify-content:flex-start;gap:4%;padding:4px 6px;font-size:28px}.bn .hid>div{width:30%}
.bn .lk{display:grid;grid-template-columns:25.4% repeat(10,1fr);border-bottom:1px solid #808080}.bn .lk>div{border-right:1px solid #808080;text-align:center}.bn .lk>div:last-child{border-right:0}
.bn .lk .a{font-size:22px;border-bottom:1px solid #808080;color:#b02020;padding:3px 0}.bn .lk .a.o{color:#f0643c}.bn .lk .b{font-size:27px;line-height:1.35;padding:4px 0}
.bn .bt{display:grid;grid-template-columns:36% 14.4% repeat(7,1fr) 7.4%;background:#eefbfc;border-bottom:1px solid #808080}.bn .bt>div{border-right:1px solid #808080;text-align:center}.bn .bt>div:last-child{border-right:0}
.bn .five{display:grid;grid-template-columns:repeat(5,1fr);font-size:25px;padding:8px 2px;line-height:1.5}.bn .t1{font-size:19px;padding:12px 0;border-bottom:1px solid #808080;min-height:62px}.bn .t2{font-size:20px;padding:12px 0}
.bn .ft{background:#fdeef3;font-size:25px;padding:8px 14px;letter-spacing:.04em}
</style>"""


def _gz(gz: str, cls: str) -> str:
    na = xg.nayin(TG.index(gz[0]), DZ.index(gz[1]))
    return f"<div class='k {cls}'><div class='z'><span>{gz[0]}</span><span>{gz[1]}</span></div><div class='n'>{na}</div></div>"


def year_gz(y: int) -> str:
    return TG[(y - 4) % 10] + DZ[(y - 4) % 12]


def months(y: int) -> list[tuple[str, datetime, str]]:
    """該年（立春起算）十二個節月：節名、交節時刻、干支。"""
    s = (y - 4) % 10 % 5 * 2 + 2
    return [(n, t, TG[(s + k) % 10] + DZ[(k + 2) % 12]) for k, (n, t) in enumerate(xg.jie_dates(y))]


def ming_gua(z: dict, birth: dict) -> tuple[str, str, str]:
    """八宅命卦（以立春換年）：卦名、卦象、東四／西四。"""
    y = birth["time"].year
    if year_gz(y) != z["four"][0]:
        y -= 1
    r = y
    while r > 9:
        r = sum(map(int, str(r)))
    n = 11 - r if birth["gender"] == "男" else 4 + r
    n = (n - 1) % 9 + 1
    if n == 5:
        n = 2 if birth["gender"] == "男" else 8
    name, sym = GUA[n]
    return name, sym, "東四" if n in (1, 3, 4, 9) else "西四"


def _up(s: str, cls: str = "") -> str:
    return f"<span class='up {cls}'>" + "".join(f"<span>{c}</span>" for c in s) + "</span>"


def html(z: dict, lunar_text: str, birth: dict, name: str, year: int) -> str:
    """出生八字盤。z：build_bazi 的結果；year：用來標示目前大運。"""
    t, sex = birth["time"], birth["gender"]; dm, dw = z["day_master"], z["day_wx"]
    ps = list(reversed(z["pillars"])); roc = t.year - 1911                     # 由左到右：時 日 月 年
    w = "木火土金水"; near = (w[(w.index(dw) - 1) % 5], dw)                      # 生我、同我＝幫身

    def tone(ch: str) -> str: return "bl" if WUXING_OF[ch] in near else "rd"
    def gtone(g: str) -> str: return "bl" if g in HELP else "rd"
    def cells(fn, cls=""): return "<div class='g p4'>" + "".join(f"<div class='{cls}'>{fn(p)}</div>" for p in ps) + "</div>"

    luck = [d for d in z["da_yun"] if d["gz"]][:10][::-1]; s = z["strength"]
    lk = "<div class='lk'><div><div class='a' style='color:#111'>日主旺度</div><div class='b' style='font-size:23px'>" + f"<span class='bl'>+{s['same']}</span><br><span class='rd'>-{s['diff']}</span></div></div>"
    lk += "".join(f"<div class='{'on' if d['start_year'] <= year <= d['end_year'] else ''}' title='{d['start_year']}–{d['end_year']}'><div class='a {'o' if k % 2 else ''}'>{d['start_age']}</div>"
                  f"<div class='b'>{''.join(f'<div class={tone(c)}>{c}</div>' for c in d['gz'])}</div></div>" for k, d in enumerate(luck)) + "</div>"
    col = {"木": "rd", "火": "pu", "土": "bl", "金": "gr", "水": "gy"}; se = z["wx"]["season"]; by = {v: k for k, v in se.items()}
    five = "<div class='five' style='background:#fdeef3;border-bottom:1px solid #808080'>" + "".join(f"<span>{k}</span>" for k in "用喜閒仇忌") + "".join(f"<span class='{col[z['yong'][k]]}'>{z['yong'][k]}</span>" for k in "用喜閒仇忌") + "</div>"
    five += "<div class='five'>" + "".join(f"<span>{k}</span>" for k in "旺相死囚休") + "".join(f"<span class='{col[by[k]]}'>{by[k]}</span>" for k in "旺相死囚休") + "</div>"
    ry = z["ren_yuan"]; gname, gsym, side = ming_gua(z, birth)
    small = [("日空", z["day_kong"], "gr"), ("年空", z["year_kong"], "pu"), ("胎息", z["tai_xi"], "og"), ("胎元", z["tai_yuan"], "og"), ("命格", z["ming_ge"].replace("格", ""), "pu"),
             ("身宮", z["shen_gong"], "gr"), ("命宮", z["ming_gong"], "bl")]
    bt = (f"<div class='bt'><div>{five}</div><div style='display:flex;justify-content:center;gap:10px;align-items:center;font-size:23px'>{_up(ry['gan'] + '　' + ry['shi_shen'], 'bl')}{_up('人元用事')}</div>"
          + "".join(f"<div><div class='t1'>{_up(a)}</div><div class='t2'>{_up(b, c)}</div></div>" for a, b, c in small)
          + f"<div style='font-size:24px;padding:10px 0'>{_up(side, 'bl')}<div style='font-size:40px;line-height:1.3'>{gsym}</div><span class='rd'>{gname}</span></div></div>")
    yang = "陽" if TG.index(z["four"][0][0]) % 2 == 0 else "陰"
    body = (
        f"<div class='r' style='display:flex;justify-content:space-between'><span>公元 <i>{t.year}</i> 年　<u>肖{ZOO[DZ.index(z['four'][0][1])]}</u>　<b>{yang}{sex}</b></span><span style='font-size:28px;color:#14149a'>{escape(name)}</span></div>"
        f"<div class='r'>農曆　<i>{lunar_text}</i><br>{'民國' if roc > 0 else '國曆'}　<b>{roc if roc > 0 else t.year}</b> 年　<b>{t.month}</b> 月　<b>{t.day}</b> 日　<b>{t:%H:%M}</b></div>"
        + cells(lambda p: _up("命主", "gy") if p["label"] == "日" else _up(p["zhu_xing"], gtone(p["zhu_xing"])), "god") + cells(lambda p: f"{p['gan']}<br>{p['zhi']}", "gan")
        + cells(lambda p: "<div class='hid'>" + "".join(f"<div class='{gtone(c['shi_shen'])}'>{c['gan']}</div>" for c in p["cang"]) + "</div>")
        + cells(lambda p: "<div class='hid'>" + "".join(f"<div>{_up(c['shi_shen'], gtone(c['shi_shen']))}</div>" for c in p["cang"]) + "</div>")
        + lk + bt + f"<div class='ft'>{z['jiao_yun_text']}</div>")
    return CSS.replace("\n", "") + f"<div class='bn'><div class='w'>{body}</div></div>"


def flow_html(z: dict, birth: dict, year: int, today: date | None = None) -> str:
    """流年兩排（前十年、後十年）與該年流月。"""
    t = birth["time"]; dm = z["day_master"]; today = today or date.today()

    def years(a: int) -> str:
        return "<div class='g p10'>" + "".join(
            f"<div class='{'on' if y == year else ''}'><div class='yr {'o' if y % 2 else ''}'>{y}</div>{_gz(year_gz(y), 'mid')}<div class='sm'>{shi_shen(dm, year_gz(y)[0])}"
            f"<br>{f'{y - t.year + 1} 歲' if y >= t.year else '—'}</div></div>" for y in range(a + 9, a - 1, -1)) + "</div>"

    ms = months(year); cur = next((k for k in range(11, -1, -1) if ms[k][1].date() <= today), None) if ms[0][1].date() <= today < months(year + 1)[0][1].date() else None
    body = ("<div class='h'>流年（虛歲以年份計）</div>" + years(year - 10) + years(year) + f"<div class='h'>{year} 年流月（交節為台灣時間）</div><div class='g p12'>" + "".join(
        f"<div class='{'on' if k == cur else ''}'><div class='j'>{k + 1}{ms[k][0]}</div><div class='d' title='{ms[k][1]:%Y-%m-%d %H:%M}'>{ms[k][1].month}/{ms[k][1].day}</div>{_gz(ms[k][2], 'mid')}<div class='sm'>{shi_shen(dm, ms[k][2][0])}</div></div>"
        for k in range(11, -1, -1)) + "</div>")
    return CSS.replace("\n", "") + f"<div class='bn'><div class='w'>{body}</div></div>"
