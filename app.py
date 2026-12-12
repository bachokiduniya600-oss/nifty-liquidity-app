import pandas as pd
import streamlit as st

st.set_page_config(page_title="Nifty Pro Radar 2-in-1", layout="centered")

st.title("📱 Nifty Pro Trading Radar")
st.caption("Liquidity Radar, Support/Resistance और Fake Breakout Detector")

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
        ["📊 App 1: SL Hunt & PCR", "🎯 App 2: Support/Res & Trap Detector"]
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
                    "🔼 ऊपर का SL (Call)",
                    int(max_ce["Strike"]),
                    f"OI: {int(max_ce['CE_OI']):,}",
                )
            with col2:
                st.metric(
                    "🔽 नीचे का SL (Put)",
                    int(max_pe["Strike"]),
                    f"OI: {int(max_pe['PE_OI']):,}",
                )
            with col3:
                st.metric("⚖️ Intraday PCR", intraday_pcr)

            st.divider()

            if (max_ce["Strike"] - spot_price) <= 150 and max_ce[
                "CE_Chg_OI"
            ] < 0:
                st.error(
                    f"🚨 ALERT: {int(max_ce['Strike'])} पर Call Writers के SL"
                    " कट रहे हैं! ऊपर तेज़ मूव संभव।"
                )
            elif (spot_price - max_pe["Strike"]) <= 150 and max_pe[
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
    # APP 2: Support/Resistance, Strength & Fake Breakout Detector
    # ==========================================
    with tab2:
        st.subheader("🎯 Support, Resistance और Trap चेक")

        filtered_df["Res_Power"] = filtered_df["CE_OI"] + (
            filtered_df["CE_Vol"] * 0.5
        )
        filtered_df["Sup_Power"] = filtered_df["PE_OI"] + (
            filtered_df["PE_Vol"] * 0.5
        )

        above_s = filtered_df[filtered_df["Strike"] >= spot_price]
        below_s = filtered_df[filtered_df["Strike"] <= spot_price]

        if not above_s.empty and not below_s.empty:
            strong_res = above_s.loc[above_s["Res_Power"].idxmax()]
            strong_sup = below_s.loc[below_s["Sup_Power"].idxmax()]

            c1, c2 = st.columns(2)
            with c1:
                st.metric(
                    label="🧱 सबसे मजबूत Resistance",
                    value=int(strong_res["Strike"]),
                    delta=(
                        f"Chg OI: {int(strong_res['CE_Chg_OI']):+} | Vol:"
                        f" {int(strong_res['CE_Vol']):,}"
                    ),
                )
            with c2:
                st.metric(
                    label="🛡️ सबसे मजबूत Support",
                    value=int(strong_sup["Strike"]),
                    delta=(
                        f"Chg OI: {int(strong_sup['PE_Chg_OI']):+} | Vol:"
                        f" {int(strong_sup['PE_Vol']):,}"
                    ),
                )

            st.divider()

            # --- नया फीचर: FAKE BREAKOUT / TRAP DETECTOR ---
            st.markdown("#### 🕵️ Fake Breakout / Liquidity Trap जांच")
            trap_found = False

            # 1. चेक करें कि क्या Spot Resistance के पास/ऊपर है, फिर भी Call Writers नए ऑर्डर जोड़ रहे हैं
            if (strong_res["Strike"] - spot_price) <= 50 and strong_res[
                "CE_Chg_OI"
            ] > 0:
                st.warning(
                    f"⚠️ FAKE BREAKOUT खतरा (Bull Trap): भाव"
                    f" {int(strong_res['Strike'])} Resistance के बिल्कुल पास है,"
                    f" लेकिन Call Writers भागने के बजाय +{int(strong_res['CE_Chg_OI']):,}"
                    " नए कॉन्ट्रैक्ट बेच रहे हैं! ऊपर खरीदने से बचें।"
                )
                trap_found = True

            # 2. चेक करें कि क्या Spot Support के पास/नीचे है, फिर भी Put Writers नए ऑर्डर जोड़ रहे हैं
            if (spot_price - strong_sup["Strike"]) <= 50 and strong_sup[
                "PE_Chg_OI"
            ] > 0:
                st.warning(
                    f"⚠️ FAKE BREAKDOWN खतरा (Bear Trap): भाव"
                    f" {int(strong_sup['Strike'])} Support के बिल्कुल पास है,"
                    f" लेकिन Put Writers भागने के बजाय +{int(strong_sup['PE_Chg_OI']):,}"
                    " नए कॉन्ट्रैक्ट जोड़ रहे हैं! नीचे बेचने से बचें।"
                )
                trap_found = True

            # 3. अगर Resistance के नीचे ऐसे स्ट्राइक पर भी Call OI बना है जिसे बाज़ार पार कर चुका है
            passed_res = below_s[
                (below_s["CE_OI"] > strong_res["CE_OI"] * 0.8)
                & (below_s["CE_Chg_OI"] > 0)
            ]
            if not passed_res.empty:
                trapped_strike = int(passed_res.iloc[-1]["Strike"])
                st.error(
                    f"🚨 असली BREAKOUT या बड़ा जाल: बाज़ार {trapped_strike} को"
                    " पार कर चुका है पर वहाँ Call Writers अभी भी डटे हैं (Chg OI"
                    " Positive)। यदि 15 मिनट ऊपर टिक गया तो तेज़ Short"
                    " Covering आएगी, वरना वापस नीचे गिरेगा!"
                )
                trap_found = True

            if not trap_found:
                st.success(
                    "✅ अभी कोई बड़ा Fake Breakout ट्रैप नहीं दिख रहा है।"
                )

            st.divider()

            # --- ट्रेंड ताकत (Strong Buy / Strong Sell / Weak) ---
            net_pe_chg = filtered_df["PE_Chg_OI"].sum()
            net_ce_chg = filtered_df["CE_Chg_OI"].sum()
            total_pe_vol = filtered_df["PE_Vol"].sum()
            total_ce_vol = filtered_df["CE_Vol"].sum()

            if net_pe_chg > (net_ce_chg * 1.4) and total_pe_vol > total_ce_vol:
                st.success(
                    "🚀 कुल रुझान: STRONG BUY (मजबूत तेज़ी) — Put Writers और"
                    " Volume दोनों मजबूत हैं।"
                )
            elif (
                net_ce_chg > (net_pe_chg * 1.4) and total_ce_vol > total_pe_vol
            ):
                st.error(
                    "🔻 कुल रुझान: STRONG SELL (मजबूत मंदी) — Call Writers और"
                    " Volume दोनों हावी हैं।"
                )
            elif net_pe_chg > net_ce_chg:
                st.info("📈 कुल रुझान: WEAK BUY (हल्की तेज़ी)")
            elif net_ce_chg > net_pe_chg:
                st.warning("📉 कुल रुझान: WEAK SELL (हल्की मंदी)")
            else:
                st.info("⚖️ कुल रुझान: SIDEWAYS / NEUTRAL")

            with st.expander("🔍 टॉप 3 Support और Resistance लेवल देखें"):
                top_res = above_s.nlargest(3, "Res_Power")[
                    ["Strike", "CE_OI", "CE_Chg_OI", "CE_Vol", "CE_IV"]
                ]
                top_sup = below_s.nlargest(3, "Sup_Power")[
                    ["Strike", "PE_OI", "PE_Chg_OI", "PE_Vol", "PE_IV"]
                ]
                st.write("**टॉप 3 Resistance:**")
                st.dataframe(top_res, use_container_width=True)
                st.write("**टॉप 3 Support:**")
                st.dataframe(top_sup, use_container_width=True)
else:
    st.info(
        "👆 NSE की वेबसाइट से Option Chain की CSV फाइल अपलोड करें—दोनों ऐप्स एक"
        " साथ चालू हो जाएंगे।"
    )
