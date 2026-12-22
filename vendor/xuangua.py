"""八字玄卦（五柱時空卦）：用起卦當下的年、月、日、時、分排五柱，看一件事的狀態與走向。

起卦：四柱同八字（節氣換月、23:00 換日）。分柱把一個時辰 120 分鐘平分給十二地支，每 10 分鐘一支，由子起；
      分干由時干用五鼠遁推（和日干起時干同一口訣）。
斷卦：公開資料只有起卦方法，沒有可靠的斷卦細則。這裡用子平八字的通則（月令旺衰、透干、通根、空亡、生剋、沖合）計分，
      每一分都列出理由；宮位取象是本工具採用的約定，不是任何一家的獨門斷法。
"""
from __future__ import annotations

import math
from datetime import datetime, timedelta

from liuyao import BW, CS, DZ, TG, TPE, WXN, _sun_lon, clash, gen, he, ke, pillars

SW = [0, 0, 1, 1, 2, 2, 3, 3, 4, 4]                        # 天干五行
CANG = ["癸", "己癸辛", "甲丙戊", "乙", "戊乙癸", "丙庚戊", "丁己", "己丁乙", "庚壬戊", "辛", "戊辛丁", "壬甲"]
WEIGHT = {1: [1.0], 2: [.7, .3], 3: [.6, .3, .1]}
NAYIN = ("海中金 爐中火 大林木 路旁土 劍鋒金 山頭火 澗下水 城頭土 白蠟金 楊柳木 泉中水 屋上土 霹靂火 松柏木 長流水 砂中金 山下火 平地木 壁上土 金箔金 "
         "覆燈火 天河水 大驛土 釵釧金 桑柘木 大溪水 沙中土 天上火 石榴木 大海水").split()
STAGE = "長生 沐浴 冠帶 臨官 帝旺 衰 病 死 墓 絕 胎 養".split()
CS_YIN = {1: 6, 3: 9, 5: 9, 7: 0, 9: 3}                     # 陰干長生：乙午 丁酉 己酉 辛子 癸卯
NAMES = ["年", "月", "日", "時", "分"]
ROLE = {"年": "遠因、長輩、大環境", "月": "眼前的環境與助力", "日": "問事的人（日干）與自身處境（日支）", "時": "所問的事、對方", "分": "事情的走向與結果"}
GROUP = ["比劫", "食傷", "財星", "官殺", "印星"]
JIE = ["立春", "驚蟄", "清明", "立夏", "芒種", "小暑", "立秋", "白露", "寒露", "立冬", "大雪", "小寒"]
HAI = [{0, 7}, {1, 6}, {2, 5}, {3, 4}, {8, 11}, {9, 10}]
SAN_HE = {(0, 4, 8): 4, (3, 7, 11): 0, (2, 6, 10): 1, (1, 5, 9): 3}
SAN_HUI = {(2, 3, 4): 0, (5, 6, 7): 1, (8, 9, 10): 3, (0, 1, 11): 4}
SAN_XING = [(2, 5, 8), (1, 7, 10)]
GAN_HE = {0: 2, 1: 3, 2: 4, 3: 0, 4: 1}                      # 甲己土 乙庚金 丙辛水 丁壬木 戊癸火
# 類別：(名稱, 看哪一類十神；None = 看日主自己)
CATS = {"self": ("自身運勢・一般", None), "cai": ("求財・投資・生意", 2), "guan": ("工作・升遷・功名", 3), "wen": ("考試・文書・合約", 4),
        "hunm": ("婚姻感情（男問女方）", 2), "hunf": ("婚姻感情（女問男方）", 3), "bing": ("疾病・健康（問自身）", None), "zi": ("子女・晚輩・寵物", 1),
        "fu": ("父母長輩・房屋車輛", 4), "xiong": ("兄弟朋友・同事", 0), "shi": ("失物・尋物", 2), "xing": ("出行・平安", None), "song": ("官司訴訟", None)}


def ten_god(d: int, o: int) -> str:
    g, same = (SW[o] - SW[d]) % 5, d % 2 == o % 2
    return [("比肩", "劫財"), ("食神", "傷官"), ("偏財", "正財"), ("七殺", "正官"), ("偏印", "正印")][g][0 if same else 1]


def stage(g: int, z: int) -> str:
    return STAGE[(z - CS[SW[g]]) % 12] if g % 2 == 0 else STAGE[(CS_YIN[g] - z) % 12]


def nayin(g: int, z: int) -> str:
    return NAYIN[next(i for i in range(60) if i % 10 == g and i % 12 == z) // 2]


def minute_pillar(when: datetime, hour_stem: int) -> tuple[int, int]:
    z = ((when.hour * 60 + when.minute - 60) % 120) // 10
    return (hour_stem % 5 * 2 + z) % 10, z


def five(when: datetime) -> dict:
    P = pillars(when)
    return {"p": [P["y"], P["m"], P["d"], P["h"], minute_pillar(when, P["h"][0])], "kong": P["kong"], "near": P["near"]}


def relations(p: list) -> list[str]:
    """五柱之間的天干合沖、地支合沖刑害與三合三會。"""
    out = []; z = [x[1] for x in p]
    for i in range(5):
        for j in range(i + 1, 5):
            at = f"（{NAMES[i]}、{NAMES[j]}）"; (a, b), (c, d) = sorted((p[i][0], p[j][0])), sorted((z[i], z[j])); lo, hi = a, b
            if hi - lo == 5: out.append(f"{TG[a]}{TG[b]}合{WXN[GAN_HE[lo]]}{at}")
            elif hi - lo == 6 and lo < 4: out.append(f"{TG[a]}{TG[b]}相沖{at}")
            if he(c, d): out.append(f"{DZ[c]}{DZ[d]}六合{at}")
            if clash(c, d): out.append(f"{DZ[c]}{DZ[d]}相沖{at}")
            if {c, d} in HAI: out.append(f"{DZ[c]}{DZ[d]}相害{at}")
            if {c, d} == {0, 3}: out.append(f"{DZ[c]}{DZ[d]}相刑{at}")
            if c == d and c in (4, 6, 9, 11): out.append(f"{DZ[c]}{DZ[d]}自刑{at}")
    s = set(z)
    for table, word in ((SAN_HE, "三合"), (SAN_HUI, "三會")):
        out += [f"{''.join(DZ[x] for x in k)}{word}{WXN[w]}局" for k, w in table.items() if set(k) <= s]
    return out + [f"{''.join(DZ[x] for x in k)}三刑" for k in SAN_XING if set(k) <= s]


def season(month_w: int, w: int) -> tuple[str, int]:
    """五行在月令的狀態與分數。"""
    return ("旺", 2) if w == month_w else ("相", 1) if gen(month_w, w) else ("休", -1) if gen(w, month_w) else ("囚", -1) if ke(w, month_w) else ("死", -2)


def judge(F: dict, cat: str) -> dict:
    p, kong = F["p"], F["kong"]; name, grp = CATS[cat]
    dg, dz = p[2]; dw = SW[dg]; mw = BW[p[1][1]]; N = []; tot = 0

    def add(score, text):
        nonlocal tot
        tot += score; N.append({"分": score, "理由": text})

    # 日主強弱：天干各 1 分、藏干依本中餘氣、月支加重一半
    power = [0.0] * 5
    for i, (g, z) in enumerate(p):
        if i != 2: power[SW[g]] += 1
        for h, wt in zip(CANG[z], WEIGHT[len(CANG[z])]): power[SW[TG.index(h)]] += wt * (1.5 if i == 1 else 1)
    pct = round((power[dw] + power[(dw + 4) % 5]) / sum(power) * 100)
    body = "偏強" if pct >= 60 else "偏弱" if pct <= 40 else "中和"

    def roots(w): return [i for i, (_, z) in enumerate(p) if any(SW[TG.index(h)] == w for h in CANG[z])]
    def main_roots(w): return [i for i, (_, z) in enumerate(p) if BW[z] == w]
    T = dw if grp is None else (dw + grp) % 5; what = "日主" if grp is None else GROUP[grp]
    st, sc = season(mw, T); N.append({"分": 0, "理由": f"用神看{what}，五行屬{WXN[T]}；日主{TG[dg]}{WXN[dw]}{body}（幫身佔 {pct}%）。"})
    add(sc, f"{what}在月令{DZ[p[1][1]]}月為「{st}」。")
    show = [] if grp is None else [i for i, (g, _) in enumerate(p) if i != 2 and SW[g] == T]; rt, mr = roots(T), main_roots(T)
    if grp is None:
        add(1 if body == "中和" else -1 if body == "偏弱" else 0, {"中和": "日主強弱適中，應付得來。", "偏弱": "日主偏弱，心力或條件不足，宜找幫手。", "偏強": "日主偏強，有主見，但容易固執。"}[body])
        add(1 if rt else -1, "日主有根（" + "、".join(NAMES[i] + "支" for i in rt) + "），有依靠。" if rt else "日主無根，缺少實際的支撐。")
        guan = [i for i, (g, _) in enumerate(p) if i != 2 and SW[g] == (dw + 3) % 5]
        if cat in ("bing", "song") and guan:
            add(-1, f"官殺透出在{'、'.join(NAMES[i] + '干' for i in guan)}，{'身體有壓力，不舒服要就醫' if cat == 'bing' else '有公權力或對手的壓力'}。")
    elif show:
        add(1, f"{what}透出在{'、'.join(NAMES[i] + '干' for i in show)}，事情已經浮上檯面。")
        add(1 if rt else -1, f"{what}有根，實際可靠。" if rt else f"{what}無根虛浮，聽起來好、落實難。")
    elif rt:
        add(0, f"{what}只藏在{'、'.join(NAMES[i] + '支' for i in rt)}，還沒明朗，要主動打聽。")
    else:
        add(-2, f"五柱不見{what}，時機未到，或問的事還沒有著落。")
    if mr and all(p[i][1] in kong for i in mr):
        add(-1, f"{what}的主要根氣{'、'.join(DZ[p[i][1]] for i in mr)}落空亡，要等出空才算數。")
    hit = [i for i in mr if any(clash(p[i][1], p[j][1]) for j in range(5) if j != i)]
    if hit:
        add(-1, f"{what}的根{'、'.join(DZ[p[i][1]] for i in hit)}被沖，基礎會動搖。")
    if any(abs(p[i][0] - dg) == 5 for i in show):
        add(1, f"{what}與日主相合，事情會朝你靠過來。")
    if grp in (1, 2, 3) and body == "偏弱" and show and sc > 0:
        add(-1, f"{what}旺而日主弱，機會在眼前但吃力，不要一個人扛。")
    if grp in (2, 3) and body == "偏強" and (show or mr):
        add(1, f"日主有力，承擔得起{what}。")
    # 分柱：結果
    fg, fz = p[4]
    for lab, w in ((f"分干{TG[fg]}{WXN[SW[fg]]}", SW[fg]), (f"分支{DZ[fz]}{WXN[BW[fz]]}", BW[fz])):
        if w == T or gen(w, T): add(1, f"{lab}{'比助' if w == T else '生扶'}{what}，後續有助力。")
        elif ke(w, T): add(-1, f"{lab}剋{what}，後續有阻力。")
        else: add(0, f"{lab}{'洩' if gen(T, w) else '受制於'}{what}，影響不大。")
    for tz, who, bad, good in ((dz, "日支", "結果會打亂你原本的安排", "結果與你有緣"), (p[3][1], "時支", "事情後段生變", "事情後段談得攏")):
        if clash(fz, tz): add(-1, f"分支{DZ[fz]}沖{who}{DZ[tz]}，{bad}。")
        elif he(fz, tz): add(1, f"分支{DZ[fz]}合{who}{DZ[tz]}，{good}。")
    label = "大吉" if tot >= 6 else "吉" if tot >= 3 else "平" if tot >= 0 else "不利" if tot >= -3 else "凶"
    # 應期
    yq = []; same = [i for i, w in enumerate(BW) if w == T]; day = lambda zs: "、".join(DZ[z] for z in zs)
    if mr and all(p[i][1] in kong for i in mr): yq.append(f"用神空亡：出旬之後，或逢{day(sorted({p[i][1] for i in mr}))}日填實。")
    if hit: yq.append(f"用神逢沖：等合住的{day(sorted({(1 - p[i][1]) % 12 for i in hit}))}日較穩定。")
    if grp is not None and not show and not rt: yq.append(f"用神不現：等{WXN[T]}旺的{day(same)}日或{day(same)}月才有消息。")
    if not yq: yq.append(f"逢用神當旺的{day(same)}日，較容易有消息。")
    near = [w for z, w in ((p[3][1], "時"), (fz, "分")) if clash(z, dz)]
    yq.append(f"{'、'.join(near)}支沖日支，事情來得快。" if near else "時、分支沒有沖日支，節奏平穩，不必急。")
    return {"用神": what, "用神五行": WXN[T], "日主強弱": body, "程式初判": label, "分數": tot, "判斷依據": N, "應期": yq, "類別": name}


def jie_dates(year: int) -> list[tuple[str, datetime]]:
    """該年立春到次年小寒的交節時刻（台灣時間，太陽黃經近似計算，誤差約幾分鐘）。"""
    out = []; t = datetime(year, 1, 25)
    for k in range(12):
        want = (315 + 30 * k) % 360

        def left(x): return (want - _sun_lon(x.replace(tzinfo=TPE).timestamp() / 86400 + 2440587.5) + 180) % 360 - 180
        for _ in range(6):
            t += timedelta(days=left(t) * 365.2422 / 360)
        out.append((JIE[k], t)); t += timedelta(days=30)
    return out


def cast(when: datetime, cat: str) -> dict:
    F = five(when); p = F["p"]; dg = p[2][0]; J = judge(F, cat)
    yy = when.year - (1 if when.month <= 2 and p[0][0] != (when.year - 4) % 10 else 0)       # 立春前算前一年
    months = [{"節": n, "交節": t.strftime("%m/%d %H:%M"), "干支": TG[(p[0][0] % 5 * 2 + 2 + k) % 10] + DZ[(k + 2) % 12],
               "天干十神": ten_god(dg, (p[0][0] % 5 * 2 + 2 + k) % 10), "現在": (k + 2) % 12 == p[1][1]} for k, (n, t) in enumerate(jie_dates(yy))]
    years = [{"年": y, "干支": TG[(y - 4) % 10] + DZ[(y - 4) % 12], "納音": nayin((y - 4) % 10, (y - 4) % 12), "天干十神": ten_god(dg, (y - 4) % 10), "現在": y == yy}
             for y in range(yy, yy + 10)]
    return {
        "起卦時間": when.strftime("%Y-%m-%d %H:%M"), "接近交節": "起卦時間接近交節，月柱可能差一個月" if F["near"] else "",
        "空亡": "".join(DZ[k] for k in F["kong"]), "日主": TG[dg] + WXN[SW[dg]],
        "五柱": [{"柱": n, "干": TG[g], "支": DZ[z], "天干十神": "日主" if i == 2 else ten_god(dg, g), "藏干": [f"{h}{ten_god(dg, TG.index(h))}" for h in CANG[z]],
                "納音": nayin(g, z), "十二運": stage(dg, z), "空亡": z in F["kong"], "取象": ROLE[n]} for i, (n, (g, z)) in enumerate(zip(NAMES, p))],
        "沖合刑害": relations(p) or ["五柱之間沒有明顯的沖合刑害"], **J, "流月": months, "流年": years}


def prompt(G: dict, question: str) -> str:
    """貼給任何 AI 都能用的解卦提示詞。"""
    pil = "\n".join(f"{x['柱']}柱 {x['干']}{x['支']}：天干{x['天干十神']}；藏干 {'、'.join(x['藏干'])}；{x['納音']}；日主在此為{x['十二運']}{'；空亡' if x['空亡'] else ''}　〔{x['取象']}〕"
                    for x in reversed(G["五柱"]))
    why = "\n".join(f"・{x['理由']}{'（%+d）' % x['分'] if x['分'] else ''}" for x in G["判斷依據"])
    now = next(m for m in G["流月"] if m["現在"]); rest = G["流月"][G["流月"].index(now):]
    return f"""你是熟悉子平八字與時空卦的命理老師。請解這一個「八字玄卦」（以起卦當下的年月日時分排五柱，問一件事，不是問事人的出生命盤）。

【盤面】（已由程式排好，以此為準，不要重新排盤或更改干支）
起卦時間：{G['起卦時間']}（台灣時間）　日主：{G['日主']}（{G['日主強弱']}）　空亡：{G['空亡']}
五柱（分、時、日、月、年）：{'　'.join(x['干'] + x['支'] for x in reversed(G['五柱']))}
{pil}
沖合刑害：{'；'.join(G['沖合刑害'])}
近期流月：{'、'.join(f"{m['干支']}（{m['節']} {m['交節'][:5]} 起，{m['天干十神']}）" for m in rest)}

【程式初判】{G['程式初判']}（用神 {G['用神']}，屬{G['用神五行']}，總分 {G['分數']:+d}）
{why}
應期參考：{' '.join(G['應期'])}

【所問】類別：{G['類別']}
事由：{question.strip() or '未說明'}

【請依序回答】
1.【結論】先用一兩句話直接回答所問：成不成、順不順、關鍵在哪裡。
2.【人與事】日柱看問事的人，時柱看所問的事或對方，兩者的生剋沖合代表什麼關係。
3.【用神】{G['用神']}的旺衰、透藏、有根無根、空亡，事情是真有其事還是虛浮。
4.【過程】年柱、月柱看來由與環境，誰幫忙、誰阻礙。
5.【結果】分柱對用神、日柱、時柱的作用，最後會怎麼收尾。
6.【應期】可能有消息的日支或月份，並說明理由。
7.【建議】兩三個具體、自己做得到的做法。

【規則】
- 只用上面盤面裡的干支與十神，每個論點都要指出是哪一柱、什麼關係。
- 程式初判是用子平通則計分，只作參考；你有不同看法請說明理由。
- 不要編造書名、口訣或古文。分不清楚的地方直接說不確定。
- 不預測死亡、重病或官司輸贏；疾病、法律、投資請提醒以專業意見為準。
- 若事由寫「未說明」或太籠統，先說明只能看大方向，並建議我把問題問具體。
- 用繁體中文，白話說明術語，約 500～800 字。"""
