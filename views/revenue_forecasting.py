"""View: revenue forecasting (sections: Financial analytics, Revenue forecast, Pipeline & MRO forecasts).

Generated from the original page; render(slots) places each named section into the container given in `slots`.
"""
import numpy as np
import pandas as pd
import streamlit as st
from components import charts as ch
from components import state, ui
from components.ui import inr, num, pct
from src import analytics as an
from src import forecasting as fc

SECTIONS = ['Financial analytics', 'Revenue forecast', 'Pipeline & MRO forecasts']


def render(slots: dict | None = None):
    slots = slots or {}
    m = state.model()
    f = state.filters()
    fd = an.filtered(m, f)
    o = fd["orders"]
    if o.empty:
        ui.empty_state()
        return
    k = an.kpis(fd, m, f)
    as_of = m["orders"].order_date.max()
    if 'Financial analytics' in slots:
        with slots['Financial analytics']:
            ui.tags("Simulated")
            n_cust = o[o.booked == 1].customer_id.nunique()
            months = max((f.date_to - f.date_from).days / 30.44, 1)
            # LTV: average annual gross profit per buying customer × expected lifetime (from observed annual churn), only with ≥12 months
            lt_note = ""
            if months >= 12:
                last = m["orders"][m["orders"].booked == 1].groupby("customer_id").order_date.max()
                churn = ((as_of - last).dt.days > 365).mean()
                churn = max(churn, 0.05)
                gp_per_cust_year = k["Gross profit"] / max(n_cust, 1) / (months / 12)
                ltv = gp_per_cust_year / churn
                lt_note = f"LTV = annual GP per customer ({inr(gp_per_cust_year)}) ÷ annual churn ({churn:.0%}); gross-profit basis, undiscounted."
            else:
                ltv = np.nan
                lt_note = "LTV not shown: needs ≥12 months of history in the selected period."
            cac = k["CAC"]
            payback = an.safe_div(cac, (k["Gross profit"] / max(n_cust, 1)) / months) if n_cust else np.nan
            ui.kpi_row([
                ("Revenue", inr(k["Total revenue"])), ("Gross profit", inr(k["Gross profit"])), ("Gross margin", pct(k["Gross margin"])),
                ("Average order value", inr(k["Average order value"])), ("Revenue per customer", inr(an.safe_div(k["Total revenue"], n_cust))),
                ("Marketing expenditure", inr(k["Marketing expenditure"])), ("CAC", inr(cac), an.KPI_DEFINITIONS["CAC"][0] + f" New customers: {k['New customers']}"),
                ("LTV (est.)", inr(ltv), lt_note), ("LTV : CAC", f"{an.safe_div(ltv, cac):.1f}×" if not np.isnan(an.safe_div(ltv, cac)) else "—"),
                ("Marketing payback", f"{payback:.1f} months" if payback == payback else "—", "CAC ÷ monthly gross profit per customer"),
            ])
            st.caption(lt_note + " CAC uses total marketing spend over new customers acquired (first order in period) – an upper bound, since spend also serves existing accounts.")
            c1, c2, c3 = st.columns(3)
            for col, dim, title in [(c1, "vertical", "Revenue & GP by vertical"), (c2, "industry_name", "Revenue & GP by industry"), (c3, "region", "Revenue & GP by geography")]:
                d = o.groupby(dim).agg(revenue=("revenue", "sum"), gross_profit=("gross_profit", "sum")).reset_index()
                d["gross_margin_pct"] = d.gross_profit / d.revenue.replace(0, np.nan) * 100
                with col:
                    ui.chart(ch.grouped_bar(d.sort_values("revenue"), dim, ["revenue", "gross_profit"], title, None, "₹", names=["Revenue", "Gross profit"], height=420),
                             d.round(1), f"fa_{dim}")
            bt = o.groupby("business_type").agg(revenue=("revenue", "sum"), gp=("gross_profit", "sum")).reset_index()
            vals = [o.order_value.sum(), -(o.order_value.sum() - o.revenue.sum()), -o.cost.sum(), k["Gross profit"]]
            ui.chart(ch.waterfall(["Booked order value", "Not yet recognised / cancelled", "Cost of goods (simulated)", "Gross profit"], vals,
                                  "From booked orders to gross profit"), pd.DataFrame({"step": ["Booked", "Unrecognised", "COGS", "GP"], "value": vals}), "fa_wf")
            oa = fd["opps_all_dates"]
            open_proj = oa[(oa.outcome == "Open") & (oa.business_type == "Project/OEM")].opportunity_value.sum()
            btr = bt.set_index("business_type").revenue
            st.markdown(f"Project/OEM revenue {inr(btr.get('Project/OEM', 0))} · MRO revenue {inr(btr.get('MRO', 0))} · "
                        f"Open project pipeline {inr(open_proj)}")
    if 'Revenue forecast' in slots:
        with slots['Revenue forecast']:
            ui.tags("Historical actuals", "Model predictions")
            full = an.apply(m["orders"], f, None)  # dimension filters, full time span for modelling
            series = fc.monthly_series(full, "revenue", end=as_of)
            # drop the trailing partial month if it ends before the last day of the month
            if as_of != as_of + pd.offsets.MonthEnd(0):
                series = series.iloc[:-1]
            if len(series) < 9:
                ui.empty_state("At least 9 months of history are needed for model comparison.")
            else:
                c1, c2 = st.columns(2)
                holdout = c1.slider("Chronological hold-out (months)", 3, 6, 4, key="fc_ho")
                horizon = c2.slider("Forecast horizon (months)", 3, 12, 6, key="fc_h")
                bt, preds = fc.backtest(series, holdout)
                st.markdown("**Model comparison on the hold-out** (trained on earlier months only)")
                st.dataframe(bt.round(1), hide_index=True, width="stretch",
                             column_config={"MAE": st.column_config.NumberColumn(format="₹%.0f"), "RMSE": st.column_config.NumberColumn(format="₹%.0f"),
                                            "coverage_95pct_interval": st.column_config.NumberColumn("Interval coverage", format="%.2f")})
                st.caption("MAPE excludes months with zero actual revenue; sMAPE is bounded and handles zeros. With ~18 monthly points, error estimates are themselves uncertain.")
                best = bt.dropna(subset=["RMSE"]).iloc[0].model
                sel = st.selectbox("Forecast model", list(fc.MODELS), index=list(fc.MODELS).index(best), key="fc_model")
                fut = fc.forecast(series, sel, horizon)
                ui.chart(ch.actual_vs_forecast(series, fut, f"Monthly revenue – actual vs {sel} forecast ({horizon} months)", preds.get(sel)),
                         fut.reset_index().rename(columns={"index": "month"}).round(0), "fc_main")
                ui.kpi_row([("Forecast total", inr(fut.forecast.sum())), ("95% interval (sum of bounds)", f"{inr(fut.lo.sum())} – {inr(fut.hi.sum())}"),
                            ("Hold-out RMSE", inr(bt.set_index("model").RMSE.get(sel))), ("Horizon", f"{horizon} months")], cols=4)
                st.caption(f"Best model on this hold-out: {best}. Forecasts are statistical projections of simulated data – not targets or guidance.")
    if 'Pipeline & MRO forecasts' in slots:
        with slots['Pipeline & MRO forecasts']:
            ui.tags("Model predictions")
            st.warning("These three forecasts measure different things and **must not be added**: the revenue forecast already contains future project and "
                       "MRO orders. Pipeline and MRO views explain *where* that revenue may come from.")
            hw = fc.historical_win_rate_by_stage(m["opportunities"])
            probs = None
            try:
                probs = state.scored().set_index("lead_id").conversion_probability
            except Exception:
                pass
            pf = fc.pipeline_forecast(fd["opps_all_dates"], hw, probs, as_of)
            pred = state.mro_pred()
            pred = pred[pred.expected_next <= as_of + pd.DateOffset(months=6)]
            pred = pred.assign(month=pred.expected_next.clip(lower=as_of).dt.to_period("M").dt.to_timestamp())
            mro_m = pred[pred.status != "Lapsed / possible churn"].groupby("month").expected_value.sum()
            c1, c2 = st.columns(2)
            with c1:
                if pf.empty:
                    ui.empty_state("No open pipeline.")
                else:
                    d = pf.reset_index()
                    ui.chart(ch.grouped_bar(d, "close_month", list(pf.columns), "Opportunity pipeline forecast (open opportunities)", "Expected close month", "₹"), d.round(0), "fc_pipe")
            with c2:
                d = mro_m.reset_index()
                ui.chart(ch.bar(d, "month", "expected_value", "MRO repeat-purchase forecast (next 6 months, excl. lapsed)", "Expected reorder month", "₹ (value × confidence)"),
                         d.round(0), "fc_mro")
            st.caption("MRO forecast: Σ average cycle value × confidence for customer-product pairs expected to reorder; pipeline forecast: open opportunity value × probability basis.")
