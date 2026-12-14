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

saved_key = st.secrets.get("GEMINI_API_KEY", "") if hasattr(st, "secrets") else ""

with st.sidebar:
    st.header("🔑 Optional AI Settings")
    if saved_key:
        st.success("✅ Google API Key सेव है!")
        api_key = saved_key
    else:
        api_key = st.text_input("Google Gemini API Key", type="password")

st.title("📱 Nifty Pro Trading Radar (3-in-1)")
st.caption("कॉमन ऑटो-मेमोरी, 5-Min Live Compare और Final Entry-Exit प्लान")

uploaded_file = st.file_uploader("1️⃣ NSE Option Chain CSV फाइल यहाँ अपलोड करें", type=["csv"])

if len(st.session_state.csv_history) > 0:
    last_item = st.session_state.csv_history[-1]
    st.caption(f"📂 मेमोरी: **{len(st.session_state.csv_history)} फाइल** | ताज़ा: **{last_item['name']}** ({last_item['time']})")
    c_u, c_r = st.columns(2)
    with c_u:
        if len(st.session_state.csv_history) > 1 and st.button("↩️ Undo", use_container_width=True):
            st.session_state.csv_history.pop()
            st.rerun()
    with c_r:
        if st.button("🗑️ Reset मेमोरी", use_container_width=True):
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
        st.error("⚠️ यह पुरानी CSV फाइल पहले ही अपलोड हो चुकी है।")
if len(st.session_state.csv_history) > 0:
    df = st.session_state.csv_history[-1]["df"].copy()
    act = df[(df["CE_LTP"] > 0) & (df["PE_LTP"] > 0)].copy()
    est_spot = int(act.loc[(act["CE_LTP"] - act["PE_LTP"]).abs().idxmin()]["Strike"]) if not act.empty else int(df["Strike"].median())
    spot = st.number_input("Nifty Spot Price (ज़रूरत हो तो बदलें)", value=est_spot, step=50)
    f_df = df[(df["Strike"] >= spot - 1000) & (df["Strike"] <= spot + 1000)].copy()

    tab1, tab2, tab3, tab4 = st.tabs(["📊 App 1: SL & PCR", "🎯 App 2: Entry & Target", "🚀 App 3: 5-Min Compare & Plan", "🎨 App 4: SMC Visual Map"])

    with tab1:
        pcr = round(f_df["PE_OI"].sum() / f_df["CE_OI"].sum(), 2) if f_df["CE_OI"].sum() > 0 else 0.0
        abv, blw = f_df[f_df["Strike"] >= spot], f_df[f_df["Strike"] <= spot]
        if not abv.empty and not blw.empty:
            m_ce, m_pe = abv.loc[abv["CE_OI"].idxmax()], blw.loc[blw["PE_OI"].idxmax()]
            c1, c2, c3 = st.columns(3)
            c1.metric("🔼 ऊपर का SL", int(m_ce["Strike"]), f"OI: {int(m_ce['CE_OI']):,}")
            c2.metric("🔽 नीचे का SL", int(m_pe["Strike"]), f"OI: {int(m_pe['PE_OI']):,}")
            c3.metric("⚖️ PCR", pcr)
            st.divider()
            ce_hunt = (m_ce["Strike"] - spot) <= 100 and m_ce["CE_Chg_OI"] < 0
            pe_hunt = (spot - m_pe["Strike"]) <= 100 and m_pe["PE_Chg_OI"] < 0
            if ce_hunt and pcr >= 1.0:
                st.success(f"🟢 मजबूत खरीद (BUY): {int(m_ce['Strike'])} पर SL कट रहे हैं।")
            elif pe_hunt and pcr <= 1.0:
                st.error(f"🔴 मजबूत बिक्री (SELL): {int(m_pe['Strike'])} पर SL कट रहे हैं।")
            elif pcr >= 1.25:
                st.success(f"🟢 रुझान तेज़ी का (Bullish): PCR {pcr}")
            elif pcr <= 0.75:
                st.error(f"🔴 रुझान मंदी का (Bearish): PCR {pcr}")
            else:
                st.info(f"🟡 इंतज़ार करें (Sideways): PCR {pcr}")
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
            nc1.metric("🚧 करीबी Resistance", int(i_res["Strike"]), f"Chg: {int(i_res['CE_Chg_OI']):+}")
            nc2.metric("🛟 करीबी Support", int(i_sup["Strike"]), f"Chg: {int(i_sup['PE_Chg_OI']):+}")
            st.divider()
            if f_df["PE_Chg_OI"].sum() > f_df["CE_Chg_OI"].sum():
                ent = int(i_sup["Strike"])
                tgt = (int(s_res["Strike"]) if (i_res["Strike"] - spot) < 30 else int(i_res["Strike"])) - 10
                st.success("🚀 दिशा: BUY (तेज़ी)")
                t1, t2, t3 = st.columns(3)
                t1.metric("🛒 Entry", f"{ent}-{ent+15}")
                t2.metric("🎯 Safe Exit", f"{tgt}")
                t3.metric("🛑 SL", f"{ent-25}")
            elif f_df["CE_Chg_OI"].sum() > f_df["PE_Chg_OI"].sum():
                ent = int(i_res["Strike"])
                tgt = (int(s_sup["Strike"]) if (spot - i_sup["Strike"]) < 30 else int(i_sup["Strike"])) + 10
                st.error("🔻 दिशा: SELL (मंदी)")
                t1, t2, t3 = st.columns(3)
                t1.metric("🛒 Entry", f"{ent-15}-{ent}")
                t2.metric("🎯 Safe Exit", f"{tgt}")
                t3.metric("🛑 SL", f"{ent+25}")
            else:
                st.info("⚖️ दिशा: NO TRADE")

    with tab3:
        st.subheader("🚀 लाइव 5-Min तुलना और पूरा लेवल मैप")
        with st.expander("➕ बाज़ार की ताकत जोड़ें (Optional: Advances या Equity CSV)"):
            adv = st.number_input("Nifty 50 में कितने शेयर हरे हैं?", 0, 50, 0)
            eq_csv = st.file_uploader("Equity Market Watch CSV डालें (Optional)", type=["csv"], key="eq")
            if eq_csv is not None:
                eq_df = pd.read_csv(eq_csv)
                eq_df.columns = [c.strip().replace('"', '') for c in eq_df.columns]
                if "SYMBOL" in eq_df.columns and "% CHANGE" in eq_df.columns:
                    stks = eq_df[eq_df["SYMBOL"] != "NIFTY 50"].copy()
                    stks["pct"] = pd.to_numeric(stks["% CHANGE"], errors="coerce").fillna(0)
                    adv = int((stks["pct"] > 0).sum())
                    st.caption(f"📊 Equity CSV से मिला: **{adv}/50 हरे शेयर**")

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
                st.info(f"📌 **फाइल #1 ({hist[0]['time']}) सेव है।** 5-10 मिनट बाद दूसरी CSV डालें।")
            else:
                has_cmp = True
                st.caption(f"🔄 तुलना: **नई ({hist[-1]['time']})** बनाम **पिछली ({hist[-2]['time']})**")
                mrg = pd.merge(foc, hist[-2]["df"][["Strike", "CE_OI", "PE_OI", "CE_Vol", "PE_Vol"]], on="Strike", suffixes=("_n", "_o"))
                d_ce = (mrg["CE_OI_n"] - mrg["CE_OI_o"]).sum()
                d_pe = (mrg["PE_OI_n"] - mrg["PE_OI_o"]).sum()
                ca, cb = st.columns(2)
                ca.metric("नए Put (Support)", f"{int(d_pe):+,}")
                cb.metric("नए Call (Resistance)", f"{int(d_ce):+,}")
            st.divider()

            dist_r, dist_s = int(up_t["Strike"]) - spot, spot - int(dn_t["Strike"])
            stop_sig, stop_msg = False, ""
            if has_cmp and d_ce == 0 and d_pe == 0:
                stop_sig, stop_msg = True, "नया OI नहीं बदला है।"
            elif dist_r <= 15 and (d_ce > 0 or up_t["CE_Chg_OI"] > 0):
                stop_sig, stop_msg = True, f"बाज़ार रुकावट ({int(up_t['Strike'])}) पर खड़ा है।"
            elif dist_s <= 15 and (d_pe > 0 or dn_t["PE_Chg_OI"] > 0):
                stop_sig, stop_msg = True, f"बाज़ार सपोर्ट ({int(dn_t['Strike'])}) पर खड़ा है।"
            elif adv > 0 and 22 <= adv <= 28:
                stop_sig, stop_msg = True, f"शेयर बंटे हुए हैं ({adv}/50 हरे)।"

            if stop_sig:
                st.error(f"🛑 **अभी रुकें (NO BUY / WAIT):** {stop_msg}")

            st.subheader("🎯 अंतिम Entry, Safe Exit और Stop-Loss प्लान")
            b_sc = (2 if (has_cmp and d_pe > d_ce) else (1 if (not has_cmp and foc["PE_Chg_OI"].sum() > foc["CE_Chg_OI"].sum()) else 0)) + (1 if adv >= 30 else 0)
            s_sc = (2 if (has_cmp and d_ce > d_pe) else (1 if (not has_cmp and foc["CE_Chg_OI"].sum() > foc["PE_Chg_OI"].sum()) else 0)) + (1 if (0 < adv <= 20) else 0)

            verdict_text = "Neutral"
            if stop_sig:
                verdict_text = f"STOP / WAIT ({stop_msg})"
                st.warning("⏳ **अंतिम सलाह: अभी नया ट्रेड न लें।**")
            elif b_sc > s_sc:
                p_tgt = int(up_t["Strike"]) - 10 if dist_r > 25 else max_up - 10
                p_sl = int(dn_t["Strike"]) - 15 if dist_s <= 60 else spot - 30
                verdict_text = f"BUY (Entry: {spot}, Target: {p_tgt}, SL: {p_sl})"
                st.success("🚀 **अंतिम फैसला: BUY (Call Side / तेज़ी का ट्रेड)**")
                p1, p2, p3 = st.columns(3)
                p1.metric("🛒 Entry", f"{spot}")
                p2.metric("🏁 Safe Exit", f"{p_tgt}")
                p3.metric("🛑 Stop-Loss", f"{p_sl}")
            elif s_sc > b_sc:
                p_tgt = int(dn_t["Strike"]) + 10 if dist_s > 25 else max_dn + 10
                p_sl = int(up_t["Strike"]) + 15 if dist_r <= 60 else spot + 30
                verdict_text = f"SELL (Entry: {spot}, Target: {p_tgt}, SL: {p_sl})"
                st.error("🔻 **अंतिम फैसला: SELL (Put Side / मंदी का ट्रेड)**")
                p1, p2, p3 = st.columns(3)
                p1.metric("🛒 Entry", f"{spot}")
                p2.metric("🏁 Safe Exit", f"{p_tgt}")
                p3.metric("🛑 Stop-Loss", f"{p_sl}")
            else:
                st.info("⚖️ **अंतिम फैसला: इंतज़ार करें (Neutral)**")

            st.divider()
            st.subheader("📸 डबल कन्फर्मेशन: 5-Min चार्ट फोटो (Optional)")
            chart_img = st.file_uploader("5-मिनट चार्ट का स्क्रीनशॉट यहाँ डालें", type=["png", "jpg", "jpeg"], key="opt_chart")
            if chart_img is not None:
                img_obj = Image.open(chart_img)
                st.image(img_obj, caption="5-Min Chart", use_container_width=True)
                if st.button("🔍 डेटा + चार्ट का पक्का फैसला लें", type="primary"):
                    if not api_key:
                        st.error("⚠️ कृपया Streamlit Secrets में अपनी Google API Key डालें।")
                    else:
                        with st.spinner("AI डेटा और चार्ट का मिलान कर रहा है..."):
                            try:
                                client = genai.Client(api_key=api_key)
                                ai_prompt = f"Nifty 50 डेटा निष्कर्ष: '{verdict_text}', Resistance {int(up_t['Strike'])}, Support {int(dn_t['Strike'])}। इस 5-मिनट चार्ट फोटो को देखकर हिंदी में 3 बिंदुओं में बताएं: 1. क्या चार्ट डेटा का साथ दे रहा है? 2. क्या कोई Fake Breakout दिख रहा है? 3. अंतिम फैसला: [✅ पक्का ट्रेड लें (10-15 Min) / ⚠️ रुकें]।"
                                res = client.models.generate_content(model="gemini-3.5-flash-lite", contents=list((ai_prompt, img_obj)))
                                st.markdown(res.text)
                            except Exception as e:
                                st.error(f"एरर आया: {e}")
    with tab4:
        st.subheader("🎨 SMC Visual Map (Order Block + Liquidity + Target Box)")
        st.caption("चार्ट की क्रॉप की हुई फोटो डालें—AI उस पर Order Block, $$$ Liquidity और Entry/Target/SL के रंगीन बॉक्स बना देगा।")
        smc_img = st.file_uploader("5-Min चार्ट की साफ फोटो अपलोड करें", type=["png", "jpg", "jpeg"], key="smc_pic")
        if smc_img is not None:
            base_img = Image.open(smc_img).convert("RGBA")
            st.image(base_img, caption="आपका अपलोड किया हुआ चार्ट", use_container_width=True)
            if st.button("🖌️ चार्ट पर SMC लेवल्स और Target बॉक्स बनाएं", type="primary"):
                if not api_key:
                    st.error("⚠️ कृपया Streamlit Secrets में अपनी Google API Key डालें।")
                else:
                    with st.spinner("AI चार्ट पर Order Block, Liquidity और Entry-Exit बॉक्स बना रहा है..."):
                        try:
                            import json
                            from PIL import ImageDraw
                            client = genai.Client(api_key=api_key)
                            smc_prompt = (
                                "Analyze this 5-minute Nifty chart using Smart Money Concepts (SMC) and return ONLY a valid JSON object (no markdown, no extra text). "
                                "All coordinates must be normalized integers from 0 to 1000 (0=top/left, 1000=bottom/right). "
                                "JSON format: "
                                '{"direction": "BUY or SELL", '
                                '"ob_box": [ymin, xmin, ymax, xmax], '
                                '"liq_point": [y, x], '
                                '"bos_point": [y, x], '
                                '"entry_y": y_int, '
                                '"target_y": y_int, '
                                '"sl_y": y_int, '
                                '"summary": "2 short lines in Hindi explaining the setup"}'
                            )
                            resp = client.models.generate_content(model="gemini-3.5-flash-lite", contents=list((smc_prompt, base_img)))
                            raw_txt = resp.text.strip().replace("```json", "").replace("```", "").strip()
                            data = json.loads(raw_txt)

                            w, h = base_img.size
                            overlay = Image.new("RGBA", base_img.size, (255, 255, 255, 0))
                            draw = ImageDraw.Draw(overlay)

                            # 1. गुलाबी ORDER BLOCK बॉक्स
                            oy1, ox1, oy2, ox2 = data["ob_box"]
                            draw.rectangle([ox1*w/1000, oy1*h/1000, ox2*w/1000, oy2*h/1000], fill=(230, 120, 220, 80), outline=(180, 0, 180, 255), width=3)
                            draw.text((ox1*w/1000 + 10, oy1*h/1000 + 8), "ORDER BLOCK", fill=(140, 0, 140, 255))

                            # 2. $$$ Liquidity और BOS लेबल
                            ly, lx = data["liq_point"]
                            draw.text((lx*w/1000, ly*h/1000), "$$$ LIQUIDITY", fill=(0, 0, 0, 255))
                            by, bx = data["bos_point"]
                            draw.text((bx*w/1000, by*h/1000), "BOS / Inducement", fill=(0, 80, 200, 255))

                            # 3. दाईं तरफ Green Target और Red Stop-Loss बॉक्स
                            ey = data["entry_y"] * h / 1000
                            ty = data["target_y"] * h / 1000
                            sy = data["sl_y"] * h / 1000
                            bx_start, bx_end = int(w * 0.68), int(w * 0.92)

                            draw.rectangle([bx_start, min(ey, ty), bx_end, max(ey, ty)], fill=(0, 200, 100, 75), outline=(0, 150, 70, 255), width=2)
                            draw.text((bx_start + 8, ty), f"TARGET ({data['direction']})", fill=(0, 110, 50, 255))

                            draw.rectangle([bx_start, min(ey, sy), bx_end, max(ey, sy)], fill=(255, 70, 70, 75), outline=(200, 0, 0, 255), width=2)
                            draw.text((bx_start + 8, sy), "STOP LOSS", fill=(180, 0, 0, 255))

                            final_img = Image.alpha_composite(base_img, overlay).convert("RGB")
                            st.image(final_img, caption="🎨 AI SMC Visual Map (Order Block + Liquidity + Target/SL)", use_container_width=True)
                            st.info(f"🧭 **SMC विश्लेषण:** {data['summary']}")
                        except Exception as e:
                            st.error(f"चित्र बनाने में हल्की त्रुटि आई (कृपया साफ क्रॉप की हुई चार्ट फोटो डालें): {e}")
else:
    st.info("👆 NSE की वेबसाइट से Option Chain की CSV फाइल अपलोड करें—तीनों ऐप्स एक साथ चालू हो जाएंगे।")
