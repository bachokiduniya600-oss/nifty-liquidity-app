import streamlit as st
import pandas as pd

st.set_page_config(page_title="Liquidity Radar", layout="centered")

st.title("Nifty Liquidity Radar")
st.caption("Live OI & Stop-Loss Hunting Tracker")

spot_price = st.number_input("Nifty Spot Price", value=23815, step=10)

option_chain_data = [
    {"Strike": 23600, "CE_OI": 1500000, "CE_Chg_OI": 100000,  "PE_OI": 6500000, "PE_Chg_OI": 800000},
    {"Strike": 23700, "CE_OI": 2200000, "CE_Chg_OI": 200000,  "PE_OI": 9200000, "PE_Chg_OI": 1500000},
    {"Strike": 23800, "CE_OI": 5500000, "CE_Chg_OI": 900000,  "PE_OI": 5800000, "PE_Chg_OI": 850000},
    {"Strike": 23900, "CE_OI": 9800000, "CE_Chg_OI": -450000, "PE_OI": 1800000, "PE_Chg_OI": 120000},
    {"Strike": 24000, "CE_OI": 8500000, "CE_Chg_OI": 1100000, "PE_OI": 900000,  "PE_OI": 50000},
]
df = pd.DataFrame(option_chain_data)

above_spot = df[df["Strike"] >= spot_price]
below_spot = df[df["Strike"] <= spot_price]

if not above_spot.empty and not below_spot.empty:
    max_ce = above_spot.loc[above_spot["CE_OI"].idxmax()]
    max_pe = below_spot.loc[below_spot["PE_OI"].idxmax()]

    col1, col2 = st.columns(2)
    with col1:
        st.metric(label="Upper SL Zone (Call)", value=int(max_ce["Strike"]), delta=f"OI: {int(max_ce['CE_OI']/100000)} L")
    with col2:
        st.metric(label="Lower SL Zone (Put)", value=int(max_pe["Strike"]), delta=f"OI: {int(max_pe['PE_OI']/100000)} L")

    st.divider()

    if (max_ce["Strike"] - spot_price) <= 100 and max_ce["CE_Chg_OI"] < 0:
        st.error(f"ALERT: {int(max_ce['Strike'])} Call Writers SL Hit (Short Covering)!")
    elif (spot_price - max_pe["Strike"]) <= 100 and max_pe["PE_Chg_OI"] < 0:
        st.error(f"ALERT: {int(max_pe['Strike'])} Put Writers SL Hit (Long Unwinding)!")
    else:
        st.info("Market is in range. Waiting for SL hunt.")

    st.subheader("OI Comparison Chart")
    chart_data = df.set_index("Strike")[["CE_OI", "PE_OI"]]
    st.bar_chart(chart_data)

if st.button("Refresh Data"):
    st.rerun()
