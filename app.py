import pandas as pd
import streamlit as st

st.set_page_config(page_title="NSE CSV Liquidity & PCR Radar", layout="centered")

st.title("📱 NSE Liquidity & PCR Radar")
st.caption("NSE की CSV फाइल अपलोड करें — Stop-Loss ज़ोन और PCR तुरंत देखें")

# 1. CSV फाइल अपलोड करने का बटन
uploaded_file = st.file_uploader("NSE Option Chain CSV फाइल यहाँ चुनें", type=["csv"])

if uploaded_file is not None:
    # NSE CSV की पहली 2 लाइनें हेडर होती हैं, उन्हें छोड़कर डेटा पढ़ें
    raw_df = pd.read_csv(uploaded_file, skiprows=2, header=None)

    # कॉमा (,) और डैश (-) हटाकर नंबर में बदलने का फंक्शन
    def clean_num(val):
        if pd.isna(val) or str(val).strip() in ["-", "", "nan"]:
            return 0.0
        return float(str(val).replace(",", "").strip())

    # NSE की सटीक कॉलम पोजीशन से डेटा निकालें
    df = pd.DataFrame()
    df["CE_OI"] = raw_df[1].apply(clean_num)
    df["CE_Chg_OI"] = raw_df[2].apply(clean_num)
    df["CE_LTP"] = raw_df[5].apply(clean_num)
    df["Strike"] = raw_df[11].apply(clean_num)
    df["PE_LTP"] = raw_df[17].apply(clean_num)
    df["PE_Chg_OI"] = raw_df[20].apply(clean_num)
    df["PE_OI"] = raw_df[21].apply(clean_num)

    # जिन स्ट्राइक पर कोई डेटा नहीं है उन्हें हटाएं
    df = df[df["Strike"] > 0]

    # 2. Spot Price का अपने आप अनुमान लगाएं (जहाँ Call और Put का भाव सबसे करीब हो)
    active_df = df[(df["CE_LTP"] > 0) & (df["PE_LTP"] > 0)].copy()
    if not active_df.empty:
        active_df["diff"] = (active_df["CE_LTP"] - active_df["PE_LTP"]).abs()
        estimated_spot = int(active_df.loc[active_df["diff"].idxmin()]["Strike"])
    else:
        estimated_spot = int(df["Strike"].median())

    spot_price = st.number_input("Spot Price (ज़रूरत हो तो बदलें)", value=estimated_spot, step=50)

    # 3. PCR (Put-Call Ratio) कैलकुलेशन (कुल और आसपास के स्ट्राइक का)
    total_pe_oi = df["PE_OI"].sum()
    total_ce_oi = df["CE_OI"].sum()
    overall_pcr = round(total_pe_oi / total_ce_oi, 2) if total_ce_oi > 0 else 0.0

    # Spot के 1000 पॉइंट ऊपर और नीचे का डेटा फ़िल्टर करें (इंट्राडे के लिए सबसे सटीक)
    filtered_df = df[(df["Strike"] >= spot_price - 1000) & (df["Strike"] <= spot_price + 1000)]
    near_pe_oi = filtered_df["PE_OI"].sum()
    near_ce_oi = filtered_df["CE_OI"].sum()
    intraday_pcr = round(near_pe_oi / near_ce_oi, 2) if near_ce_oi > 0 else 0.0

    # PCR से बाज़ार का रुझान (Sentiment) तय करें
    if intraday_pcr >= 1.25:
        pcr_signal = "🟢 तेज़ी (Bullish)"
    elif intraday_pcr <= 0.75:
        pcr_signal = "🔴 मंदी (Bearish)"
    else:
        pcr_signal = "🟡 रेंज / साइडवेज (Neutral)"

    st.divider()

    # 4. ऊपर और नीचे के SL ज़ोन निकालें
    above_spot = filtered_df[filtered_df["Strike"] >= spot_price]
    below_spot = filtered_df[filtered_df["Strike"] <= spot_price]

    if not above_spot.empty and not below_spot.empty:
        max_ce = above_spot.loc[above_spot["CE_OI"].idxmax()]
        max_pe = below_spot.loc[below_spot["PE_OI"].idxmax()]

        # मोबाइल पर 3 मुख्य कार्ड्स दिखाएं
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric(
                label="🔼 ऊपर का SL (Call)",
                value=int(max_ce["Strike"]),
                delta=f"OI: {int(max_ce['CE_OI']):,}"
            )
        with col2:
            st.metric(
                label="🔽 नीचे का SL (Put)",
                value=int(max_pe["Strike"]),
                delta=f"OI: {int(max_pe['PE_OI']):,}"
            )
        with col3:
            st.metric(
                label="⚖️ Intraday PCR",
                value=intraday_pcr,
                delta=f"Total PCR: {overall_pcr}"
            )

        st.subheader(f"बाज़ार का रुझान (PCR आधार): {pcr_signal}")

        st.divider()

        # 5. लिक्विडिटी हंटिंग अलर्ट
        if (max_ce["Strike"] - spot_price) <= 150 and max_ce["CE_Chg_OI"] < 0:
            st.error(f"🚨 ALERT: {int(max_ce['Strike'])} पर Call Writers के SL कट रहे हैं (Short Covering)! ऊपर तेज़ मूव संभव।")
        elif (spot_price - max_pe["Strike"]) <= 150 and max_pe["PE_Chg_OI"] < 0:
            st.error(f"🚨 ALERT: {int(max_pe['Strike'])} पर Put Writers के SL कट रहे हैं (Long Unwinding)! नीचे गिरावट संभव।")
        else:
            st.info("⏳ बाज़ार अभी रेंज में है। बड़े SL हंट (Unwinding) का इंतज़ार करें।")

        # 6. OI तुलना चार्ट
        st.subheader("📊 Option Chain OI ग्राफ")
        chart_data = filtered_df.set_index("Strike")[["CE_OI", "PE_OI"]]
        st.bar_chart(chart_data)

        # 7. पूरा डेटा टेबल
        with st.expander("📋 पूरा फ़िल्टर डेटा देखें"):
            st.dataframe(filtered_df[["Strike", "CE_OI", "CE_Chg_OI", "PE_OI", "PE_Chg_OI"]], use_container_width=True)
else:
    st.info("👆 NSE की वेबसाइट से Option Chain की CSV फाइल डाउनलोड करें और ऊपर अपलोड करें।")
