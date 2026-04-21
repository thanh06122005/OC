import streamlit as st
import pandas as pd
import time
import json
import re

st.set_page_config(page_title="OpenClaw Multi-Agent Pricing System", page_icon="🦞", layout="wide")

st.markdown("""
<style>
.agent-box{border:1px solid #e0e0e0;border-radius:10px;padding:16px;margin-bottom:12px;background:#fafafa}
.pricing-agent{border-left:4px solid #1976D2}
.inventory-agent{border-left:4px solid #2E7D32}
.finance-agent{border-left:4px solid #D84315}
.risk-agent{border-left:4px solid #6A1B9A}
.orchestrator{border-left:4px solid #37474F;background:#ECEFF1}
.agent-title{font-weight:600;font-size:15px;margin-bottom:4px}
.agent-goal{font-size:12px;color:#777;margin-bottom:10px}
.agent-text{font-size:14px;line-height:1.7;color:#333}
.action-card{border-radius:8px;padding:16px;text-align:center}
.metric-val{font-size:22px;font-weight:700}
.metric-lbl{font-size:12px;color:#555;margin-top:4px}
</style>
""", unsafe_allow_html=True)

SKUS = {
    "SKU-001 · Sony WH-1000XM5 🔴 Critical Stockout": {
        "id":"SKU-001","name":"Sony WH-1000XM5",
        "stock":10,"demand_7d":50,"price":349,
        "competitor_price":331,"competitor_change":-5,"margin":38,"reorder_lead_days":7,
    },
    "SKU-002 · Samsung 4K Monitor 🟡 Overstock": {
        "id":"SKU-002","name":'Samsung 27" 4K Monitor',
        "stock":120,"demand_7d":30,"price":599,
        "competitor_price":579,"competitor_change":-3,"margin":42,"reorder_lead_days":14,
    },
    "SKU-003 · Logitech MX Keys 🟢 Balanced": {
        "id":"SKU-003","name":"Logitech MX Keys",
        "stock":45,"demand_7d":40,"price":109,
        "competitor_price":109,"competitor_change":0,"margin":35,"reorder_lead_days":5,
    },
}

SIMULATION = {
    "SKU-001": {
        "pricing": "Demand forecast is 50 units over 7 days but we only have 10 in stock — scarcity is our leverage. I recommend increasing price by **+8% to $377**. With competitor at $331, we still hold a premium position. At this demand rate, we will sell out regardless of a small price increase, so we should capture maximum revenue per unit.",
        "inventory": "This is a **critical stockout scenario**. With only 10 units and 50 units of demand forecast, we have just 1.4 days of supply against a 7-day lead time — we are already past the reorder point. I strongly recommend an **emergency reorder of 150 units** immediately. Every hour of delay increases the probability of a stockout event costing us 40+ lost sales.",
        "finance": "Current gross margin is 38% at $349. A price increase to $377 pushes margin to approximately **42%** — this is exactly the right move. Do NOT follow the competitor's $331 price cut; that would compress margin to ~32% and sacrifice profitability when demand clearly supports a premium. The reorder cost will be recovered within days given current sell-through velocity.",
        "risk": "**NO ESCALATION** required. Price change of +8% is within the auto-approval threshold of ±20%, and the reorder value of ~$4,200 (150 units × $28 cost) stays below the $5,000 manual approval limit. All three agents are aligned: raise price and reorder urgently. Proceed automatically.",
        "narrative": "All four agents are aligned on the core diagnosis: we face a critical stockout with strong demand. The Pricing Agent correctly identified that scarcity justifies a premium — I am approving +8% to $377, which also improves our margin position as the Finance Agent noted. The Inventory Agent's emergency reorder of 150 units is approved; the PO value stays under the $5,000 auto-approval threshold. We will not match the competitor's price cut — the Finance Agent is right that our demand signal does not require discounting.",
        "decision": {"price_action":"+8% → $377","reorder_qty":"150 units (urgent)","escalate":"No"},
    },
    "SKU-002": {
        "pricing": "Stock is at 120 units with only 30 units of 7-day demand — we are holding 28 days of inventory. Competitor has dropped to $579, down 3%. I reluctantly recommend a **-3% price match to $581** to stimulate demand and start clearing this overstock. Holding premium pricing while sitting on 4x weekly demand is a margin trap.",
        "inventory": "We have a classic **overstock situation**: 120 units against 30-unit weekly demand equals 28 days of supply. This ties up significant working capital and warehouse space. My recommendation is to reduce price to accelerate sell-through — target clearing to **45 units** within 30 days. No reorder needed; flag the next scheduled PO for cancellation.",
        "finance": "I object to any discount deeper than -3%. Yes, we have overstock, but our margin at $599 is a healthy **42%**. Dropping to $579 reduces margin to ~39% — tolerable. But going further would be destroying value unnecessarily. The carrying cost of overstock for 30 days is roughly $180 in storage versus the margin we would sacrifice on a deeper cut. Hold the line at -3%.",
        "risk": "**NO ESCALATION** needed. Price decrease of -3% is well within the auto-approval band. No reorder is being triggered. However, I flag a **medium monitoring alert**: if the competitor drops further below $560, we may need to revisit within 7 days. Set a price monitoring trigger at that level.",
        "narrative": "The agents had a useful tension: Pricing wants to clear stock, Finance wants to protect margin. I am resolving this in Finance's favour — a -3% price match to $581 is sufficient stimulus without sacrificing margin beyond the acceptable threshold. The Inventory Agent's recommendation to cancel the next PO is approved. I am also setting a competitor monitoring trigger at $560. Risk Agent confirms auto-approval is appropriate.",
        "decision": {"price_action":"-3% → $581","reorder_qty":"No reorder — cancel next PO","escalate":"No"},
    },
    "SKU-003": {
        "pricing": "Market conditions are stable — competitor is holding at $109 and demand forecast of 40 units against 45 in stock means healthy 1.1-week coverage. I recommend **holding price at $109**. There is no demand signal or competitive pressure that justifies a change. Any increase risks losing price-sensitive buyers to the identical competitor price.",
        "inventory": "Stock situation is healthy: 45 units covers 7.9 days of demand and our lead time is only 5 days — giving us a comfortable 2.9-day buffer. I recommend a **routine reorder of 40 units** to maintain 2-week coverage. This is not urgent; standard purchase order scheduling is appropriate.",
        "finance": "Margin at 35% is acceptable. With stable pricing and no competitive pressure, there is no financial action needed this cycle. The routine reorder of 40 units maintains our unit economics. I flag that 35% is at the low end of our portfolio margin profile — worth noting for the next supplier contract renegotiation.",
        "risk": "**NO ESCALATION** needed. All signals are green: price is stable, stock is adequate, agents are unanimous, and the routine reorder of ~$1,800 stays well below the $5,000 threshold. Standard operating cycle — system should proceed automatically and re-check in 15 minutes.",
        "narrative": "This is a textbook balanced scenario — all four agents reached consensus with no conflicts to resolve. Price holds at $109 with no competitive justification to move. A routine reorder of 40 units maintains 2-week coverage without triggering manual approval. The Finance Agent's margin note is logged for the next supplier review but requires no immediate action. This is exactly what an automated system should handle: routine decisions executed without human intervention, freeing buyers to focus on the difficult cases.",
        "decision": {"price_action":"Hold at $109","reorder_qty":"40 units (routine)","escalate":"No"},
    },
}

CAPABILITIES = [
    {"name":"CompetitorPriceFetcher","description":"Fetches real-time competitor prices for matched SKUs","input":{"sku_id":"string","platforms":"list[string]"},"output":{"competitor_price":"float","delta_pct":"float","source":"string"},"constraint":"Rate limit: 100 req/hr · Auth: API key · Cost: $0.002/call"},
    {"name":"DemandForecaster","description":"Predicts 7/14/30-day demand using sales history and seasonality","input":{"sku_id":"string","horizon_days":"int","history_window":"int"},"output":{"forecast_units":"int","confidence":"float","trend":"string"},"constraint":"Min 30 days history · Cost: $0.01/call · SLA: <2s"},
    {"name":"InventoryMonitor","description":"Tracks real-time stock levels and days-of-supply across warehouses","input":{"sku_id":"string","warehouse_ids":"list[string]"},"output":{"total_stock":"int","days_of_supply":"float","warehouses":"dict"},"constraint":"Sync every 15 min · Auth: OAuth2 · No rate limit"},
    {"name":"PricingEngine","description":"Calculates optimal price within business rules: margin floor, competitor band, elasticity","input":{"sku_id":"string","competitor_price":"float","demand_signal":"string","margin_floor":"float"},"output":{"recommended_price":"float","change_pct":"float","rationale":"string"},"constraint":"Max ±20% per cycle · Must stay above margin floor · Audit logged"},
    {"name":"PurchaseOrderGenerator","description":"Creates and submits POs to supplier systems when reorder is triggered","input":{"sku_id":"string","qty":"int","supplier_id":"string","urgency":"string"},"output":{"po_number":"string","estimated_arrival":"string","total_cost":"float"},"constraint":"Auto-approve ≤$5,000 · Human approval >$5,000 · EDI required"},
    {"name":"EscalationManager","description":"Routes decisions exceeding thresholds to human buyers with full context","input":{"sku_id":"string","reason":"string","agent_recommendations":"dict"},"output":{"ticket_id":"string","assigned_to":"string","channel":"string"},"constraint":"SLA: 5 min · Slack + Email · Always logged"},
]

AGENTS = [
    {"key":"pricing",  "label":"Pricing Agent",  "goal":"Goal: maximize revenue",          "css":"pricing-agent",  "icon":"🔵"},
    {"key":"inventory","label":"Inventory Agent", "goal":"Goal: prevent stockout/overstock", "css":"inventory-agent","icon":"🟢"},
    {"key":"finance",  "label":"Finance Agent",   "goal":"Goal: protect gross margin",       "css":"finance-agent",  "icon":"🔴"},
    {"key":"risk",     "label":"Risk Agent",      "goal":"Goal: flag escalation needs",      "css":"risk-agent",     "icon":"🟣"},
]

def sku_snapshot(sku):
    dos = round(sku["stock"] / max(sku["demand_7d"]/7, 0.1), 1)
    return pd.DataFrame({
        "Field":["Stock","Demand (7d)","Days of supply","Lead time","Price","Competitor","Margin"],
        "Value":[f"{sku['stock']} units",f"{sku['demand_7d']} units",f"{dos} days",
                 f"{sku['reorder_lead_days']} days",f"${sku['price']}",
                 f"${sku['competitor_price']} ({sku['competitor_change']:+d}%)",f"{sku['margin']}%"],
    })

# ── UI ────────────────────────────────────────────────────────
st.markdown("## 🦞 OpenClaw — Multi-Agent Pricing & Inventory System")
st.markdown("**Project 2 · E-Commerce Operations** · VNU-UET · Modern Topics in Digital Business")
st.divider()

tab1, tab2, tab3 = st.tabs(["🤖 Agent Demo", "📋 Capability Registry", "🔁 Reasoning Loop"])

with tab1:
    col_cfg, col_main = st.columns([1, 2])

    with col_cfg:
        st.markdown("### ⚙️ Mode")
        mode = st.radio("mode", ["🎬 Simulation (no API key)", "🔑 Live Gemini API"], label_visibility="collapsed")
        live_mode = mode.startswith("🔑")

        api_key = ""
        if live_mode:
            api_key = st.text_input("Gemini API Key", type="password", placeholder="From aistudio.google.com — free")
            st.markdown("[Get free key →](https://aistudio.google.com/app/apikey)")
        else:
            st.success("No API key needed. Responses are pre-built and realistic.")

        st.markdown("### 📦 SKU Scenario")
        sku_choice = st.radio("sku", list(SKUS.keys()), label_visibility="collapsed")
        sku = SKUS[sku_choice]

        st.dataframe(sku_snapshot(sku), hide_index=True, use_container_width=True)

        can_run = (not live_mode) or (live_mode and bool(api_key))
        run_btn = st.button("▶ Run Agent Council", type="primary", use_container_width=True, disabled=not can_run)

    with col_main:
        st.markdown("### 🧠 Agent Council")

        if st.session_state.get("last_sku") != sku_choice:
            st.session_state["results"] = {}
            st.session_state["orch"] = {}
            st.session_state["last_sku"] = sku_choice

        if run_btn:
            st.session_state["results"] = {}
            st.session_state["orch"] = {}
            prog = st.progress(0, text="Initializing agent council...")

            if not live_mode:
                sim = SIMULATION[sku["id"]]
                for i, agent in enumerate(AGENTS):
                    prog.progress((i+1)*18, text=f"{agent['label']} reasoning...")
                    time.sleep(0.7)
                    st.session_state["results"][agent["key"]] = sim[agent["key"]]
                prog.progress(90, text="Orchestrator synthesizing final decision...")
                time.sleep(0.9)
                st.session_state["orch"] = {"narrative": sim["narrative"], "decision": sim["decision"]}
            else:
                try:
                    from google import genai
                    from google.genai import types
                    ctx = f"SKU:{sku['id']} ({sku['name']}) | Stock:{sku['stock']} | Demand 7d:{sku['demand_7d']} | Days supply:{round(sku['stock']/max(sku['demand_7d']/7,0.1),1)} | Lead:{sku['reorder_lead_days']}d | Price:${sku['price']} | Competitor:${sku['competitor_price']}({sku['competitor_change']:+d}%) | Margin:{sku['margin']}%"
                    systems = {
                        "pricing":   "You are the Pricing Agent. Goal: maximize revenue. Give a specific % price recommendation. 2-3 sentences.",
                        "inventory": "You are the Inventory Agent. Goal: prevent stockout/overstock. Give a specific reorder qty recommendation. 2-3 sentences.",
                        "finance":   "You are the Finance Agent. Goal: protect gross margin. Assess financial risk, cite the margin %. 2-3 sentences.",
                        "risk":      "You are the Risk Agent. State ESCALATE or NO ESCALATION. Escalate if price change >20% or reorder >$5000. 2 sentences.",
                    }
                    client = genai.Client(api_key=api_key)
                    for i, agent in enumerate(AGENTS):
                        prog.progress((i+1)*18, text=f"{agent['label']} reasoning...")
                        r = client.models.generate_content(
                            model="gemini-2.0-flash",
                            contents=f"Analyze this SKU:\n{ctx}",
                            config=types.GenerateContentConfig(system_instruction=systems[agent["key"]]),
                        )
                        st.session_state["results"][agent["key"]] = r.text.strip()
                        time.sleep(0.4)
                    prog.progress(90, text="Orchestrator deciding...")
                    outputs = "\n".join(f"{AGENTS[i]['label']}: {st.session_state['results'][AGENTS[i]['key']]}" for i in range(4))
                    orch_r = client.models.generate_content(
                        model="gemini-2.0-flash",
                        contents=f"SKU:\n{ctx}\n\nAgents:\n{outputs}",
                        config=types.GenerateContentConfig(system_instruction='You are the Orchestrator. Synthesize 4 agents into ONE decision. 3-4 sentences then output EXACTLY: DECISION_JSON:{"price_action":"...","reorder_qty":"...","escalate":"Yes/No"}'),
                    )
                    orch_text = orch_r.text.strip()
                    match = re.search(r'DECISION_JSON:(\{.*?\})', orch_text)
                    st.session_state["orch"] = {
                        "narrative": orch_text[:orch_text.find("DECISION_JSON:")].strip() if match else orch_text,
                        "decision": json.loads(match.group(1)) if match else {},
                    }
                except Exception as e:
                    st.error(f"Gemini API error: {e}")

            prog.progress(100, text="Done!")
            time.sleep(0.3)
            prog.empty()

        results = st.session_state.get("results", {})
        if results:
            ca, cb = st.columns(2)
            cols = [ca, cb, ca, cb]
            for i, agent in enumerate(AGENTS):
                with cols[i]:
                    st.markdown(f'<div class="agent-box {agent["css"]}"><div class="agent-title">{agent["icon"]} {agent["label"]}</div><div class="agent-goal">{agent["goal"]}</div><div class="agent-text">{results.get(agent["key"],"")}</div></div>', unsafe_allow_html=True)

        orch = st.session_state.get("orch", {})
        if orch:
            st.markdown("---")
            st.markdown("### ⚫ Orchestrator — Final Decision")
            st.markdown(f'<div class="agent-box orchestrator"><div class="agent-title">⚫ Orchestrator Agent</div><div class="agent-goal">Synthesizes all agents → optimal business decision</div><div class="agent-text">{orch.get("narrative","")}</div></div>', unsafe_allow_html=True)
            dec = orch.get("decision", {})
            if dec:
                st.markdown("#### ✅ Actions Executed")
                c1, c2, c3 = st.columns(3)
                esc = dec.get("escalate","No")
                ec, eb = ("#B71C1C","#FFEBEE") if esc=="Yes" else ("#1B5E20","#E8F5E9")
                with c1:
                    st.markdown(f'<div class="action-card" style="background:#E3F2FD"><div class="metric-val" style="color:#1565C0">{dec.get("price_action","—")}</div><div class="metric-lbl">Price Decision</div></div>', unsafe_allow_html=True)
                with c2:
                    st.markdown(f'<div class="action-card" style="background:#FFF3E0"><div class="metric-val" style="color:#E65100">{dec.get("reorder_qty","—")}</div><div class="metric-lbl">Reorder / PO Action</div></div>', unsafe_allow_html=True)
                with c3:
                    st.markdown(f'<div class="action-card" style="background:{eb}"><div class="metric-val" style="color:{ec}">{"⚠️ " if esc=="Yes" else "✅ "}{esc}</div><div class="metric-lbl">Human Escalation</div></div>', unsafe_allow_html=True)
        elif not results:
            st.info("👈 Select a SKU scenario then click **▶ Run Agent Council**")

with tab2:
    st.markdown("### 📋 Capability Registry")
    st.caption("6 capabilities with formal input/output schemas and constraints — OpenClaw standard")
    st.divider()
    for cap in CAPABILITIES:
        with st.expander(f"**{cap['name']}** — {cap['description']}"):
            c1, c2 = st.columns(2)
            with c1:
                st.markdown("**Input Schema**")
                st.json(cap["input"])
            with c2:
                st.markdown("**Output Schema**")
                st.json(cap["output"])
            st.markdown(f"**Constraints:** `{cap['constraint']}`")

with tab3:
    st.markdown("### 🔁 Agent Reasoning Loop")
    st.caption("Narrate each step during your demo — thầy hỏi là trả lời được ngay")
    st.divider()
    for num, title, desc in [
        ("1","Scan","CompetitorPriceFetcher + InventoryMonitor + DemandForecaster run in parallel"),
        ("2","Detect","System classifies scenario: stockout / overstock / price war / balanced"),
        ("3","Decompose","Orchestrator breaks problem into sub-goals, dispatches to 4 specialist agents"),
        ("4","Debate","4 agents reason independently — each with a different goal and incentive"),
        ("5","Resolve","Orchestrator synthesizes all 4 recommendations, resolves trade-offs"),
        ("6","Execute","PricingEngine updates price · PurchaseOrderGenerator creates PO · EscalationManager alerts"),
        ("7","Adapt","System re-runs every 15 min and adapts based on new data"),
    ]:
        st.markdown(f'<div style="display:flex;align-items:flex-start;gap:14px;margin-bottom:14px"><div style="background:#1976D2;color:white;border-radius:50%;width:32px;height:32px;display:flex;align-items:center;justify-content:center;font-weight:700;font-size:13px;flex-shrink:0">{num}</div><div><div style="font-weight:600;font-size:15px">{title}</div><div style="font-size:13px;color:#555;margin-top:2px">{desc}</div></div></div>', unsafe_allow_html=True)

    st.divider()
    st.markdown("### 🔀 Parallel vs Sequential Execution")
    st.markdown("""
| Phase | Type | Capabilities |
|---|---|---|
| Data fetch | **Parallel** | CompetitorPriceFetcher, InventoryMonitor, DemandForecaster |
| Agent debate | **Parallel** | Pricing, Inventory, Finance, Risk |
| Orchestration | **Sequential** | Waits for all 4 agents |
| Execution | **Parallel** | PricingEngine + PurchaseOrderGenerator |
| Escalation | **Conditional** | EscalationManager — only if threshold breached |
""")
    st.divider()
    st.markdown("### ⚠️ Failure Handling")
    st.markdown("""
| Trigger | Response |
|---|---|
| Competitor data unavailable | Use cached price, flag confidence = LOW |
| Agent returns no output | Orchestrator skips, notes missing input |
| Price change > 20% | Auto-escalate regardless of other signals |
| PO value > $5,000 | Block execution, create approval ticket |
| Agent conflict (raise vs cut) | Orchestrator priority: margin > revenue > market share |
""")
