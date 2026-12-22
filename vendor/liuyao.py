"""六爻排盤與斷卦（由「易經卜卦/index.html」的程式逐行改寫成 Python，兩邊結果一致）。

斷法：納甲、世應、六親、六獸依京房八宮與《火珠林》；旺衰、暗動、日破、月破、旬空、進退神、回頭生剋、伏神、應期
取《增刪卜易》《卜筮正宗》的通行規則，分數是原工具的簡化。卦爻辭、卦圖象解在 yijing_data.json。
23:00 換日；土長生取寅（火土同宮）。
"""
from __future__ import annotations

import json
import math
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

DATA = json.loads((Path(__file__).resolve().parent / "yijing_data.json").read_text("utf-8"))
TRI, HEX, CATS, POSM = DATA["trigrams"], DATA["hex"], DATA["cats"], DATA["pos"]
TG, DZ, WXN = "甲乙丙丁戊己庚辛壬癸", "子丑寅卯辰巳午未申酉戌亥", "木火土金水"
BW = [4, 2, 0, 0, 2, 1, 1, 2, 3, 3, 2, 4]                 # 地支五行
JIN = {11: 0, 2: 3, 5: 6, 8: 9, 1: 4, 4: 7, 7: 10, 10: 1}  # 進神
CS = [11, 2, 2, 5, 8]                                     # 五行長生
SHOU, SST = ["青龍", "朱雀", "勾陳", "螣蛇", "白虎", "玄武"], [0, 0, 1, 1, 2, 3, 4, 4, 5, 5]
POS = "初二三四五上"
CYC = ["父母", "兄弟", "子孫", "妻財", "官鬼"]
TPE = timezone(timedelta(hours=8))


def gen(a, b): return (a + 1) % 5 == b            # a 生 b
def ke(a, b): return (a + 2) % 5 == b             # a 剋 b
def clash(a, b): return (a - b) % 12 == 6
def he(a, b): return (a + b) % 12 == 1
def tomb(w): return (CS[w] + 8) % 12
def jue(w): return (CS[w] + 9) % 12


def _sun_lon(jd):
    t, r = (jd - 2451545) / 36525, math.pi / 180
    l0, m = 280.46646 + 36000.76983 * t + 0.0003032 * t * t, (357.52911 + 35999.05029 * t - 0.0001537 * t * t) * r
    c = ((1.914602 - 0.004817 * t - 0.000014 * t * t) * math.sin(m) + (0.019993 - 0.000101 * t) * math.sin(2 * m) + 0.000289 * math.sin(3 * m))
    return (l0 + c - 0.00569 - 0.00478 * math.sin((125.04 - 1934.136 * t) * r)) % 360


def pillars(when: datetime) -> dict:
    """when：台灣時間（不帶時區）。"""
    jd = when.replace(tzinfo=TPE).timestamp() / 86400 + 2440587.5
    lon = _sun_lon(jd); k = math.floor(((lon - 315) % 360) / 30)
    yy = when.year - (1 if when.month <= 2 and k >= 10 else 0)
    ys, mb, ms = (yy - 4) % 10, (k + 2) % 12, ((yy - 4) % 10 % 5 * 2 + 2 + k) % 10
    di = (date(when.year, when.month, when.day).toordinal() + 1721425 + (when.hour >= 23) - 11) % 60
    ds, hb = di % 10, (when.hour + 1) // 2 % 12
    xs, off = di - di % 10, (lon - 315) % 30
    return {"y": (ys, (yy - 4) % 12), "m": (ms, mb), "d": (ds, di % 12), "h": ((ds % 5 * 2 + hb) % 10, hb),
            "kong": [(xs + 10) % 12, (xs + 11) % 12], "near": off < 0.05 or off > 29.95}


def _palace(lo, up):
    def inv(k): return "".join("0" if c == "1" else "1" for c in k)
    return {"TTT": (up, 6, "八純"), "FTT": (up, 1, "一世"), "FFT": (up, 2, "二世"), "FFF": (up, 3, "三世"), "TFF": (inv(lo), 4, "四世"),
            "TTF": (inv(lo), 5, "五世"), "FTF": (inv(lo), 4, "遊魂"), "TFT": (lo, 3, "歸魂")}["".join("T" if lo[i] == up[i] else "F" for i in range(3))]


def _qin(p, w):
    return "兄弟" if w == p else "子孫" if gen(p, w) else "妻財" if ke(p, w) else "官鬼" if ke(w, p) else "父母"


def _br(lo, up, i): return TRI[lo]["b"][0][i] if i < 3 else TRI[up]["b"][1][i - 3]
def _st(lo, up, i): return TRI[lo]["s"][0] if i < 3 else TRI[up]["s"][1]


def _chong_he(key):
    b = [_br(key[:3], key[3:], i) for i in range(6)]
    if all(clash(b[i], b[i + 3]) for i in range(3)):
        return "六沖"
    return "六合" if all(he(b[i], b[i + 3]) for i in range(3)) else ""


def _eval(b, mov, cb, P):
    """一爻在月建、日辰、變爻下的旺衰。"""
    w, mb, db = BW[b], P["m"][1], P["d"][1]; mw, dw = BW[mb], BW[db]
    n = []; s = 0; po = kong = an = hz = False
    if b == mb: s += 3; n.append("臨月建（旺）")
    elif clash(b, mb): s -= 3; po = True; n.append("逢月破")
    elif w == mw: s += 2; n.append("得月令（旺）")
    elif gen(mw, w): s += 1; n.append("月建生之（相）")
    elif gen(w, mw): s -= 1; n.append("休於月令")
    elif ke(w, mw): s -= 1; n.append("囚於月令")
    else: s -= 2; n.append("受月建剋（死）")
    if not po and he(b, mb): s += 1; n.append("與月建相合")
    if b == db: s += 2; n.append("臨日辰")
    elif w == dw: s += 1; n.append("日辰比扶")
    elif gen(dw, w): s += 1; n.append("日辰生之")
    elif ke(dw, w): s -= 1; n.append("日辰剋之")
    if clash(b, db):
        if mov: n.append("動爻逢日沖")
        elif s > 0: s += 1; an = True; n.append("旺相逢日沖，為暗動")
        else: s -= 2; n.append("休囚逢日沖，為日破")
    if he(b, db):
        if mov: hz = True; n.append("動逢日合，為合住")
        else: s += 1; n.append("靜逢日合，為合起")
    if b in P["kong"]:
        kong = True
        if po: s -= 1; n.append("旬空又月破，為真空")
        elif mov or s >= 2: n.append("旬空，然旺動不為空，出旬即實")
        else: s -= 1; n.append("旬空")
    if mov and cb is not None:
        cw = BW[cb]
        if JIN.get(b) == cb: s += 1; n.append("化進神")
        elif JIN.get(cb) == b: s -= 1; n.append("化退神")
        if gen(cw, w): s += 2; n.append("化回頭生")
        elif ke(cw, w): s -= 2; n.append("化回頭剋")
        elif gen(w, cw): s -= 1; n.append("化出洩氣")
        if cb == tomb(w): s -= 1; n.append("化入墓")
        if cb == jue(w): s -= 1; n.append("化絕")
        if cb == CS[w]: s += 1; n.append("化長生")
        if cb in P["kong"]: s -= 1; n.append("化空")
        if clash(cb, mb): s -= 1; n.append("化月破")
    return {"s": s, "n": n, "po": po, "kong": kong, "an": an, "hz": hz}


def build(vals: list[int], when: datetime) -> dict:
    """vals：初爻到上爻，6 老陰、7 少陽、8 少陰、9 老陽。"""
    P = pillars(when); lines = [v % 2 for v in vals]; mov = [v in (6, 9) for v in vals]
    chg = [1 - y if m else y for y, m in zip(lines, mov)]
    key, ck = "".join(map(str, lines)), "".join(map(str, chg)); lo, up, clo, cup = key[:3], key[3:], ck[:3], ck[3:]
    pk, shi, label = _palace(lo, up); pw = TRI[pk]["w"]; ying = (shi + 2) % 6 + 1; ss = SST[P["d"][0]]
    rows = []
    for i in range(6):
        b, cb = _br(lo, up, i), _br(clo, cup, i) if mov[i] else None
        rows.append({"i": i, "v": vals[i], "yang": lines[i], "mov": mov[i], "b": b, "s": _st(lo, up, i), "w": BW[b], "q": _qin(pw, BW[b]),
                     "shou": SHOU[(ss + i) % 6], "shi": i + 1 == shi, "ying": i + 1 == ying, "cb": cb, "cs": _st(clo, cup, i) if mov[i] else None,
                     "cw": BW[cb] if mov[i] else None, "cq": _qin(pw, BW[cb]) if mov[i] else None, "ev": _eval(b, mov[i], cb, P), "fu": None})
    have = {r["q"] for r in rows}
    for r in rows:                                          # 卦中缺的六親，從本宮首卦找伏神
        pb = _br(pk, pk, r["i"]); pq = _qin(pw, BW[pb])
        if pq not in have:
            r["fu"] = {"b": pb, "s": _st(pk, pk, r["i"]), "w": BW[pb], "q": pq, "ev": _eval(pb, False, None, P)}
    return {"P": P, "H": HEX[key], "C": HEX[ck], "hu": HEX[key[1:4] + key[2:5]], "palace": TRI[pk]["n"], "label": label, "pw": pw,
            "rows": rows, "moved": any(mov), "ch": _chong_he(key), "cch": _chong_he(ck)}


def judge(R: dict, cat: str) -> dict:
    cg = next((c for c in CATS if c["id"] == cat), CATS[0]); rows = R["rows"]; N = []
    shi, yi = next(r for r in rows if r["shi"]), next(r for r in rows if r["ying"])
    u = shi["q"] if cg["u"] == "世" else cg["u"]; alt = []; fei = None

    def nm(r): return f"{r['q']}{DZ[r['b']]}{WXN[r['w']]}"
    if cg["u"] == "世":
        Y = shi
    else:
        c = sorted((r for r in rows if r["q"] == u), key=lambda r: (-r["mov"], -(r["shi"] or r["ying"]), -r["ev"]["s"]))
        if c:
            Y, alt = c[0], c[1:]
        else:
            fei = next(r for r in rows if r["fu"] and r["fu"]["q"] == u); Y = {**fei["fu"], "i": fei["i"], "mov": False, "shi": False, "ying": False}
    tot = Y["ev"]["s"]
    if fei:
        N.append(f"用神取{u}，不上卦，伏於第{Y['i'] + 1}爻{nm(fei)}之下，伏神為{nm(Y)}。")
    else:
        N.append(f"用神取{u}，在{POS[Y['i']]}爻{nm(Y)}{'（發動）' if Y['mov'] else '（安靜）'}{'，持世' if Y['shi'] else ''}{'，臨應' if Y['ying'] else ''}。")
    N += [f"用神{x}。" for x in Y["ev"]["n"]]
    if fei:
        tot -= 1; N.append("用神不上卦，伏而待時，事多遲滯或須他人引出。")
        if fei["ev"]["kong"] or fei["ev"]["po"]: tot += 1; N.append("飛神空破，伏神易於出現。")
        if ke(fei["w"], Y["w"]): tot -= 1; N.append("飛神剋伏神，伏神受壓難出。")
        elif gen(fei["w"], Y["w"]): tot += 1; N.append("飛神生伏神，伏而得助。")
    if alt:
        N.append(f"另有{'、'.join(POS[r['i']] + '爻' + nm(r) for r in alt)}亦為{u}，以動、持世者為主，餘者參看。")
    for r in rows:
        if r is Y or not (r["mov"] or r["ev"]["an"]):
            continue
        w = (1 if r["ev"]["s"] >= 0 else .5) * (.5 if r["ev"]["hz"] else 1); how = "發動" if r["mov"] else "暗動"
        if gen(r["w"], Y["w"]): tot += w; N.append(f"{POS[r['i']]}爻{nm(r)}{how}，生扶用神{'（其力稍弱）' if w < 1 else ''}。")
        elif ke(r["w"], Y["w"]): tot -= 2 * w; N.append(f"{POS[r['i']]}爻{nm(r)}{how}，剋傷用神{'（衰而力減）' if w < 1 else ''}。")
    sw, yw = shi["w"], yi["w"]
    N.append("應生世：對方或外境有利於我。" if gen(yw, sw) else "應剋世：外境或對方阻我。" if ke(yw, sw) else "世生應：我需付出、遷就對方。" if gen(sw, yw)
             else "世剋應：我可掌控局面。" if ke(sw, yw) else "世應比和：雙方立場相近。")
    if clash(shi["b"], yi["b"]): N.append("世應相沖：彼此意見相左，易有變動。")
    if he(shi["b"], yi["b"]): N.append("世應相合：雙方有情，易於成就。")
    if cg["u"] != "世" and shi["ev"]["kong"]: N.append("世爻旬空：自身心意未定，或尚未真正投入。")
    ch, cch, moved = R["ch"], R["cch"], R["moved"]
    if ch == "六沖": N.append(f"本卦為六沖卦：事多散、易變，近事速決{'；沖變合，先難後成' if moved and cch == '六合' else ''}。")
    if ch == "六合": N.append(f"本卦為六合卦：事易成合{'；合變沖，先成後散，宜防反覆' if moved and cch == '六沖' else ''}。")
    if not ch and moved and cch: N.append(f"變卦為{cch}卦：{'事終歸於合' if cch == '六合' else '事終有散變'}。")
    if not moved: N.append("六爻安靜：事態平穩，以用神旺衰及日月為斷，應期多在逢值、逢沖之日。")

    def mv(q): return any(r["q"] == q and (r["mov"] or r["ev"]["an"]) for r in rows)
    tips = {"bing": [(mv("官鬼"), "官鬼發動，病勢正盛，宜及早就醫。"), (mv("子孫"), "子孫發動，醫藥得力，病可漸退。")],
            "xing": [(mv("官鬼"), "官鬼發動，途中防阻滯、驚擾。"), (mv("子孫"), "子孫福神發動，出行平安。")],
            "song": [(gen(yw, sw) or ke(sw, yw), "世旺制應，訟事於我有利。"), (mv("官鬼"), "官鬼發動，官府介入，事態升高。")],
            "cai": [(mv("兄弟"), "兄弟發動劫財，防破耗、競爭。"), (mv("子孫"), "子孫發動生財，財源有路。")],
            "guan": [(mv("子孫"), "子孫發動剋官，仕途工作受阻。"), (mv("妻財"), "妻財發動生官，有助於功名。")],
            "wen": [(mv("妻財"), "妻財發動剋父母，文書考試不利。"), (mv("官鬼"), "官鬼發動生父母，文書有成。")],
            "shi": [(bool(fei), "用神伏藏，物尚在而未現，宜細尋隱蔽處。"), (mv("兄弟"), "兄弟發動，物恐被人取去。")]}
    N += [t for ok, t in tips.get(cat, []) if ok]
    tot = math.floor(tot * 2 + .5) / 2
    label = "大吉" if tot >= 4 else "吉" if tot >= 2 else "平" if tot >= 0 else "不利" if tot >= -2 else "凶"
    b, w, ev = Y["b"], Y["w"], Y["ev"]; s = ev["s"]; yq = []

    def days(x): return "、".join(c for i, c in enumerate(DZ) if BW[i] == x)
    if ev["kong"]: yq.append(f"用神旬空：出旬之後，或逢沖空之{DZ[(b + 6) % 12]}日、填實之{DZ[b]}日。")
    if ev["po"]: yq.append(f"用神月破：出月之後，或逢填實之{DZ[b]}日、{DZ[b]}月。")
    if fei: yq.append(f"伏神待出：逢沖開飛神之{DZ[(fei['b'] + 6) % 12]}日，或伏神值日之{DZ[b]}日。")
    if Y["mov"] and ev["hz"]: yq.append(f"動而逢合：逢沖開之{DZ[(b + 6) % 12]}日。")
    elif Y["mov"] and s >= 1: yq.append(f"動而有氣：逢合之{DZ[(13 - b) % 12]}日，或值日之{DZ[b]}日。")
    elif not Y["mov"] and s >= 1: yq.append(f"靜而旺相：逢沖動之{DZ[(b + 6) % 12]}日，或值日之{DZ[b]}日。")
    if s >= 4: yq.append(f"用神太旺：逢入墓之{DZ[tomb(w)]}日。")
    if s <= -1: yq.append(f"用神衰弱：待逢生扶之日（{days((w + 4) % 5)}、{days(w)}日）。")
    if not yq: yq.append(f"以用神值日之{DZ[b]}日、逢沖之{DZ[(b + 6) % 12]}日為候。")
    return {"用神": u, "程式初判": label, "分數": tot, "判斷依據": N, "應期": yq, "類別": cg["n"]}


def cast(vals: list[int], when: datetime, cat: str) -> dict:
    """完整排盤與初判，全部是可直接顯示的文字。"""
    R = build(vals, when); J = judge(R, cat); P = R["P"]

    def gz(p): return TG[p[0]] + DZ[p[1]]
    def nj(s, z, w): return TG[s] + DZ[z] + WXN[w]
    return {
        "起卦時間": when.strftime("%Y-%m-%d %H:%M"), "四柱": f"{gz(P['y'])}年 {gz(P['m'])}月 {gz(P['d'])}日 {gz(P['h'])}時", "旬空": "".join(DZ[k] for k in P["kong"]),
        "接近交節": "起卦時間接近交節，月建可能差一個月" if P["near"] else "",
        "本卦": R["H"]["full"], "卦宮": f"{R['palace']}宮{R['label']}", "卦象": R["ch"], "之卦": R["C"]["full"] if R["moved"] else "六爻安靜，沒有之卦",
        "之卦卦象": R["cch"] if R["moved"] else "", "互卦": R["hu"]["full"],
        "各爻由上到下": [{
            "爻": POS[r["i"]] + "爻", "六獸": r["shou"], "六親": r["q"], "納甲": nj(r["s"], r["b"], r["w"]),
            "狀態": {9: "老陽動", 6: "老陰動"}.get(r["v"]) or ("少陽" if r["yang"] else "少陰"), "世應": "世" if r["shi"] else "應" if r["ying"] else "",
            "變爻": r["cq"] + nj(r["cs"], r["cb"], r["cw"]) if r["mov"] else "", "伏神": r["fu"]["q"] + nj(r["fu"]["s"], r["fu"]["b"], r["fu"]["w"]) if r["fu"] else "",
            "旺衰": r["ev"]["n"]} for r in reversed(R["rows"])],
        **{k: J[k] for k in ("用神", "程式初判", "分數", "判斷依據", "應期")},
        "本卦卦辭": R["H"]["gua"], "動爻爻辭": [f"{POS[r['i']]}爻：{R['H']['yao'][r['i']]}" for r in R["rows"] if r["mov"]],
        "之卦卦辭": R["C"]["gua"] if R["moved"] else "", "卦圖象解": R["H"]["img"] or [],
        # 以下是原網頁也有、供畫面使用的欄位
        "之卦圖象解": (R["C"]["img"] or []) if R["moved"] else [], "本卦提要": R["H"]["kw"], "之卦提要": R["C"]["kw"] if R["moved"] else "",
        "動爻爻位": [f"{POS[r['i']]}爻：{POSM[r['i']]}" for r in R["rows"] if r["mov"]], "類別": J["類別"],
    }


def from_numbers(a: int, b: int, c: int) -> list[int]:
    """三數起卦：第一數除 8 取下卦、第二數取上卦、第三數除 6 取動爻（先天卦數）。"""
    key = {t["n"]: k for k, t in TRI.items()}; order = "坤乾兌離震巽坎艮"
    bits = [int(x) for x in key[order[a % 8]] + key[order[b % 8]]]; mv = (c % 6 or 6) - 1
    return [(9 if y else 6) if i == mv else (7 if y else 8) for i, y in enumerate(bits)]
