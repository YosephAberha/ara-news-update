"""
ARA Commodity Market Intelligence — v3
Live news engine · DACH · Europe · Global
"""

import feedparser
import streamlit as st
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor
import hashlib
import re
from urllib.parse import quote

try:
    from dateutil import parser as dateparser
    DATEUTIL = True
except ImportError:
    DATEUTIL = False

try:
    from deep_translator import GoogleTranslator
    TRANSLATE_AVAILABLE = True
except ImportError:
    TRANSLATE_AVAILABLE = False


# ── Page Config ────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="ARA Market Intelligence",
    page_icon="📰",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ── Session State Defaults ─────────────────────────────────────────────────────
for k, v in {
    "dark": True,
    "lang": "Both",
    "region": "All",
    "category": "All",
    "active_cat": "All",
}.items():
    if k not in st.session_state:
        st.session_state[k] = v


# ═══════════════════════════════════════════════════════════════════════════════
# THEME CSS
# ═══════════════════════════════════════════════════════════════════════════════

def inject_css(dark: bool):
    if dark:
        bg, bg2, bg3 = "#07091A", "#0C1124", "#101830"
        card, card_h = "#0D1628", "#131F3A"
        border, border2 = "#192840", "#1F3558"
        text, text2, text3 = "#DCE8F5", "#7A9BBE", "#3E5870"
        inp_bg = "#0C1829"
        shadow = "0 4px 24px rgba(0,0,0,0.5)"
        glow   = "0 0 20px rgba(14,200,196,0.15)"
        header_bg = "linear-gradient(135deg,#060C1A 0%,#0A1628 100%)"
        pill_bg   = "#0C1829"
        pill_act  = "rgba(14,200,196,0.15)"
        pill_text = "#4A6A88"
        scrollbar = "#1E3050"
    else:
        bg, bg2, bg3 = "#F0F4F8", "#FFFFFF", "#F8FAFC"
        card, card_h = "#FFFFFF", "#F0F8FF"
        border, border2 = "#E2E8F0", "#CBD5E1"
        text, text2, text3 = "#0D1117", "#4A5568", "#94A3B8"
        inp_bg = "#FFFFFF"
        shadow = "0 2px 12px rgba(0,0,0,0.08)"
        glow   = "0 0 20px rgba(13,148,136,0.10)"
        header_bg = "linear-gradient(135deg,#FFFFFF 0%,#F0F9FF 100%)"
        pill_bg   = "#F1F5F9"
        pill_act  = "rgba(13,148,136,0.12)"
        pill_text = "#64748B"
        scrollbar = "#CBD5E1"

    accent  = "#0EC8C4" if dark else "#0D9488"
    accent2 = "#0AADA9" if dark else "#0B7C78"

    st.markdown(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&display=swap');

* {{ box-sizing: border-box; margin: 0; padding: 0; }}

[data-testid="stAppViewContainer"] {{
  background: {bg} !important;
  color: {text};
  font-family: 'Inter', -apple-system, Roboto, Arial, sans-serif;
}}
[data-testid="stSidebar"], [data-testid="stHeader"] {{ display: none !important; }}
#MainMenu, footer, [data-testid="stToolbar"] {{ display: none !important; }}
.block-container {{ padding: 0 !important; max-width: 100% !important; }}
div[data-testid="stVerticalBlock"] > div {{ gap: 0 !important; }}

/* ── Scrollbar ── */
::-webkit-scrollbar {{ width: 6px; height: 6px; }}
::-webkit-scrollbar-track {{ background: transparent; }}
::-webkit-scrollbar-thumb {{ background: {scrollbar}; border-radius: 3px; }}

/* ── Animations ── */
@keyframes fadeInUp {{
  from {{ opacity:0; transform:translateY(14px); }}
  to   {{ opacity:1; transform:translateY(0); }}
}}
@keyframes pulse {{
  0%,100% {{ opacity:1; transform:scale(1); }}
  50%     {{ opacity:0.4; transform:scale(0.85); }}
}}
@keyframes shimmer {{
  0%   {{ background-position: -400px 0; }}
  100% {{ background-position: 400px 0; }}
}}
@keyframes slideIn {{
  from {{ opacity:0; transform:translateX(-8px); }}
  to   {{ opacity:1; transform:translateX(0); }}
}}
@keyframes countUp {{
  from {{ opacity:0; transform:translateY(6px); }}
  to   {{ opacity:1; transform:translateY(0); }}
}}

/* ── Header bar ── */
.ara-header {{
  background: {header_bg};
  border-bottom: 1px solid {border2};
  padding: 14px 32px 12px;
  display: flex;
  align-items: center;
  gap: 20px;
  position: sticky;
  top: 0;
  z-index: 999;
  backdrop-filter: blur(20px);
  -webkit-backdrop-filter: blur(20px);
}}
.ara-logo-wrap {{ display:flex; align-items:center; gap:12px; flex-shrink:0; }}
.ara-logo-wrap img {{ height:36px; width:auto; }}
.ara-brand {{ display:flex; flex-direction:column; }}
.ara-brand-name {{
  font-size:16px; font-weight:800; letter-spacing:-.02em;
  color:{text}; line-height:1.1;
}}
.ara-brand-sub {{
  font-size:9.5px; text-transform:uppercase; letter-spacing:.12em;
  color:{text3}; font-weight:600;
}}
.ara-search-wrap {{ flex:1; max-width:620px; }}
.ara-controls {{ display:flex; align-items:center; gap:10px; margin-left:auto; flex-shrink:0; }}

/* ── Live pill ── */
.live-pill {{
  display:inline-flex; align-items:center; gap:5px;
  background: rgba(239,68,68,0.12); border:1px solid rgba(239,68,68,0.25);
  padding:3px 10px; border-radius:20px;
  font-size:10.5px; font-weight:700; color:#EF4444;
  text-transform:uppercase; letter-spacing:.06em;
}}
.live-dot {{
  width:6px; height:6px; background:#EF4444; border-radius:50%;
  animation: pulse 1.8s ease-in-out infinite;
}}

/* ── Theme toggle ── */
.theme-btn {{
  background: {pill_bg}; border:1px solid {border};
  border-radius:20px; padding:5px 14px;
  font-size:12px; font-weight:600; cursor:pointer; color:{text2};
  transition: all .2s; white-space:nowrap;
}}
.theme-btn:hover {{ border-color:{accent}; color:{accent}; }}

/* ── Category pill bar ── */
.pill-bar {{
  background: {bg2};
  border-bottom: 1px solid {border};
  padding: 10px 32px;
  display: flex;
  gap: 8px;
  overflow-x: auto;
  scrollbar-width: none;
  align-items: center;
}}
.pill-bar::-webkit-scrollbar {{ display:none; }}

.pill {{
  display: inline-flex; align-items: center; gap: 5px;
  padding: 6px 14px; border-radius: 100px;
  font-size: 12px; font-weight: 600;
  border: 1px solid {border}; background: {pill_bg};
  color: {pill_text}; cursor: pointer; white-space: nowrap;
  transition: all .18s ease; text-decoration:none;
  user-select: none;
}}
.pill:hover {{ border-color:{accent}; color:{accent}; background:{pill_act}; }}
.pill-active {{ border-color:{accent} !important; color:{accent} !important; background:{pill_act} !important; }}
.pill-count {{
  background: {border}; color:{text3}; border-radius:10px;
  padding:0 5px; font-size:10px; font-weight:700;
}}
.pill-active .pill-count {{ background:{accent}; color:#fff; }}

/* ── Region toggles ── */
.region-bar {{
  background: {bg2}; border-bottom:1px solid {border};
  padding: 8px 32px;
  display: flex; gap: 6px; align-items: center;
}}
.rtag {{
  padding:4px 12px; border-radius:6px; font-size:11.5px; font-weight:600;
  border:1px solid {border}; background:{pill_bg}; color:{pill_text};
  cursor:pointer; transition:all .15s; white-space:nowrap;
}}
.rtag:hover {{ border-color:{accent}; color:{accent}; }}
.rtag-dach.active   {{ background:rgba(26,115,232,0.12); border-color:#1A73E8; color:#1A73E8; }}
.rtag-europe.active {{ background:rgba(52,168,83,0.12);  border-color:#34A853; color:#34A853; }}
.rtag-global.active {{ background:rgba(251,188,5,0.12);  border-color:#F59E0B; color:#B45309; }}
.rtag-all.active    {{ background:{pill_act}; border-color:{accent}; color:{accent}; }}

/* ── Stats bar ── */
.stats-row {{ display:flex; gap:12px; padding:16px 32px; background:{bg}; border-bottom:1px solid {border}; }}
.stat-card {{
  flex:1; background:{bg2}; border:1px solid {border};
  border-radius:10px; padding:12px 16px; text-align:center;
  animation: countUp .4s ease forwards;
  transition: box-shadow .2s;
}}
.stat-card:hover {{ box-shadow:{glow}; border-color:{border2}; }}
.stat-num {{ font-size:24px; font-weight:800; color:{text}; line-height:1.1; }}
.stat-label {{ font-size:9.5px; text-transform:uppercase; letter-spacing:.09em; color:{text3}; margin-top:3px; font-weight:600; }}
.stat-accent {{ color:{accent}; }}

/* ── Section header ── */
.sec-head {{
  font-size:10.5px; font-weight:800; text-transform:uppercase;
  letter-spacing:.12em; color:{text3};
  padding:20px 0 8px; border-bottom:1px solid {border}; margin-bottom:12px;
  display:flex; align-items:center; gap:8px;
}}
.sec-head-count {{
  background:{border}; color:{text2}; border-radius:6px;
  padding:1px 7px; font-size:10px; font-weight:700;
}}

/* ── News Cards ── */
.news-card {{
  background: {card};
  border: 1px solid {border};
  border-left: 3.5px solid transparent;
  border-radius: 10px;
  padding: 15px 17px;
  margin-bottom: 8px;
  transition: transform .18s ease, box-shadow .18s ease, border-color .18s ease;
  animation: fadeInUp .3s ease forwards;
  cursor: pointer;
  position: relative;
  overflow: hidden;
}}
.news-card::before {{
  content:''; position:absolute; top:0; left:0; right:0; height:1px;
  background:linear-gradient(90deg,transparent,{border2},transparent);
  opacity:0; transition:opacity .2s;
}}
.news-card:hover {{
  transform: translateY(-2px);
  box-shadow: {shadow};
  background: {card_h};
  border-color: {border2};
}}
.news-card:hover::before {{ opacity:1; }}

/* Category border colors — 5 categories */
.cat-markets    {{ border-left-color:#F59E0B; }}
.cat-regulation {{ border-left-color:#EF4444; }}
.cat-supply     {{ border-left-color:#8B5CF6; }}
.cat-trade      {{ border-left-color:#3B82F6; }}
.cat-env        {{ border-left-color:#22C55E; }}

/* ── Card internals ── */
.card-top {{ display:flex; justify-content:space-between; align-items:flex-start; margin-bottom:8px; }}
.cat-tag {{
  display:inline-flex; align-items:center; gap:4px;
  padding:2px 8px; border-radius:4px;
  font-size:10px; font-weight:700; text-transform:uppercase; letter-spacing:.05em;
}}
/* Category tag pills — 5 categories */
.tag-markets    {{ background:rgba(245,158,11,0.12); color:#F59E0B; }}
.tag-regulation {{ background:rgba(239,68,68,0.12);  color:#EF4444; }}
.tag-supply     {{ background:rgba(139,92,246,0.12); color:#8B5CF6; }}
.tag-trade      {{ background:rgba(59,130,246,0.12); color:#3B82F6; }}
.tag-env        {{ background:rgba(34,197,94,0.12);  color:#22C55E; }}

.region-tag {{
  font-size:9.5px; font-weight:700; padding:2px 7px;
  border-radius:4px; text-transform:uppercase; letter-spacing:.04em;
}}
.reg-dach   {{ background:rgba(26,115,232,.10); color:#1A73E8; }}
.reg-europe {{ background:rgba(52,168,83,.10);  color:#34A853; }}
.reg-global {{ background:rgba(245,158,11,.10); color:#B45309; }}

.news-title {{
  font-size:13.5px; font-weight:600; color:{text}; line-height:1.5;
  margin-bottom:6px;
}}
.news-title a {{ color:{text}; text-decoration:none; }}
.news-title a:hover {{ color:{accent}; text-decoration:none; }}

.news-summary {{
  font-size:12px; color:{text2}; line-height:1.58; margin-bottom:9px;
  display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; overflow:hidden;
}}

.card-meta {{
  display:flex; flex-wrap:wrap; gap:8px; align-items:center;
  font-size:11px; color:{text3};
}}
.meta-source {{ font-weight:600; color:{text2}; }}
.meta-sep {{ color:{text3}; }}
.lang-dot {{
  padding:1px 5px; border-radius:3px; font-size:9.5px; font-weight:700;
  background:{border}; color:{text3}; text-transform:uppercase;
}}
.today-flash {{
  background:#EF4444; color:#fff; font-size:9px; font-weight:800;
  padding:1px 5px; border-radius:3px; text-transform:uppercase;
  letter-spacing:.04em; animation:pulse 2s infinite;
}}

/* ── Tabs ── */
.stTabs [data-baseweb="tab-list"] {{
  background: {bg2}; border:1px solid {border}; border-bottom:none;
  border-radius:10px 10px 0 0; padding:0 12px; gap:0;
  margin: 0 32px;
}}
.stTabs [data-baseweb="tab"] {{
  color:{text2}; font-size:13px; font-weight:500;
  padding:10px 18px; border-bottom:2px solid transparent; border-radius:0;
  transition:color .15s;
}}
.stTabs [aria-selected="true"] {{
  color:{accent} !important; border-bottom:2px solid {accent} !important;
  background:transparent !important; font-weight:700;
}}
[data-baseweb="tab-panel"] {{ background:transparent; padding:0 32px; }}

/* ── Search ── */
[data-testid="stTextInput"] input {{
  background:{inp_bg} !important; border:1px solid {border2} !important;
  color:{text} !important; border-radius:10px !important;
  font-size:13.5px !important; padding:9px 16px !important;
  box-shadow:none !important; transition:border-color .2s !important;
}}
[data-testid="stTextInput"] input:focus {{
  border-color:{accent} !important;
  box-shadow:0 0 0 3px {pill_act} !important;
}}
[data-testid="stTextInput"] input::placeholder {{ color:{text3} !important; }}

/* ── Select boxes ── */
[data-testid="stSelectbox"] > div > div {{
  background:{inp_bg} !important; border:1px solid {border2} !important;
  border-radius:8px !important; color:{text} !important;
}}

/* ── Buttons ── */
[data-testid="stButton"] button {{
  background:{pill_bg} !important; border:1px solid {border2} !important;
  border-radius:100px !important; color:{text2} !important;
  font-size:13px !important; font-weight:600 !important;
  padding:8px 20px !important; transition:all .18s !important;
  white-space:nowrap !important; letter-spacing:-.01em !important;
}}
[data-testid="stButton"] button p {{
  white-space:nowrap !important; margin:0 !important;
  font-size:13px !important; font-weight:600 !important;
}}
[data-testid="stButton"] button:hover {{
  border-color:{accent} !important; color:{accent} !important;
  background:{pill_act} !important;
}}

/* ── No-results ── */
.no-results {{
  text-align:center; padding:56px 32px; color:{text3};
  font-size:13px; line-height:1.7;
}}
.no-results span {{ font-size:32px; display:block; margin-bottom:12px; }}

/* ── Loading shimmer ── */
.shimmer {{
  background: linear-gradient(90deg, {bg2} 25%, {bg3} 50%, {bg2} 75%);
  background-size: 400px 100%;
  animation: shimmer 1.4s infinite;
  border-radius:8px; height:80px; margin-bottom:8px;
}}

/* ── Info box ── */
.info-box {{
  background:{pill_act}; border:1px solid {accent}; border-radius:8px;
  padding:10px 16px; font-size:12px; color:{text2}; margin-bottom:12px;
}}

/* ── Expander ── */
[data-testid="stExpander"] {{
  background:{bg2} !important; border:1px solid {border} !important;
  border-radius:10px !important;
}}
[data-testid="stExpander"] summary {{ color:{text2} !important; font-weight:600 !important; }}

/* ── Feed Directory Table ── */
.feed-table {{ width:100%; border-collapse:collapse; font-size:11.5px; margin-top:8px; }}
.feed-table th {{
  padding:6px 10px; text-align:left; border-bottom:2px solid {border2};
  color:{text3}; font-weight:700; text-transform:uppercase; letter-spacing:.06em; font-size:10px;
}}
.feed-table td {{ padding:5px 10px; border-bottom:1px solid {border}; color:{text2}; vertical-align:middle; }}
.feed-table tr:hover td {{ background:{pill_act}; }}
.feed-status-ok   {{ color:#10B981; font-weight:700; }}
.feed-status-dead {{ color:#EF4444; font-weight:700; }}
</style>
""", unsafe_allow_html=True)



# ═══════════════════════════════════════════════════════════════════════════════
# CATEGORIES
# ═══════════════════════════════════════════════════════════════════════════════

CATEGORIES = {
    "markets":    {"label": "Price & Markets",         "icon": "💰", "css": "cat-markets",    "tag": "tag-markets"},
    "regulation": {"label": "Regulation & Compliance", "icon": "📋", "css": "cat-regulation", "tag": "tag-regulation"},
    "supply":     {"label": "Supply & Feedstock",      "icon": "📦", "css": "cat-supply",     "tag": "tag-supply"},
    "trade":      {"label": "Trade & Policy",          "icon": "🌐", "css": "cat-trade",      "tag": "tag-trade"},
    "env":        {"label": "Environmental",           "icon": "🌿", "css": "cat-env",        "tag": "tag-env"},
}

# Classification rules — priority order (first match wins)
CLASSIFY_RULES = [
    ("markets", [
        # Price signals
        "thg price", "thg-preis", "quota price", "quotenpreis", "certificate price",
        "hvo price", "fame price", "ucome price", "biofuel price", "biodiesel price",
        "spot price", "spotpreis", "€/t", "eur/t", "price per tonne", "preis pro tonne",
        "market price", "marktpreis", "pricing", "preisbewegung", "preisanstieg",
        "price rally", "price drop", "price surge", "tallow price", "uco price",
        "rapeseed price", "rapsöl preis", "feedstock price", "rohstoffpreis",
        # Economic indicators
        "economy", "wirtschaft", "inflation", "gdp", "interest rate",
        "investment", "market outlook", "forecast", "prognose",
        "growth", "wachstum", "recession", "konjunktur", "financial result",
        "quarterly", "earnings", "profit", "revenue", "market share",
    ]),
    ("regulation", [
        # Regulatory frameworks
        "red iii", "red3", "bimschg", "bimschv", "nabisy", "thg-quote", "thg quota",
        "certification", "compliance", "iscc", "redcert", "directive", "richtlinie",
        "blending mandate", "mandate", "anforderung", "norm", "gesetz", "law",
        "regulation", "regulierung", "quota allocation", "quota tightening",
        "ble release", "uba enforce", "bundesnetzagentur", "bundesministerium",
        "nabis", "biokraftstoffquote", "greenhouse gas reduction",
        # Certification & fraud
        "iscc suspension", "iscc fraud", "iscc certificate",
        "redcert suspension", "redcert fraud",
        "certificate fraud", "certificate forgery", "fake certificate",
        "fraudulent certificate", "mass balance audit",
        "chain of custody", "nabisy fraud", "biofuel fraud",
        "certification scheme", "certification update", "iscc plus",
        "rspo", "sustainability certification", "double counting",
        "book and claim", "certificate cancellation",
    ]),
    ("supply", [
        # Supply chain & logistics
        "feedstock", "rohstoff", "uco supply", "used cooking oil supply", "supply shortage",
        "tallow supply", "rapeseed supply", "palm oil supply", "production capacity",
        "port disruption", "port strike", "rotterdam port", "antwerp port",
        "barge", "logistics", "logistik", "supply chain", "lieferkette",
        "vessel", "cargo", "harvest", "ernte", "crop yield", "production",
        "herstellung", "low water", "niedrigwasser", "rhine", "rhein",
        # Crop & harvest reports
        "wasde", "crop report", "harvest forecast", "oilseed supply",
        "rapeseed harvest", "sunflower harvest", "soybean harvest",
        "palm oil production", "palm oil output",
        "usda report", "agri bulletin", "crop outlook", "crop estimate",
        "erntebericht", "ernteprognose", "anbaufläche raps",
        "oilseed balance", "vegetable oil production", "fao report",
        "mpob report", "mpob data", "crop condition", "planting progress",
        # Maritime & freight
        "baltic dry", "freight rate", "tanker rate", "bunker price",
        "shipping cost", "freight index", "vessel charter", "demurrage",
        "barge rate", "port congestion", "freight market",
        "vlsfo", "lsfo", "marine fuel price", "ship fuel cost",
        "container rate", "freight disruption", "shipping route",
    ]),
    ("trade", [
        # Demand & trade flows
        "demand", "nachfrage", "import volume", "export volume", "trade flow",
        "consumption", "verbrauch", "buyer", "offtake", "procurement",
        "market demand", "fuel demand", "blending demand", "uptake",
        "import ban", "export ban", "trade restriction", "tariff",
        "import duty", "trade war", "handelskrieg",
        # Anti-dumping & trade defence
        "anti-dumping", "antidumping", "countervailing duty", "trade defence",
        "trade defense", "provisional duty", "definitive duty",
        "trade case biofuel", "trade case biodiesel", "trade case hvo",
        "wto dispute", "import investigation", "import duty biofuel",
        "safeguard measure", "trade remedy", "unfair import",
        "dumping margin", "injury investigation", "eu investigation biofuel",
        # Political & policy
        "policy", "politik", "government", "regierung", "minister",
        "parliament", "eu commission", "european council", "coalition",
        "election", "wahl", "bundesregierung", "bmwk", "bmuv",
        "political", "geopolitic", "sanction", "opec", "g7", "g20",
    ]),
    ("env", [
        "climate", "klima", "emission", "co2", "carbon", "greenhouse",
        "treibhausgas", "sustainability", "nachhaltigkeit", "net zero",
        "decarbonization", "renewable energy", "erneuerbare energie",
        "ets", "carbon market", "emissionshandel", "biodiversity", "deforestation",
    ]),
]

# ── Tier 1: Direct ARA product & market terms ─────────────────────────────────
# Article admitted if it contains ANY of these — they directly name our products,
# feedstocks, or specific regulations.
ARA_DIRECT = {
    # Core biofuel products
    "hvo", "hvo100", "ucome", "biodiesel", "biokraftstoff",
    "biomethane", "biomethan", "bioethanol", "biojet",
    "saf", "sustainable aviation fuel", "renewable diesel",
    "fatty acid methyl ester", "hydrotreated vegetable oil",
    "used cooking oil methyl ester", "fatty acid methyl ester biofuel",
    "biofuel", "biofuels", "biokraft",
    # Feedstocks ARA trades or sources
    "used cooking oil", "gebrauchtes speiseöl",
    "palm fatty acid distillate", "crude palm oil",
    "tallow", "rapeseed oil", "rapeseed", "raps", "rapsöl",
    "animal fat", "tierisches fett", "ucso", "sunflower oil",
    "sonnenblumenöl", "pflanzenöl",
    "oilseed", "ölsaat", "bioenergie",
    # Regulatory & market specifics
    "thg-quote", "thg quote", "thg quota", "treibhausgasminderungsquote",
    "nabisy", "biokraftquote", "blending mandate", "biofuel mandate",
    "red iii", "red3", "bimschg", "bimschv",
    "iscc", "redcert", "ble quota", "ble allocation",
    # ARA logistics hubs
    "ara port", "rotterdam barge", "rhine barge", "antwerp barge",
    # Direct trade actions on biofuels
    "biofuel tariff", "biodiesel tariff", "biofuel anti-dumping",
    "biodiesel anti-dumping", "biofuel import ban", "biofuel sanction",
    # Certification & fraud (direct)
    "iscc", "redcert", "iscc suspension", "certificate fraud", "nabisy fraud",
    "biofuel fraud", "certificate forgery", "mass balance", "double counting",
    # Anti-dumping & trade cases (direct)
    "anti-dumping biodiesel", "countervailing duty biofuel",
    "eu trade defence biofuel", "provisional duty biodiesel",
    # Crop & harvest (direct feedstock signals)
    "wasde", "rapeseed harvest", "sunflower harvest", "oilseed supply",
    "palm oil production", "mpob", "ufop", "fnr biokraftstoff",
    # Freight (direct)
    "bunker biofuel", "barge rate biofuel", "vlsfo", "marine biofuel",
    # Key associations & registries
    "european biodiesel board", "ebb statistics", "bioenergy europe",
    "fediol", "ble nabisy", "ble bimschv",
}

# ── Tier 2: Situational context terms (reference only) ───────────────────────
# NOT used for article filtering. Kept here as documentation of the situational
# factors that shaped the Google News feed query design. All article filtering
# now uses ARA_DIRECT title matching only (see _passes_kw_strict).
ARA_SITUATIONAL = {
    # Feedstock-producing country events (supply chain origin)
    "indonesia export ban", "indonesia palm oil", "malaysia palm oil",
    "ukraine grain", "ukraine crop", "ukraine rapeseed", "ukraine sunflower",
    "ukraine oilseed", "ukraine export", "ukraine harvest",
    "black sea grain", "black sea export", "black sea shipping",
    "russia sanction grain", "russia grain export",
    "china uco", "china cooking oil export", "china used cooking oil",
    "argentina soy", "brazil soy",
    # Shipping & logistics disruptions (specific routes/events)
    "red sea attack", "red sea disruption", "red sea shipping", "red sea tanker",
    "suez canal closure", "suez canal disruption", "suez blockage", "suez transit",
    "panama canal water", "panama canal drought", "panama canal restriction",
    "rotterdam strike", "antwerp strike", "port strike europe",
    "rhine low water", "rhine water level", "niedrigwasser rhein",
    "barge disruption", "tanker diversion", "shipping reroute",
    "cape of good hope diversion",
    # Wars & conflicts with commodity market impact
    "russia ukraine war", "ukraine war", "russia war",
    "middle east conflict", "iran sanction", "russia sanction",
    "fertilizer sanction",
    # EU regulations indirectly affecting feedstocks & trade
    "eudr", "eu deforestation", "deforestation regulation",
    "cbam", "carbon border adjustment",
    "refueleu", "refuel eu", "fueleu", "fuel eu maritime",
    "corsia", "fit for 55", "fitfor55",
    "imo 2050", "imo decarbonization", "marpol biofuel",
    # Environmental incidents affecting port/fuel operations
    "ölpest", "port pollution", "tanker spill", "contamination fuel",
    # Agricultural & weather events affecting feedstock harvests
    "drought rapeseed", "drought sunflower", "drought oilseed",
    "crop failure europe", "oilseed crop failure",
    "ernte ausfall", "dürre ernte", "ernte prognose",
    "rapeseed yield", "sunflower yield", "palm oil yield",
    "oilseed forecast",
    # Policy changes with indirect biofuel market impact
    "palm oil ban", "palm oil sanction",
    "waste cooking oil regulation", "fuel carbon levy",
    # Indonesia domestic biodiesel mandate (B35/B40 consumes domestic palm → less export)
    "indonesia b35", "indonesia b40", "indonesia biodiesel mandate",
    "indonesia domestic biofuel", "pertamina biofuel",
    # US Renewable Fuel Standard — affects global UCO/biofuel demand
    "renewable fuel standard", "rfs waiver", "epa rfs", "rin price",
    "d4 rin", "d5 rin", "d6 rin", "cellulosic biofuel",
    # Crop disease / pest events
    "blackleg rapeseed", "clubroot rapeseed", "flea beetle rapeseed",
    "palm oil disease", "oil palm disease",
    # Shipping fuel regulation driving biofuel demand
    "imo 2020", "imo 2030", "imo 2050", "marpol annex",
    "shipping decarbonization", "marine biofuel demand",
    # Trade route risk
    "hormuz strait", "bab el-mandeb", "cape of good hope route",
    # Competitor/market events
    "neste biofuel", "total biofuel", "bp biofuel", "shell biofuel",
    "verbio biofuel", "marquard bahls", "oiltanking",
}

REGION_CSS = {"dach": "reg-dach", "europe": "reg-europe", "global": "reg-global"}
REGION_LABELS = {"dach": "DACH", "europe": "Europe", "global": "Global"}


def classify(title: str, summary: str, fallback: str = "markets") -> str:
    text = f"{title} {summary}".lower()
    for cat, kws in CLASSIFY_RULES:
        if any(kw in text for kw in kws):
            return cat
    return fallback


def _passes_kw_strict(title: str) -> bool:
    """Universal gate — an ARA_DIRECT term must appear in the article title."""
    return any(kw in title.lower() for kw in ARA_DIRECT)


# Off-topic signals — if any of these appear in the title, the article is rejected
# regardless of keyword match (safety net for lifestyle/entertainment content).
BLOCKLIST = {
    # Known false-positive acronym collisions
    "hall of fame",        # "fame" acronym collision
    "uco bank",            # "uco" acronym collision (United Commercial Bank)
    # Food & restaurant context (tallow/rapeseed appear in food media)
    "fast food",
    "food chain using",
    "restaurant chain using",
    "health benefits of",
    "how to cook",
    "cooking with",
    # Entertainment & lifestyle (EN)
    "celebrity", "horoscope", "star sign",
    "film review", "movie review", "box office",
    "michelin star", "restaurant review",
    "weight loss", "diet plan",
    "fashion week", "fashion show",
    "beauty tips", "skincare tips",
    # German equivalents
    "promi", "horoskop", "filmkritik", "modewoche",
    "kochrezept", "rezepte", "abnehmen", "gesundheitstipp",
}


def _is_blocked(title: str) -> bool:
    t = title.lower()
    return any(kw in t for kw in BLOCKLIST)


# ═══════════════════════════════════════════════════════════════════════════════
# FEED SOURCES
# ═══════════════════════════════════════════════════════════════════════════════

def _gn(q: str, lang: str = "en", country: str = "US") -> str:
    return f"https://news.google.com/rss/search?q={quote(q)}+when:7d&hl={lang}&gl={country}&ceid={country}:{lang}"


FEED_SOURCES = [
    # ── DACH — Government & Regulatory ───────────────────────────────────────
    {"name": "Umweltbundesamt (UBA)", "short": "UBA",
     "url": "https://www.umweltbundesamt.de/service/presse/pressemitteilungen/rss.xml",
     "region": "dach", "lang": "de", "filter": True, "default_cat": "regulation"},
    {"name": "Bundesnetzagentur", "short": "BNetzA",
     "url": "https://www.bundesnetzagentur.de/SharedDocs/RSS/DE/Presse.xml",
     "region": "dach", "lang": "de", "filter": True, "default_cat": "regulation"},
    {"name": "BMWK", "short": "BMWK",
     "url": "https://www.bmwk.de/SiteGlobals/Functions/RSSFeed/DE/RSSNewsfeed/RSSNewsfeed_Presse.xml",
     "region": "dach", "lang": "de", "filter": True, "default_cat": "trade"},
    {"name": "BMUV", "short": "BMUV",
     "url": "https://www.bmuv.de/service/presse/pressemitteilungen/rss",
     "region": "dach", "lang": "de", "filter": True, "default_cat": "env"},

    # ── DACH — News Media ─────────────────────────────────────────────────────
    {"name": "Zeit Online — Wirtschaft", "short": "ZEIT",
     "url": "https://newsfeed.zeit.de/wirtschaft/index",
     "region": "dach", "lang": "de", "filter": True, "default_cat": "markets"},
    {"name": "Spiegel — Wirtschaft", "short": "Spiegel",
     "url": "https://www.spiegel.de/wirtschaft/index.rss",
     "region": "dach", "lang": "de", "filter": True, "default_cat": "markets"},
    {"name": "Handelsblatt", "short": "Handelsblatt",
     "url": "https://www.handelsblatt.com/contentexport/feed/schlagzeilen",
     "region": "dach", "lang": "de", "filter": True, "default_cat": "markets"},

    # ── DACH — Google News surveillance ──────────────────────────────────────
    {"name": "GN: THG-Quote & NABISY", "short": "Google News DE",
     "url": _gn('("THG-Quote" OR "NABISY" OR "BImSchG" OR "Biokraftstoffquote") (Preis OR Markt OR Regulierung OR Gesetz OR Änderung)', "de", "DE"),
     "region": "dach", "lang": "de", "filter": True, "default_cat": "regulation"},
    {"name": "GN: HVO & Biodiesel DE", "short": "Google News DE",
     "url": _gn('(HVO OR "HVO100" OR Biodiesel OR FAME OR UCOME OR Biokraftstoff) (Preis OR Markt OR Handel OR Versorgung OR Produktion OR Import OR Export)', "de", "DE"),
     "region": "dach", "lang": "de", "filter": True, "default_cat": "markets"},
    {"name": "GN: Rohstoffe & Feedstocks DE", "short": "Google News DE",
     "url": _gn('(Rapsöl OR "gebrauchtes Speiseöl" OR Talg OR "tierisches Fett" OR PFAD) (Preis OR Versorgung OR Ernte OR Handel OR Mangel)', "de", "DE"),
     "region": "dach", "lang": "de", "filter": True, "default_cat": "supply"},
    {"name": "GN: Klimapolitik & Biokraft DE", "short": "Google News DE",
     "url": _gn('(Biokraftstoff OR Biodiesel OR HVO OR "erneuerbare Kraftstoffe") (Klimaschutz OR Emissionshandel OR CO2 OR Treibhausgas)', "de", "DE"),
     "region": "dach", "lang": "de", "filter": True, "default_cat": "env"},

    # ── Europe — Specialist biofuel & energy press ────────────────────────────
    {"name": "Euractiv Energy", "short": "Euractiv",
     "url": "https://www.euractiv.com/sections/energy/feed/",
     "region": "europe", "lang": "en", "filter": True, "default_cat": "trade"},
    {"name": "Carbon Pulse", "short": "Carbon Pulse",
     "url": "https://carbon-pulse.com/feed/",
     "region": "europe", "lang": "en", "filter": True, "default_cat": "markets"},
    {"name": "ICIS Biofuels & Bioenergy", "short": "ICIS",
     "url": "https://www.icis.com/explore/resources/news/rss/?topic=Biofuels%20and%20Bioenergy",
     "region": "europe", "lang": "en", "filter": True, "default_cat": "markets"},
    {"name": "European Environment Agency (EEA)", "short": "EEA",
     "url": "https://www.eea.europa.eu/news/news-feed.rss",
     "region": "europe", "lang": "en", "filter": True, "default_cat": "env"},
    {"name": "Euractiv Agriculture & Food", "short": "Euractiv Agri",
     "url": "https://www.euractiv.com/sections/agriculture-food/feed/",
     "region": "europe", "lang": "en", "filter": True, "default_cat": "supply"},

    # ── Europe — Google News surveillance ─────────────────────────────────────
    {"name": "GN: EU RED III & Biofuel Mandates", "short": "Google News EU",
     "url": _gn('(biofuel OR biodiesel OR HVO OR FAME OR UCOME OR biomethane) ("RED III" OR directive OR mandate OR regulation OR policy OR compliance)', "en", "GB"),
     "region": "europe", "lang": "en", "filter": True, "default_cat": "regulation"},
    {"name": "GN: UCO & Feedstock Prices EU", "short": "Google News EU",
     "url": _gn('("used cooking oil" OR UCO OR rapeseed OR tallow OR PFAD OR "animal fat") (price OR supply OR shortage OR export OR import OR harvest)', "en", "GB"),
     "region": "europe", "lang": "en", "filter": True, "default_cat": "supply"},
    {"name": "GN: ARA Ports & Rhine Logistics", "short": "Google News EU",
     "url": _gn('(Rotterdam OR Antwerp OR Amsterdam OR "ARA port" OR "Rhine barge") (biofuel OR biodiesel OR HVO OR FAME OR cargo OR disruption OR freight)', "en", "GB"),
     "region": "europe", "lang": "en", "filter": True, "default_cat": "supply"},
    {"name": "GN: EU Biofuel Trade & Tariffs", "short": "Google News EU",
     "url": _gn('(biofuel OR biodiesel OR HVO OR UCOME) (tariff OR "anti-dumping" OR import OR export OR "trade restriction" OR ban)', "en", "GB"),
     "region": "europe", "lang": "en", "filter": True, "default_cat": "trade"},
    {"name": "GN: EU Carbon & Biofuel Credits", "short": "Google News EU",
     "url": _gn('(biofuel OR biodiesel OR "renewable fuel" OR HVO) ("carbon market" OR ETS OR "emission trading" OR "carbon credit" OR "carbon price")', "en", "GB"),
     "region": "europe", "lang": "en", "filter": True, "default_cat": "markets"},

    # ── Global — Specialist & wire sources ───────────────────────────────────
    {"name": "Biofuels International", "short": "Biofuels Int'l",
     "url": "https://biofuels-news.com/feed/",
     "region": "global", "lang": "en", "filter": True, "default_cat": "markets"},
    {"name": "Reuters — Energy & Environment", "short": "Reuters",
     "url": "https://feeds.reuters.com/reuters/environment",
     "region": "global", "lang": "en", "filter": True, "default_cat": "env"},
    {"name": "Reuters — Business", "short": "Reuters Biz",
     "url": "https://feeds.reuters.com/reuters/businessNews",
     "region": "global", "lang": "en", "filter": True, "default_cat": "markets"},
    {"name": "IEA News", "short": "IEA",
     "url": "https://www.iea.org/news.xml",
     "region": "global", "lang": "en", "filter": True, "default_cat": "markets"},
    {"name": "UNFCCC", "short": "UNFCCC",
     "url": "https://unfccc.int/rss/news",
     "region": "global", "lang": "en", "filter": True, "default_cat": "env"},
    {"name": "Renewable Energy World", "short": "REW",
     "url": "https://www.renewableenergyworld.com/feed/",
     "region": "global", "lang": "en", "filter": True, "default_cat": "markets"},

    # ── Global — Google News surveillance ─────────────────────────────────────
    {"name": "GN: HVO & FAME Global Trade", "short": "Google News",
     "url": _gn('(HVO OR FAME OR UCOME OR biodiesel OR "used cooking oil") (price OR market OR trade OR import OR export OR tariff OR "anti-dumping")', "en", "US"),
     "region": "global", "lang": "en", "filter": True, "default_cat": "markets"},
    {"name": "GN: UCO & Tallow Supply Global", "short": "Google News",
     "url": _gn('("used cooking oil" OR UCO OR tallow OR PFAD OR "animal fat") (price OR supply OR shortage OR harvest OR China OR Indonesia OR Malaysia OR export)', "en", "US"),
     "region": "global", "lang": "en", "filter": True, "default_cat": "supply"},
    {"name": "GN: SAF & Biojet Demand", "short": "Google News",
     "url": _gn('(SAF OR "sustainable aviation fuel" OR biojet OR "aviation biofuel") (mandate OR blending OR price OR supply OR production OR regulation)', "en", "US"),
     "region": "global", "lang": "en", "filter": True, "default_cat": "trade"},
    {"name": "GN: Biofuel Commodity Prices", "short": "Google News",
     "url": _gn('(biofuel OR biodiesel OR HVO OR "renewable diesel") (price OR commodity OR market OR futures OR spot)', "en", "US"),
     "region": "global", "lang": "en", "filter": True, "default_cat": "markets"},
    {"name": "GN: Biofuel Policy & Geopolitics", "short": "Google News",
     "url": _gn('(biofuel OR biodiesel OR HVO OR "renewable fuel") (sanction OR "trade war" OR tariff OR "anti-dumping" OR ban OR government OR policy)', "en", "US"),
     "region": "global", "lang": "en", "filter": True, "default_cat": "trade"},

    # ── Industry Associations & Statistical Bodies ────────────────────────────
    {"name": "Bioenergy Europe", "short": "Bioenergy EU",
     "url": "https://bioenergyeurope.org/articles.html?format=feed&type=rss",
     "region": "europe", "lang": "en", "filter": True, "default_cat": "regulation"},
    {"name": "EU DG AGRI — Agriculture News", "short": "EU DG AGRI",
     "url": "https://agriculture.ec.europa.eu/news/rss_en",
     "region": "europe", "lang": "en", "filter": True, "default_cat": "supply"},
    {"name": "FAO — Food & Agriculture", "short": "FAO",
     "url": "https://www.fao.org/news/rss-feed/en/",
     "region": "global", "lang": "en", "filter": True, "default_cat": "supply"},
    {"name": "EU Trade Defence (Anti-Dumping)", "short": "EU Trade",
     "url": "https://trade.ec.europa.eu/tdi/ajax.cfm?action=RSS",
     "region": "europe", "lang": "en", "filter": True, "default_cat": "trade"},
    {"name": "US EPA — Fuels & RFS", "short": "US EPA",
     "url": "https://www.epa.gov/feeds/announcements.rss",
     "region": "global", "lang": "en", "filter": True, "default_cat": "regulation"},

    # ── Google News — Industry Associations & Statistical Reports ────────────
    {"name": "GN: EBB & Biodiesel Statistics", "short": "Google News",
     "url": _gn('("European Biodiesel Board" OR EBB OR "UFOP" OR "Bioenergy Europe") (biodiesel OR biofuel OR HVO OR statistics OR production OR capacity OR market)', "en", "GB"),
     "region": "europe", "lang": "en", "filter": True, "default_cat": "markets"},
    {"name": "GN: UFOP Raps & Biokraftstoffe", "short": "Google News DE",
     "url": _gn('(UFOP OR "FNR" OR "Bioenergy Europe") (Raps OR Biokraftstoff OR Biodiesel OR HVO OR Markt OR Preis)', "de", "DE"),
     "region": "dach", "lang": "de", "filter": True, "default_cat": "supply"},
    {"name": "GN: BLE NABISY Quota Allocations", "short": "Google News DE",
     "url": _gn('(BLE OR NABISY OR "Bundesanstalt für Landwirtschaft") (Biokraftstoff OR THG-Quote OR Quotenallokation OR BImSchV OR Zertifikat)', "de", "DE"),
     "region": "dach", "lang": "de", "filter": True, "default_cat": "regulation"},

    # ── Google News — Anti-Dumping & Trade Cases ─────────────────────────────
    {"name": "GN: Anti-Dumping Biodiesel & HVO", "short": "Google News EU",
     "url": _gn('("anti-dumping" OR "countervailing duty" OR "trade defence" OR "trade remedy") (biodiesel OR HVO OR biofuel OR "used cooking oil" OR "vegetable oil")', "en", "GB"),
     "region": "europe", "lang": "en", "filter": True, "default_cat": "trade"},
    {"name": "GN: EU Trade Cases Biofuel", "short": "Google News EU",
     "url": _gn('("EU investigation" OR "European Commission" OR "provisional duty" OR "definitive duty") (biodiesel OR biofuel OR HVO OR UCOME OR "used cooking oil")', "en", "GB"),
     "region": "europe", "lang": "en", "filter": True, "default_cat": "trade"},
    {"name": "GN: US EPA RFS & RIN Prices", "short": "Google News",
     "url": _gn('(EPA OR "renewable fuel standard" OR RFS OR "RIN price" OR "D4 RIN" OR "D6 RIN") (biofuel OR biodiesel OR "used cooking oil" OR UCO OR waiver)', "en", "US"),
     "region": "global", "lang": "en", "filter": True, "default_cat": "regulation"},

    # ── Google News — Crop & Harvest Reports ─────────────────────────────────
    {"name": "GN: USDA WASDE Oilseeds", "short": "Google News",
     "url": _gn('(WASDE OR "USDA report" OR "world agricultural supply" OR "oilseed supply") (rapeseed OR soybean OR "sunflower oil" OR "palm oil" OR "vegetable oil")', "en", "US"),
     "region": "global", "lang": "en", "filter": True, "default_cat": "supply"},
    {"name": "GN: EU Rapeseed & Sunflower Harvest", "short": "Google News EU",
     "url": _gn('(rapeseed OR canola OR "sunflower oil" OR "vegetable oil") (harvest OR yield OR production OR crop OR forecast OR shortage OR surplus) Europe', "en", "GB"),
     "region": "europe", "lang": "en", "filter": True, "default_cat": "supply"},
    {"name": "GN: Malaysia MPOB Palm Oil Data", "short": "Google News",
     "url": _gn('(MPOB OR "Malaysia palm oil" OR "palm oil board") (production OR export OR stock OR inventory OR price OR monthly OR supply)', "en", "US"),
     "region": "global", "lang": "en", "filter": True, "default_cat": "supply"},
    {"name": "GN: Indonesia Biodiesel Mandate B35/B40", "short": "Google News",
     "url": _gn('Indonesia (B35 OR B40 OR "biodiesel mandate" OR "domestic biofuel" OR "palm oil mandate" OR Pertamina) (biofuel OR biodiesel OR "palm oil" OR export OR policy)', "en", "US"),
     "region": "global", "lang": "en", "filter": True, "default_cat": "trade"},

    # ── Google News — Certification & Fraud ──────────────────────────────────
    {"name": "GN: ISCC & REDcert News", "short": "Google News",
     "url": _gn('(ISCC OR REDcert OR "ISCC PLUS" OR "mass balance" OR "chain of custody") (biofuel OR biodiesel OR HVO OR suspension OR fraud OR update OR certification)', "en", "US"),
     "region": "global", "lang": "en", "filter": True, "default_cat": "regulation"},
    {"name": "GN: Biofuel Fraud & Certificate Forgery", "short": "Google News",
     "url": _gn('(biofuel OR biodiesel OR "used cooking oil" OR HVO) (fraud OR forgery OR "fake certificate" OR "false claims" OR investigation OR "double counting" OR scandal)', "en", "US"),
     "region": "global", "lang": "en", "filter": True, "default_cat": "regulation"},

    # ── Google News — Maritime & Freight ─────────────────────────────────────
    {"name": "GN: Baltic Freight & Tanker Rates", "short": "Google News",
     "url": _gn('("Baltic Dry" OR "tanker rate" OR "freight rate" OR "bunker price" OR VLSFO OR "marine fuel") (commodity OR biofuel OR "vegetable oil" OR "used cooking oil" OR shipping)', "en", "GB"),
     "region": "global", "lang": "en", "filter": True, "default_cat": "supply"},
    {"name": "GN: IMO & Maritime Fuel Regulations", "short": "Google News",
     "url": _gn('(IMO OR MARPOL OR "FuelEU Maritime" OR "maritime decarbonization") (biofuel OR biomethane OR "bio-LNG" OR "green fuel" OR methanol OR "renewable fuel")', "en", "GB"),
     "region": "global", "lang": "en", "filter": True, "default_cat": "supply"},

    # ── Situational / Indirect Impact Surveillance ────────────────────────────
    # These feeds track events that don't name ARA products directly but
    # materially affect feedstock supply, logistics, pricing, or regulations.

    # Feedstock origin: Ukraine & Black Sea (rapeseed, sunflower oil)
    {"name": "GN: Ukraine & Black Sea — Oils & Grains", "short": "Google News",
     "url": _gn('(Ukraine OR "Black Sea") (rapeseed OR "sunflower oil" OR "vegetable oil" OR grain OR export OR harvest OR war OR sanction OR blockade)', "en", "US"),
     "region": "global", "lang": "en", "filter": True, "default_cat": "supply"},

    # Feedstock origin: Indonesia & Malaysia (palm oil, PFAD)
    {"name": "GN: Indonesia & Malaysia — Palm Oil Policy", "short": "Google News",
     "url": _gn('(Indonesia OR Malaysia) ("palm oil" OR PFAD OR "palm fatty acid" OR "vegetable oil") (export OR ban OR tax OR policy OR sanction OR restriction OR quota)', "en", "US"),
     "region": "global", "lang": "en", "filter": True, "default_cat": "supply"},

    # Feedstock origin: China UCO exports
    {"name": "GN: China — UCO & Cooking Oil Export", "short": "Google News",
     "url": _gn('China ("used cooking oil" OR UCO OR "cooking oil" OR "waste oil") (export OR ban OR restriction OR regulation OR policy OR supply)', "en", "US"),
     "region": "global", "lang": "en", "filter": True, "default_cat": "supply"},

    # Logistics: Red Sea, Suez, Panama — shipping disruptions
    {"name": "GN: Shipping Disruptions — Red Sea & Suez", "short": "Google News",
     "url": _gn('("Red Sea" OR "Suez Canal" OR "Panama Canal") (shipping OR disruption OR attack OR closure OR freight OR vessel OR tanker OR commodity)', "en", "US"),
     "region": "global", "lang": "en", "filter": True, "default_cat": "supply"},

    # EU Deforestation Regulation — affects palm/soy feedstock sourcing
    {"name": "GN: EUDR — EU Deforestation Regulation", "short": "Google News EU",
     "url": _gn('(EUDR OR "EU deforestation" OR "deforestation regulation") (palm OR soy OR biofuel OR feedstock OR supply OR compliance OR commodity)', "en", "GB"),
     "region": "europe", "lang": "en", "filter": True, "default_cat": "regulation"},

    # EU Climate Package — fit for 55, CBAM, ReFuelEU
    {"name": "GN: Fit for 55 & CBAM — Biofuel Impact", "short": "Google News EU",
     "url": _gn('("fit for 55" OR CBAM OR "carbon border" OR ReFuelEU OR "FuelEU Maritime") (biofuel OR biodiesel OR fuel OR trade OR import OR cost OR compliance)', "en", "GB"),
     "region": "europe", "lang": "en", "filter": True, "default_cat": "regulation"},

    # IMO / Maritime fuel regulations driving marine biofuel demand
    {"name": "GN: IMO & Maritime Decarbonization", "short": "Google News",
     "url": _gn('(IMO OR MARPOL OR "maritime decarbonization" OR "shipping emissions") (biofuel OR "bio-LNG" OR biomethane OR "renewable fuel" OR "green fuel" OR methanol)', "en", "US"),
     "region": "global", "lang": "en", "filter": True, "default_cat": "trade"},

    # Wars & sanctions with commodity market impact
    {"name": "GN: Wars & Sanctions — Commodity Impact", "short": "Google News",
     "url": _gn('(war OR sanction OR conflict OR embargo) ("vegetable oil" OR "cooking oil" OR rapeseed OR tallow OR "palm oil" OR grain OR "energy commodity")', "en", "US"),
     "region": "global", "lang": "en", "filter": True, "default_cat": "trade"},

    # Droughts, floods & weather events hitting feedstock harvests
    {"name": "GN: Weather & Crop Events — Feedstocks", "short": "Google News",
     "url": _gn('(drought OR flood OR frost OR "crop failure" OR "harvest shortfall" OR heatwave) (rapeseed OR "sunflower oil" OR soybean OR "palm oil" OR "vegetable oil" OR "used cooking oil")', "en", "US"),
     "region": "global", "lang": "en", "filter": True, "default_cat": "supply"},

    # Pollution incidents or environmental rules hitting port/fuel operations
    {"name": "GN: Environmental Incidents & Fuel Regulations", "short": "Google News",
     "url": _gn('("oil spill" OR contamination OR pollution OR "environmental incident") (Rotterdam OR Antwerp OR Amsterdam OR port OR tanker OR biofuel OR "fuel storage")', "en", "GB"),
     "region": "europe", "lang": "en", "filter": True, "default_cat": "env"},
]


# ═══════════════════════════════════════════════════════════════════════════════
# DATA LAYER
# ═══════════════════════════════════════════════════════════════════════════════

def _parse_dt(entry) -> datetime | None:
    for attr in ("published_parsed", "updated_parsed"):
        val = getattr(entry, attr, None)
        if val:
            try:
                return datetime(*val[:6], tzinfo=timezone.utc)
            except Exception:
                pass
    if DATEUTIL:
        for attr in ("published", "updated"):
            val = getattr(entry, attr, "")
            if val:
                try:
                    dt = dateparser.parse(val)
                    if dt:
                        return dt.astimezone(timezone.utc) if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
                except Exception:
                    pass
    return None


def _fmt(dt: datetime | None) -> str:
    if not dt:
        return "n.d."
    secs = (datetime.now(timezone.utc) - dt).total_seconds()
    if secs < 3600:   return f"{int(secs/60)}m ago"
    if secs < 86400:  return f"{int(secs/3600)}h ago"
    if secs < 604800: return f"{int(secs/86400)}d ago"
    return dt.strftime("%d %b %Y")


def _age(dt: datetime | None) -> float:
    return (datetime.now(timezone.utc) - dt).total_seconds() if dt else float("inf")


def _clean(title: str, is_gn: bool) -> str:
    return re.sub(r"\s+-\s+[^-]+$", "", title).strip() if is_gn else title.strip()


def _pub(title: str, fallback: str, is_gn: bool) -> str:
    if is_gn:
        m = re.search(r"\s+-\s+([^-]+)$", title)
        return m.group(1).strip() if m else fallback
    return fallback


def _strip_html(s: str) -> str:
    return re.sub(r"<[^>]+>", "", s or "").strip()


def _uid(s: str) -> str:
    return hashlib.md5(s.encode()).hexdigest()


def _fetch_single(url: str, name: str, do_filter: bool, region: str, lang: str, default_cat: str) -> list[dict]:
    """Fetch one RSS feed. No cache decorator — called in parallel inside cached load_all()."""
    try:
        feed = feedparser.parse(url, request_headers={"User-Agent": "Mozilla/5.0 ARA-Intelligence/4.0"})
        if feed.bozo and not feed.entries:
            return []
        is_gn = "news.google.com" in url
        out = []
        for e in feed.entries[:40]:
            raw = e.get("title", "").strip()
            if not raw:
                continue
            summary = _strip_html(e.get("summary", e.get("description", "")))
            link  = e.get("link", "")
            title = _clean(raw, is_gn)
            pub   = _pub(raw, name, is_gn)
            if _is_blocked(title):
                continue
            if do_filter and not _passes_kw_strict(title):
                continue
            dt  = _parse_dt(e)
            age = _age(dt)
            cat = classify(title, summary, default_cat)
            out.append({
                "title":    title,
                "summary":  summary[:360] if summary else "",
                "url":      link,
                "source":   name,
                "pub":      pub,
                "date":     dt,
                "date_str": _fmt(dt),
                "is_today": age < 86400,
                "is_week":  age < 604800,
                "is_month": age < 2592000,
                "cat":      cat,
                "region":   region,
                "lang":     lang,
                "is_gn":    is_gn,
                "_uid":     _uid(link or raw),
            })
        return out
    except Exception:
        return []


def _fetch_src(src: dict) -> tuple[str, list[dict]]:
    """Unpack a source dict for ThreadPoolExecutor.map()."""
    return src["name"], _fetch_single(
        src["url"], src["name"], src["filter"],
        src["region"], src["lang"], src["default_cat"],
    )


@st.cache_data(ttl=600, show_spinner=False)
def load_all() -> tuple[list[dict], dict[str, int]]:
    seen: set[str] = set()
    seen_titles: set[str] = set()
    articles: list[dict] = []
    feed_stats: dict[str, int] = {}

    with ThreadPoolExecutor(max_workers=min(32, len(FEED_SOURCES))) as ex:
        for name, items in ex.map(_fetch_src, FEED_SOURCES):
            feed_stats[name] = len(items)
            for item in items:
                # Deduplicate by URL hash AND by normalised title (catches same article
                # from multiple regional Google News feeds with different redirect URLs).
                title_key = " ".join(item["title"].lower().split())[:120]
                if item["_uid"] not in seen and title_key not in seen_titles:
                    seen.add(item["_uid"])
                    seen_titles.add(title_key)
                    articles.append(item)

    articles.sort(
        key=lambda x: x["date"] if x["date"] else datetime.min.replace(tzinfo=timezone.utc),
        reverse=True,
    )
    return articles, feed_stats


@st.cache_data(ttl=3600, show_spinner=False)
def xlate(text: str, target: str) -> str:
    if not TRANSLATE_AVAILABLE or not text:
        return text
    try:
        return GoogleTranslator(source="auto", target=target).translate(text[:4999]) or text
    except Exception:
        return text


# ═══════════════════════════════════════════════════════════════════════════════
# UI COMPONENTS
# ═══════════════════════════════════════════════════════════════════════════════

def render_header(dark: bool):
    icon = "☀️" if dark else "🌙"
    mode = "Light mode" if dark else "Dark mode"
    st.markdown("""
<div class="ara-header">
  <div class="ara-brand">
    <div class="ara-brand-name">ARA Commodities</div>
    <div class="ara-brand-sub">News Update</div>
  </div>
  <div style="flex:1"></div>
  <div class="live-pill"><span class="live-dot"></span>LIVE</div>
</div>
""", unsafe_allow_html=True)

    # Controls row below header
    c1, c2, c3, c4, c5 = st.columns([4, 1.1, 1.1, 0.8, 0.8])
    with c1:
        search = st.text_input(
            "",
            placeholder="🔍  Search — HVO, THG-Quote, UCO, Rotterdam, RED III, rapeseed, tariff…",
            label_visibility="collapsed",
            key="search",
        )
    with c2:
        region = st.selectbox("Region", ["All Regions", "DACH", "Europe", "Global"], label_visibility="collapsed", key="region_sel")
    with c3:
        lang_sel = st.selectbox("Language", ["Both", "English only", "Deutsch only"], label_visibility="collapsed", key="lang_sel")
    with c4:
        if st.button(f"{icon} {mode}", use_container_width=True):
            st.session_state.dark = not st.session_state.dark
            st.rerun()
    with c5:
        if st.button("🔄 Refresh", use_container_width=True):
            load_all.clear()
            st.rerun()

    return search, region, lang_sel


def render_category_pills(articles: list[dict]) -> str:
    counts: dict[str, int] = {}
    for a in articles:
        counts[a["cat"]] = counts.get(a["cat"], 0) + 1

    active = st.session_state.get("active_cat", "All")
    visible = [("All", "📰", "All", len(articles))] + [
        (k, m["icon"], m["label"], counts.get(k, 0))
        for k, m in CATEGORIES.items() if counts.get(k, 0) > 0
    ]

    cols = st.columns(len(visible))
    for col, (key, icon, label, count) in zip(cols, visible):
        with col:
            if st.button(
                f"{icon} {label}  {count}",
                key=f"_pill_{key}",
                type="primary" if active == key else "secondary",
                use_container_width=True,
            ):
                st.session_state.active_cat = key
                st.rerun()

    return active


def render_stats(articles: list[dict]):
    today  = sum(1 for a in articles if a["is_today"])
    by_cat = {k: sum(1 for a in articles if a["cat"] == k) for k in CATEGORIES}
    by_reg = {r: sum(1 for a in articles if a["region"] == r) for r in ("dach", "europe", "global")}

    data = [
        (len(articles), "Total Articles",        "stat-accent"),
        (today,          "Today",                 ""),
        (by_reg["dach"], "DACH",                  ""),
        (by_reg["europe"], "Europe",              ""),
        (by_reg["global"], "Global",              ""),
        (by_cat.get("price",0), "Price & Markets",""),
        (by_cat.get("reg",0),   "Regulations",    ""),
    ]
    cols = st.columns(len(data))
    for col, (num, lbl, cls) in zip(cols, data):
        col.markdown(
            f'<div class="stat-card"><div class="stat-num {cls}">{num}</div>'
            f'<div class="stat-label">{lbl}</div></div>',
            unsafe_allow_html=True,
        )
    st.markdown("<div style='height:4px'></div>", unsafe_allow_html=True)


def render_card(a: dict, xlate_to: str | None):
    cat  = CATEGORIES.get(a["cat"], CATEGORIES["markets"])
    rlbl = REGION_LABELS.get(a["region"], "Global")
    rcss = REGION_CSS.get(a["region"], "reg-global")

    title   = xlate(a["title"],   xlate_to) if xlate_to and a["lang"] != xlate_to else a["title"]
    summary = xlate(a["summary"], xlate_to) if xlate_to and a["lang"] != xlate_to and a["summary"] else a["summary"]

    today_badge = '<span class="today-flash">Today</span> ' if a["is_today"] else ""
    gn_note     = ' <span style="font-size:9px;opacity:.45;">via Google News</span>' if a["is_gn"] else ""

    st.markdown(f"""
<div class="news-card {cat['css']}">
  <div class="card-top">
    <span class="cat-tag {cat['tag']}">{cat['icon']} {cat['label']}</span>
    <span class="region-tag {rcss}">{rlbl}</span>
  </div>
  <div class="news-title">
    {today_badge}<a href="{a['url']}" target="_blank" rel="noopener noreferrer">{title}</a>
  </div>
  {f'<div class="news-summary">{summary}</div>' if summary else ''}
  <div class="card-meta">
    <span class="meta-source">📰 {a['pub']}</span>
    <span class="meta-sep">·</span>
    <span>{a['date_str']}</span>
    <span class="meta-sep">·</span>
    <span class="lang-dot">{a['lang'].upper()}</span>
    {gn_note}
  </div>
</div>
""", unsafe_allow_html=True)


def render_grid(articles: list[dict], xlate_to: str | None):
    if not articles:
        st.markdown("""
<div class="no-results">
  <span>🔍</span>
  No articles match your current filters.<br>
  <small>Try a different region, category, or time range — or refresh the feeds.</small>
</div>""", unsafe_allow_html=True)
        return

    order = list(CATEGORIES.keys())
    grouped: dict[str, list] = {k: [] for k in order}
    for a in articles:
        grouped.setdefault(a["cat"], []).append(a)

    for code in order:
        items = grouped.get(code, [])
        if not items:
            continue
        m = CATEGORIES[code]
        st.markdown(
            f'<div class="sec-head">{m["icon"]} {m["label"]}'
            f'<span class="sec-head-count">{len(items)}</span></div>',
            unsafe_allow_html=True,
        )
        c1, c2 = st.columns(2, gap="medium")
        for i, art in enumerate(items[:48]):
            with (c1 if i % 2 == 0 else c2):
                render_card(art, xlate_to)
        if len(items) > 48:
            st.markdown(
                f'<div style="text-align:center;padding:8px 0 4px;font-size:11.5px;color:#7A9BBE;">'
                f'+ {len(items) - 48} more — use search or filters to narrow results</div>',
                unsafe_allow_html=True,
            )


# ═══════════════════════════════════════════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════════════════════════════════════════

def main():
    dark = st.session_state.dark
    inject_css(dark)

    search, region_sel, lang_sel = render_header(dark)

    # ── Load data ─────────────────────────────────────────────────────────────
    with st.spinner("Fetching live intelligence feeds…"):
        all_articles, feed_stats = load_all()

    # ── Category pills ────────────────────────────────────────────────────────
    st.markdown("<div style='height:6px'></div>", unsafe_allow_html=True)
    active_cat = render_category_pills(all_articles)
    st.markdown("<div style='height:2px'></div>", unsafe_allow_html=True)

    # ── Filter logic ──────────────────────────────────────────────────────────
    region_map = {"DACH": "dach", "Europe": "europe", "Global": "global"}
    lang_map   = {"English only": "en", "Deutsch only": "de"}
    xlate_to   = {"English only": "en", "Deutsch only": "de"}.get(lang_sel) if TRANSLATE_AVAILABLE else None

    def filter_pool(pool: list[dict]) -> list[dict]:
        out = pool
        if search:
            q = search.lower()
            out = [a for a in out if q in a["title"].lower() or q in a["summary"].lower()
                   or q in a["pub"].lower() or q in a["source"].lower()]
        if region_sel in region_map:
            out = [a for a in out if a["region"] == region_map[region_sel]]
        if active_cat != "All":
            out = [a for a in out if a["cat"] == active_cat]
        if lang_sel in lang_map and not TRANSLATE_AVAILABLE:
            out = [a for a in out if a["lang"] == lang_map[lang_sel]]
        return out

    # ── Tab counts (unfiltered, time-only) ───────────────────────────────────
    n_today = sum(1 for a in all_articles if a["is_today"])
    n_week  = sum(1 for a in all_articles if a["is_week"])
    n_month = sum(1 for a in all_articles if a["is_month"])
    n_all   = len(all_articles)

    # ── Tabs ──────────────────────────────────────────────────────────────────
    t1, t2, t3, t4 = st.tabs([
        f"🔴 Today  {n_today}",
        f"📅 This Week  {n_week}",
        f"📆 This Month  {n_month}",
        f"📚 All News  {n_all}",
    ])

    with t1:
        pool = filter_pool([a for a in all_articles if a["is_today"]])
        st.markdown("<div style='height:6px'></div>", unsafe_allow_html=True)
        render_stats(pool)
        if not pool:
            st.markdown("""<div class="info-box" style="margin:0 32px;">
              Government RSS feeds often update once or twice daily.
              Today's articles appear here within minutes of publication.
              Check <b>This Week</b> for the latest coverage.
            </div>""", unsafe_allow_html=True)
        render_grid(pool, xlate_to)

    with t2:
        pool = filter_pool([a for a in all_articles if a["is_week"]])
        st.markdown("<div style='height:6px'></div>", unsafe_allow_html=True)
        render_stats(pool)
        render_grid(pool, xlate_to)

    with t3:
        pool = filter_pool([a for a in all_articles if a["is_month"]])
        st.markdown("<div style='height:6px'></div>", unsafe_allow_html=True)
        render_stats(pool)
        render_grid(pool, xlate_to)

    with t4:
        pool = filter_pool(all_articles)
        st.markdown("<div style='height:6px'></div>", unsafe_allow_html=True)
        render_stats(pool)
        render_grid(pool, xlate_to)

    # ── Translation notice ────────────────────────────────────────────────────
    if lang_sel != "Both" and not TRANSLATE_AVAILABLE:
        st.warning(
            "Full page translation needs `deep-translator` — install with: `pip install deep-translator` "
            "then restart. Currently showing only articles in the selected language.",
            icon="⚠️",
        )

    # ── Source directory ──────────────────────────────────────────────────────
    st.markdown("<div style='height:12px'></div>", unsafe_allow_html=True)
    with st.expander("📋 Feed Sources & Coverage Directory", expanded=False):
        dead = [s["name"] for s in FEED_SOURCES if feed_stats.get(s["name"], 0) == 0]
        if dead:
            preview = ", ".join(dead[:5]) + ("…" if len(dead) > 5 else "")
            st.markdown(
                f'<div class="info-box">⚠️ {len(dead)} feed(s) returned 0 articles '
                f'(may be offline or URL changed): {preview}</div>',
                unsafe_allow_html=True,
            )

        rows_html = ""
        for s in FEED_SOURCES:
            count = feed_stats.get(s["name"], 0)
            status = (
                f'<span class="feed-status-ok">● {count}</span>'
                if count > 0 else
                '<span class="feed-status-dead">● 0</span>'
            )
            cat_lbl   = CATEGORIES.get(s["default_cat"], {}).get("label", s["default_cat"])
            feed_type = "Google News" if "news.google.com" in s["url"] else "Direct RSS"
            rows_html += (
                f"<tr><td>{s['name']}</td>"
                f"<td><span class='region-tag reg-{s['region']}'>{s['region'].upper()}</span></td>"
                f"<td>{cat_lbl}</td><td>{s['lang'].upper()}</td>"
                f"<td>{feed_type}</td>"
                f"<td>{'Filtered' if s['filter'] else 'Full'}</td>"
                f"<td style='text-align:center'>{status}</td></tr>\n"
            )

        st.markdown(f"""
<table class="feed-table"><thead><tr>
  <th>Source</th><th>Region</th><th>Category</th>
  <th>Lang</th><th>Type</th><th>Filter</th><th>Articles</th>
</tr></thead>
<tbody>{rows_html}</tbody></table>
<div style="font-size:11px;color:#6B8096;margin-top:10px;line-height:1.7;">
  <b>{len(FEED_SOURCES)} live feeds</b> · <b>{len(CATEGORIES)} categories</b> ·
  last refreshed {datetime.now(timezone.utc).strftime('%H:%M UTC')}<br>
  Fetched in parallel ({min(32, len(FEED_SOURCES))} threads) · Cache TTL: 10 min
</div>""", unsafe_allow_html=True)


if __name__ == "__main__":
    main()
