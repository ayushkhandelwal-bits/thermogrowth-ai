"""Turn an insight into an owned action (persisted in the `actions` table)."""
from __future__ import annotations

from datetime import date, timedelta

import numpy as np
import streamlit as st

from components import state
from database import db_manager as db
from src import revops


def _create(ins: dict, source: str):
    snap = state.snapshot()
    mk = ins.get("metric_key")
    base = snap.get(mk) if mk else None
    aid = revops.create_action(
        db.get_engine(), source=source, title=ins["title"], problem=ins["observation"], evidence=ins["observation"],
        root_cause=ins.get("diagnosis", ""), intervention=ins.get("decision", ""), responsible_function=ins.get("function", "RevOps"),
        owner=ins.get("owner", ""), priority=ins.get("priority", "High"), deadline=str(date.today() + timedelta(days=30)),
        expected_impact=ins.get("outcome", ""), metric_key=mk,
        baseline_value=None if base is None or (isinstance(base, float) and np.isnan(base)) else float(base),
        customer_facing=int(ins.get("customer_facing", 0)))
    db.bump_version()
    st.session_state["_action_toast"] = f"Action #{aid} created – see Action Centre."


def insight_card(ins: dict, source: str, key: str):
    with st.container(border=True):
        st.markdown(f"**{ins['title']}**")
        c = st.columns(6)
        for col, (lbl, v) in zip(c, [("Observation", ins["observation"]), ("Diagnosis", ins.get("diagnosis", "")),
                                     ("Recommended decision", ins.get("decision", "")), ("Action owner", ins.get("owner", "")),
                                     ("Expected outcome", ins.get("outcome", "")), ("Measurement", ins.get("measurement", ""))]):
            col.markdown(f"<div class='tg-small'><b style='color:#0F766E'>{lbl}</b><br>{v}</div>", unsafe_allow_html=True)
        lab = "➕ Create action" + (" (needs approval – customer-facing)" if ins.get("customer_facing") else "")
        st.button(lab, key=key, on_click=_create, args=(ins, source))


def show_toast():
    msg = st.session_state.pop("_action_toast", None)
    if msg:
        st.toast(msg, icon="✅")
