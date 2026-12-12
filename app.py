import pandas as pd
import streamlit as st

st.set_page_config(page_title="Nifty Pro Radar 2-in-1", layout="centered")

st.title("📱 Nifty Pro Trading Radar")
st.caption("Immediate (50-100 Pt) और Major Support/Resistance ट्रैकर")

uploaded_file = st.file_uploader(
    "NSE Option Chain CSV फाइल यहाँ अपलोड करें", type=["csv"]
)

if uploaded_file is not None:
    raw_df = pd.read_csv(uploaded_file, skiprows=2, header=None)

    def clean_num(val):
        if pd.isna(val) or str(val).strip() in ["-", "", "nan"]:
            return 0.0
        return float(str(val).replace(",", "").strip())

    df = pd.DataFrame()
    df["CE_OI"] = raw_df[1].apply(clean_num)
    df["CE_Chg_OI"] = raw_df[2].apply(clean_num)
    df["CE_Vol"] = raw_df[3].apply(clean_num)
    df["CE_IV"] = raw_df[4].apply(clean_num)
    df["CE_LTP"] = raw_df[5].apply(clean_num)
    df["Strike"] = raw_df[11].apply(clean_num)
    df["PE_LTP"] = raw_df[17].apply(clean_num)
    df["PE_IV"] = raw_df[18].apply(clean_num)
    df["PE_Vol"] = raw_df[19].apply(clean_num)
    df["PE_Chg_OI"] = raw_df[20].apply(clean_num)
    df["PE_OI"] = raw_df[21].apply(clean_num)

    df = df[df["Strike"] > 0]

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

    tab1, tab2 = st.tabs(
        ["📊 App 1: SL Hunt & PCR", "🎯 App 2: Near (50-100) & Major Levels"]
    )

    # ==========================================
    # APP 1: SL Hunt & PCR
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
                st.metric(
                    "🔼 ऊपर का बड़ा SL",
                    int(max_ce["Strike"]),
                    f"OI: {int(max_ce['CE_OI']):,}",
                )
            with col2:
                st.metric(
                    "🔽 नीचे का बड़ा SL",
                    int(max_pe["Strike"]),
                    f"OI: {int(max_pe['PE_OI']):,}",
                )
            with col3:
                st.metric("⚖️ Intraday PCR", intraday_pcr)

            st.divider()

            if (max_ce["Strike"] - spot_price) <= 100 and max_ce[
                "CE_Chg_OI"
            ] < 0:
                st.error(
                    f"🚨 ALERT: {int(max_ce['Strike'])} पर Call Writers के SL"
                    " कट रहे हैं! ऊपर तेज़ मूव संभव।"
                )
            elif (spot_price - max_pe["Strike"]) <= 100 and max_pe[
                "PE_Chg_OI"
            ] < 0:
                st.error(
                    f"🚨 ALERT: {int(max_pe['Strike'])} पर Put Writers के SL"
                    " कट रहे हैं! नीचे गिरावट संभव।"
                )
            else:
                st.info("⏳ बाज़ार अभी रेंज में है। SL हंट का इंतज़ार करें।")

            st.bar_chart(filtered_df.set_index("Strike")[["CE_OI", "PE_OI"]])

    # ==========================================
    # APP 2: Immediate (50-100 Pt) + Major Levels & Trap Detector
    # ==========================================
    with tab2:
        filtered_df["Res_Power"] = filtered_df["CE_OI"] + (
            filtered_df["CE_Vol"] * 0.5
        )
        filtered_df["Sup_Power"] = filtered_df["PE_OI"] + (
            filtered_df["PE_Vol"] * 0.5
        )

        # 1. करीबी रेंज (Spot से 0 से 100 पॉइंट ऊपर और नीचे)
        near_above = filtered_df[
            (filtered_df["Strike"] >= spot_price)
            & (filtered_df["Strike"] <= spot_price + 100)
        ]
        near_below = filtered_df[
            (filtered_df["Strike"] <= spot_price)
            & (filtered_df["Strike"] >= spot_price - 100)
        ]

        # 2. बड़ी रेंज (पूरे 1000 पॉइंट में)
        above_s = filtered_df[filtered_df["Strike"] >= spot_price]
        below_s = filtered_df[filtered_df["Strike"] <= spot_price]

        if not near_above.empty and not near_below.empty:
            imm_res = near_above.loc[near_above["Res_Power"].idxmax()]
            imm_sup = near_below.loc[near_below["Sup_Power"].idxmax()]

            st.subheader("⚡ पहला पड़ाव (50–100 पॉइंट रेंज)")
            st.caption(
                "बाज़ार बड़े लेवल तक जाने से पहले यहाँ से भी मुड़ सकता है:"
            )
            nc1, nc2 = st.columns(2)
            with nc1:
                st.metric(
                    label="🚧 करीबी Resistance (Immediate)",
                    value=int(imm_res["Strike"]),
                    delta=f"Chg OI: {int(imm_res['CE_Chg_OI']):+}",
                )
            with nc2:
                st.metric(
                    label="🛟 करीबी Support (Immediate)",
                    value=int(imm_sup["Strike"]),
                    delta=f"Chg OI: {int(imm_sup['PE_Chg_OI']):+}",
                )

        if not above_s.empty and not below_s.empty:
            strong_res = above_s.loc[above_s["Res_Power"].idxmax()]
            strong_sup = below_s.loc[below_s["Sup_Power"].idxmax()]

            st.divider()
            st.subheader("🏛️ बड़ी दीवार (Major Range)")
            c1, c2 = st.columns(2)
            with c1:
                st.metric(
                    label="🧱 बड़ा Resistance (Major)",
                    value=int(strong_res["Strike"]),
                    delta=f"OI: {int(strong_res['CE_OI']):,}",
                )
            with c2:
                st.metric(
                    label="🛡️ बड़ा Support (Major)",
                    value=int(strong_sup["Strike"]),
                    delta=f"OI: {int(strong_sup['PE_OI']):,}",
                )

            st.divider()

            # --- करीबी लेवल पर भी Fake Breakout / Reversal जांच ---
            st.markdown("#### 🕵️ करीबी मोड़ और Fake Breakout जांच")
            trap_found = False

            if not near_above.empty and imm_res["CE_Chg_OI"] > 0:
                st.warning(
                    f"⚠️ सतर्क रहें: भाव {int(imm_res['Strike'])} के करीबी"
                    f" Resistance के पास है और वहाँ +{int(imm_res['CE_Chg_OI']):,}"
                    " नई Call राइटिंग जुड़ी है। बाज़ार बड़े लेवल से पहले ही"
                    " यहाँ से नीचे मुड़ सकता है!"
                )
                trap_found = True

            if not near_below.empty and imm_sup["PE_Chg_OI"] > 0:
                st.warning(
                    f"⚠️ सतर्क रहें: भाव {int(imm_sup['Strike'])} के करीबी"
                    f" Support के पास है और वहाँ +{int(imm_sup['PE_Chg_OI']):,}"
                    " नई Put राइटिंग जुड़ी है। बाज़ार बड़े सपोर्ट से पहले ही"
                    " यहाँ से ऊपर पलट सकता है!"
                )
                trap_found = True

            if not trap_found:
                st.success("✅ करीबी 50-100 पॉइंट की रेंज में रास्ता साफ है।")

            st.divider()

            # कुल रुझान
            net_pe_chg = filtered_df["PE_Chg_OI"].sum()
            net_ce_chg = filtered_df["CE_Chg_OI"].sum()
            total_pe_vol = filtered_df["PE_Vol"].sum()
            total_ce_vol = filtered_df["CE_Vol"].sum()

            if net_pe_chg > (net_ce_chg * 1.4) and total_pe_vol > total_ce_vol:
                st.success("🚀 कुल रुझान: STRONG BUY (मजबूत तेज़ी)")
            elif (
                net_ce_chg > (net_pe_chg * 1.4) and total_ce_vol > total_pe_vol
            ):
                st.error("🔻 कुल रुझान: STRONG SELL (मजबूत मंदी)")
            elif net_pe_chg > net_ce_chg:
                st.info("📈 कुल रुझान: WEAK BUY (हल्की तेज़ी)")
            elif net_ce_chg > net_pe_chg:
                st.warning("📉 कुल रुझान: WEAK SELL (हल्की मंदी)")
            else:
                st.info("⚖️ कुल रुझान: SIDEWAYS / NEUTRAL")
else:
    st.info(
        "👆 NSE की वेबसाइट से Option Chain की CSV फाइल अपलोड करें—दोनों ऐप्स एक"
        " साथ चालू हो जाएंगे।"
    )
