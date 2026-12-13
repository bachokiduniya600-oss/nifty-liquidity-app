from datetime import datetime, timedelta, timezone
import pandas as pd
import streamlit as st
from google import genai
from PIL import Image

st.set_page_config(page_title="Nifty Pro Radar 3-in-1", layout="centered")

def get_ist():
    return datetime.now(timezone(timedelta(hours=5, minutes=30))).strftime("%I:%M:%S %p")

def clean_num(val):
    if pd.isna(val) or str(val).strip() in ["-", "", "nan"]:
        return 0.0
    return float(str(val).replace(",", "").strip())

if "csv_history" not in st.session_state:
    st.session_state.csv_history = []

# Secrets से अपने आप API Key उठाने का सिस्टम
saved_key = st.secrets.get("GEMINI_API_KEY", "") if hasattr(st, "secrets") else ""

with st.sidebar:
    st.header("🔑 Optional AI Settings")
    if saved_key:
        st.success("✅ Google API Key सुरक्षित रूप से सेव है!")
        api_key = saved_key
    else:
        api_key = st.text_input("Google Gemini API Key (सिर्फ चार्ट के लिए)", type="password")
        st.caption("Streamlit Settings -> Secrets में सेव करने पर बार-बार नहीं डालनी पड़ेगी।")

st.title("📱 Nifty Pro Trading Radar (3-in-1)")
st.caption("कॉमन ऑटो-मेमोरी, 5-Min Live Compare और Final Entry-Exit प्लान")

uploaded_file = st.file_uploader("1️⃣ NSE Option Chain CSV फाइल यहाँ अपलोड करें", type=["csv"])

if len(st.session_state.csv_history) > 0:
    last_item = st.session_state.csv_history[-1]
    st.caption(f"📂 मेमोरी में फाइलें: **{len(st.session_state.csv_history)}** | ताज़ा: **{last_item['name']}** ({last_item['time']})")
    c_u, c_r = st.columns(2)
    with c_u:
        if len(st.session_state.csv_history) > 1 and st.button("↩️ आखिरी फाइल हटाएं (Undo)", use_container_width=True):
            st.session_state.csv_history.pop()
            st.rerun()
    with c_r:
        if st.button("🗑️ पूरी मेमोरी साफ करें (Reset)", use_container_width=True):
            st.session_state.csv_history = []
            st.rerun()

if uploaded_file is not None:
    raw_df = pd.read_csv(uploaded_file, skiprows=2, header=None)
    new_df = pd.DataFrame({
        "CE_OI": raw_df[1].apply(clean_num),
        "CE_Chg_OI": raw_df[2].apply(clean_num),
        "CE_Vol": raw_df[3].apply(clean_num),
        "CE_IV": raw_df[4].apply(clean_num),
        "CE_LTP": raw_df[5].apply(clean_num),
        "Strike": raw_df[11].apply(clean_num),
        "PE_LTP": raw_df[17].apply(clean_num),
        "PE_IV": raw_df[18].apply(clean_num),
        "PE_Vol": raw_df[19].apply(clean_num),
        "PE_Chg_OI": raw_df[20].apply(clean_num),
        "PE_OI": raw_df[21].apply(clean_num),
    })
    new_df = new_df[new_df["Strike"] > 0].reset_index(drop=True)
    fp = (float(new_df["CE_OI"].sum()), float(new_df["PE_OI"].sum()), float(new_df["CE_Vol"].sum()), float(new_df["PE_Vol"].sum()))
    hist = st.session_state.csv_history

    if len(hist) == 0 or fp not in [x["fp"] for x in hist]:
        hist.append({"time": get_ist(), "name": uploaded_file.name, "fp": fp, "df": new_df.copy()})
        st.rerun()
    elif fp != hist[-1]["fp"]:
        st.error("⚠️ रुकें! यह पुरानी CSV फाइल आप पहले ही अपलोड कर चुके हैं। कृपया नई CSV चुनें।")

if len(st.session_state.csv_history) > 0:
    df = st.session_state.csv_history[-1]["df"].copy()
    act = df[(df["CE_LTP"] > 0) & (df["PE_LTP"] > 0)].copy()
    est_spot = int(act.loc[(act["CE_LTP"] - act["PE_LTP"]).abs().idxmin()]["Strike"]) if not act.empty else int(df["Strike"].median())
    spot = st.number_input("Nifty Spot Price (ज़रूरत हो तो बदलें)", value=est_spot, step=50)
    f_df = df[(df["Strike"] >= spot - 1000) & (df["Strike"] <= spot + 1000)].copy()

    tab1, tab2, tab3 = st.tabs(["📊 App 1: SL & PCR", "🎯 App 2: Entry & Target", "🚀 App 3: 5-Min Compare & Plan"])

    with tab1:
        pcr = round(f_df["PE_OI"].sum() / f_df["CE_OI"].sum(), 2) if f_df["CE_OI"].sum() > 0 else 0.0
        abv, blw = f_df[f_df["Strike"] >= spot], f_df[f_df["Strike"] <= spot]
        if not abv.empty and not blw.empty:
            m_ce, m_pe = abv.loc[abv["CE_OI"].idxmax()], blw.loc[blw["PE_OI"].idxmax()]
            c1, c2, c3 = st.columns(3)
            c1.metric("🔼 ऊपर का बड़ा SL", int(m_ce["Strike"]), f"OI: {int(m_ce['CE_OI']):,}")
            c2.metric("🔽 नीचे का बड़ा SL", int(m_pe["Strike"]), f"OI: {int(m_pe['PE_OI']):,}")
            c3.metric("⚖️ Intraday PCR", pcr)
            st.divider()
            ce_hunt = (m_ce["Strike"] - spot) <= 100 and m_ce["CE_Chg_OI"] < 0
            pe_hunt = (spot - m_pe["Strike"]) <= 100 and m_pe["PE_Chg_OI"] < 0
            if ce_hunt and pcr >= 1.0:
                st.success(f"🟢 मजबूत खरीद (BUY): {int(m_ce['Strike'])} पर SL कट रहे हैं और PCR ({pcr}) मजबूत है।")
            elif pe_hunt and pcr <= 1.0:
                st.error(f"🔴 मजबूत बिक्री (SELL): {int(m_pe['Strike'])} पर SL कट रहे हैं और PCR ({pcr}) कमज़ोर है।")
            elif ce_hunt:
                st.info(f"📈 हल्का खरीद संकेत: {int(m_ce['Strike'])} पर SL कट रहे हैं।")
            elif pe_hunt:
                st.warning(f"📉 हल्का बिक्री संकेत: {int(m_pe['Strike'])} पर SL कट रहे हैं।")
            elif pcr >= 1.25:
                st.success(f"🟢 रुझान तेज़ी का: PCR ({pcr}) मजबूत है।")
            elif pcr <= 0.75:
                st.error(f"🔴 रुझान मंदी का: PCR ({pcr}) कमज़ोर है।")
            else:
                st.info(f"🟡 इंतज़ार करें (Sideways): PCR ({pcr}) बीच में है।")
            st.bar_chart(f_df.set_index("Strike")[["CE_OI", "PE_OI"]])

    with tab2:
        f_df["Res_P"] = f_df["CE_OI"] + (f_df["CE_Vol"] * 0.5)
        f_df["Sup_P"] = f_df["PE_OI"] + (f_df["PE_Vol"] * 0.5)
        n_abv = f_df[(f_df["Strike"] >= spot) & (f_df["Strike"] <= spot + 100)]
        n_blw = f_df[(f_df["Strike"] <= spot) & (f_df["Strike"] >= spot - 100)]
        abv_s, blw_s = f_df[f_df["Strike"] >= spot], f_df[f_df["Strike"] <= spot]
        if not n_abv.empty and not n_blw.empty and not abv_s.empty and not blw_s.empty:
            i_res, i_sup = n_abv.loc[n_abv["Res_P"].idxmax()], n_blw.loc[n_blw["Sup_P"].idxmax()]
            s_res, s_sup = abv_s.loc[abv_s["Res_P"].idxmax()], blw_s.loc[blw_s["Sup_P"].idxmax()]
            nc1, nc2 = st.columns(2)
            nc1.metric("🚧 करीबी Resistance", int(i_res["Strike"]), f"Chg OI: {int(i_res['CE_Chg_OI']):+}")
            nc2.metric("🛟 करीबी Support", int(i_sup["Strike"]), f"Chg OI: {int(i_sup['PE_Chg_OI']):+}")
            st.divider()
            if f_df["PE_Chg_OI"].sum() > f_df["CE_Chg_OI"].sum():
                ent = int(i_sup["Strike"])
                tgt = (int(s_res["Strike"]) if (i_res["Strike"] - spot) < 30 else int(i_res["Strike"])) - 10
                st.success("🚀 दिशा: BUY (तेज़ी)")
                t1, t2, t3 = st.columns(3)
                t1.metric("🛒 Entry", f"{ent} - {ent + 15}")
                t2.metric("🎯 Safe Target", f"{tgt}")
                t3.metric("🛑 Stop-Loss", f"{ent - 25}")
            elif f_df["CE_Chg_OI"].sum() > f_df["PE_Chg_OI"].sum():
                ent = int(i_res["Strike"])
                tgt = (int(s_sup["Strike"]) if (spot - i_sup["Strike"]) < 30 else int(i_sup["Strike"])) + 10
                st.error("🔻 दिशा: SELL (मंदी)")
                t1, t2, t3 = st.columns(3)
                t1.metric("🛒 Entry", f"{ent - 15} - {ent}")
                t2.metric("🎯 Safe Target", f"{tgt}")
                t3.metric("🛑 Stop-Loss", f"{ent + 25}")
            else:
                st.info("⚖️ दिशा: NO TRADE")
            st.divider()
            trap = False
            if i_res["CE_Chg_OI"] > 0:
                st.warning(f"⚠️ सतर्क: {int(i_res['Strike'])} पर +{int(i_res['CE_Chg_OI']):,} नई Call राइटिंग जुड़ी है।")
                trap = True
            if i_sup["PE_Chg_OI"] > 0:
                st.warning(f"⚠️ सतर्क: {int(i_sup['Strike'])} पर +{int(i_sup['PE_Chg_OI']):,} नई Put राइटिंग जुड़ी है।")
                trap = True
            if not trap:
                st.success("✅ करीबी रेंज में रास्ता साफ है।")

    with tab3:
        st.subheader("🚀 लाइव 5-Min तुलना और पूरा लेवल मैप")
        with st.expander("➕ बाज़ार की ताकत जोड़ें (Optional: Advances या Equity CSV)"):
            adv = st.number_input("Nifty 50 में कितने शेयर हरे हैं?", 0, 50, 0)
            eq_csv = st.file_uploader("या Equity Market Watch CSV डालें (Optional)", type=["csv"], key="eq")
            if eq_csv is not None:
                eq_df = pd.read_csv(eq_csv)
                eq_df.columns = [c.strip().replace('"', '') for c in eq_df.columns]
                if "SYMBOL" in eq_df.columns and "% CHANGE" in eq_df.columns:
                    stks = eq_df[eq_df["SYMBOL"] != "NIFTY 50"].copy()
                    stks["pct"] = pd.to_numeric(stks["% CHANGE"], errors="coerce").fillna(0)
                    adv = int((stks["pct"] > 0).sum())
                    h_df = stks[stks["SYMBOL"].isin(["HDFCBANK", "ICICIBANK", "RELIANCE", "INFY", "AXISBANK"])]
                    st.caption(f"📊 Equity CSV: **{adv}/50 हरे** | Top 5 इंजन: **{(h_df['pct'] > 0).sum()} हरे, {(h_df['pct'] < 0).sum()} लाल**")

        foc = df[(df["Strike"] >= spot - 300) & (df["Strike"] <= spot + 300)].copy()
        fa, fb = foc[foc["Strike"] >= spot], foc[foc["Strike"] <= spot]
        if not fa.empty and not fb.empty:
            up_t, dn_t = fa.loc[fa["CE_OI"].idxmax()], fb.loc[fb["PE_OI"].idxmax()]
            maj_a, maj_b = f_df[f_df["Strike"] > up_t["Strike"]], f_df[f_df["Strike"] < dn_t["Strike"]]
            max_up = int(maj_a.loc[maj_a["CE_OI"].idxmax()]["Strike"]) if not maj_a.empty else int(up_t["Strike"] + 100)
            max_dn = int(maj_b.loc[maj_b["PE_OI"].idxmax()]["Strike"]) if not maj_b.empty else int(dn_t["Strike"] - 100)

            m1, m2 = st.columns(2)
            m1.info(f"🔼 **ऊपर जाने का लेवल:** **{int(up_t['Strike'])}**\n\n🎯 **कहाँ तक:** **{max_up}**")
            m2.warning(f"🔽 **नीचे जाने का लेवल:** **{int(dn_t['Strike'])}**\n\n🎯 **कहाँ तक:** **{max_dn}**")
            st.divider()

            hist = st.session_state.csv_history
            d_ce, d_pe, has_cmp = 0.0, 0.0, False
            if len(hist) < 2:
