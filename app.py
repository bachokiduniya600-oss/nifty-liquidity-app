from datetime import datetime, timedelta, timezone
import pandas as pd
import streamlit as st

st.set_page_config(page_title="Nifty Pro Radar 3-in-1", layout="centered")

# भारतीय समय (IST) निकालने का फंक्शन
def get_ist_time():
    ist = timezone(timedelta(hours=5, minutes=30))
    return datetime.now(ist).strftime("%I:%M:%S %p")

# कॉमन ऑटो-मेमोरी (तीनों ऐप्स के लिए एक साथ काम करेगी)
if "csv_history" not in st.session_state:
    st.session_state.csv_history = []

st.title("📱 Nifty Pro Trading Radar (3-in-1)")
st.caption("कॉमन ऑटो-मेमोरी, 5-Min Live Compare और Final Entry-Exit प्लान")

# 1. एक ही जगह मुख्य Option Chain CSV अपलोड करें
uploaded_file = st.file_uploader(
    "1️⃣ NSE Option Chain CSV फाइल यहाँ अपलोड करें", type=["csv"]
)

# 2. कॉमन मेमोरी कंट्रोल बटन (तीनों ऐप्स के लिए ऊपर ही उपलब्ध)
if len(st.session_state.csv_history) > 0:
    st.caption(
        f"📂 मेमोरी में सुरक्षित फाइलें: **{len(st.session_state.csv_history)}** | ताज़ा अपलोड: **{st.session_state.csv_history[-1]['name']}** ({st.session_state.csv_history[-1]['time']})"
    )
    mem_c1, mem_c2 = st.columns(2)
    with mem_c1:
        if len(st.session_state.csv_history) > 1:
            if st.button("↩️ आखिरी फाइल हटाएं (Undo)", use_container_width=True):
                st.session_state.csv_history.pop()
                st.rerun()
    with mem_c2:
        if st.button("🗑️ पूरी मेमोरी साफ करें (Reset)", use_container_width=True):
            st.session_state.csv_history = []
            st.rerun()

def clean_num(val):
    if pd.isna(val) or str(val).strip() in ["-", "", "nan"]:
        return 0.0
    return float(str(val).replace(",", "").strip())

# नई फाइल अपलोड होने पर उसे प्रोसेस करें और मेमोरी में डालें
if uploaded_file is not None:
    raw_df = pd.read_csv(uploaded_file, skiprows=2, header=None)

    new_df = pd.DataFrame()
    new_df["CE_OI"] = raw_df[1].apply(clean_num)
    new_df["CE_Chg_OI"] = raw_df[2].apply(clean_num)
    new_df["CE_Vol"] = raw_df[3].apply(clean_num)
    new_df["CE_IV"] = raw_df[4].apply(clean_num)
    new_df["CE_LTP"] = raw_df[5].apply(clean_num)
    new_df["Strike"] = raw_df[11].apply(clean_num)
    new_df["PE_LTP"] = raw_df[17].apply(clean_num)
    new_df["PE_IV"] = raw_df[18].apply(clean_num)
    new_df["PE_Vol"] = raw_df[19].apply(clean_num)
    new_df["PE_Chg_OI"] = raw_df[20].apply(clean_num)
    new_df["PE_OI"] = raw_df[21].apply(clean_num)

    new_df = new_df[new_df["Strike"] > 0].reset_index(drop=True)

    # डेटा फिंगरप्रिंट चेक (डुप्लीकेट फाइल रोकने के लिए)
    fingerprint = (
        float(new_df["CE_OI"].sum()),
        float(new_df["PE_OI"].sum()),
        float(new_df["CE_Vol"].sum()),
        float(new_df["PE_Vol"].sum()),
    )

    history = st.session_state.csv_history
    if len(history) == 0:
        history.append({
            "time": get_ist_time(),
            "name": uploaded_file.name,
            "fingerprint": fingerprint,
            "df": new_df.copy(),
        })
        st.rerun()
    else:
        existing_fps = [item["fingerprint"] for item in history]
        if fingerprint not in existing_fps:
            history.append({
                "time": get_ist_time(),
                "name": uploaded_file.name,
                "fingerprint": fingerprint,
                "df": new_df.copy(),
            })
            st.rerun()
        elif fingerprint != history[-1]["fingerprint"]:
            st.error(
                "⚠️ रुकें! यह पुरानी CSV फाइल आप पहले ही अपलोड कर चुके हैं। कृपया नई डाउनलोड की गई CSV फाइल चुनें।"
            )

# मेमोरी में मौजूद सबसे ताज़ा फाइल से तीनों ऐप्स चलाएं
if len(st.session_state.csv_history) > 0:
    df = st.session_state.csv_history[-1]["df"].copy()

    # Spot Price का अनुमान
    active_df = df[(df["CE_LTP"] > 0) & (df["PE_LTP"] > 0)].copy()
    if not active_df.empty:
        active_df["diff"] = (active_df["CE_LTP"] - active_df["PE_LTP"]).abs()
        estimated_spot = int(active_df.loc[active_df["diff"].idxmin()]["Strike"])
    else:
        estimated_spot = int(df["Strike"].median())

    spot_price = st.number_input(
        "Nifty Spot Price (ज़रूरत हो तो बदलें)", value=estimated_spot, step=50
    )
    filtered_df = df[
        (df["Strike"] >= spot_price - 1000)
        & (df["Strike"] <= spot_price + 1000)
    ].copy()

    # --- तीनों एप्लिकेशन के लिए टैब्स ---
    tab1, tab2, tab3 = st.tabs([
        "📊 App 1: SL & PCR",
        "🎯 App 2: Entry & Target",
        "🚀 App 3: 5-Min Compare & Final Plan",
    ])

    # ==========================================
    # APP 1: पुराना SL Hunt & PCR (सुरक्षित)
    # ==========================================
    with tab1:
        near_pe_oi = filtered_df["PE_OI"].sum()
        near_ce_oi = filtered_df["CE_OI"].sum()
        intraday_pcr = (
            round(near_pe_oi / near_ce_oi, 2) if near_ce_oi > 0 else 0.0
        )

        above_spot = filtered_df[filtered_df["Strike"] >= spot_price]
        below_spot = filtered_df[filtered_df["Strike"] <= spot_price]

        if not above_spot.empty and not below_spot.empty:
            max_ce = above_spot.loc[above_spot["CE_OI"].idxmax()]
            max_pe = below_spot.loc[below_spot["PE_OI"].idxmax()]

            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("🔼 ऊपर का बड़ा SL", int(max_ce["Strike"]), f"OI: {int(max_ce['CE_OI']):,}")
            with col2:
                st.metric("🔽 नीचे का बड़ा SL", int(max_pe["Strike"]), f"OI: {int(max_pe['PE_OI']):,}")
            with col3:
                st.metric("⚖️ Intraday PCR", intraday_pcr)

            st.divider()
            st.subheader("🧭 App 1 का सीधा निष्कर्ष (SL + PCR)")

            ce_sl_hunting = (max_ce["Strike"] - spot_price) <= 100 and max_ce["CE_Chg_OI"] < 0
            pe_sl_hunting = (spot_price - max_pe["Strike"]) <= 100 and max_pe["PE_Chg_OI"] < 0

            if ce_sl_hunting and intraday_pcr >= 1.0:
                st.success(f"🟢 मजबूत खरीद संकेत (BUY / तेज़ी): {int(max_ce['Strike'])} पर Call Writers के SL कट रहे हैं और PCR ({intraday_pcr}) भी तेज़ी दिखा रहा है।")
            elif pe_sl_hunting and intraday_pcr <= 1.0:
                st.error(f"🔴 मजबूत बिक्री संकेत (SELL / मंदी): {int(max_pe['Strike'])} पर Put Writers के SL कट रहे हैं और PCR ({intraday_pcr}) भी मंदी दिखा रहा है।")
            elif ce_sl_hunting:
                st.info(f"📈 हल्का खरीद संकेत (Short Covering): {int(max_ce['Strike'])} पर SL कट रहे हैं।")
            elif pe_sl_hunting:
                st.warning(f"📉 हल्का बिक्री संकेत (Long Unwinding): {int(max_pe['Strike'])} पर SL कट रहे हैं।")
            elif intraday_pcr >= 1.25:
                st.success(f"🟢 रुझान तेज़ी का (Bullish): PCR ({intraday_pcr}) मजबूत है—गिरावट पर खरीदने के मौके देखें।")
            elif intraday_pcr <= 0.75:
                st.error(f"🔴 रुझान मंदी का (Bearish): PCR ({intraday_pcr}) कमज़ोर है—उछाल पर बेचने के मौके देखें।")
            else:
                st.info(f"🟡 इंतज़ार करें (Sideways): PCR ({intraday_pcr}) बीच में है।")

            st.divider()
            st.bar_chart(filtered_df.set_index("Strike")[["CE_OI", "PE_OI"]])

    # ==========================================
    # APP 2: पुराना Entry, Target & SL Plan (सुरक्षित)
    # ==========================================
    with tab2:
        filtered_df["Res_Power"] = filtered_df["CE_OI"] + (filtered_df["CE_Vol"] * 0.5)
        filtered_df["Sup_Power"] = filtered_df["PE_OI"] + (filtered_df["PE_Vol"] * 0.5)

        near_above = filtered_df[(filtered_df["Strike"] >= spot_price) & (filtered_df["Strike"] <= spot_price + 100)]
        near_below = filtered_df[(filtered_df["Strike"] <= spot_price) & (filtered_df["Strike"] >= spot_price - 100)]

        above_s = filtered_df[filtered_df["Strike"] >= spot_price]
        below_s = filtered_df[filtered_df["Strike"] <= spot_price]

        if not near_above.empty and not near_below.empty and not above_s.empty and not below_s.empty:
            imm_res = near_above.loc[near_above["Res_Power"].idxmax()]
            imm_sup = near_below.loc[near_below["Sup_Power"].idxmax()]
            strong_res = above_s.loc[above_s["Res_Power"].idxmax()]
            strong_sup = below_s.loc[below_s["Sup_Power"].idxmax()]

            st.subheader("⚡ पहला पड़ाव (50–100 पॉइंट रेंज)")
            nc1, nc2 = st.columns(2)
            with nc1:
                st.metric("🚧 करीबी Resistance", int(imm_res["Strike"]), f"Chg OI: {int(imm_res['CE_Chg_OI']):+}")
            with nc2:
                st.metric("🛟 करीबी Support", int(imm_sup["Strike"]), f"Chg OI: {int(imm_sup['PE_Chg_OI']):+}")

            st.divider()

            net_pe_chg = filtered_df["PE_Chg_OI"].sum()
            net_ce_chg = filtered_df["CE_Chg_OI"].sum()

            st.subheader("📋 पेपर ट्रेडिंग प्लान (Nifty Spot के आधार पर)")

            if net_pe_chg > net_ce_chg:
                entry_lvl = int(imm_sup["Strike"])
                raw_target = int(strong_res["Strike"]) if (imm_res["Strike"] - spot_price) < 30 else int(imm_res["Strike"])
                safe_target = raw_target - 10
                sl_lvl = entry_lvl - 25

                st.success("🚀 दिशा: BUY (Call Side / तेज़ी का प्लान)")
                t1, t2, t3 = st.columns(3)
                t1.metric("🛒 Entry (खरीद ज़ोन)", f"{entry_lvl} - {entry_lvl + 15}")
                t2.metric("🎯 Safe Target (पहले निकलें)", f"{safe_target}")
                t3.metric("🛑 Stop-Loss", f"{sl_lvl}")
            elif net_ce_chg > net_pe_chg:
                entry_lvl = int(imm_res["Strike"])
                raw_target = int(strong_sup["Strike"]) if (spot_price - imm_sup["Strike"]) < 30 else int(imm_sup["Strike"])
                safe_target = raw_target + 10
                sl_lvl = entry_lvl + 25

                st.error("🔻 दिशा: SELL (Put Side / मंदी का प्लान)")
                t1, t2, t3 = st.columns(3)
                t1.metric("🛒 Entry (बिक्री ज़ोन)", f"{entry_lvl - 15} - {entry_lvl}")
                t2.metric("🎯 Safe Target (पहले निकलें)", f"{safe_target}")
