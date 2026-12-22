# 命理合參 Agent（本機 Streamlit）：用中文問，自動排紫微、八字、六爻，再對照解讀
import os
import time as _clock
from datetime import date, datetime, timedelta

import pandas as pd
import streamlit as st

import agent
import bazi_board
import board
import mingli
import pin_guard
import prompt

if hasattr(_clock, "tzset"):          # 雲端主機是 UTC；起卦時刻與「今天」一律用台灣時間（CST-8 即 UTC+8，不需要時區資料庫）
    os.environ["TZ"] = "CST-8"; _clock.tzset()

st.set_page_config(page_title="命理合參 Agent", page_icon="☯", layout="wide")
S = st.session_state
IDEAS = ["我的個性和適合的工作方向？", f"{date.today().year + 1} 年要注意什麼？", "未來五年哪一年變動最大？"]
MAX_QUESTIONS = 30


def secret(name: str) -> str:
    try:
        return str(st.secrets.get(name, "") or "").strip()
    except Exception:  # noqa: BLE001
        return ""


def reset():
    S.log, S.messages, S.evidence, S.casts = [], [], [], {}


if "log" not in S:
    reset()
    S.birth = None

# ---------- 側邊欄：出生資料與金鑰 ----------
with st.sidebar:
    st.header("☯ 出生資料")
    name = st.text_input("姓名（可留空）", key="b_name", help="只顯示在命盤上，不會送給 Claude", max_chars=12)
    gender = st.radio("性別", ["男", "女"], horizontal=True, key="b_gender")
    bdate = st.date_input("國曆出生日期", value=None, min_value=date(1900, 1, 1), max_value=date.today(), key="b_date")
    btime = st.time_input("出生時間", value=None, step=timedelta(minutes=1), key="b_time", help="越準越好；差一個時辰就是另一張盤")
    why = mingli.taiwan_shift(bdate) if bdate else ""
    shift = False
    if why:
        st.warning(f"這一天台灣{why}，當時的時鐘快 1 小時。")
        shift = st.checkbox("我填的是當年時鐘的時間，請減 1 小時", key="b_shift")
    solar = st.checkbox("用真太陽時（進階）", key="b_solar", help="依出生地經度與均時差修正；不確定就不要勾")
    lon = st.number_input("出生地東經", 70.0, 150.0, 121.5, 0.1, key="b_lon", help="台北 121.5、台中 120.7、高雄 120.3") if solar else None
    if st.button("排盤", type="primary", width="stretch", disabled=not (bdate and btime), key="b_go"):
        t = datetime.combine(bdate, btime); notes = []
        if shift:
            t -= timedelta(hours=1); notes.append("已依當年時鐘減 1 小時")
        elif why:
            notes.append(f"出生日台灣{why}，使用者沒有選擇減 1 小時；若他填的是當年時鐘時間，時辰可能要往前一個小時")
        if lon is not None:
            m = round(mingli.bazi_core.true_solar_offset_min(t, lon)); t += timedelta(minutes=m); notes.append(f"已換算真太陽時（{m:+d} 分鐘）")
        birth = {"time": t.replace(second=0, microsecond=0), "gender": gender, "notes": notes}
        if birth != S.birth:
            S.birth = birth; reset()                   # 換了一個人，對話重新開始
    if S.birth and st.button("清除出生資料", width="stretch", key="b_clear"):
        S.birth = None; reset(); st.rerun()
    st.divider()
    saved = secret("ANTHROPIC_API_KEY")
    if mingli.PUBLIC and saved:              # 公開網站：擁有者的金鑰只給輸入正確 AI 密碼的人
        pin, owner, saved = secret("AGENT_PIN"), saved, ""
        if pin:
            typed = st.text_input("🔒 AI 密碼（使用網站擁有者的金鑰）", type="password", key="ai_pin")
            if pin_guard.check("AGENT_PIN", pin, typed):
                saved = owner; st.success("密碼正確。")
            elif pin_guard.locked_minutes("AGENT_PIN"):
                st.error(f"錯太多次，請 {pin_guard.locked_minutes('AGENT_PIN')} 分鐘後再試。")
            elif typed:
                st.error("密碼不正確。")
        else:
            st.caption("網站擁有者：Secrets 有金鑰但沒有設定 AGENT_PIN，為了避免陌生人花你的額度，金鑰暫不啟用。")
    key = st.text_input("🔑 Claude API Key", type="password", key="api_key", placeholder="已可使用，可留空" if saved else "sk-ant-...").strip() or saved
    st.caption("金鑰與出生資料只存在這次瀏覽，不寫入檔案。提問時，出生時間和命盤會送到 Claude。")

st.title("☯ 命理合參 Agent")
st.caption("命盤與卦象由程式計算，AI 只負責對照和解說。傳統命理僅供參考，不構成醫療、法律或投資建議。")
LEAN = {"程式計算": "", "身強（用洩剋耗）": "身強", "身弱（用生扶）": "身弱"}
lean = LEAN.get(S.get("bz_lean", "程式計算"), "")
tools = mingli.MingTools(S.birth, S.casts, lean=lean)
if S.birth:
    st.success(f"目前命盤：{S.birth['gender']}，排盤時刻 {S.birth['time']:%Y-%m-%d %H:%M}" + "".join(f"；{n}" for n in S.birth["notes"]))
    for n in tools._notes()[len(S.birth["notes"]):]:
        st.warning(n)
else:
    st.info("先在左側填出生資料再按「排盤」，就能問命盤。只想起卦問一件事，可以直接問，不用填。")

tab_ask, tab_zw, tab_bz, tab_pr, tab_gua = st.tabs(["🤖 問 Agent", "紫微命盤", "八字命盤", "📋 AI 提示詞", "卦象"])


# ---------- 問 Agent ----------
def show(m: dict):
    st.markdown(m["text"])
    if m["role"] != "assistant":
        return
    if m["bad"]:
        st.warning("⚠️ 這些說法和程式排出來的不符，請不要採用：\n" + "\n".join(f"- {b}" for b in m["bad"]))
    elif m["steps"]:
        st.caption("✅ 盤面核對：提到的干支、星曜宮位、卦名和引文，沒有發現和程式結果不符的地方。解讀內容不在核對範圍。")
    if m["steps"]:
        with st.expander(f"🔎 查了 {len(m['steps'])} 項（可看原始資料）"):
            for s in m["steps"]:
                st.markdown(("⚠️ " if s["error"] else "✓ ") + s["text"] + (f"：{s['error']}" if s["error"] else ""))
                if s["data"]:
                    st.code(s["data"][:6000], language=None, wrap_lines=True)
    u = m["usage"]
    st.caption(f"用量：輸入 {u['input'] + u['cache_read'] + u['cache_write']:,}、輸出 {u['output']:,} tokens"
               + (f"，約 US${m['cost']:.3f}" if m["cost"] is not None else ""))


with tab_ask:
    if not key:
        st.info("要提問，請先在左側填入 Claude API Key。紫微與八字命盤不用金鑰就能看。")
    log_box, talk_box, idea_box = (st.container() for _ in range(3))      # 固定位置，對話變長時按鈕不會錯位
    for m in S.log:
        with log_box.chat_message(m["role"]):
            show(m)
    full = sum(m["role"] == "user" for m in S.log) >= MAX_QUESTIONS
    if full:
        st.info(f"這次對話已問滿 {MAX_QUESTIONS} 題，請按「新對話」。")
    ask = None
    if not S.log:
        for i, (col, idea) in enumerate(zip(idea_box.columns(len(IDEAS)), IDEAS)):
            if col.button(idea, key=f"idea{i}", width="stretch", disabled=not key or not S.birth):
                ask = idea
    ask = st.chat_input("例：這份新工作談得成嗎？（會起卦）／明年感情運如何？", key="ask", disabled=not key or full) or ask
    if S.log and st.button("🧹 新對話", key="new_chat"):
        reset(); st.rerun()
    if ask:
        with talk_box:
            st.chat_message("user").markdown(ask)
            with st.status("排盤與對照中…", expanded=True) as status:
                now = datetime.now()
                text = (f"[現在 {now:%Y-%m-%d %H:%M}；出生資料{'已提供，' + S.birth['gender'] + '命' if S.birth else '未提供'}]\n\n{ask}")
                trial = dict(S.casts); t2 = mingli.MingTools(S.birth, trial, now, lean)
                try:
                    res = agent.run_turn(S.messages, text, t2, key, on_step=lambda s: st.write("▶ " + s))
                except agent.AgentError as e:
                    res = None; status.update(label="沒有完成", state="error"); st.error(str(e))
                S.casts = trial                       # 卦已經起了就留著，失敗後再問同一件事不會重擲
                if res:
                    status.update(label="完成", state="complete")
        if res:
            S.messages = res["messages"]; S.evidence += [text, *res["evidence"]]
            bad = mingli.verify(res["reply"], "\n".join(S.evidence), t2)
            S.log += [{"role": "user", "text": ask}, {"role": "assistant", "text": res["reply"], "bad": bad,
                                                      **{k: res[k] for k in ("steps", "usage", "cost")}}]
            st.rerun()

# ---------- 命盤 ----------
with tab_zw:
    z = None
    if S.birth:
        try:
            with st.spinner("排紫微盤…"):
                z = tools.ziwei()
        except mingli.ToolError as e:
            st.error(str(e))
    if z:
        c1, c2, c3 = st.columns([2, 1, 1])
        view = c1.radio("四化顯示", ["本命", "大限", "流年"], horizontal=True, key="zw_view")
        first = S.birth["time"].year
        zy = c2.number_input("年份", first, first + 99, min(max(date.today().year, first), first + 99), key="zw_year", help="決定大限與流年")
        focus = c3.selectbox("看三方四正", ["不標示", *[p["宮"] for p in z["十二宮"]]], key="zw_focus")
        st.markdown(board.html(tools._z(), tools._b(), S.birth, name.strip(), view, int(zy), "" if focus == "不標示" else focus[:-1]), unsafe_allow_html=True)
        st.caption("排盤程式與「紫微斗數倪」相同（預設流派）。亮度：◎ 廟　○ 旺　△ 得、利、平　╳ 不、陷。實框是生年四化，虛框「限」「年」是大限、流年四化。"
                   "倪版填了出生地會自動換算真太陽時；要對照請在左側勾「用真太陽時」。")
        with st.expander("表格版（含廟旺文字）"):
            st.markdown(f"**{z['五行局']}**　農曆 {z['農曆']}　命主 {z['命主']}　身主 {z['身主']}")
            st.dataframe(pd.DataFrame([{"宮位": p["宮"] + ("（身宮）" if p["身宮"] else ""), "干支": p["干支"],
                                        "主星": p["主星"] if isinstance(p["主星"], str) else "、".join(p["主星"]), "輔星煞星": "、".join(p["輔星煞星"]), "雜曜": "、".join(p["雜曜"]),
                                        "生年四化": "、".join(p["生年四化"]), "大限（虛歲）": "–".join(map(str, p["大限虛歲"]))} for p in z["十二宮"]]),
                         hide_index=True, width="stretch", height=460)
    elif not S.birth:
        st.info("尚未排盤。")
with tab_bz:
    if S.birth:
        first = S.birth["time"].year; b1, b2 = st.columns(2)
        by = b1.number_input("看哪一年", first, first + 89, min(max(date.today().year, first), first + 89), key="bz_year", help="決定目前大運、流年與流月")
        b2.selectbox("喜忌依據", list(LEAN), key="bz_lean", help="各家軟體計算旺度的方式不同。想和星僑一致時，照它的結果選：旺度正數較大選身強，負數較大選身弱。AI 解讀也會跟著用。")
        base = mingli.lunar_base(S.birth["time"], S.birth["gender"]); z8 = tools._b()
        ly = base.lunar_year - 1911
        lunar = f"{ly if ly > 0 else base.lunar_year} 年　{'閏 ' if base.is_leap_month else ''}{base.lunar_month} 月　{base.lunar_day} 日　{base.hour_branch} 時"
        st.markdown(bazi_board.html(z8, lunar, S.birth, name.strip(), int(by)), unsafe_allow_html=True)
        st.caption("四柱與「八字預測」同一支程式。藍色是幫身（比劫、印），紅色是耗身（食傷、財、官殺）。旺度分數是程式自己的算法，數字和星僑不能直接比較；身宮各家算法也不同。")
        with st.expander(f"流年・流月（{int(by)} 年）"):
            st.markdown(bazi_board.flow_html(z8, S.birth, int(by)), unsafe_allow_html=True)
        with st.expander("完整文字資料（五行、喜忌、刑沖合害）"):
            st.code(tools.bazi()["命盤"], language=None, wrap_lines=True)
    else:
        st.info("尚未排盤。")
with tab_pr:
    st.caption("不用金鑰。選好要問的事，程式會把紫微、八字、大運、流年和十二個流月都填好，複製後貼給 ChatGPT、Claude 或 Gemini。內容含出生日期時間與命盤，不含姓名。")
    if S.birth:
        q1, q2, q3 = st.columns([2, 1, 1]); first = S.birth["time"].year
        topic = q1.selectbox("要問哪一方面", list(prompt.TOPICS), key="pr_topic")
        py = q2.number_input("哪一年", first, first + 89, min(max(date.today().year, first), first + 89), key="pr_year")
        pm = q3.selectbox("特別想看哪個月", ["整年", *[f"{m} 月" for m in range(1, 13)]], key="pr_month")
        pq = st.text_input("具體問題", placeholder="例：明年適合換工作嗎？哪幾個月比較順？", key="pr_q")
        try:
            text = prompt.build(tools, topic, pq, int(py), None if pm == "整年" else int(pm.split()[0]))
            st.code(text, language=None, wrap_lines=True, height=520)
            st.download_button("⬇️ 下載成文字檔", text.encode("utf-8-sig"), f"紫微八字問事_{int(py)}.txt", "text/plain", key="pr_dl")
            st.caption("滑鼠移到框內，右上角會出現複製按鈕。貼到其他 AI 後，那邊的回答不會經過這裡的盤面核對。")
        except mingli.ToolError as e:
            st.error(str(e))
    else:
        st.info("請先在左側填出生資料並按「排盤」。")
with tab_gua:
    if not S.casts:
        st.info("還沒有起過卦。在「問 Agent」問一件具體的事，它會幫你起卦。")
    for c in S.casts.values():
        g = c["卦"]
        st.markdown(f"**{g['所問']}**　{c['時間']}　本卦 **{g['本卦']}** → 之卦 **{g['之卦']}**　程式初判：{g['程式初判']}")
        st.dataframe(pd.DataFrame(g["各爻由上到下"]).assign(旺衰=lambda d: d["旺衰"].map("、".join)), hide_index=True, width="stretch")
