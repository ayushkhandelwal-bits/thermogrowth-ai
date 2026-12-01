"""Global sidebar filters (rendered once in app.py so they persist across pages)."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from src import analytics as an
from src.reference_data import VERTICALS


def render(model: dict) -> an.Filters:
    o = model["orders"]
    dmin, dmax = o.order_date.min().date(), o.order_date.max().date()
    with st.sidebar.expander("Global filters", expanded=False):
        if st.button("Reset filters", width="stretch", key="f_reset"):
            for k in list(st.session_state):
                if k.startswith("f_") and k != "f_reset":
                    del st.session_state[k]
        rng = st.date_input("Date range", value=(dmin, dmax), min_value=dmin, max_value=dmax, key="f_dates", format="DD/MM/YYYY")
        verts = st.multiselect("Product vertical", VERTICALS, key="f_vert")
        cat_opts = sorted(model["products"][model["products"].vertical.isin(verts or VERTICALS)].category.unique())
        cats = st.multiselect("Product category", cat_opts, key="f_cat")
        inds = st.multiselect("Industry", sorted(model["industries"].industry_name), key="f_ind")
        regs = st.multiselect("Geography (region)", sorted(model["customers"].region.unique()), key="f_reg")
        chans = st.multiselect("Marketing channel", sorted(model["campaigns"].source_channel.unique()) + [an.NO_CAMPAIGN], key="f_ch")
        ctypes = st.multiselect("Customer type", sorted(model["customers"].customer_type.unique()), key="f_ct")
        bts = st.multiselect("Project/OEM vs MRO", ["Project/OEM", "MRO"], key="f_bt")
        scs = st.multiselect("Direct vs distributor", ["Direct", "Distributor"], key="f_sc")
    if isinstance(rng, (list, tuple)) and len(rng) == 2:
        d0, d1 = pd.Timestamp(rng[0]), pd.Timestamp(rng[1])
    else:
        d0, d1 = pd.Timestamp(dmin), pd.Timestamp(dmax)
    f = an.Filters(date_from=d0, date_to=d1, verticals=verts, categories=cats, industries=inds, regions=regs, channels=chans,
                   customer_types=ctypes, business_types=bts, sales_channels=scs)
    st.session_state["filters"] = f
    n_active = sum(bool(x) for x in [verts, cats, inds, regs, chans, ctypes, bts, scs]) + int((d0.date(), d1.date()) != (dmin, dmax))
    st.sidebar.caption(f"{n_active} filter(s) active" if n_active else "No filters active – full dataset")
    return f
