"""View: ai copilot (sections: single section).

Generated from the original page; render(slots) places each named section into the container given in `slots`.
"""
import pandas as pd
import streamlit as st
import config
from components import charts as ch
from components import state, ui
from src import ai_engine as ai
from src import analytics as an

SECTIONS = []


def render(slots: dict | None = None):
    slots = slots or {}
    m = state.model()
    f = state.filters()
    fd = an.filtered(m, f)
    has_key = bool(config.openai_api_key())
    c1, c2 = st.columns([3, 1])
    with c1:
        if has_key:
            st.success(f"LLM mode available ({config.openai_model()}). The LLM classifies intent and narrates computed results; it never queries data or invents figures.")
        else:
            st.info("No OPENAI_API_KEY configured – using the deterministic insight engine (fully functional). Set the key in `.env` or Streamlit secrets to enable LLM narration.")
    use_llm = c2.toggle("Use LLM narration", value=has_key, disabled=not has_key, key="cp_llm")
    with st.expander("How the Copilot works"):
        st.markdown("**Question → intent detection → approved analytical function → result retrieval → interpretation → recommendation.**  \n"
                    "Intents map to vetted functions over the current filtered dataset (no free-form SQL, no writes). Each answer returns: direct answer, "
                    "supporting figures, comparison, interpretation, recommended action, data source & period and limitations.")
        st.dataframe(pd.DataFrame(list(ai.INTENT_DESCRIPTIONS.items()), columns=["intent", "what it answers"]), hide_index=True, width="stretch")
    examples = ["Which product category is generating the highest revenue?", "Which industry has the highest qualified enquiry conversion?",
                "Why are quotation conversions declining?", "Which campaigns should receive more budget?", "Which customers may be ready for repeat purchases?",
                "Which sales opportunities are overdue?", "Which region offers the strongest opportunity?", "What happens if marketing expenditure increases by 20%?",
                "What is the expected impact of improving quotation conversion?", "Which MRO customers should be prioritised?"]
    st.markdown("**Try an example**")
    cols = st.columns(5)
    for i, e in enumerate(examples):
        if cols[i % 5].button(e, key=f"cp_ex_{i}", width="stretch"):
            st.session_state["cp_pending"] = e
    if "cp_history" not in st.session_state:
        st.session_state["cp_history"] = []
    q = st.chat_input("Ask about revenue, channels, leads, pipeline, MRO or scenarios…")
    q = q or st.session_state.pop("cp_pending", None)
    ctx = ai.CopilotContext(model=m, fd=fd, filters=f, base=state.baseline(), mro_pred=state.mro_pred, xsell_count=len(state.xsell()))
    def _render_answer(question, ans, intent, narrative):
        with st.chat_message("user"):
            st.write(question)
        with st.chat_message("assistant"):
            if ans is None and intent != "none":
                st.markdown(f"The question maps to `{intent}`, but the current filter selection has too little data to answer it. "
                            "Widen the filters in the sidebar and ask again.")
                return
            if ans is None:
                st.markdown("I couldn't map that question to an approved analysis. Try one of the examples, or ask about revenue, industries, "
                            "quotations, campaigns, repeat purchases, overdue opportunities, regions, lost reasons or what-if scenarios.")
                return
            st.caption(f"Intent: `{intent}`")
            if narrative:
                st.markdown(narrative)
                st.divider()
            st.markdown(f"**1. Direct answer** – {ans.direct_answer}")
            st.markdown("**2. Supporting figures**")
            st.dataframe(ans.figures, hide_index=True, width="stretch")
            if ans.chart:
                cdf = ans.chart["df"]
                st.plotly_chart(ch.bar(cdf, ans.chart["x"], ans.chart["y"], "", None, ans.chart["y"].replace("_", " "), height=300), width="stretch",
                                key=f"cp_chart_{id(ans)}")
            st.markdown(f"**3. Comparison** – {ans.comparison or '—'}")
            st.markdown(f"**4. Business interpretation** – {ans.interpretation}")
            st.markdown(f"**5. Recommended action** – {ans.action}")
            st.markdown(f"**6. Data source & date range** – {ans.source}")
            st.markdown(f"**7. Limitations** – {ans.limitations or 'Simulated demo data.'} Simulated data – not actual Tempsens performance.")
    if q:
        with st.spinner("Analysing…"):
            ans, intent, narrative = ai.ask(q, ctx, use_llm=use_llm)
        st.session_state["cp_history"].append((q, ans, intent, narrative))
        from database import db_manager as _db
        from src import revops as _rv

        _rv.audit(_db.get_engine(), "AI Copilot", f"question answered (intent={intent})",
                  f"Q: {q} | LLM narration: {'yes' if narrative else 'no'}", "generative" if narrative else "rule-based")
    for item in st.session_state["cp_history"][-6:]:
        _render_answer(*item)
    if st.session_state["cp_history"]:
        if st.button("Clear conversation", key="cp_clear"):
            st.session_state["cp_history"] = []
            st.rerun()
