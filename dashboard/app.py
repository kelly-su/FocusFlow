"""
FocusFlow Dashboard v3
Genre analysis, auto-generated insights, improved visuals.
"""

import json, sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from collections import Counter
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))
import config

CONTEXT_COLORS = {
    "focus": "#A8D8EA", "meeting": "#FFAAA5", "personal": "#FFD3B6",
    "transit": "#D5AAFF", "class": "#B5EAD7", "community": "#F3C4FB",
    "unscheduled": "#E2E2E2", "unclassified": "#C7CEEA",
}
GENRE_COLORS = {
    "Classical": "#A8D8EA", "Worship": "#F3C4FB", "Pop": "#FFAAA5",
    "R&B/Soul": "#FFD3B6", "Hip-Hop": "#C7CEEA", "Indie": "#B5EAD7",
    "K-Pop": "#D5AAFF", "Mandopop": "#FFDAC1", "Rock": "#FFB7B2",
    "Electronic": "#B5EAD7", "Jazz": "#A8D8EA", "Folk": "#E2F0CB", "Other": "#E2E2E2",
}
DAY_ORDER = ["Monday","Tuesday","Wednesday","Thursday","Friday","Saturday","Sunday"]

@st.cache_data(ttl=300)
def load_data():
    db_path = config.SQLITE_DB_PATH
    if not db_path.exists(): return pd.DataFrame()
    conn = sqlite3.connect(str(db_path))
    df = pd.read_sql("SELECT * FROM unified_timeline", conn)
    conn.close()
    if df.empty: return df
    df["played_at"] = pd.to_datetime(df["played_at"], utc=True).dt.tz_convert(config.LOCAL_TZ)
    df["date"] = pd.to_datetime(df["date"]).dt.date
    if "genre" not in df.columns: df["genre"] = "Other"
    df["genre"] = df["genre"].fillna("Other")
    return df

def to_local_naive(ts):
    """Convert a timestamp to local time, then drop the offset so Plotly draws it as-is."""
    return pd.to_datetime(ts, utc=True).tz_convert(config.LOCAL_TZ).tz_localize(None)

def filter_by_date_range(df, dr):
    if df.empty: return df
    return df[(df["date"] >= dr[0]) & (df["date"] <= dr[1])]

# ── Auto-generate insights ──
def generate_insights(df):
    """Analyze the data and return a list of insight strings."""
    insights = []
    if df.empty or len(df) < 10: return insights

    # 1. Genre by context
    for ctx in ["focus", "community", "transit", "personal", "class"]:
        ctx_df = df[df["context_type"] == ctx]
        if len(ctx_df) >= 5:
            top_genre = ctx_df["genre"].value_counts().index[0]
            pct = ctx_df["genre"].value_counts().iloc[0] / len(ctx_df) * 100
            if top_genre != "Other" and pct >= 40:
                insights.append(f"<b>{pct:.0f}%</b> of your <b>{ctx}</b> listening is <b>{top_genre}</b> music.")

    # 2. Weekend vs weekday
    weekday = df[df["day_of_week"] < 5]
    weekend = df[df["day_of_week"] >= 5]
    if len(weekday) > 0 and len(weekend) > 0:
        wd_days = max(weekday["date"].nunique(), 1)
        we_days = max(weekend["date"].nunique(), 1)
        wd_avg = len(weekday) / wd_days
        we_avg = len(weekend) / we_days
        if we_avg > wd_avg * 1.3:
            insights.append(f"You listen <b>{we_avg/wd_avg:.1f}x more</b> on weekends ({we_avg:.0f} songs/day) than weekdays ({wd_avg:.0f} songs/day).")
        elif wd_avg > we_avg * 1.3:
            insights.append(f"You listen <b>{wd_avg/we_avg:.1f}x more</b> on weekdays ({wd_avg:.0f} songs/day) than weekends ({we_avg:.0f} songs/day).")

    # 3. Peak listening hour
    hour_counts = df.groupby("hour_of_day").size()
    if not hour_counts.empty:
        peak_hour = hour_counts.idxmax()
        h_fmt = f"{peak_hour % 12 or 12}{'AM' if peak_hour < 12 else 'PM'}"
        insights.append(f"Your peak listening hour is <b>{h_fmt}</b> with {hour_counts.max()} plays.")

    # 4. Genre diversity by context
    focus_genres = df[df["context_type"] == "focus"]["genre"].nunique()
    unscheduled_genres = df[df["context_type"] == "unscheduled"]["genre"].nunique()
    if focus_genres > 0 and unscheduled_genres > 0:
        if focus_genres < unscheduled_genres:
            insights.append(f"Your focus sessions are more genre-concentrated ({focus_genres} genres) vs. free time ({unscheduled_genres} genres), suggesting deliberate music choices when working.")

    # 5. Most listened day
    day_counts = df.groupby("day_name").size()
    if not day_counts.empty:
        top_day = day_counts.idxmax()
        insights.append(f"<b>{top_day}</b> is your most active listening day with <b>{day_counts.max()}</b> songs.")

    return insights[:5]  # Cap at 5

# ── Page config ──
st.set_page_config(page_title="FocusFlow", page_icon="♪", layout="wide", initial_sidebar_state="collapsed")
if "dark_mode" not in st.session_state: st.session_state.dark_mode = False
dark = st.session_state.dark_mode

if dark:
    BG="#1a1a2e"; BG_CARD="#22223a"; TEXT_PRIMARY="#e8e8e8"; TEXT_SECONDARY="#a0a0b0"
    TEXT_MUTED="#6c6c80"; BORDER="#333355"; PLOT_BG="#22223a"; PLOT_GRID="#2a2a45"
    PLOT_TEXT="#a0a0b0"; ACCENT="#A8D8EA"
else:
    BG="#FAFAF8"; BG_CARD="#FFFFFF"; TEXT_PRIMARY="#2C2C2C"; TEXT_SECONDARY="#5A5A5A"
    TEXT_MUTED="#9A9A9A"; BORDER="#E8E6E1"; PLOT_BG="#FFFFFF"; PLOT_GRID="#F0EFEB"
    PLOT_TEXT="#5A5A5A"; ACCENT="#7EA8BE"

st.markdown(f"""
<style>
    @import url('https://fonts.googleapis.com/css2?family=EB+Garamond:ital,wght@0,400;0,500;0,600;0,700;0,800;1,400;1,500&family=DM+Sans:wght@300;400;500;600&display=swap');
    header[data-testid="stHeader"] {{ background: {BG} !important; }}
    [data-testid="stToolbar"], [data-testid="stDecoration"], .stDeployButton {{ display: none !important; }}
    #MainMenu, footer {{ visibility: hidden; }}
    .stApp {{ background-color: {BG}; font-family: 'DM Sans', sans-serif; color: {TEXT_PRIMARY}; }}
    h1,h2,h3,h4,h5 {{ font-family: 'EB Garamond', serif !important; color: {TEXT_PRIMARY} !important; font-weight: 500 !important; }}
    .stTabs [data-baseweb="tab-list"] {{ gap:0; border-bottom:1px solid {BORDER}; background:transparent; }}
    .stTabs [data-baseweb="tab"] {{ font-family:'EB Garamond',serif; font-size:1.15rem; font-weight:500; color:{TEXT_MUTED}; padding:12px 24px; border-bottom:2px solid transparent; background:transparent; }}
    .stTabs [data-baseweb="tab"][aria-selected="true"] {{ color:{TEXT_PRIMARY}; border-bottom:2px solid {ACCENT}; font-weight:600; }}
    .stTabs [data-baseweb="tab-highlight"],.stTabs [data-baseweb="tab-border"] {{ display:none; }}
    .metric-card {{ background:{BG_CARD}; border-radius:12px; padding:20px 16px; text-align:center; border:1px solid {BORDER}; min-height:100px; }}
    .metric-value {{ font-family:'EB Garamond',serif; font-size:1.9rem; color:{TEXT_PRIMARY}; margin:6px 0 2px; line-height:1.2; font-weight:500; word-break:break-word; }}
    .metric-label {{ font-family:'DM Sans',sans-serif; font-size:0.65rem; color:{TEXT_MUTED}; text-transform:uppercase; letter-spacing:1.5px; font-weight:500; }}
    .stButton > button {{ background:{BORDER} !important; color:{TEXT_PRIMARY} !important; border:1px solid {BORDER} !important; border-radius:8px; font-family:'DM Sans',sans-serif; font-size:0.85rem; padding:6px 18px; font-weight:500; }}
    .stButton > button:hover {{ background:{TEXT_MUTED} !important; color:white !important; }}
    .stButton > button p,.stButton > button span,.stButton > button div {{ color:{TEXT_PRIMARY} !important; }}
    .stButton > button:hover p,.stButton > button:hover span,.stButton > button:hover div {{ color:white !important; }}
    .context-card {{ background:{BG_CARD}; border-radius:10px; padding:14px 16px; border:1px solid {BORDER}; margin-bottom:8px; }}
    .context-card-label {{ font-size:0.7rem; color:{TEXT_MUTED}; text-transform:uppercase; letter-spacing:1.5px; }}
    .context-card-value {{ font-size:1.05rem; font-weight:600; color:{TEXT_PRIMARY}; margin-top:4px; font-family:'EB Garamond',serif; }}
    .context-card-sub {{ font-size:0.78rem; color:{TEXT_MUTED}; }}
    .insight-card {{ background:{BG_CARD}; border-left:3px solid {ACCENT}; border-radius:0 10px 10px 0; padding:14px 20px; margin-bottom:10px; border-top:1px solid {BORDER}; border-right:1px solid {BORDER}; border-bottom:1px solid {BORDER}; }}
    .insight-text {{ font-size:0.95rem; color:{TEXT_PRIMARY}; line-height:1.5; font-family:'DM Sans',sans-serif; }}
    .soft-divider {{ height:1px; background:{BORDER}; margin:2rem 0; }}
    .footer-text {{ text-align:center; padding:1.5rem 0 2rem; color:{TEXT_MUTED}; font-size:0.78rem; }}
    .block-container {{ padding-top:3rem; max-width:1200px; }}
    [data-testid="stMetricValue"] {{ font-family:'EB Garamond',serif; color:{TEXT_PRIMARY}; }}
    [data-testid="stMetricLabel"] {{ color:{TEXT_SECONDARY}; }}
    [data-testid="stDateInput"] input {{ background:{BG_CARD} !important; color:{TEXT_PRIMARY} !important; border:1px solid {BORDER} !important; }}
    [data-testid="stDateInput"] div[data-baseweb="input"] {{ background:{BG_CARD} !important; border-color:{BORDER} !important; }}
    [data-testid="stExpander"] {{ border:1px solid {BORDER}; border-radius:10px; background:{BG_CARD}; }}
    div[data-testid="stRadio"] > div {{ gap: 0.5rem; }}
    div[data-testid="stRadio"] label span {{ font-size: 0.85rem !important; }}
</style>
""", unsafe_allow_html=True)

def base_layout(**overrides):
    layout = dict(plot_bgcolor=PLOT_BG, paper_bgcolor="rgba(0,0,0,0)", font=dict(family="DM Sans", color=PLOT_TEXT))
    if "margin" not in overrides: layout["margin"] = dict(l=20,r=20,t=40,b=30)
    layout.update(overrides)
    return layout

# ── HEADER ──
ct, _, cc = st.columns([5,3,2])
with ct:
    st.markdown(f'<span style="font-size:0.75rem;letter-spacing:3px;color:{TEXT_MUTED};text-transform:uppercase;font-family:DM Sans,sans-serif;">Music × Productivity</span>', unsafe_allow_html=True)
    st.markdown(f'<h1 style="font-family:EB Garamond,serif;font-size:3rem;margin:0;color:{TEXT_PRIMARY};line-height:1.1;font-weight:500;">FocusFlow</h1>', unsafe_allow_html=True)
    st.markdown(f'<p style="color:{TEXT_MUTED};font-size:0.9rem;margin-top:4px;font-family:DM Sans,sans-serif;">How your music maps to your day</p>', unsafe_allow_html=True)
with cc:
    c1,c2 = st.columns(2)
    with c1:
        if st.button("Dark" if not dark else "Light"): st.session_state.dark_mode = not dark; st.rerun()
    with c2:
        if st.button("Refresh"): st.cache_data.clear(); st.rerun()

df = load_data()
if df.empty:
    st.warning("No data found. Run `python pipeline.py` first."); st.stop()

all_dates = sorted(df["date"].unique())
min_date, max_date = min(all_dates), max(all_dates)
f1,f2,_ = st.columns([2,2,6])
with f1: start_date = st.date_input("From", value=min_date, min_value=min_date, max_value=max_date)
with f2: end_date = st.date_input("To", value=max_date, min_value=min_date, max_value=max_date)
fdf = filter_by_date_range(df, (start_date, end_date))
if fdf.empty: st.warning("No data in range."); st.stop()

total_plays=len(fdf); unique_artists=fdf["artist_name"].nunique(); total_minutes=round(fdf["duration_min"].sum(),1)
num_days=fdf["date"].nunique(); top_genre=fdf["genre"].value_counts().index[0] if not fdf.empty else "—"

for col,val,lbl in zip(st.columns(5),
    [str(total_plays),str(unique_artists),f"{total_minutes:.0f}",str(num_days),top_genre],
    ["Total Plays","Artists","Minutes","Days Tracked","Top Genre"]):
    with col: st.markdown(f'<div class="metric-card"><div class="metric-label">{lbl}</div><div class="metric-value">{val}</div></div>', unsafe_allow_html=True)

st.markdown("")
tab1,tab2,tab3,tab4 = st.tabs(["Daily Timeline","Context & Genre","Weekly Patterns","Top Stats & Explorer"])

# ═══════ TAB 1: DAILY TIMELINE ═══════
with tab1:
    st.markdown("<h3>Pick a day to see your listening mapped to your schedule</h3>", unsafe_allow_html=True)
    avail = sorted(fdf["date"].unique())
    sel_date = st.select_slider("Date", options=avail, value=avail[-1], format_func=lambda d: d.strftime("%a, %b %d"), label_visibility="collapsed")
    ddf = fdf[fdf["date"]==sel_date].copy()
    if ddf.empty: st.info("No listening data for this day.")
    else:
        cal_file = config.RAW_DATA_DIR / "calendar_events.json"
        day_events = []
        if cal_file.exists():
            for ev in json.loads(cal_file.read_text()):
                try:
                    if to_local_naive(ev["start_time"]).date()==sel_date: day_events.append(ev)
                except: continue
        fig = go.Figure()
        for ev in day_events:
            try:
                s=to_local_naive(ev["start_time"]); e=to_local_naive(ev["end_time"])
                from transformers.context_classifier import classify_event
                ctx=classify_event(ev); color=CONTEXT_COLORS.get(ctx,"#C7CEEA")
                fig.add_shape(type="rect",x0=s,x1=e,y0=0,y1=1,yref="paper",fillcolor=color,opacity=0.3,layer="below",line_width=0)
                fig.add_annotation(x=s+(e-s)/2,y=0.92,yref="paper",text=f"<b>{ev.get('summary','')[:22]}</b>",showarrow=False,font=dict(size=9,color=PLOT_TEXT,family="DM Sans"),bgcolor=color,borderpad=3,opacity=0.9)
            except: continue
        ddf=ddf.sort_values("played_at")
        colors=[CONTEXT_COLORS.get(c,"#ccc") for c in ddf["context_type"]]
        fig.add_trace(go.Scatter(x=ddf["played_at"].dt.tz_localize(None),y=[0.45]*len(ddf),mode="markers",marker=dict(size=12,color=colors,line=dict(width=1.5,color=BG_CARD)),
            hovertemplate="<b>%{customdata[0]}</b><br>%{customdata[1]}<br>%{customdata[2]}<br>%{customdata[3]}<extra></extra>",
            customdata=list(zip(ddf["track_name"],ddf["artist_name"],ddf["genre"],ddf["played_at"].dt.strftime("%I:%M %p")))))
        fig.update_layout(**base_layout(height=300),showlegend=False,yaxis=dict(visible=False,range=[0,1]),xaxis=dict(tickformat="%I %p",gridcolor=PLOT_GRID,tickfont=dict(size=10,color=PLOT_TEXT),linecolor=BORDER))
        st.plotly_chart(fig, use_container_width=True)
        seen=set(); lhtml=[]
        for ctx in ddf["context_type"]:
            if ctx not in seen:
                seen.add(ctx); c=CONTEXT_COLORS.get(ctx,"#ccc")
                lhtml.append(f'<span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:{c};margin-right:5px;"></span><span style="margin-right:16px;font-size:0.8rem;color:{TEXT_SECONDARY};">{ctx.title()}</span>')
        st.markdown(f'<div style="padding:4px 0 12px;">{"".join(lhtml)}</div>', unsafe_allow_html=True)
        ca,cb,cc2 = st.columns(3)
        with ca: st.metric("Tracks", len(ddf))
        with cb: st.metric("Minutes", f"{ddf['duration_min'].sum():.0f}")
        with cc2: st.metric("Top genre", ddf["genre"].mode().iloc[0] if not ddf.empty else "—")
        with st.expander(f"All tracks on {sel_date.strftime('%B %d')}", expanded=False):
            tbl=ddf[["played_at","track_name","artist_name","genre","context_type","duration_min"]].copy()
            tbl["played_at"]=tbl["played_at"].dt.strftime("%I:%M %p")
            tbl.columns=["Time","Track","Artist","Genre","Context","Min"]
            st.dataframe(tbl, use_container_width=True, hide_index=True)

# ═══════ TAB 2: CONTEXT & GENRE ═══════
with tab2:
    st.markdown("<h3>How your music genre shifts across contexts</h3>", unsafe_allow_html=True)

    # Auto-generated insights
    insights = generate_insights(fdf)
    if insights:
        st.markdown("<h4>Key Insights</h4>", unsafe_allow_html=True)
        for ins in insights:
            st.markdown(f'<div class="insight-card"><div class="insight-text">{ins}</div></div>', unsafe_allow_html=True)
        st.markdown(f'<div class="soft-divider"></div>', unsafe_allow_html=True)

    c1,c2 = st.columns(2)

    # Genre distribution overall
    with c1:
        genre_counts = fdf["genre"].value_counts().reset_index()
        genre_counts.columns = ["genre","plays"]
        fig_g = go.Figure(go.Bar(
            y=genre_counts["genre"][::-1], x=genre_counts["plays"][::-1], orientation="h",
            marker=dict(color=[GENRE_COLORS.get(g,"#E2E2E2") for g in genre_counts["genre"][::-1]], cornerradius=5),
            text=genre_counts["plays"][::-1], textposition="outside", textfont=dict(size=12,color=PLOT_TEXT)))
        fig_g.update_layout(**base_layout(height=380, margin=dict(l=20,r=60,t=50,b=20)),
            title=dict(text="Plays by Genre",font=dict(size=15,family="EB Garamond",color=TEXT_PRIMARY)),
            xaxis=dict(visible=False), yaxis=dict(tickfont=dict(size=12,color=PLOT_TEXT)))
        st.plotly_chart(fig_g, use_container_width=True)

    # Genre donut
    with c2:
        fig_gd = go.Figure(go.Pie(labels=genre_counts["genre"], values=genre_counts["plays"], hole=0.6,
            marker=dict(colors=[GENRE_COLORS.get(g,"#E2E2E2") for g in genre_counts["genre"]], line=dict(color=BG_CARD,width=2.5)),
            textinfo="percent+label", textfont=dict(size=10,family="DM Sans"),
            hovertemplate="%{label}<br>%{value} plays<extra></extra>"))
        fig_gd.update_layout(**base_layout(height=380, margin=dict(l=20,r=20,t=50,b=20)),
            title=dict(text="Genre Distribution",font=dict(size=15,family="EB Garamond",color=TEXT_PRIMARY)),
            showlegend=False, annotations=[dict(text=f"<b>{total_plays}</b><br><span style='font-size:10px'>plays</span>",x=0.5,y=0.5,font_size=18,showarrow=False,font_color=TEXT_PRIMARY,font_family="EB Garamond")])
        st.plotly_chart(fig_gd, use_container_width=True)

    st.markdown(f'<div class="soft-divider"></div>', unsafe_allow_html=True)

    # Context × Genre stacked bar (the key cross-system chart)
    st.markdown("<h4>Genre Breakdown by Context</h4>", unsafe_allow_html=True)
    st.markdown(f'<p style="color:{TEXT_MUTED};font-size:0.85rem;margin-bottom:16px;">This is the core cross-platform insight — how your music taste shifts based on what you\'re doing.</p>', unsafe_allow_html=True)

    ctx_genre = fdf.groupby(["context_type","genre"]).size().reset_index(name="plays")
    ctx_totals = ctx_genre.groupby("context_type")["plays"].sum().reset_index(name="total")
    ctx_genre = ctx_genre.merge(ctx_totals, on="context_type")
    ctx_genre["pct"] = (ctx_genre["plays"] / ctx_genre["total"] * 100).round(1)

    # Filter to contexts with enough data
    valid_ctx = ctx_totals[ctx_totals["total"] >= 3]["context_type"].tolist()
    ctx_genre_f = ctx_genre[ctx_genre["context_type"].isin(valid_ctx)]

    if not ctx_genre_f.empty:
        all_genres_sorted = fdf["genre"].value_counts().index.tolist()
        fig_stack = go.Figure()
        for genre in all_genres_sorted:
            gdata = ctx_genre_f[ctx_genre_f["genre"]==genre]
            if gdata.empty: continue
            fig_stack.add_trace(go.Bar(
                name=genre, y=[c.title() for c in gdata["context_type"]], x=gdata["pct"],
                orientation="h", marker=dict(color=GENRE_COLORS.get(genre,"#E2E2E2"), cornerradius=3),
                hovertemplate=f"{genre}: %{{x:.1f}}%<br>%{{customdata}} plays<extra></extra>",
                customdata=gdata["plays"],
            ))
        fig_stack.update_layout(**base_layout(height=max(250, len(valid_ctx)*50), margin=dict(l=20,r=20,t=10,b=30)),
            barmode="stack", showlegend=True, legend=dict(orientation="h",yanchor="bottom",y=1.02,xanchor="center",x=0.5,font=dict(size=10)),
            xaxis=dict(title="",ticksuffix="%",gridcolor=PLOT_GRID,tickfont=dict(size=10,color=PLOT_TEXT)),
            yaxis=dict(tickfont=dict(size=12,color=PLOT_TEXT)))
        st.plotly_chart(fig_stack, use_container_width=True)

    st.markdown(f'<div class="soft-divider"></div>', unsafe_allow_html=True)

    # Context plays bar + top genre cards
    st.markdown("<h4>Top Genre by Context</h4>", unsafe_allow_html=True)
    ctx_list = sorted(fdf["context_type"].unique())
    ctx_cols = st.columns(min(len(ctx_list),4))
    for i,ctx in enumerate(ctx_list):
        ctx_df = fdf[fdf["context_type"]==ctx]
        if len(ctx_df) < 2: continue
        top_g = ctx_df["genre"].mode().iloc[0]
        g_pct = (ctx_df["genre"]==top_g).sum() / len(ctx_df) * 100
        color = CONTEXT_COLORS.get(ctx,"#ccc")
        with ctx_cols[i % len(ctx_cols)]:
            st.markdown(f'<div class="context-card" style="border-left:3px solid {color};"><div class="context-card-label">{ctx.upper()}</div><div class="context-card-value">{top_g}</div><div class="context-card-sub">{g_pct:.0f}% of {len(ctx_df)} plays</div></div>', unsafe_allow_html=True)

# ═══════ TAB 3: WEEKLY PATTERNS ═══════
with tab3:
    st.markdown("<h3>When and how much you listen throughout the week</h3>", unsafe_allow_html=True)
    ch,cd = st.columns([3,2])
    with ch:
        hm = fdf.groupby(["day_name","hour_of_day"]).size().reset_index(name="plays")
        hp = hm.pivot(index="day_name",columns="hour_of_day",values="plays").fillna(0)
        od = [d for d in DAY_ORDER if d in hp.index]; hp = hp.reindex(od)
        for h in range(24):
            if h not in hp.columns: hp[h]=0
        hp = hp[sorted(hp.columns)]
        hlabels = [f"{h%12 or 12}{'a' if h<12 else 'p'}" for h in range(24)]
        cs = [[0,"#1a1a2e"],[.25,"#2a3f5f"],[.5,"#5DADE2"],[.75,"#A8D8EA"],[1,"#d4f0fc"]] if dark else [[0,"#f8f8f6"],[.2,"#ddeef5"],[.4,"#A8D8EA"],[.7,"#5DADE2"],[1,"#2E86C1"]]
        fig_h = go.Figure(go.Heatmap(z=hp.values,x=hlabels,y=[d[:3] for d in od],colorscale=cs,showscale=False,hovertemplate="<b>%{y} at %{x}</b><br>%{z} plays<extra></extra>",xgap=3,ygap=3))
        fig_h.update_layout(**base_layout(height=320,margin=dict(l=40,r=20,t=50,b=30)),title=dict(text="Listening Heatmap",font=dict(size=15,family="EB Garamond",color=TEXT_PRIMARY)),xaxis=dict(tickfont=dict(size=9,color=PLOT_TEXT),dtick=2),yaxis=dict(tickfont=dict(size=11,color=PLOT_TEXT),autorange="reversed"))
        st.plotly_chart(fig_h, use_container_width=True)
    with cd:
        dc = fdf.groupby("day_name").size().reset_index(name="plays")
        dc["day_name"]=pd.Categorical(dc["day_name"],categories=DAY_ORDER,ordered=True)
        dc=dc.sort_values("day_name")
        pr=["#FFAAA5","#FFD3B6","#FFDAC1","#B5EAD7","#A8D8EA","#C7CEEA","#D5AAFF"]
        fig_d = go.Figure(go.Bar(x=[d[:3] for d in dc["day_name"]],y=dc["plays"],marker=dict(color=pr[:len(dc)],cornerradius=6),text=dc["plays"],textposition="outside",textfont=dict(size=12,color=PLOT_TEXT)))
        fig_d.update_layout(**base_layout(height=320,margin=dict(l=20,r=20,t=50,b=30)),title=dict(text="Plays by Day",font=dict(size=15,family="EB Garamond",color=TEXT_PRIMARY)),yaxis=dict(visible=False),xaxis=dict(tickfont=dict(size=12,color=PLOT_TEXT)))
        st.plotly_chart(fig_d, use_container_width=True)

    st.markdown(f'<div class="soft-divider"></div>', unsafe_allow_html=True)

    # Genre by time of day
    st.markdown("<h4>Genre by Time of Day</h4>", unsafe_allow_html=True)
    st.markdown(f'<p style="color:{TEXT_MUTED};font-size:0.85rem;margin-bottom:12px;">Do your genre preferences shift from morning to night?</p>', unsafe_allow_html=True)
    fdf_tod = fdf.copy()
    fdf_tod["time_block"] = pd.cut(fdf_tod["hour_of_day"], bins=[0,6,12,17,21,24], labels=["Night (12-6a)","Morning (6a-12p)","Afternoon (12-5p)","Evening (5-9p)","Late Night (9p-12a)"], right=False, ordered=False)
    tod_genre = fdf_tod.groupby(["time_block","genre"]).size().reset_index(name="plays")
    tod_totals = tod_genre.groupby("time_block")["plays"].sum().reset_index(name="total")
    tod_genre = tod_genre.merge(tod_totals, on="time_block")
    tod_genre["pct"] = (tod_genre["plays"]/tod_genre["total"]*100).round(1)

    if not tod_genre.empty:
        fig_tod = go.Figure()
        for genre in fdf["genre"].value_counts().index:
            gd = tod_genre[tod_genre["genre"]==genre]
            if gd.empty: continue
            fig_tod.add_trace(go.Bar(name=genre, x=gd["time_block"], y=gd["pct"],
                marker=dict(color=GENRE_COLORS.get(genre,"#E2E2E2"), cornerradius=3),
                hovertemplate=f"{genre}: %{{y:.1f}}%<extra></extra>"))
        fig_tod.update_layout(**base_layout(height=300,margin=dict(l=20,r=20,t=10,b=30)),
            barmode="stack", showlegend=True, legend=dict(orientation="h",yanchor="bottom",y=1.02,xanchor="center",x=0.5,font=dict(size=10)),
            xaxis=dict(tickfont=dict(size=11,color=PLOT_TEXT)), yaxis=dict(title="",ticksuffix="%",gridcolor=PLOT_GRID,tickfont=dict(size=10,color=PLOT_TEXT)))
        st.plotly_chart(fig_tod, use_container_width=True)

    st.markdown(f'<div class="soft-divider"></div>', unsafe_allow_html=True)
    st.markdown("<h4>Daily Listening Trend</h4>", unsafe_allow_html=True)
    dt = fdf.groupby("date").agg(plays=("track_id","count"),minutes=("duration_min","sum"),artists=("artist_name","nunique")).reset_index()
    dt["date"]=pd.to_datetime(dt["date"])
    tm = st.radio("Metric",["plays","minutes","artists"],horizontal=True,label_visibility="collapsed")
    fig_t = go.Figure(go.Scatter(x=dt["date"],y=dt[tm],mode="lines+markers",line=dict(color=ACCENT,width=2.5,shape="spline"),marker=dict(size=7,color=ACCENT,line=dict(width=2,color=BG_CARD)),fill="tozeroy",fillcolor=f"rgba(168,216,234,{'0.08' if dark else '0.12'})",hovertemplate=f"<b>%{{x|%b %d}}</b><br>{tm.title()}: %{{y}}<extra></extra>"))
    fig_t.update_layout(**base_layout(height=260,margin=dict(l=20,r=20,t=10,b=30)),xaxis=dict(tickformat="%b %d",gridcolor=PLOT_GRID,tickfont=dict(size=10,color=PLOT_TEXT)),yaxis=dict(gridcolor=PLOT_GRID,title="",tickfont=dict(size=10,color=PLOT_TEXT)))
    st.plotly_chart(fig_t, use_container_width=True)

# ═══════ TAB 4: TOP STATS & EXPLORER ═══════
with tab4:
    st.markdown("<h3>Your top artists, genres, and the full dataset</h3>", unsafe_allow_html=True)
    ca,ct2 = st.columns(2)
    with ca:
        st.markdown("<h4>Top Artists</h4>", unsafe_allow_html=True)
        ac = fdf["artist_name"].value_counts().head(10).reset_index(); ac.columns=["artist","plays"]
        fig_a = go.Figure(go.Bar(y=ac["artist"][::-1],x=ac["plays"][::-1],orientation="h",
            marker=dict(color=[f"rgba(168,216,234,{0.35+0.065*i})" for i in range(len(ac))],cornerradius=5),
            text=ac["plays"][::-1],textposition="outside",textfont=dict(size=11,color=PLOT_TEXT)))
        fig_a.update_layout(**base_layout(height=380,margin=dict(l=20,r=50,t=10,b=20)),xaxis=dict(visible=False),yaxis=dict(tickfont=dict(size=11,color=PLOT_TEXT,family="DM Sans")))
        st.plotly_chart(fig_a, use_container_width=True)
    with ct2:
        st.markdown("<h4>Top Genres</h4>", unsafe_allow_html=True)
        gc = fdf["genre"].value_counts().head(10).reset_index(); gc.columns=["genre","plays"]
        fig_gc = go.Figure(go.Bar(y=gc["genre"][::-1],x=gc["plays"][::-1],orientation="h",
            marker=dict(color=[GENRE_COLORS.get(g,"#E2E2E2") for g in gc["genre"][::-1]],cornerradius=5),
            text=gc["plays"][::-1],textposition="outside",textfont=dict(size=11,color=PLOT_TEXT)))
        fig_gc.update_layout(**base_layout(height=380,margin=dict(l=20,r=50,t=10,b=20)),xaxis=dict(visible=False),yaxis=dict(tickfont=dict(size=11,color=PLOT_TEXT,family="DM Sans")))
        st.plotly_chart(fig_gc, use_container_width=True)

    st.markdown(f'<div class="soft-divider"></div>', unsafe_allow_html=True)

    # Artist-Genre-Context table
    st.markdown("<h4>Artist Genre Map</h4>", unsafe_allow_html=True)
    artist_genre_ctx = fdf.groupby(["artist_name","genre"]).agg(plays=("track_id","count"),contexts=("context_type",lambda x: ", ".join(sorted(x.unique())))).reset_index().sort_values("plays",ascending=False).head(15)
    artist_genre_ctx.columns = ["Artist","Genre","Plays","Contexts"]
    st.dataframe(artist_genre_ctx, use_container_width=True, hide_index=True)

    st.markdown(f'<div class="soft-divider"></div>', unsafe_allow_html=True)
    st.markdown("<h4>Data Explorer</h4>", unsafe_allow_html=True)
    cs1,cs2 = st.columns([2,1])
    with cs1: search = st.text_input("Search",placeholder="Search tracks or artists...",label_visibility="collapsed")
    with cs2: ctx_f = st.multiselect("Context",options=sorted(fdf["context_type"].unique()),default=None,placeholder="All contexts",label_visibility="collapsed")
    edf = fdf.copy()
    if search: edf=edf[edf["track_name"].str.contains(search,case=False,na=False)|edf["artist_name"].str.contains(search,case=False,na=False)]
    if ctx_f: edf=edf[edf["context_type"].isin(ctx_f)]
    disp=edf[["played_at","track_name","artist_name","genre","context_type","duration_min"]].copy()
    disp["played_at"]=disp["played_at"].dt.strftime("%b %d, %I:%M %p")
    disp.columns=["Played At","Track","Artist","Genre","Context","Min"]
    st.dataframe(disp, use_container_width=True, hide_index=True, height=400)
    st.download_button("Export as CSV",fdf.to_csv(index=False),f"focusflow_{datetime.now().strftime('%Y%m%d')}.csv","text/csv")

st.markdown(f'<div class="soft-divider"></div>', unsafe_allow_html=True)
st.markdown(f'<div class="footer-text">FocusFlow · Spotify × Google Calendar Data Pipeline · Built with Streamlit + Plotly</div>', unsafe_allow_html=True)