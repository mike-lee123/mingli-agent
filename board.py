"""紫微十二宮方盤：版面仿「紫微斗數倪」的 ChartBoard／PalaceCell／BaZiCenter。"""
from __future__ import annotations

from html import escape

from bazi_core import trad, _nayin
from mingli import ziwei

DZ, TG = ziwei.BRANCHES, ziwei.STEMS
GRID = {5: (1, 1), 6: (1, 2), 7: (1, 3), 8: (1, 4), 4: (2, 1), 9: (2, 4), 3: (3, 1), 10: (3, 4), 2: (4, 1), 1: (4, 2), 0: (4, 3), 11: (4, 4)}
SYMBOL = {"廟": "◎", "旺": "○", "得": "△", "利": "△", "平": "△", "閒": "△", "地": "△", "不": "╳", "陷": "╳"}
ORDER = ["major", "lucky", "sha", "minor"]
HUA = {"祿": "#10b981", "權": "#3b82f6", "科": "#eab308", "忌": "#ef4444"}
JIANG = "將星 攀鞍 歲驛 息神 華蓋 劫煞 災煞 天煞 指背 咸池 月煞 亡神".split()
SUI = "歲建 晦氣 喪門 貫索 官符 小耗 歲破 龍德 白虎 天德 弔客 病符".split()
JIANG_START = {0: 0, 4: 0, 8: 0, 1: 9, 5: 9, 9: 9, 2: 6, 6: 6, 10: 6, 3: 3, 7: 3, 11: 3}
WX = dict(zip("甲乙丙丁戊己庚辛壬癸子丑寅卯辰巳午未申酉戌亥", "木木火火土土金金水水水土木木土火火土金金土水"))
WXC = {"木": "#4fb06d", "火": "#f0716c", "土": "#d2a24a", "金": "#c9c9c9", "水": "#5a9fe0"}
ZOO = "鼠牛虎兔龍蛇馬羊猴雞狗豬"
CSS = """<style>
.zw{overflow-x:auto;background:#050b16;border-radius:10px;padding:14px;color:#e5e7eb;font-family:"Noto Sans TC","Microsoft JhengHei",sans-serif}
.zw .t{text-align:center;margin-bottom:10px;min-width:820px}.zw .t b{font-size:20px;letter-spacing:.2em;color:#f1e3b4}.zw .t div{font-size:14px;color:#b9c4d6;margin-top:4px}
.zw .g{display:grid;grid-template-columns:repeat(4,1fr);grid-template-rows:repeat(4,minmax(205px,auto));gap:1px;background:#8a6f2f;border:1px solid #8a6f2f;min-width:820px}
.zw .c{background:#050b16;padding:6px;display:flex;flex-direction:column;justify-content:space-between}
.zw .c.ming{background:#15130c}.zw .c.dec{background:#140d22;box-shadow:inset 4px 0 0 #9333ea}.zw .c.san{box-shadow:inset 0 0 0 2px #2f6fdc}.zw .c.foc{background:#0d1f42;box-shadow:inset 0 0 0 3px #60a5fa}
.zw .s{display:flex;flex-direction:row-reverse;flex-wrap:wrap;align-items:flex-start;align-content:flex-start;gap:4px 3px}
.zw .s>div{display:flex;flex-direction:column;align-items:center}
.zw .v{writing-mode:vertical-rl;text-orientation:upright;line-height:1.05}
.zw .major{font-size:19px;font-weight:700;color:#f59e0b}.zw .lucky{font-size:16px;color:#38bdf8}.zw .sha{font-size:16px;color:#f87171}.zw .minor{font-size:14px;color:#aab6c8}
.zw .y{font-size:13px;line-height:15px;color:#f87171}
.zw .h{font-size:13px;font-weight:700;line-height:17px;min-width:18px;text-align:center;border-radius:4px;margin-top:2px;color:#fff}
.zw .o{background:transparent!important;border:1px dashed}.zw .o small{font-size:9px}
.zw .f{display:flex;align-items:flex-end;justify-content:space-between;margin-top:6px}.zw .f .l{font-size:12px;line-height:1.25;color:#aab6c8}.zw .f .l i{font-style:normal;color:#a78bfa}
.zw .f .m{text-align:center;line-height:1.15}.zw .f .m b{display:block;font-size:16px}.zw .f .m span{font-size:22px;font-weight:700;letter-spacing:.08em;color:#ef4444}.zw .f .m span.mg{color:#f59e0b}
.zw .f .m em{font-style:normal;font-size:12px;font-weight:700;color:#38bdf8;border:1px solid #38bdf8;border-radius:3px;padding:0 2px;margin-left:3px;vertical-align:4px}
.zw .f .r{font-size:17px;line-height:1.15;text-align:center;color:#cbd5e1}
.zw .mid{grid-row:2/4;grid-column:2/4;background:#050b16;padding:8px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:9px;font-size:13px;color:#b9c4d6}
.zw .b{display:flex;flex-direction:row-reverse;border:1px solid #33415c}.zw .b>div{border-left:1px solid #33415c;padding:3px 6px;text-align:center}.zw .b>div:last-child{border-left:0}
.zw .b .k{font-size:12px;color:#93a1b8;margin-bottom:4px}
</style>"""


def _gz(gz: str, size: int, sep: str = "") -> str:
    return sep.join(f"<span style='font-size:{size}px;font-weight:700;color:{WXC[WX[ch]]}'>{ch}</span>" for ch in gz)


def _hua(tag: str, over: str = "") -> str:
    col = HUA[tag]
    return f"<span class='h o' style='color:{col};border-color:{col}'><small>{over}</small>{tag}</span>" if over else f"<span class='h' style='background:{col}'>{tag}</span>"


def html(c, bz: dict, birth: dict, name: str, view: str, year: int, focus: str = "") -> str:
    """c：套好倪版星曜的命盤；bz：bazi_core 的八字；view：本命／大限／流年；focus：要標三方四正的宮名。"""
    age = c.liunian_age(year); dec = c.dayun_palace_by_age(age); yb = (year - 4) % 12
    stem = c.stem_of[dec] if view == "大限" and dec is not None else TG[(year - 4) % 10] if view == "流年" else None
    over = dict(zip(ziwei.SIHUA_TABLE[stem], "祿權科忌")) if stem else {}
    anchor = dec if view == "大限" and dec is not None else yb if view == "流年" else DZ.index(c.year_branch)
    fi = next((i for i in range(12) if c.palace_name(i) == focus), None) if focus else None
    cells = []
    for i, (row, col) in GRID.items():
        stars = sorted(c.palace_stars[i], key=lambda s: ORDER.index(c.star_type[s])); out = []
        if not any(c.star_type[s] == "major" for s in stars):
            out.append("<div><span class='v minor'>空宮</span></div>")
        for s in stars:
            sym = SYMBOL.get(c.light.get(s, ""), "")
            out.append(f"<div title='{s}{c.light.get(s, '')}'><span class='v {c.star_type[s]}'>{s}</span>" + (f"<span class='y'>{sym}</span>" if sym else "")
                       + (_hua(c.birth_sihua[s][1]) if s in c.birth_sihua else "") + (_hua(over[s], view[-1] if view == "大限" else "年") if s in over else "") + "</div>")
        p = c.palace_name(i); a, b = c.dayun_of[i]
        cls = "foc" if i == fi else "san" if fi is not None and (i - fi) % 12 in (4, 6, 8) else "dec" if i == dec and view != "本命" else "ming" if i == c.ming_idx else ""
        cells.append(
            f"<div class='c {cls}' style='grid-row:{row};grid-column:{col}'><div class='s'>{''.join(out)}</div><div class='f'>"
            f"<div class='l'><i>{c.boshi[i]}</i><br>{JIANG[(i - JIANG_START[anchor]) % 12]}<br>{SUI[(i - anchor) % 12]}</div>"
            f"<div class='m'><b{' style=color:#c084fc' if i == dec else ''}>{a}~{b}</b><span class='{'mg' if i == c.ming_idx else ''}'>{'命宮' if p == '命' else p}</span>{'<em>身</em>' if i == c.shen_idx else ''}"
            + (f"<b style='font-size:12px;color:#7dd3fc'>流年命宮</b>" if view == "流年" and i == yb else "") + f"</div><div class='r'>{c.stem_of[i]}<br>{DZ[i]}</div></div></div>")
    t = birth["time"]; roc = t.year - 1911; mg = c.palace_gz(c.ming_idx); dy = bz["da_yun"]
    info = [("姓名", escape(name))] if name else []
    info += [("國曆", f"{('民國' + str(roc)) if roc > 0 else t.year}年<br>{t.month}月{t.day}日<br>{c.hour_branch}時"), ("農曆", c.lunar_text.replace("年", "年<br>", 1).replace("日", "日<br>", 1)),
             ("生年", f"{c.year_gz}<br>{trad(_nayin(c.year_gz))}"), ("命局", f"{c.ju_name}<br>{trad(_nayin(mg))}"), ("命主", c.ming_zhu), ("身主", c.shen_zhu),
             ("子斗", DZ[c.liuyue_doujun(0)]), ("流斗", f"{DZ[c.liuyue_doujun(yb)]}<br>{year}")]
    pil = "".join(f"<div><div class='k'>{p['label']}</div><div style='font-size:12px'>{p['zhu_xing']}</div>{_gz(p['gan'] + p['zhi'], 21, '<br>')}</div>" for p in bz["pillars"])
    lun = "".join(f"<div><div class='k'>{k}</div><div style='font-size:12px'>&nbsp;</div>{_gz(g, 21, '<br>')}</div>" for k, g in zip("年月日時", c.lunar_pillars))
    luck = "".join(f"<div{' style=background:#2a1a4a' if d['start_year'] <= year <= d['end_year'] else ''}><div class='k'>{d['start_age']}</div>{_gz(d['gz'], 15, '<br>') if d['gz'] else '運前'}</div>" for d in dy[:9])
    four = "".join(f"<div style='color:{HUA[h]}'>化{h} {s}</div>" for h, s in zip("祿權科忌", ziwei.SIHUA_TABLE[c.year_stem]))
    mid = (f"<div class='mid'><div>肖{ZOO[DZ.index(c.year_branch)]}・{c.yinyang}・公元{t.year}年・{year} 年虛{age}歲</div>"
           f"<div class='b'>{''.join(f'<div><div class=k>{k}</div>{v}</div>' for k, v in info)}</div><div class='b'><div class='k' style='margin:0'>生年四化</div>{four}</div>"
           f"<div style='display:flex;flex-direction:row-reverse;gap:12px;text-align:center'><div>節氣四柱<div class='b'>{pil}</div></div>" + (f"<div>不論節氣<div class='b'>{lun}</div></div>" if lun else "")
           + f"</div><div style='text-align:center'>大運　{bz['start_text']}（{'順' if bz['forward'] else '逆'}）<div class='b'>{luck}</div></div></div>")
    head = (f"<div class='t'><b>{escape(name) + '・' if name else ''}紫微斗數命盤</b><div>國曆 {t.year}年{t.month}月{t.day}日 {t:%H:%M}（{c.hour_branch}時）・農曆 {c.lunar_text}・{birth['gender']}"
            + (f"・{view}四化（{stem}干）" if stem else "") + "</div></div>")
    return CSS.replace("\n", "") + f"<div class='zw'>{head}<div class='g'>{''.join(cells)}{mid}</div></div>"
