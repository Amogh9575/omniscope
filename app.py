from datetime import datetime
from html import escape
from typing import Any

import streamlit as st

from agents import DOMAINS, coordinate, run_agent, split_report
from db import get_activity, get_reports, init_db, save_activity, save_report

st.set_page_config(page_title="OmniScope AI", page_icon="🌐", layout="wide")
init_db()

st.markdown(
    """
    <style>
    html, body, [class*="css"] { font-family: 'Times New Roman', serif; }
    .stApp { background: linear-gradient(135deg, #0b1b3a 0%, #0f2a5c 55%, #0b3b4a 100%); }
    #MainMenu, footer, header { visibility: hidden; }
    .block-container { padding-top: 2rem; max-width: 1200px; }

    .hero { text-align: center; padding: 28px 10px 10px; }
    .hero h1 { font-size: 3.2rem; margin: 0;
      background: linear-gradient(90deg, #5eead4, #38bdf8);
      -webkit-background-clip: text; -webkit-text-fill-color: transparent; }
    .hero p { font-size: 1.25rem; color: #cbd5e1; margin-top: 6px; }
    .pill { display: inline-block; padding: 4px 14px; margin: 4px; border-radius: 999px;
      background: rgba(20,184,166,0.15); border: 1px solid #14b8a6; color: #5eead4; font-size: 0.9rem; }

    div[data-testid="stVerticalBlockBorderWrapper"] {
      border-radius: 16px; border: 1px solid rgba(94,234,212,0.35);
      background: rgba(255,255,255,0.04); transition: transform .2s, box-shadow .2s; }
    div[data-testid="stVerticalBlockBorderWrapper"]:hover {
      transform: translateY(-3px); box-shadow: 0 8px 24px rgba(20,184,166,0.25); }

    div[data-testid="stMetric"] { background: rgba(255,255,255,0.06); border-radius: 14px;
      padding: 14px; border-left: 4px solid #14b8a6; }

    .stButton > button { border-radius: 12px; font-weight: 600; border: 1px solid #14b8a6; transition: all .2s; }
    .stButton > button:hover { transform: scale(1.03); box-shadow: 0 0 14px rgba(20,184,166,0.6); }

    button[data-baseweb="tab"] { font-size: 1.05rem; }
    a { color: #5eead4 !important; }
    </style>
    <div class="hero">
      <h1>🌐 OmniScope AI</h1>
      <p>Know the world in 30 seconds. Verified.</p>
      <span class="pill">🌍 Geopolitics</span>
      <span class="pill">🤖 AI &amp; Technology</span>
      <span class="pill">📈 Global Economy</span>
      <span class="pill">🔗 Every claim sourced</span>
    </div>
    """,
    unsafe_allow_html=True,
)
st.write("")


def render_sources(sources: list[dict[str, Any]]) -> None:
    for source in sources:
        number = source.get("number", "")
        title = escape(str(source.get("title") or "Source"))
        url = str(source.get("url") or "")
        if url:
            st.markdown(f"[[{number}] {title}]({url})")
        else:
            st.markdown(f"[{number}] {title}")


COLORS = {
    "Geopolitics": "#f59e0b",
    "AI & Technology": "#38bdf8",
    "Global Economy & Business": "#34d399",
}
ICONS = {
    "Geopolitics": "🌍",
    "AI & Technology": "🤖",
    "Global Economy & Business": "📈",
}


def render_report(report: str, outputs: list[dict[str, Any]], topic: str) -> None:
    sections = split_report(report)
    total_sources = sum(output["n_sources"] for output in outputs)
    conflict_text = sections["conflicts"] or "No conflicts found."
    conflicts_found = "no conflicts found" not in conflict_text.lower()
    metric_columns = st.columns(3)
    metric_columns[0].metric("Agents used", len(outputs))
    metric_columns[1].metric("Sources checked", total_sources)
    metric_columns[2].metric("Conflicts", "Found" if conflicts_found else "None")

    st.markdown(
        "<h2 style='color:#5eead4;margin:0'>⚡ Quick Read</h2>",
        unsafe_allow_html=True,
    )
    st.caption("30-second briefing")
    with st.container(border=True):
        st.markdown(sections["quick"] or "No quick summary was returned.")

    with st.expander("Detailed report"):
        st.markdown(sections["detailed"] or "No detailed summary was returned.")

    if conflicts_found:
        st.warning(conflict_text)
    else:
        st.success(conflict_text)

    cards = st.columns(len(outputs))
    for column, output in zip(cards, outputs):
        with column:
            with st.container(border=True):
                color = COLORS.get(output["domain"], "#5eead4")
                icon = ICONS.get(output["domain"], "🔎")
                st.markdown(
                    f"<h4 style='color:{color};margin:0'>"
                    f"{icon} {escape(output['domain'])}</h4>",
                    unsafe_allow_html=True,
                )
                st.markdown(output["summary"])
                with st.expander("Sources"):
                    render_sources(output["sources"])

    source_lines = [
        f"[{source.get('number', '')}] {source.get('title', 'Source')} — "
        f"{source.get('url', '')}"
        for output in outputs
        for source in output["sources"]
    ]
    export_text = (
        f"OmniScope AI — {topic}\n\n{report}\n\nSources\n"
        + "\n".join(source_lines)
    )
    st.download_button(
        "Download report (.txt)",
        data=export_text,
        file_name="omniscope-report.txt",
        mime="text/plain",
    )

new_tab, past_tab, activity_tab = st.tabs(
    ["🔎 New Research", "📚 Past Reports", "🛰️ Agent Activity"]
)

with new_tab:
    st.markdown("#### Start with a topic")
    quick_columns = st.columns(3)
    examples = ["Ukraine war", "OpenAI", "Oil prices"]
    for column, example in zip(quick_columns, examples):
        if column.button(example, use_container_width=True):
            st.session_state["topic"] = example

    topic = st.text_input("Research topic", key="topic", placeholder="e.g. AI regulation")
    selected_domains = st.multiselect(
        "Specialist domains",
        options=list(DOMAINS),
        default=list(DOMAINS),
    )

    if st.button("Generate report", type="primary", use_container_width=True):
        if not topic.strip():
            st.error("Enter a research topic before generating a report.")
        elif not selected_domains:
            st.error("Select at least one specialist domain.")
        else:
            status = st.status("Agents are researching...", expanded=True)
            outputs = []
            next_source = 1
            try:
                for domain in selected_domains:
                    status.write(
                        f"{ICONS[domain]} {domain} agent is searching and summarizing..."
                    )
                    output = run_agent(domain, topic.strip(), start=next_source)
                    outputs.append(output)
                    next_source += output["n_sources"]
                    save_activity(domain, topic.strip(), output["n_sources"])
                    status.write(
                        f"✅ {domain} done ({output['n_sources']} sources)"
                    )
                status.write(
                    "🧠 Coordinator is combining findings and checking conflicts..."
                )
                report = coordinate(topic.strip(), outputs)
                sources = [
                    {
                        "domain": output["domain"],
                        **source,
                    }
                    for output in outputs
                    for source in output["sources"]
                ]
                save_report(topic.strip(), selected_domains, report, sources)
                status.update(
                    label="Report ready!", state="complete", expanded=False
                )
                st.session_state["latest_result"] = {
                    "topic": topic.strip(),
                    "outputs": outputs,
                    "report": report,
                }
            except Exception as error:
                status.update(label="Something went wrong", state="error")
                st.error(f"Something went wrong: {error}")

    latest = st.session_state.get("latest_result")
    if latest:
        render_report(latest["report"], latest["outputs"], latest["topic"])

with past_tab:
    reports = get_reports()
    if not reports:
        st.info("No saved reports yet. Generate a report to see it here.")
    for saved in reports:
        created_at = datetime.fromisoformat(saved["created_at"]).astimezone().strftime(
            "%Y-%m-%d %H:%M %Z"
        )
        with st.expander(f"{saved['topic']} · {created_at}"):
            st.caption("Agents: " + ", ".join(saved["domains"]))
            st.markdown(split_report(saved["report"])["quick"])
            with st.expander("Full report"):
                st.markdown(saved["report"])
            with st.expander("Sources"):
                render_sources(saved["sources"])

with activity_tab:
    activity = get_activity()
    if activity:
        st.dataframe(activity, use_container_width=True, hide_index=True)
    else:
        st.info("Agent activity will appear here after the first research run.")
