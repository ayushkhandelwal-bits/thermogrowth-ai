"""Synthetic commercial data generator for ThermoGrowth AI.

Generates an internally consistent, rule-based simulation of an industrial B2B
revenue engine (marketing → leads → opportunities → quotations → orders →
repeat purchases). ALL OUTPUT IS SIMULATED and must never be presented as
actual Tempsens performance.

The same seed + config always reproduces the same dataset.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field

import numpy as np
import pandas as pd

from src import reference_data as ref

# --------------------------------------------------------------------------------------
# Configuration & simulation assumptions (documented on the Assumptions page)
# --------------------------------------------------------------------------------------


@dataclass
class GenConfig:
    seed: int = 42
    n_customers: int = 500
    n_leads: int = 1000
    n_campaigns: int = 40
    n_distributors: int = 25
    n_sales_reps: int = 15
    n_sessions: int = 500
    n_interactions: int = 1500
    months: int = 18
    end_date: str = "2026-11-30"
    existing_customer_share: float = 0.55
    mro_intensity: float = 1.0          # scales repeat-order frequency
    qualification_bias: float = 0.0     # shifts lead qualification log-odds
    win_bias: float = 0.0               # shifts opportunity win log-odds

    def to_dict(self):
        return asdict(self)


# Category-level simulation parameters (SIMULATED ASSUMPTIONS, not Tempsens pricing)
# asp = median MRO order-line value (₹), margin = simulated gross margin,
# reorder = median replenishment interval (days), mro = propensity for MRO demand
CATEGORY_PARAMS = {
    "Thermocouples":                 dict(asp=90_000, margin=0.38, reorder=95, mro=0.85),
    "RTDs":                          dict(asp=80_000, margin=0.36, reorder=130, mro=0.75),
    "Thermowells":                   dict(asp=70_000, margin=0.33, reorder=160, mro=0.65),
    "Infrared Pyrometers":           dict(asp=250_000, margin=0.42, reorder=330, mro=0.35),
    "Thermal Imaging":               dict(asp=600_000, margin=0.45, reorder=420, mro=0.20),
    "Furnace Cameras":               dict(asp=900_000, margin=0.44, reorder=450, mro=0.15),
    "Temperature Gauges":            dict(asp=40_000, margin=0.30, reorder=120, mro=0.70),
    "Calibration Equipment":         dict(asp=500_000, margin=0.40, reorder=365, mro=0.30),
    "Fibre Optic & Specialty Sensors": dict(asp=400_000, margin=0.46, reorder=300, mro=0.25),
    "Temperature Transmitters":      dict(asp=60_000, margin=0.34, reorder=150, mro=0.60),
    "Immersion & Process Heaters":   dict(asp=300_000, margin=0.31, reorder=210, mro=0.45),
    "Component Heaters":             dict(asp=60_000, margin=0.33, reorder=75, mro=0.85),
    "Furnaces & Ovens":              dict(asp=1_200_000, margin=0.28, reorder=540, mro=0.10),
    "Heating Cables & Mats":         dict(asp=200_000, margin=0.30, reorder=240, mro=0.40),
    "Thermocouple & Extension Cables": dict(asp=150_000, margin=0.27, reorder=110, mro=0.75),
    "Instrumentation & Control Cables": dict(asp=250_000, margin=0.22, reorder=180, mro=0.50),
    "Mineral Insulated Cables":      dict(asp=300_000, margin=0.34, reorder=200, mro=0.50),
    "Special Application Cables":    dict(asp=120_000, margin=0.30, reorder=60, mro=0.90),
    "Heat Trace Cables":             dict(asp=200_000, margin=0.29, reorder=240, mro=0.40),
    "Nickel Alloy Conductors":       dict(asp=200_000, margin=0.25, reorder=120, mro=0.70),
}
PROJECT_VALUE_MULTIPLIER = 9.0

CHANNELS = {
    #                         spend range (₹)        impressions range         CTR    quality  leads/₹L  touch type
    "Google Search":          dict(spend=(300_000, 900_000),  imp=(150_000, 600_000), ctr=0.035, q=0.0,  eff=4.0, touch="Paid search click"),
    "SEO":                    dict(spend=(100_000, 300_000),  imp=(200_000, 700_000), ctr=0.020, q=0.15, eff=7.0, touch="Organic search visit"),
    "LinkedIn":               dict(spend=(300_000, 1_000_000), imp=(200_000, 800_000), ctr=0.006, q=0.20, eff=2.5, touch="LinkedIn engagement"),
    "Industrial Exhibitions": dict(spend=(800_000, 2_500_000), imp=(4_000, 15_000),   ctr=0.10,  q=0.45, eff=1.6, touch="Exhibition booth visit"),
    "Technical Seminars":     dict(spend=(150_000, 500_000),  imp=(300, 1_200),       ctr=0.40,  q=0.55, eff=3.5, touch="Seminar attendance"),
    "Webinars":               dict(spend=(50_000, 200_000),   imp=(2_000, 8_000),     ctr=0.15,  q=0.25, eff=6.0, touch="Webinar registration"),
    "Email Campaigns":        dict(spend=(30_000, 100_000),   imp=(20_000, 80_000),   ctr=0.025, q=-0.25, eff=9.0, touch="Email click"),
    "Distributor Referrals":  dict(spend=(100_000, 300_000),  imp=(500, 2_000),       ctr=0.30,  q=0.30, eff=5.0, touch="Distributor referral"),
    "OEM Referrals":          dict(spend=(50_000, 200_000),   imp=(200, 800),         ctr=0.35,  q=0.50, eff=5.5, touch="OEM referral"),
    "Direct Sales Prospecting": dict(spend=(200_000, 600_000), imp=(500, 2_500),      ctr=0.20,  q=0.35, eff=3.0, touch="Sales prospecting call"),
    "Industry Partnerships":  dict(spend=(100_000, 400_000),  imp=(2_000, 10_000),    ctr=0.08,  q=0.25, eff=3.0, touch="Partner referral"),
}

STAGES = ["Enquiry Received", "Qualified", "Technical Discussion", "Technical Evaluation",
          "Quotation Submitted", "Negotiation", "Purchase Order Received"]
STAGE_PROB = {"Enquiry Received": 0.05, "Qualified": 0.10, "Technical Discussion": 0.20, "Technical Evaluation": 0.35,
              "Quotation Submitted": 0.50, "Negotiation": 0.70, "Purchase Order Received": 1.0, "Lost / Cancelled": 0.0}
# stage durations (min, max days) to complete each stage, by business type
STAGE_DUR = {
    "Project/OEM": {"Qualified": (3, 14), "Technical Discussion": (10, 40), "Technical Evaluation": (20, 90),
                    "Quotation Submitted": (7, 30), "Negotiation": (15, 60)},
    "MRO": {"Qualified": (1, 4), "Technical Discussion": (1, 6), "Technical Evaluation": (0, 4),
            "Quotation Submitted": (1, 7), "Negotiation": (2, 12)},
}
LOST_REASONS = ["Pricing", "Technical incompatibility", "Competitor selected", "Delayed response",
                "Customer project postponed", "Budget constraints", "Procurement decision", "Other"]
COMPETITORS = ["Competitor A (simulated)", "Competitor B (simulated)", "Competitor C (simulated)",
               "Local fabricator (simulated)", "Import supplier (simulated)"]

REGION_STATES = {
    "North": ["Delhi", "Haryana", "Punjab", "Uttar Pradesh", "Rajasthan"],
    "West": ["Maharashtra", "Gujarat", "Goa"],
    "South": ["Karnataka", "Tamil Nadu", "Telangana", "Andhra Pradesh", "Kerala"],
    "East": ["West Bengal", "Odisha", "Jharkhand", "Bihar"],
    "Central": ["Madhya Pradesh", "Chhattisgarh"],
}
INTL_COUNTRIES = ["UAE", "Saudi Arabia", "Germany", "Poland", "USA", "Indonesia", "South Korea", "Mexico",
                  "South Africa", "Egypt", "Italy", "Vietnam"]
REGION_WEIGHTS = {"West": 0.19, "North": 0.15, "South": 0.15, "East": 0.12, "Central": 0.08, "International": 0.31}

# industry weights loosely informed by the FY2026 public industry mix (S03), then simulated
INDUSTRY_WEIGHTS = {"IND01": .17, "IND02": .06, "IND03": .05, "IND04": .08, "IND05": .13, "IND06": .11, "IND07": .04,
                    "IND08": .03, "IND09": .015, "IND10": .045, "IND11": .04, "IND12": .07, "IND13": .08, "IND14": .05,
                    "IND15": .05}

_NAME_A = ["Aravali", "Bharat", "Coastal", "Deccan", "Eastern", "Ganga", "Himalaya", "Indus", "Jaywant", "Kaveri",
           "Lakshya", "Malwa", "Narmada", "Orion", "Pinnacle", "Quantum", "Rathore", "Sahyadri", "Trident", "Uday",
           "Vindhya", "Western", "Yamuna", "Zenith", "Apex", "Crest", "Delta", "Everest", "Falcon", "Granite",
           "Horizon", "Ironclad", "Keystone", "Meridian", "Northstar", "Omkar", "Prism", "Radiant", "Summit", "Vertex"]
_NAME_B = {"IND01": ["Steels", "Ispat", "Metals", "Alloys", "Forgings"], "IND02": ["Glass Works", "Glassware", "Float Glass"],
           "IND03": ["Cements", "Cement Works"], "IND04": ["Energy", "Oil & Gas", "Petroleum Services"],
           "IND05": ["Petrochem", "Refineries", "Polymers"], "IND06": ["Power", "Energy Systems", "Power Gen"],
           "IND07": ["Auto Components", "Motors", "Autotech"], "IND08": ["Pharma", "Lifesciences", "Labs"],
           "IND09": ["Aerosystems", "Aerospace"], "IND10": ["Defence Systems", "Strategic Systems"],
           "IND11": ["Renewables", "Green Energy", "Solar"], "IND12": ["Chemicals", "Chem Industries", "Specialty Chem"],
           "IND13": ["Industries", "Manufacturing", "Engineering Works"], "IND14": ["Projects", "EPC", "Infra Engineering"],
           "IND15": ["Equipment", "Furnace Builders", "Machines"]}
_SUFFIX_IN = ["Pvt Ltd", "Ltd", "Industries Ltd", "LLP"]
_SUFFIX_INTL = ["LLC", "GmbH", "Sp. z o.o.", "Inc.", "PT", "Co. Ltd", "S.A. de C.V."]
_FIRST = ["Aarav", "Meera", "Rohan", "Kavya", "Vikram", "Ananya", "Siddharth", "Priya", "Arjun", "Neha", "Karan",
          "Ishita", "Rahul", "Pooja", "Aditya", "Sneha", "Nikhil", "Ritu", "Manish", "Divya"]
_LAST = ["Mehta", "Sharma", "Iyer", "Rao", "Kulkarni", "Banerjee", "Joshi", "Nair", "Chauhan", "Patel", "Menon",
         "Verma", "Bhat", "Saxena", "Desai", "Reddy", "Kapoor", "Ghosh", "Pillai", "Agarwal"]


def _sigmoid(x):
    return 1.0 / (1.0 + np.exp(-x))


# --------------------------------------------------------------------------------------
# Generator
# --------------------------------------------------------------------------------------
class SyntheticGenerator:
    def __init__(self, cfg: GenConfig | None = None):
        self.cfg = cfg or GenConfig()
        self.rng = np.random.default_rng(self.cfg.seed)
        self.end = pd.Timestamp(self.cfg.end_date)
        self.start = (self.end - pd.DateOffset(months=self.cfg.months)) + pd.Timedelta(days=1)
        self.products = ref.products_df()
        self.industries = ref.industries_df()
        self.rel = ref.category_relevance()
        self.prod_cat = dict(zip(self.products.product_id, self.products.category))
        self.prod_vert = dict(zip(self.products.product_id, self.products.vertical))

    # ---------------- helpers ----------------
    def _date_between(self, a: pd.Timestamp, b: pd.Timestamp) -> pd.Timestamp:
        span = max((b - a).days, 0)
        return a + pd.Timedelta(days=int(self.rng.integers(0, span + 1)))

    def _relevance(self, product_id, industry_id):
        return self.rel[self.prod_cat[product_id]].get(industry_id, 0.05)

    def _pick_product_for_industry(self, industry_id, mro_bias=False):
        pids = self.products.product_id.values
        w = np.array([self._relevance(p, industry_id) ** 2 + 0.02 for p in pids])
        if mro_bias:
            w = w * np.array([CATEGORY_PARAMS[self.prod_cat[p]]["mro"] for p in pids])
        return self.rng.choice(pids, p=w / w.sum())

    # ---------------- master data ----------------
    def sales_team(self):
        regions = ["North", "West", "South", "East", "Central", "International"]
        rows = []
        for i in range(self.cfg.n_sales_reps):
            region = regions[i % len(regions)]
            spec = ref.VERTICALS[i % 3] if i % 4 else "All verticals"
            terr = ", ".join(REGION_STATES.get(region, INTL_COUNTRIES[:6]))
            rows.append(dict(salesperson_id=f"SP{i+1:03d}",
                             salesperson_name=f"{_FIRST[i % len(_FIRST)]} {_LAST[(i*7) % len(_LAST)]} (fictional)",
                             region=region, product_specialisation=spec, assigned_territory=terr,
                             active_status="Active" if i != self.cfg.n_sales_reps - 1 else "On leave",
                             capacity_leads_per_month=int(self.rng.integers(12, 25))))
        return pd.DataFrame(rows)

    def distributors(self):
        rows = []
        regions = list(REGION_WEIGHTS)
        for i in range(self.cfg.n_distributors):
            region = regions[i % len(regions)]
            geo = (self.rng.choice(REGION_STATES[region]) if region in REGION_STATES else self.rng.choice(INTL_COUNTRIES))
            cov = self.rng.choice(["Temperature Sensing Solutions", "Specialised Cable Solutions",
                                   "Temperature Sensing Solutions; Specialised Cable Solutions",
                                   "All verticals"], p=[.35, .2, .3, .15])
            rows.append(dict(distributor_id=f"D{i+1:03d}",
                             distributor_name=f"{self.rng.choice(_NAME_A)} Process Controls {i+1} (fictional)",
                             region=region, geography=str(geo), product_coverage=str(cov),
                             active_customer_count=0,
                             status=self.rng.choice(["Active", "Active", "Active", "Onboarding", "Inactive"]),
                             onboarding_date=str((self.start - pd.Timedelta(days=int(self.rng.integers(30, 2500)))).date())))
        return pd.DataFrame(rows)

    def customers(self):
        n = self.cfg.n_customers
        ind_ids = list(INDUSTRY_WEIGHTS)
        w = np.array(list(INDUSTRY_WEIGHTS.values()))
        rows, names = [], set()
        for i in range(n):
            ind = self.rng.choice(ind_ids, p=w / w.sum())
            region = self.rng.choice(list(REGION_WEIGHTS), p=list(REGION_WEIGHTS.values()))
            intl = region == "International"
            country = self.rng.choice(INTL_COUNTRIES) if intl else "India"
            state = "—" if intl else self.rng.choice(REGION_STATES[region])
            for _ in range(20):
                nm = f"{self.rng.choice(_NAME_A)} {self.rng.choice(_NAME_B[ind])} " \
                     f"{self.rng.choice(_SUFFIX_INTL if intl else _SUFFIX_IN)}"
                if nm not in names:
                    break
                nm = f"{nm} {i}"
            names.add(nm)
            if ind == "IND14":
                ctype = "EPC Contractor"
            elif ind == "IND15":
                ctype = "OEM"
            else:
                ctype = self.rng.choice(["End User", "OEM", "Trader / Reseller", "EPC Contractor"], p=[.8, .08, .07, .05])
            existing = self.rng.random() < self.cfg.existing_customer_share
            acq = self._date_between(pd.Timestamp("2012-01-01"), self.start - pd.Timedelta(days=60)) if existing else pd.NaT
            rows.append(dict(customer_id=f"C{i+1:05d}", customer_name=nm, customer_type=ctype, industry_id=ind,
                             region=region, state=state, country=country,
                             company_size_band=self.rng.choice(["Large enterprise", "Mid-market", "Small"], p=[.3, .45, .25]),
                             acquisition_date=acq, first_order_date=acq, is_existing_customer=int(existing),
                             customer_status="Active" if existing else "Prospect"))
        df = pd.DataFrame(rows)
        # latent (not persisted) behavioural traits
        self.c_engage = dict(zip(df.customer_id, self.rng.normal(0, 0.6, n)))
        self.c_mro = dict(zip(df.customer_id, self.rng.beta(2.2, 2.0, n)))
        churn = {}
        for cid, ex in zip(df.customer_id, df.is_existing_customer):
            if ex and self.rng.random() < 0.22:
                churn[cid] = self._date_between(self.start, self.end - pd.Timedelta(days=120))
        self.c_churn = churn
        return df

    # ---------------- marketing ----------------
    def campaigns(self):
        n = self.cfg.n_campaigns
        ch_names = list(CHANNELS)
        alloc = list(ch_names) * 2
        extra_w = np.array([1.0, .6, 1.2, 1.4, .8, .8, .7, .6, .5, .8, .6])
        alloc += list(self.rng.choice(ch_names, size=max(n - len(alloc), 0), p=extra_w / extra_w.sum()))
        alloc = alloc[:n]
        self.rng.shuffle(alloc)
        inds = list(INDUSTRY_WEIGHTS)
        rows = []
        exhibition_names = ["Steel & Metals Process Expo", "Glass Industry Technology Show", "Power Plant O&M Summit",
                            "Petrochemical Instrumentation Fair", "Cement Plant Technology Meet",
                            "Industrial Heating & Furnace Expo", "International Sensors Exhibition"]
        for i, ch in enumerate(alloc):
            p = CHANNELS[ch]
            ind = self.rng.choice(inds, p=np.array(list(INDUSTRY_WEIGHTS.values())) / sum(INDUSTRY_WEIGHTS.values()))
            prod = self._pick_product_for_industry(ind)
            dur = {"Industrial Exhibitions": 4, "Technical Seminars": 1, "Webinars": 1}.get(ch, int(self.rng.integers(45, 150)))
            start = self._date_between(self.start, self.end - pd.Timedelta(days=30))
            end = min(start + pd.Timedelta(days=dur), self.end)
            budget = float(self.rng.uniform(*p["spend"]))
            spend_ratio = self.rng.uniform(0.82, 1.02)
            ongoing = end >= self.end - pd.Timedelta(days=5)
            spend = budget * spend_ratio * (self.rng.uniform(0.4, 0.8) if ongoing else 1.0)
            imp = int(self.rng.uniform(*p["imp"]))
            clicks = int(imp * p["ctr"] * self.rng.uniform(0.7, 1.3))
            iname = self.industries.set_index("industry_id").industry_name[ind]
            if ch == "Industrial Exhibitions":
                cname = f"{self.rng.choice(exhibition_names)} {start.year} (simulated)"
            else:
                cname = f"{ch} – {self.prod_cat[prod]} for {iname} #{i+1}"
            rows.append(dict(campaign_id=f"CMP{i+1:03d}", campaign_name=cname, marketing_channel=ch, product_id=prod,
                             industry_id=ind, campaign_start_date=start, campaign_end_date=end, budget=round(budget, 0),
                             actual_spend=round(min(spend, budget * 1.02), 0), impressions=imp, clicks=clicks,
                             enquiries=0, qualified_leads=0,
                             campaign_status="Active" if ongoing else "Completed"))
        return pd.DataFrame(rows)

    # ---------------- leads ----------------
    def leads(self, customers, campaigns, reps):
        n = self.cfg.n_leads
        eff = np.array([CHANNELS[c]["eff"] for c in campaigns.marketing_channel])
        w = (campaigns.actual_spend.values / 1e5) ** 0.75 * eff
        counts = self.rng.multinomial(n, w / w.sum())
        cust_by_ind = customers.groupby("industry_id").customer_id.apply(list).to_dict()
        cust_all = customers.customer_id.values
        cust = customers.set_index("customer_id")
        rows = []
        lid = 1
        rep_df = reps[reps.active_status == "Active"]
        rep_cache = {}
        cust_rows = {r.customer_id: r for r in customers.itertuples(index=False)}
        for (_, cmp), k in zip(campaigns.iterrows(), counts):
            ch = cmp.marketing_channel
            tail = 60 if ch in ("Industrial Exhibitions", "Technical Seminars", "Webinars") else 20
            for _ in range(k):
                d = self._date_between(cmp.campaign_start_date, min(cmp.campaign_end_date + pd.Timedelta(days=tail), self.end))
                if self.rng.random() < 0.6 and cmp.industry_id in cust_by_ind:
                    cid = self.rng.choice(cust_by_ind[cmp.industry_id])
                else:
                    cid = self.rng.choice(cust_all)
                c = cust_rows[cid]
                existing = bool(c.is_existing_customer)
                pid = cmp.product_id if self.rng.random() < 0.5 else self._pick_product_for_industry(c.industry_id, existing)
                cat = self.prod_cat[pid]
                mro_like = existing and self.rng.random() < (0.35 + 0.5 * CATEGORY_PARAMS[cat]["mro"])
                if mro_like:
                    etype = self.rng.choice(["Replacement / MRO", "Repeat order enquiry", "Price enquiry"], p=[.6, .25, .15])
                else:
                    opts = ["New project", "Plant expansion", "OEM requirement", "Technical query", "Catalogue / price request"]
                    pw = [.3, .2, .1, .2, .2]
                    if c.customer_type == "OEM":
                        pw = [.15, .1, .45, .15, .15]
                    etype = self.rng.choice(opts, p=pw)
                btype = "MRO" if etype in ("Replacement / MRO", "Repeat order enquiry", "Price enquiry") else "Project/OEM"
                base = CATEGORY_PARAMS[cat]["asp"]
                if btype == "Project/OEM":
                    val = base * PROJECT_VALUE_MULTIPLIER * self.rng.lognormal(0, 0.75)
                else:
                    val = base * self.rng.lognormal(0.15, 0.55)
                urgency = self.rng.choice(["High", "Medium", "Low"], p=[.45, .4, .15] if btype == "MRO" else [.2, .45, .35])
                timeline = self.rng.choice(["Immediate (<1 month)", "1–3 months", "3–6 months", "6–12 months", "Not defined"],
                                           p=[.45, .3, .1, .05, .1] if btype == "MRO" else [.08, .25, .3, .2, .17])
                rel = self._relevance(pid, c.industry_id)
                # latent qualification propensity (log-odds)
                z = (-0.35 + CHANNELS[ch]["q"] + 1.1 * (rel - 0.5) + {"High": .45, "Medium": .1, "Low": -.35}[urgency]
                     + {"Immediate (<1 month)": .35, "1–3 months": .3, "3–6 months": .05, "6–12 months": -.25, "Not defined": -.6}[timeline]
                     + (0.45 if existing else 0) + 0.5 * self.c_engage[cid] + self.cfg.qualification_bias
                     + (-0.6 if etype == "Catalogue / price request" else 0) + self.rng.normal(0, 0.5))
                # salesperson assignment: region match, then specialisation
                key = (c.region, self.prod_vert[pid])
                if key not in rep_cache:
                    cand = rep_df[rep_df.region == c.region]
                    if cand.empty:
                        cand = rep_df
                    spec_match = cand[cand.product_specialisation.isin([self.prod_vert[pid], "All verticals"])]
                    rep_cache[key] = (spec_match if not spec_match.empty else cand).salesperson_id.tolist()
                rep_id = self.rng.choice(rep_cache[key])
                resp_hours = float(np.round(self.rng.lognormal(np.log(18), 0.9), 1))
                rows.append(dict(lead_id=f"L{lid:06d}", customer_id=cid, product_id=pid, campaign_id=cmp.campaign_id,
                                 source_channel=ch, enquiry_date=d, enquiry_type=etype, business_type=btype,
                                 estimated_value=round(val, -2), urgency=urgency, purchase_timeline=timeline,
                                 technical_requirement=f"{cat} – "
                                                       f"{'replacement of installed units' if btype == 'MRO' else 'new requirement; process datasheet to be reviewed'}",
                                 assigned_salesperson_id=rep_id, first_response_hours=resp_hours,
                                 _z=z, _rel=rel))
                lid += 1
        df = pd.DataFrame(rows)
        # qualification
        p_q = _sigmoid(df._z.values)
        q = self.rng.random(len(df)) < p_q
        recent = df.enquiry_date > self.end - pd.Timedelta(days=7)
        df["qualification_status"] = np.where(recent, "Pending", np.where(q, "Qualified", "Disqualified"))
        # manual, rule-based priority score (transparent, NOT the ML probability)
        df["lead_score"] = manual_priority_score(df)
        return df

    # ---------------- opportunities, stages, quotations ----------------
    def opportunities(self, leads, customers):
        cust = customers.set_index("customer_id")
        q = leads[leads.qualification_status == "Qualified"].copy()
        # lead → opportunity conversion (slow response lowers conversion)
        p_opp = _sigmoid(0.35 + 0.6 * (q._z.values - 0.5) - 0.18 * np.log1p(q.first_response_hours.values / 24))
        conv = self.rng.random(len(q)) < p_opp
        q["_conv"] = conv
        opp_rows, hist_rows, quote_rows = [], [], []
        oid = 1
        qid = 1
        for _, l in q[q._conv].iterrows():
            btype = l.business_type
            created = l.enquiry_date + pd.Timedelta(days=int(self.rng.integers(1, 12 if btype == "MRO" else 20)))
            if created > self.end:
                continue
            value = round(l.estimated_value * self.rng.lognormal(0, 0.18), -2)
            # win propensity
            zw = ((0.45 if btype == "MRO" else -0.45) + 0.5 * (l._z - 0.8) + 0.8 * (l._rel - 0.5)
                  - 0.22 * np.log1p(l.first_response_hours / 24) + 0.3 * self.c_engage[l.customer_id]
                  - 0.12 * np.log10(max(value, 1e4) / 1e5) + self.cfg.win_bias + self.rng.normal(0, 0.45))
            will_win = self.rng.random() < _sigmoid(zw)
            # stage where it is lost (if lost)
            lost_stage = None
            if not will_win:
                lost_stage = self.rng.choice(STAGES[1:6], p=[.12, .2, .2, .25, .23])
            t = created
            reached = []
            outcome = "Won" if will_win else "Lost"
            hist = [("Enquiry Received", l.enquiry_date, created)]
            for st in STAGES[1:6]:
                lo, hi = STAGE_DUR[btype][st]
                dur = int(self.rng.integers(lo, hi + 1))
                if st == "Quotation Submitted":
                    dur += int(l.first_response_hours > 48) * int(self.rng.integers(2, 10))
                if st == "Technical Evaluation" and btype == "Project/OEM" and self.rng.random() < 0.18:
                    dur += int(self.rng.integers(60, 220))  # stalled technical evaluation
                start_t = t
                t = t + pd.Timedelta(days=dur)
                reached.append(st)
                if t > self.end:  # still open at the end of the simulation
                    hist.append((st, start_t, pd.NaT))
                    outcome = "Open"
                    break
                hist.append((st, start_t, t))
                if lost_stage == st:
                    break
            stage_now = reached[-1]
            if outcome == "Won":
                hist.append(("Purchase Order Received", t, t))
                stage_now = "Purchase Order Received"
            elif outcome == "Lost":
                hist.append(("Lost / Cancelled", t, t))
                stage_now = "Lost / Cancelled"
            planned = sum(np.mean(STAGE_DUR[btype][s]) for s in STAGES[1:6])
            expected_close = created + pd.Timedelta(days=int(planned * self.rng.uniform(0.7, 1.2)))
            lost_reason = None
            if outcome == "Lost":
                stage_idx = STAGES.index(lost_stage)
                if l.first_response_hours > 60 and self.rng.random() < 0.55:
                    lost_reason = "Delayed response"
                elif stage_idx <= 3:
                    lost_reason = self.rng.choice(["Technical incompatibility", "Customer project postponed", "Budget constraints",
                                                   "Other", "Delayed response"], p=[.35, .25, .2, .1, .1])
                else:
                    lost_reason = self.rng.choice(["Pricing", "Competitor selected", "Procurement decision", "Budget constraints",
                                                   "Customer project postponed"], p=[.38, .3, .14, .1, .08])
            c = cust.loc[l.customer_id]
            opp_id = f"OP{oid:05d}"
            competitor = self.rng.choice(COMPETITORS) if (lost_reason in ("Competitor selected", "Pricing") or self.rng.random() < .3) else None
            opp_rows.append(dict(
                opportunity_id=opp_id, lead_id=l.lead_id, customer_id=l.customer_id, product_id=l.product_id,
                salesperson_id=l.assigned_salesperson_id, business_type=btype, opportunity_value=value,
                stage=stage_now, probability=STAGE_PROB[stage_now], creation_date=created,
                expected_close_date=expected_close, actual_close_date=t if outcome != "Open" else pd.NaT,
                outcome=outcome, lost_reason=lost_reason,
                project_name=(f"{c.customer_name.split(' ')[0]} – {self.prod_cat[l.product_id]} "
                              f"{self.rng.choice(['new line', 'expansion', 'upgrade', 'OEM build', 'revamp'])}") if btype == "Project/OEM" else None,
                technical_spec_status=self.rng.choice(["Complete", "Partial", "Missing"], p=[.6, .3, .1]) if btype == "Project/OEM" else "Complete",
                vendor_registration_status=self.rng.choice(["Registered", "In progress", "Not started"], p=[.6, .28, .12]) if btype == "Project/OEM" else "Registered",
                competitor=competitor,
            ))
            for st, a, b in hist:
                hist_rows.append(dict(opportunity_id=opp_id, stage=st, entered_date=a, exited_date=b))
            # quotation
            if "Quotation Submitted" in reached and not (outcome == "Lost" and lost_stage in STAGES[1:4]):
                qdate = [h[1] for h in hist if h[0] == "Quotation Submitted"][0]
                revs = int(self.rng.integers(1, 5 if btype == "Project/OEM" else 3))
                disc = float(np.clip(self.rng.normal(0.06 + 0.015 * revs, 0.03), 0, 0.22))
                quoted = round(value * self.rng.uniform(0.95, 1.08), -2)
                if outcome == "Won":
                    qs, cs, tas, rr = "Won", "Accepted", "Approved", None
                elif outcome == "Lost":
                    qs, cs = "Lost", "Rejected"
                    tas = "Rejected" if lost_reason == "Technical incompatibility" else "Approved"
                    rr = lost_reason
                else:
                    qs = "Pending"
                    cs = "Under negotiation" if stage_now == "Negotiation" else "Awaiting response"
                    tas = self.rng.choice(["Approved", "Pending"], p=[.7, .3])
                    rr = None
                quote_rows.append(dict(quotation_id=f"Q{qid:05d}", opportunity_id=opp_id, quotation_date=qdate,
                                       product_id=l.product_id, quantity=int(max(1, round(quoted / CATEGORY_PARAMS[self.prod_cat[l.product_id]]["asp"] * 10))),
                                       quoted_value=quoted, discount=round(disc, 3), revision_number=revs,
                                       technical_approval_status=tas, commercial_status=cs, quotation_status=qs,
                                       rejection_reason=rr, competitor_selected=competitor if rr in ("Competitor selected", "Pricing") else None,
                                       days_to_quote=int((qdate - l.enquiry_date).days)))
                qid += 1
            oid += 1
        opps = pd.DataFrame(opp_rows)
        leads = leads.copy()
        conv_ids = set(opps.lead_id)
        leads["conversion_status"] = np.where(leads.lead_id.isin(conv_ids), "Converted to opportunity",
                                              np.where(leads.qualification_status == "Disqualified", "Not converted",
                                                       np.where(leads.enquiry_date > self.end - pd.Timedelta(days=21),
                                                                "In progress", "Not converted")))
        return leads, opps, pd.DataFrame(hist_rows), pd.DataFrame(quote_rows)

    # ---------------- orders ----------------
    def _lines_for(self, primary_pid, total_value, industry_id):
        n_lines = int(self.rng.choice([1, 2, 3], p=[.5, .35, .15]))
        pids = [primary_pid]
        vert = self.prod_vert[primary_pid]
        same = self.products[self.products.vertical == vert].product_id.tolist()
        cables = self.products[self.products.category == "Thermocouple & Extension Cables"].product_id.tolist()
        for _ in range(n_lines - 1):
            if self.prod_cat[primary_pid] in ("Thermocouples", "RTDs") and self.rng.random() < 0.5:
                pids.append(self.rng.choice(cables))
            else:
                w = np.array([self._relevance(p, industry_id) + .05 for p in same])
                pids.append(self.rng.choice(same, p=w / w.sum()))
        shares = self.rng.dirichlet(np.ones(len(pids)) * 2) * 0.4
        shares[0] += 0.6
        return list(zip(pids, shares * total_value))

    def orders(self, opps, quotes, customers, distributors):
        cust = customers.set_index("customer_id")
        dist_by_region = distributors[distributors.status != "Inactive"].groupby("region").distributor_id.apply(list).to_dict()
        q_by_opp = quotes.set_index("opportunity_id")
        orders, lines = [], []
        n = 1
        tid = 1

        def add_order(cid, opp_id, pid, date, value, btype, otype, discount, status_p):
            nonlocal n, tid
            c = cust.loc[cid]
            dist_p = 0.45 if btype == "MRO" else 0.18
            if c.company_size_band == "Small":
                dist_p += 0.15
            use_dist = self.rng.random() < dist_p and c.region in dist_by_region
            did = self.rng.choice(dist_by_region[c.region]) if use_dist else None
            status = self.rng.choice(["Fulfilled", "Delayed", "Partially fulfilled", "Cancelled"], p=status_p)
            if status == "Delayed" and date < self.end - pd.Timedelta(days=75):
                status = "Fulfilled"
            line_items = self._lines_for(pid, value, c.industry_id)
            frac = {"Fulfilled": 1.0, "Delayed": 0.0, "Cancelled": 0.0,
                    "Partially fulfilled": float(self.rng.uniform(0.5, 0.9))}[status]
            oid = f"SO{n:06d}"
            cost_total = 0.0
            for lp, lv in line_items:
                m = CATEGORY_PARAMS[self.prod_cat[lp]]["margin"] * self.rng.normal(1, 0.07)
                list_val = lv / (1 - discount)
                cost_total += list_val * (1 - m) * frac
                qty = int(max(1, round(lv / CATEGORY_PARAMS[self.prod_cat[lp]]["asp"] * 10)))
                lines.append(dict(transaction_id=f"T{tid:07d}", customer_id=cid, product_id=lp, order_id=oid,
                                  purchase_date=date, quantity=qty, transaction_value=round(lv, 2), order_type=otype))
                tid += 1
            order_value = round(sum(v for _, v in line_items), 2)
            revenue = round(order_value * frac, 2)
            orders.append(dict(order_id=oid, opportunity_id=opp_id, customer_id=cid, product_id=pid, order_date=date,
                               quantity=int(sum(l["quantity"] for l in lines[-len(line_items):])), order_value=order_value,
                               revenue=revenue, cost=round(cost_total, 2), gross_profit=round(revenue - cost_total, 2),
                               business_type=btype, order_type=otype, sales_channel="Distributor" if did else "Direct",
                               distributor_id=did, order_status=status, discount=round(discount, 3)))
            n += 1

        won = opps[opps.outcome == "Won"]
        for _, o in won.iterrows():
            qd = q_by_opp.loc[o.opportunity_id] if o.opportunity_id in q_by_opp.index else None
            disc = float(qd.discount) if qd is not None else 0.05
            val = float(qd.quoted_value) * (1 - disc) if qd is not None else o.opportunity_value
            otype = "New project / OEM" if o.business_type == "Project/OEM" else "MRO – via opportunity"
            add_order(o.customer_id, o.opportunity_id, o.product_id, o.actual_close_date, val, o.business_type,
                      otype, disc, [.84, .07, .05, .04])

        # repeat / replenishment orders for account customers (no opportunity record – direct reorders)
        first_won = won.groupby("customer_id").actual_close_date.min().to_dict()
        for cid, c in cust.iterrows():
            active_from = None
            if c.is_existing_customer:
                active_from = self.start - pd.Timedelta(days=int(self.rng.integers(0, 120)))
            elif cid in first_won:
                active_from = first_won[cid]
            if active_from is None:
                continue
            prop = self.c_mro[cid]
            if self.rng.random() > 0.2 + 0.75 * prop:
                continue
            n_prod = int(self.rng.choice([1, 2, 3], p=[.5, .35, .15]))
            cust_factor = self.rng.lognormal(0, 0.25) / self.cfg.mro_intensity
            churn = self.c_churn.get(cid, self.end + pd.Timedelta(days=1))
            for _ in range(n_prod):
                pid = self._pick_product_for_industry(c.industry_id, mro_bias=True)
                cp = CATEGORY_PARAMS[self.prod_cat[pid]]
                interval = cp["reorder"] * cust_factor * (1.25 - 0.5 * prop)
                t = active_from + pd.Timedelta(days=float(self.rng.uniform(0.1, 1.0) * interval))
                size = cp["asp"] * self.rng.lognormal(0, 0.3) * {"Large enterprise": 1.6, "Mid-market": 1.0, "Small": 0.6}[c.company_size_band]
                while t <= self.end and t < churn:
                    if t >= self.start:
                        add_order(cid, None, pid, t.normalize(), size * self.rng.lognormal(0, 0.25), "MRO",
                                  "Repeat / replenishment", float(np.clip(self.rng.normal(0.04, 0.02), 0, 0.12)),
                                  [.93, .03, .03, .01])
                    t = t + pd.Timedelta(days=float(interval * self.rng.lognormal(0, 0.22)))
        return pd.DataFrame(orders), pd.DataFrame(lines)

    # ---------------- interactions, touchpoints, sessions ----------------
    def interactions(self, leads, opps, orders, reps):
        rows = []
        types = ["Phone call", "Email", "Site visit", "Technical meeting", "Video call", "Quotation follow-up", "Plant audit"]
        actions = ["Share datasheet", "Schedule technical meeting", "Submit revised quotation", "Follow up on PO",
                   "Arrange site visit", "Send calibration certificate", "Check replacement schedule", "Close"]
        n_target = self.cfg.n_interactions
        opp_share = int(n_target * 0.6)
        lead_share = int(n_target * 0.25)
        acct_share = n_target - opp_share - lead_share
        o_w = np.where(opps.business_type == "Project/OEM", 3.0, 1.0)
        o_pick = self.rng.choice(len(opps), size=opp_share, p=o_w / o_w.sum()) if len(opps) else []
        for i in o_pick:
            o = opps.iloc[i]
            endd = o.actual_close_date if pd.notna(o.actual_close_date) else self.end
            d = self._date_between(o.creation_date, endd)
            out = self.rng.choice(["Positive", "Neutral", "Negative", "No response"],
                                  p=[.5, .3, .1, .1] if o.outcome == "Won" else [.25, .35, .2, .2])
            rows.append(dict(customer_id=o.customer_id, lead_id=o.lead_id, opportunity_id=o.opportunity_id,
                             salesperson_id=o.salesperson_id, interaction_date=d, interaction_type=self.rng.choice(types),
                             discussion_topic=self.rng.choice(["Technical specification", "Pricing", "Delivery schedule",
                                                               "Vendor registration", "Installation & commissioning"]),
                             outcome=out, next_action=self.rng.choice(actions), followup_date=d + pd.Timedelta(days=int(self.rng.integers(3, 21)))))
        l_pick = leads.sample(min(lead_share, len(leads)), random_state=int(self.rng.integers(1e9)))
        for _, l in l_pick.iterrows():
            d = l.enquiry_date + pd.Timedelta(hours=float(l.first_response_hours))
            d = min(d.normalize(), self.end)
            rows.append(dict(customer_id=l.customer_id, lead_id=l.lead_id, opportunity_id=None,
                             salesperson_id=l.assigned_salesperson_id, interaction_date=d, interaction_type=self.rng.choice(["Phone call", "Email"]),
                             discussion_topic="Enquiry qualification", outcome=self.rng.choice(["Positive", "Neutral", "No response"]),
                             next_action="Qualify requirement", followup_date=d + pd.Timedelta(days=int(self.rng.integers(2, 10)))))
        rep_orders = orders[orders.opportunity_id.isna()]
        if len(rep_orders):
            a_pick = rep_orders.sample(min(acct_share, len(rep_orders)), random_state=int(self.rng.integers(1e9)), replace=len(rep_orders) < acct_share)
            rep_ids = reps.salesperson_id.values
            for _, o in a_pick.iterrows():
                d = o.order_date - pd.Timedelta(days=int(self.rng.integers(1, 20)))
                rows.append(dict(customer_id=o.customer_id, lead_id=None, opportunity_id=None, salesperson_id=self.rng.choice(rep_ids),
                                 interaction_date=d, interaction_type=self.rng.choice(["Phone call", "Site visit", "Email"]),
                                 discussion_topic="Replacement / account review", outcome="Positive",
                                 next_action="Check replacement schedule", followup_date=d + pd.Timedelta(days=30)))
        df = pd.DataFrame(rows).sort_values("interaction_date").reset_index(drop=True)
        df.insert(0, "interaction_id", [f"I{i+1:06d}" for i in range(len(df))])
        return df

    def touchpoints(self, leads, campaigns):
        rows = []
        cmp = campaigns.reset_index(drop=True)
        for _, l in leads.iterrows():
            k = 1 + int(self.rng.poisson(1.4 if l.business_type == "Project/OEM" else 0.6))
            active = cmp[(cmp.campaign_start_date <= l.enquiry_date) & (cmp.campaign_start_date >= l.enquiry_date - pd.Timedelta(days=240))]
            prior = []
            if len(active) and k > 1:
                idx = self.rng.choice(len(active), size=min(k - 1, len(active)), replace=False)
                prior = list(active.iloc[idx].itertuples())
                prior.sort(key=lambda r: r.campaign_start_date)
            seq = 1
            for r in prior:
                d = self._date_between(r.campaign_start_date, min(r.campaign_end_date, l.enquiry_date))
                rows.append(dict(customer_id=l.customer_id, lead_id=l.lead_id, campaign_id=r.campaign_id, channel=r.marketing_channel,
                                 interaction_type=CHANNELS[r.marketing_channel]["touch"], interaction_date=min(d, l.enquiry_date),
                                 touchpoint_sequence=seq))
                seq += 1
            rows.append(dict(customer_id=l.customer_id, lead_id=l.lead_id, campaign_id=l.campaign_id, channel=l.source_channel,
                             interaction_type=CHANNELS[l.source_channel]["touch"] + " → enquiry", interaction_date=l.enquiry_date,
                             touchpoint_sequence=seq))
        df = pd.DataFrame(rows)
        df = df.sort_values(["lead_id", "touchpoint_sequence"]).reset_index(drop=True)
        df.insert(0, "touchpoint_id", [f"TP{i+1:07d}" for i in range(len(df))])
        return df

    def sessions(self):
        n = self.cfg.n_sessions
        srcs = ["Google Search", "SEO", "LinkedIn", "Email Campaigns", "Direct", "Referral"]
        sw = np.array([.28, .32, .12, .08, .14, .06])
        prods = self.products
        ind_names = self.industries.industry_name.tolist() + ["Unknown"]
        rows = []
        for i in range(n):
            p = prods.sample(1, random_state=int(self.rng.integers(1e9))).iloc[0]
            pages = int(1 + self.rng.poisson(3))
            dl = self.rng.random() < min(0.05 + 0.03 * pages, 0.5)
            enq = self.rng.random() < (0.02 + 0.05 * dl + 0.004 * pages)
            slug = p.official_product_url.split("/product/")[-1].strip("/") if p.official_product_url else p.category.lower().replace(" ", "-")
            rows.append(dict(session_id=f"WS{i+1:06d}", visitor_id=f"V{int(self.rng.integers(1, n*0.8)):06d}",
                             session_date=self._date_between(self.start, self.end), source_channel=self.rng.choice(srcs, p=sw),
                             landing_page=f"/product/{slug}/", product_interest=p.product_id,
                             industry_interest=self.rng.choice(ind_names), pages_viewed=pages,
                             catalogue_download=int(dl), enquiry_submitted=int(enq)))
        return pd.DataFrame(rows)

    # ---------------- orchestrate ----------------
    def generate(self) -> dict[str, pd.DataFrame]:
        reps = self.sales_team()
        dists = self.distributors()
        customers = self.customers()
        campaigns = self.campaigns()
        leads = self.leads(customers, campaigns, reps)
        leads, opps, hist, quotes = self.opportunities(leads, customers)
        orders, lines = self.orders(opps, quotes, customers, dists)
        inter = self.interactions(leads, opps, orders, reps)
        touches = self.touchpoints(leads, campaigns)
        sessions = self.sessions()

        # campaign outcome counters
        cnt = leads.groupby("campaign_id").size()
        qcnt = leads[leads.qualification_status == "Qualified"].groupby("campaign_id").size()
        campaigns["enquiries"] = campaigns.campaign_id.map(cnt).fillna(0).astype(int)
        campaigns["qualified_leads"] = campaigns.campaign_id.map(qcnt).fillna(0).astype(int)

        # customer lifecycle fields
        rev_orders = orders[orders.order_status != "Cancelled"]
        first_order = rev_orders.groupby("customer_id").order_date.min()
        last_order = rev_orders.groupby("customer_id").order_date.max()
        new_mask = customers.is_existing_customer == 0
        customers.loc[new_mask, "first_order_date"] = customers.loc[new_mask, "customer_id"].map(first_order)
        customers.loc[new_mask, "acquisition_date"] = customers.loc[new_mask, "first_order_date"]
        lo = customers.customer_id.map(last_order)
        customers["customer_status"] = np.select(
            [lo >= self.end - pd.Timedelta(days=270), lo.notna(), customers.is_existing_customer == 1],
            ["Active", "Inactive", "Inactive"], default="Prospect")

        # distributor active customer counts
        dc = orders.dropna(subset=["distributor_id"]).groupby("distributor_id").customer_id.nunique()
        dists["active_customer_count"] = dists.distributor_id.map(dc).fillna(0).astype(int)

        # opportunity last activity
        la = inter.dropna(subset=["opportunity_id"]).groupby("opportunity_id").interaction_date.max()
        opps["last_activity_date"] = opps.opportunity_id.map(la)
        opps["last_activity_date"] = opps["last_activity_date"].fillna(opps.creation_date)

        # product cost assumptions
        pc = self.products[["product_id", "category"]].copy()
        pc["simulated_average_selling_price"] = pc.category.map(lambda c: CATEGORY_PARAMS[c]["asp"])
        pc["simulated_margin"] = pc.category.map(lambda c: CATEGORY_PARAMS[c]["margin"])
        pc["simulated_unit_cost"] = (pc.simulated_average_selling_price * (1 - pc.simulated_margin)).round(0)
        pc["effective_date"] = str(self.start.date())
        pc["assumption_label"] = "SIMULATED ASSUMPTION – not Tempsens pricing or margin"
        pc = pc.drop(columns="category")

        leads = leads.drop(columns=["_z", "_rel"])
        return dict(sales_team=reps, distributors=dists, customers=customers, campaigns=campaigns, leads=leads,
                    opportunities=opps, opportunity_stage_history=hist, quotations=quotes, orders=orders,
                    purchase_history=lines, customer_interactions=inter, marketing_touchpoints=touches,
                    website_sessions=sessions, product_costs=pc)


def manual_priority_score(df: pd.DataFrame) -> np.ndarray:
    """Transparent rule-based priority score (0–100). Documented; not an ML output."""
    s = np.zeros(len(df))
    s += df.urgency.map({"High": 25, "Medium": 15, "Low": 5}).fillna(0).values
    s += df.purchase_timeline.map({"Immediate (<1 month)": 25, "1–3 months": 20, "3–6 months": 12,
                                   "6–12 months": 6, "Not defined": 0}).fillna(0).values
    v = df.estimated_value.values
    s += np.select([v >= 5e6, v >= 1e6, v >= 2e5], [25, 18, 10], default=4)
    s += df.source_channel.map({"OEM Referrals": 15, "Technical Seminars": 14, "Industrial Exhibitions": 12,
                                "Distributor Referrals": 11, "Direct Sales Prospecting": 11, "Industry Partnerships": 9,
                                "LinkedIn": 8, "SEO": 8, "Webinars": 8, "Google Search": 7, "Email Campaigns": 5}).fillna(5).values
    s += np.where(df.enquiry_type.isin(["Catalogue / price request"]), 0, 10)
    return np.clip(s, 0, 100).round(0)


def generate_all(cfg: GenConfig | None = None) -> dict[str, pd.DataFrame]:
    return SyntheticGenerator(cfg).generate()


ASSUMPTIONS = [
    ("Time window", "18 months of activity ending 30 Nov 2026 (configurable). Existing customers have acquisition dates before the window."),
    ("Industry mix", "Customer industries are sampled with weights loosely informed by the FY2026 public industry mix (S03); individual customers are fictional."),
    ("Geography", "≈31% international customers (public FY2026 export share is 28.52% of revenue, S03); domestic customers spread across five regions."),
    ("Product relevance", "Leads and orders favour products with high simulated product-industry relevance (e.g. steel → thermocouples, pyrometers; cement → pyrometers / thermal imaging for kilns; oil & gas → heaters, heat-trace, instrumentation)."),
    ("Channel economics", "Each channel has its own spend range, CTR, lead efficiency and lead-quality offset. Leads per campaign ∝ spend^0.75 × channel efficiency (diminishing returns)."),
    ("Lead qualification", "Logistic propensity from channel quality, product-industry fit, urgency, timeline, existing-customer status and latent engagement. Not every lead qualifies."),
    ("Response time", "First-response hours are log-normally distributed; slower responses reduce lead→opportunity conversion and win probability and raise 'Delayed response' losses."),
    ("Two revenue engines", "Project/OEM opportunities are ~6× larger, pass longer technical stages (evaluation 15–70 days) and win less often; MRO opportunities close in days to weeks."),
    ("Stage progression", "Opportunities move Enquiry → Qualified → Technical discussion → Technical evaluation → Quotation → Negotiation → PO. Lost opportunities exit at a sampled stage with a stage-appropriate reason."),
    ("Open pipeline", "Opportunities whose simulated journey extends past the end date remain open at their current stage."),
    ("Quotations", "Created for opportunities that reach quotation stage; revisions 1–4; discount rises with revisions."),
    ("Orders", "Won opportunities create an order at the PO date. Statuses: Fulfilled, Delayed (recent only), Partially fulfilled, Cancelled. Recognised revenue = order value × fulfilled share."),
    ("Repeat / MRO orders", "Account customers reorder selected products at product-specific intervals (e.g. thermocouples ≈95 days, furnaces ≈540 days) scaled by a customer factor; ≈22% of existing accounts lapse during the window. Direct reorders have no opportunity record by design."),
    ("Distributor vs direct", "Distributor share is higher for MRO and small customers; distributor orders reference a distributor in the customer's region."),
    ("Costs & margins", "Line cost = list value × (1 − simulated category margin); discounts reduce gross profit. All prices and margins are SIMULATED."),
    ("Reconciliation", "Order value = sum of order lines in purchase_history; revenue ≤ order value; gross profit = revenue − cost."),
    ("Reproducibility", "All randomness flows from a single seed (numpy default_rng)."),
]
