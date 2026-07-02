import json
import html
import os
import urllib.parse
import requests
import altair as alt
import pandas as pd
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

st.set_page_config(page_title="RetroCheck", page_icon="🎮", layout="centered")

# ── Local data ─────────────────────────────────────────────────────────────────
with open("games.json") as f:
    local_games = json.load(f)
local_index = {g["title"].lower(): g for g in local_games}
all_titles  = sorted([g["title"] for g in local_games])

# ── Session state ──────────────────────────────────────────────────────────────
if "selected_game" not in st.session_state:
    st.session_state.selected_game = None
if "search_query" not in st.session_state:
    st.session_state.search_query = ""
if "hide_dropdown" not in st.session_state:
    st.session_state.hide_dropdown = False

# ── Helpers ────────────────────────────────────────────────────────────────────
NEGATIVE_KW = [
    "bugs", "crashes", "broken", "glitchy", "terrible", "poor", "inconsistent",
    "controversial", "issues", "hitches", "failure", "embarrassing", "missing",
    "desync", "framerate", "plagued", "cash grab", "lazy", "stripped", "cut",
    "sluggish", "choppy", "unstable", "divisive", "blurry", "unresponsive",
    "shortened", "disappointing", "backlash", "disastrous",
]

def get_complaints(summary):
    sentences = [s.strip() for s in summary.replace("—", ".").split(".") if len(s.strip()) > 20]
    bad = [s for s in sentences if any(kw in s.lower() for kw in NEGATIVE_KW)]
    return bad[:3] or ([sentences[-1]] if sentences else [])

# ── OpenCritic API ────────────────────────────────────────────────────────────
API_KEY  = os.environ.get("RAPIDAPI_KEY", "")
API_HOST = "opencritic-api.p.rapidapi.com"
BASE_URL = f"https://{API_HOST}"

@st.cache_data(ttl=3600)
def fetch_opencritic_score(title):
    """Returns (score, num_reviews) or (None, 0). Cached for 1 hour."""
    try:
        headers = {"X-RapidAPI-Key": API_KEY, "X-RapidAPI-Host": API_HOST}
        results = requests.get(f"{BASE_URL}/game/search",
                               params={"criteria": title},
                               headers=headers, timeout=5).json()
        if not results:
            return None, 0
        game_id = results[0]["id"]
        data    = requests.get(f"{BASE_URL}/game/{game_id}",
                               headers=headers, timeout=5).json()
        score   = data.get("topCriticScore") or data.get("percentRecommended")
        return (round(score), data.get("numReviews", 0)) if score else (None, 0)
    except Exception:
        return None, 0

def auto_recommendation(versions):
    scored = [v for v in versions if v.get("score") is not None]
    if not scored:
        return "No Data"
    first = scored[0]["score"]
    last  = scored[-1]["score"]
    delta = last - first
    if delta >= 5:  return "Absolutely Worth It"
    if delta >= 0:  return "Worth It"
    if delta >= -8: return "Wait for Patches"
    return "Skip It"

# ── CSS ────────────────────────────────────────────────────────────────────────
st.markdown("""
<style>
  .stApp { background-color:#0d0d0d; }
  #MainMenu, footer, header { visibility:hidden; }

  /* Logo home button — targeted via kind="primary", used nowhere else */
  button[kind="primary"] {
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
    width: 100% !important;
    padding: 2.5rem 0 0.3rem 0 !important;
    cursor: pointer !important;
  }
  button[kind="primary"] p {
    font-size: 3.8rem !important;
    font-weight: 900 !important;
    letter-spacing: 0.06em !important;
    background: linear-gradient(90deg,#00e5ff,#7b2ff7) !important;
    -webkit-background-clip: text !important;
    -webkit-text-fill-color: transparent !important;
    background-clip: text !important;
    margin: 0 !important;
    line-height: 1.1 !important;
  }
  button[kind="primary"]:hover {
    opacity: 0.8 !important;
    background: transparent !important;
    border: none !important;
  }
  .retro-sub { text-align:center; color:#666; font-size:1.05rem; margin-top:0.1rem; letter-spacing:0.04em; margin-bottom:1rem; }

  .stTextInput > div > div > input {
    background-color:#1a1a1a !important; color:#fff !important;
    border:1px solid #333 !important; border-radius:10px !important;
    font-size:1.1rem !important; padding:0.85rem 1.2rem !important;
  }
  .stTextInput > div > div > input:focus {
    border-color:#00e5ff !important;
    box-shadow:0 0 0 3px rgba(0,229,255,0.15) !important;
  }

  button[kind="secondary"] {
    background:#161616 !important; color:#bbb !important;
    border:1px solid #2a2a2a !important; border-radius:6px !important;
    font-weight:400 !important; font-size:0.96rem !important;
    text-align:left !important; padding:0.55rem 1rem !important;
    margin-bottom:2px !important; transition:all 0.12s !important;
  }
  button[kind="secondary"]:hover {
    background:#1a2e35 !important; color:#00e5ff !important;
    border-color:#00e5ff !important;
  }

  .result-card {
    background:#111; border:1px solid #252525;
    border-radius:16px; padding:2.2rem 2.4rem; margin-top:1rem;
  }
  .game-title { font-size:2.2rem; font-weight:900; color:#fff; margin:0 0 1rem 0; line-height:1.15; }

  .badge {
    display:inline-block; padding:0.4rem 1.2rem; border-radius:999px;
    font-size:1rem; font-weight:700; letter-spacing:0.05em; margin-bottom:1.4rem;
  }
  .badge-green-bright { background:#083d1a; color:#00e676; border:1px solid #00e676; }
  .badge-green        { background:#0a3020; color:#69f0ae; border:1px solid #69f0ae; }
  .badge-orange       { background:#3d2600; color:#ffab40; border:1px solid #ffab40; }
  .badge-red          { background:#3d0a0a; color:#ff5252; border:1px solid #ff5252; }
  .badge-gray         { background:#1a1a1a; color:#888;    border:1px solid #444; }

  .section-label { font-size:0.8rem; text-transform:uppercase; letter-spacing:0.12em; color:#555; margin:1.2rem 0 0.4rem 0; }
  .desc-text { color:#bbb; font-size:1rem; line-height:1.75; }
  .rc-divider { border:none; border-top:1px solid #1e1e1e; margin:1.2rem 0; }

  .creator-section { margin-top:1.6rem; }
  .creator-section h4 { color:#00e5ff; font-size:0.8rem; text-transform:uppercase; letter-spacing:0.12em; margin-bottom:0.8rem; }
  .complaint-item { background:#1a1a1a; border-left:3px solid #ff5252; padding:0.6rem 1rem; border-radius:0 6px 6px 0; color:#bbb; font-size:0.9rem; margin-bottom:0.5rem; }
  .source-link { font-size:0.8rem; color:#555; text-decoration:none; }
  .source-link:hover { color:#00e5ff; }
  .list-label { color:#555; font-size:0.75rem; text-transform:uppercase; letter-spacing:0.1em; margin-bottom:0.4rem; }

  /* Type-ahead dropdown */
  .dd-wrap { position:relative; margin-bottom:0.25rem; }
  .dd-list {
    background:#161616; border:1px solid #2a2a2a; border-radius:10px;
    overflow:hidden; margin-top:0.25rem;
  }
  /* dropdown items — override secondary button inside dd-list */
  .dd-list button[kind="secondary"] {
    border-radius:0 !important; border:none !important; border-bottom:1px solid #1e1e1e !important;
    font-size:1rem !important; padding:0.75rem 1.2rem !important; margin-bottom:0 !important;
  }
  .dd-list button[kind="secondary"]:last-child { border-bottom:none !important; }
</style>
""", unsafe_allow_html=True)

# ── Logo / Home button — always first button rendered ──────────────────────────
if st.button("🎮 RetroCheck", key="home_logo", use_container_width=True, type="primary"):
    st.session_state.selected_game  = None
    st.session_state.search_query   = ""
    st.session_state.hide_dropdown  = False
    st.rerun()
st.markdown('<p class="retro-sub">Real critic scores. All versions. Know before you buy.</p>', unsafe_allow_html=True)

# ── Search bar + type-ahead dropdown ──────────────────────────────────────────
search_query = st.text_input(
    "", placeholder="Search games… (type any letter)",
    label_visibility="collapsed", key="search_query",
)

q = search_query.strip()

# Re-enable dropdown as soon as the user types anything new after a selection
if q and st.session_state.hide_dropdown:
    st.session_state.hide_dropdown = False

if q and not st.session_state.hide_dropdown:
    matches = [t for t in all_titles if q.lower() in t.lower()][:10]
    if matches:
        st.markdown('<div class="dd-list">', unsafe_allow_html=True)
        for i, title in enumerate(matches):
            if st.button(title, key=f"dd_{i}", use_container_width=True, type="secondary"):
                st.session_state.selected_game = local_index.get(title.lower())
                st.session_state.hide_dropdown = True
                st.rerun()
        st.markdown('</div>', unsafe_allow_html=True)
    else:
        st.markdown('<div style="color:#555;font-size:0.9rem;padding:0.4rem 0;">No games found.</div>', unsafe_allow_html=True)

# ── Result card (shown when a game is selected) ────────────────────────────────
g = st.session_state.selected_game
if g:
    versions = [dict(v) for v in g.get("versions", [])]  # shallow copy so we don't mutate JSON

    # Patch null scores for 2015+ versions using live OpenCritic data
    oc_score, oc_count = fetch_opencritic_score(g["title"])
    if oc_score:
        for v in versions:
            if v.get("score") is None and v.get("year", 0) >= 2015:
                v["score"]  = oc_score
                v["source"] = f"OpenCritic ({oc_count} reviews)"

    scored = [v for v in versions if v.get("score") is not None]

    st.markdown('<div class="result-card">', unsafe_allow_html=True)
    st.markdown(f'<div class="game-title">{html.escape(g["title"])}</div>', unsafe_allow_html=True)

    # ── Badges: best version / avoid / worth it ────────────────────────────────
    if len(scored) >= 2:
        best  = max(scored, key=lambda v: v["score"])
        worst = min(scored, key=lambda v: v["score"])
        spread = best["score"] - worst["score"]
        badge_html = (
            f'<span class="badge badge-green-bright">✓ Best Version: '
            f'{html.escape(best["platform"])} ({best["score"]})</span>'
        )
        if spread > 10:
            badge_html += (
                f' <span class="badge badge-red">✕ Avoid: '
                f'{html.escape(worst["platform"])} ({worst["score"]})</span>'
            )
        else:
            badge_html = '<span class="badge badge-green">✓ Worth It</span>'
    elif scored:
        badge_html = (
            f'<span class="badge badge-green-bright">✓ Best Version: '
            f'{html.escape(scored[0]["platform"])} ({scored[0]["score"]})</span>'
        )
    else:
        badge_html = '<span class="badge badge-gray">? No Score Data</span>'

    st.markdown(f'<div style="margin-bottom:1.4rem">{badge_html}</div>', unsafe_allow_html=True)

    # ── Line graph: year vs score ──────────────────────────────────────────────
    if scored:
        chart_df = pd.DataFrame([
            {
                "Platform": v["platform"],
                "Year":     v["year"],
                "Score":    float(v["score"]),
                "Source":   v.get("source", ""),
            }
            for v in scored
        ])

        line = (
            alt.Chart(chart_df)
            .mark_line(point=True, color="#00e5ff", strokeWidth=2)
            .encode(
                x=alt.X("Year:O",
                    axis=alt.Axis(labelColor="#ccc", titleColor="#888", title="Year",
                                  labelFontSize=11, domain=False, ticks=False)),
                y=alt.Y("Score:Q",
                    scale=alt.Scale(domain=[0, 100]),
                    axis=alt.Axis(labelColor="#888", titleColor="#888",
                                  gridColor="#222", title="Score (0–100)")),
                tooltip=[
                    alt.Tooltip("Platform:N"),
                    alt.Tooltip("Year:O"),
                    alt.Tooltip("Score:Q", format=".0f"),
                    alt.Tooltip("Source:N"),
                ],
            )
            .properties(height=220, title="")
            .configure_view(fill="#111", stroke="transparent")
            .configure(background="#111")
            .configure_point(color="#00e5ff", size=80)
            .configure_axis(gridColor="#222")
        )
        st.altair_chart(line, use_container_width=True)
    else:
        st.markdown('<div class="desc-text" style="color:#555;font-style:italic;">No scored versions available to chart.</div>', unsafe_allow_html=True)

    st.markdown('<hr class="rc-divider">', unsafe_allow_html=True)

    # ── Summary ───────────────────────────────────────────────────────────────
    st.markdown('<div class="section-label">What Changed</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="desc-text">{html.escape(g["summary"])}</div>', unsafe_allow_html=True)
    st.markdown('</div>', unsafe_allow_html=True)

    # ── Versions table ────────────────────────────────────────────────────────
    st.markdown('<div class="creator-section"><h4>All Versions</h4></div>', unsafe_allow_html=True)
    rows = []
    for v in versions:
        score_display = str(int(v["score"])) if v.get("score") is not None else "—"
        rows.append({
            "Platform": v["platform"],
            "Year":     v["year"],
            "Score":    score_display,
            "Source":   v.get("source", "—"),
        })
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

    # ── Complaints ────────────────────────────────────────────────────────────
    st.markdown('<div class="creator-section"><h4>Top Criticisms</h4></div>', unsafe_allow_html=True)
    oc_url = "https://opencritic.com/game/search?q=" + urllib.parse.quote(g["title"])
    st.markdown(f'<a href="{oc_url}" target="_blank" class="source-link">View on OpenCritic ↗</a>', unsafe_allow_html=True)
    for c in get_complaints(g["summary"]):
        st.markdown(f'<div class="complaint-item">⚠ {html.escape(c)}</div>', unsafe_allow_html=True)

    # ── Export ────────────────────────────────────────────────────────────────
    st.markdown('<div class="creator-section"><h4>Export</h4></div>', unsafe_allow_html=True)
    lines = [f"RetroCheck — {g['title']}", "=" * 50]
    for v in versions:
        score_str = str(int(v["score"])) if v.get("score") is not None else "No score"
        lines.append(f"  {v['year']}  {v['platform']:<30}  Score: {score_str:<5}  ({v.get('source','')})")
    lines.append("")
    lines.append(f"Verdict: {rec}")
    lines.append("")
    lines.append(f"Summary:\n{g['summary']}")
    st.code("\n".join(lines), language=None)

    st.markdown("<hr style='border-color:#1e1e1e;margin:1.8rem 0;'>", unsafe_allow_html=True)

# ── Full alphabetical game list (shown only when search is empty and no result is open) ──
if not q and not st.session_state.selected_game:
    st.markdown(f'<div class="list-label">{len(all_titles)} games — click to view</div>', unsafe_allow_html=True)
    cols = st.columns(3)
    for i, title in enumerate(all_titles):
        with cols[i % 3]:
            if st.button(title, key=f"gl_{i}", use_container_width=True, type="secondary"):
                st.session_state.selected_game = local_index.get(title.lower())
                st.rerun()
