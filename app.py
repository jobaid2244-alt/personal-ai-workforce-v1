import os
import json
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import TypedDict

import streamlit as st
from google import genai
from langgraph.graph import StateGraph, START, END

APP_TITLE = "Personal AI Workforce"
MODEL = "gemini-3.8-flash"
FALLBACK_MODEL = "gemini-3.5-flash-lite"
DB_PATH = Path("workforce.db")


# -----------------------------
# Security and configuration
# -----------------------------
def get_secret(name: str, default: str = "") -> str:
    try:
        value = st.secrets.get(name, default)
        if value:
            return str(value)
    except Exception:
        pass
    return os.getenv(name, default)


def require_login() -> None:
    app_password = get_secret("APP_PASSWORD")
    if not app_password:
        st.error(
            "The dashboard is locked until you configure APP_PASSWORD. "
            "Add APP_PASSWORD to Streamlit Community Cloud → App settings → Secrets."
        )
        st.code('APP_PASSWORD = "choose-a-long-private-password"')
        st.stop()

    if st.session_state.get("authenticated"):
        return

    st.title("🔐 Personal AI Workforce")
    st.write("Enter your private dashboard password.")
    entered = st.text_input("Dashboard password", type="password")
    if st.button("Unlock dashboard", type="primary"):
        if entered == app_password:
            st.session_state["authenticated"] = True
            st.rerun()
        else:
            st.error("That password does not match.")
    st.stop()


def get_api_key() -> str:
    return get_secret("GEMINI_API_KEY")


# -----------------------------
# SQLite task and project memory
# -----------------------------
def db_connect():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def initialize_db():
    with db_connect() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                task TEXT NOT NULL,
                context TEXT,
                plan TEXT,
                research TEXT,
                analysis TEXT,
                final_report TEXT,
                status TEXT NOT NULL
            )
            """
        )
        conn.commit()


def save_task(task, context, result):
    created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with db_connect() as conn:
        cursor = conn.execute(
            """
            INSERT INTO tasks
            (created_at, task, context, plan, research, analysis, final_report, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                created_at,
                task,
                context,
                result.get("plan", ""),
                result.get("research", ""),
                result.get("analysis", ""),
                result.get("final_report", ""),
                "Awaiting your approval",
            ),
        )
        conn.commit()
        return cursor.lastrowid


def approve_task(task_id):
    with db_connect() as conn:
        conn.execute(
            "UPDATE tasks SET status = ? WHERE id = ?",
            ("Approved by you", task_id),
        )
        conn.commit()


def recent_tasks(limit=5):
    with db_connect() as conn:
        rows = conn.execute(
            """
            SELECT id, created_at, task, status, final_report
            FROM tasks ORDER BY id DESC LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [dict(row) for row in rows]


def get_task(task_id):
    with db_connect() as conn:
        row = conn.execute(
            "SELECT * FROM tasks WHERE id = ?", (task_id,)
        ).fetchone()
    return dict(row) if row else None


def build_memory_context():
    rows = recent_tasks(5)
    if not rows:
        return "No previous tasks are stored yet."
    pieces = []
    for row in reversed(rows):
        summary = (row["final_report"] or "")[:900]
        pieces.append(
            f"Previous task: {row['task']}\n"
            f"Status: {row['status']}\n"
            f"Previous result excerpt: {summary}"
        )
    return "\n\n---\n\n".join(pieces)


# -----------------------------
# Gemini model calls
# -----------------------------
def is_temporary_overload(exc: Exception) -> bool:
    """Return True for temporary Gemini service-unavailable errors."""
    message = str(exc).lower()
    return (
        "503" in message
        or "unavailable" in message
        or "high demand" in message
        or "temporarily overloaded" in message
    )


def generate_with_fallback(client, prompt):
    """
    Try the primary model with short exponential backoff.
    If it remains unavailable, try the lighter fallback model.
    """
    last_error = None

    for attempt, delay in enumerate((0, 2, 4), start=1):
        if delay:
            time.sleep(delay)
        try:
            response = client.models.generate_content(
                model=MODEL,
                contents=prompt,
            )
            answer = getattr(response, "text", None)
            if not answer:
                raise RuntimeError("The model returned an empty response.")
            return answer.strip(), MODEL
        except Exception as exc:
            last_error = exc
            if not is_temporary_overload(exc):
                raise

    # The primary model remained unavailable; try the lighter fallback.
    for delay in (0, 2):
        if delay:
            time.sleep(delay)
        try:
            response = client.models.generate_content(
                model=FALLBACK_MODEL,
                contents=prompt,
            )
            answer = getattr(response, "text", None)
            if not answer:
                raise RuntimeError("The fallback model returned an empty response.")
            return answer.strip(), FALLBACK_MODEL
        except Exception as exc:
            last_error = exc
            if not is_temporary_overload(exc):
                raise

    raise RuntimeError(
        "Both Gemini models are temporarily unavailable. "
        f"Primary: {last_error}. Try again later."
    )


def ask_gemini(client, role, instructions, task, context, memory, extra=""):
    prompt = f"""
You are the {role} in a supervised personal AI workforce.

ROLE INSTRUCTIONS:
{instructions}

USER ASSIGNMENT:
{task}

USER-PROVIDED CONTEXT / SOURCE MATERIAL:
{context if context.strip() else "No additional context supplied."}

RECENT PROJECT MEMORY:
{memory}

ADDITIONAL MATERIAL:
{extra}

Rules:
- Be useful, clear, and specific.
- Do not invent facts, citations, URLs, statistics, or actions.
- If current information or external research is needed but no source material or browsing tool is available, say so clearly.
- Distinguish facts, assumptions, and recommendations.
- Do not send messages, spend money, publish, delete files, or take external actions.
"""
    answer, _used_model = generate_with_fallback(client, prompt)
    return answer


# -----------------------------
# LangGraph workflow
# -----------------------------
class WorkforceState(TypedDict, total=False):
    task: str
    context: str
    memory: str
    plan: str
    research: str
    analysis: str
    final_report: str


def build_workflow(client):
    def manager_node(state: WorkforceState):
        plan = ask_gemini(
            client,
            "Chief AI Manager",
            (
                "Turn the assignment into a short, ordered work plan. "
                "Explain what the Research Agent should do and what the Analysis "
                "Agent should do. Identify missing information and risks. "
                "Do not answer the whole assignment yet."
            ),
            state["task"],
            state.get("context", ""),
            state.get("memory", ""),
        )
        return {"plan": plan}

    def researcher_node(state: WorkforceState):
        research = ask_gemini(
            client,
            "Research Agent",
            (
                "Develop a research brief using the supplied context and your "
                "existing knowledge. Identify useful facts, questions, assumptions, "
                "and what would need external verification. Do not pretend to have "
                "searched the live web. Never fabricate citations."
            ),
            state["task"],
            state.get("context", ""),
            state.get("memory", ""),
            extra="Manager's work plan:\n" + state.get("plan", ""),
        )
        return {"research": research}

    def analyst_node(state: WorkforceState):
        analysis = ask_gemini(
            client,
            "Analysis Agent",
            (
                "Independently analyze the assignment. Develop practical options, "
                "trade-offs, risks, and recommendations. Challenge weak assumptions. "
                "Do not simply repeat the Research Agent."
            ),
            state["task"],
            state.get("context", ""),
            state.get("memory", ""),
            extra="Manager's work plan:\n" + state.get("plan", ""),
        )
        return {"analysis": analysis}

    def reviewer_node(state: WorkforceState):
        final_report = ask_gemini(
            client,
            "Final Reviewer",
            (
                "Combine the manager's plan, research brief, and independent analysis "
                "into a useful deliverable. Resolve contradictions where possible. "
                "Flag anything that remains uncertain or needs external verification. "
                "Include a short 'Limitations and next steps' section. "
                "Do not claim that external actions were completed."
            ),
            state["task"],
            state.get("context", ""),
            state.get("memory", ""),
            extra=(
                "MANAGER PLAN:\n" + state.get("plan", "") +
                "\n\nRESEARCH BRIEF:\n" + state.get("research", "") +
                "\n\nINDEPENDENT ANALYSIS:\n" + state.get("analysis", "")
            ),
        )
        return {"final_report": final_report}

    graph = StateGraph(WorkforceState)
    graph.add_node("manager", manager_node)
    graph.add_node("researcher", researcher_node)
    graph.add_node("analyst", analyst_node)
    graph.add_node("reviewer", reviewer_node)

    graph.add_edge(START, "manager")
    graph.add_edge("manager", "researcher")
    graph.add_edge("manager", "analyst")
    graph.add_edge(["researcher", "analyst"], "reviewer")
    graph.add_edge("reviewer", END)

    return graph.compile()


# -----------------------------
# Streamlit user interface
# -----------------------------
st.set_page_config(
    page_title=APP_TITLE,
    page_icon="🤖",
    layout="wide",
)

require_login()
initialize_db()

st.title("🤖 Personal AI Workforce")
st.caption("Version 1 · Supervised autonomy · Two concurrent specialist agents")

with st.sidebar:
    st.header("Control center")
    st.success("Dashboard unlocked")
    st.write(f"**Primary model:** `{MODEL}`")
    st.write(f"**Backup model:** `{FALLBACK_MODEL}`")
    st.write("**Workflow:** Manager → Research + Analysis → Reviewer")
    st.write("**Memory:** SQLite task history")
    if st.button("Lock dashboard"):
        st.session_state["authenticated"] = False
        st.rerun()

    st.divider()
    st.subheader("Recent assignments")
    history = recent_tasks(8)
    if history:
        for item in history:
            st.caption(
                f"#{item['id']} · {item['status']} · "
                f"{item['task'][:65]}"
            )
    else:
        st.caption("No saved assignments yet.")

api_key = get_api_key()
if not api_key:
    st.error(
        "Gemini API key not found. Add GEMINI_API_KEY to your Streamlit app Secrets."
    )
    st.code('GEMINI_API_KEY = "paste-your-private-key-here"')
    st.stop()

client = genai.Client(api_key=api_key)

with st.expander("1 · Test your AI connection", expanded=True):
    st.write("Run this once before your first assignment.")
    if st.button("Test Gemini connection"):
        try:
            with st.spinner("Testing the primary model and backup if needed..."):
                answer, used_model = generate_with_fallback(
                    client,
                    "Reply with exactly: AI CONNECTION WORKED",
                )
            st.success(f"Connection successful using {used_model}.")
            st.write(answer)
        except Exception as exc:
            st.error("Connection test failed.")
            st.code(str(exc))

st.divider()
st.subheader("2 · Give your workforce an assignment")

task = st.text_area(
    "What should your AI team accomplish?",
    height=130,
    placeholder=(
        "Example: Compare three realistic online business ideas I could start "
        "with little money. Explain the startup work, risks, competition, and "
        "which one is most practical."
    ),
)

context = st.text_area(
    "Optional: Add project details, pasted source material, or instructions",
    height=110,
    placeholder="Paste relevant notes or source text here. Do not include passwords or sensitive information.",
)

run_col, info_col = st.columns([1, 2])
with run_col:
    run_button = st.button(
        "🚀 Start AI workforce",
        type="primary",
        use_container_width=True,
        disabled=not task.strip(),
    )
with info_col:
    st.caption(
        "The manager creates a plan. Two agents work concurrently. "
        "A reviewer combines their work. Nothing is sent or published."
    )

if run_button:
    try:
        memory = build_memory_context()
        workflow = build_workflow(client)
        initial_state = {
            "task": task.strip(),
            "context": context.strip(),
            "memory": memory,
        }

        with st.status("Your AI workforce is working...", expanded=True) as status:
            st.write("Chief AI Manager is preparing the work plan.")
            result = workflow.invoke(initial_state)
            st.write("Research and Analysis agents completed.")
            st.write("Final Reviewer prepared the deliverable.")
            status.update(label="Assignment completed", state="complete")

        task_id = save_task(task.strip(), context.strip(), result)
        st.session_state["latest_task_id"] = task_id
        st.session_state["latest_result"] = result
        st.success(f"Assignment #{task_id} saved. It is awaiting your approval.")
    except Exception as exc:
        st.error("The assignment could not be completed.")
        st.write(
            "Check your API key, model availability, internet connection, "
            "and free-tier quota. Your dashboard has not approved or performed "
            "any external action."
        )
        st.code(str(exc))

if st.session_state.get("latest_result"):
    result = st.session_state["latest_result"]
    task_id = st.session_state.get("latest_task_id")

    st.divider()
    st.subheader(f"3 · Review assignment #{task_id}")

    with st.expander("Chief AI Manager — work plan", expanded=True):
        st.markdown(result.get("plan", "No plan returned."))

    with st.expander("Research Agent — research brief", expanded=True):
        st.markdown(result.get("research", "No research returned."))

    with st.expander("Analysis Agent — independent analysis", expanded=True):
        st.markdown(result.get("analysis", "No analysis returned."))

    st.subheader("Final reviewed deliverable")
    final_report = result.get("final_report", "")
    st.markdown(final_report)

    report_text = (
        f"# Personal AI Workforce — Assignment #{task_id}\n\n"
        f"## Assignment\n{task}\n\n"
        f"## Manager's plan\n{result.get('plan', '')}\n\n"
        f"## Research brief\n{result.get('research', '')}\n\n"
        f"## Independent analysis\n{result.get('analysis', '')}\n\n"
        f"## Final reviewed deliverable\n{final_report}\n"
    )

    st.download_button(
        "⬇️ Download complete report",
        data=report_text,
        file_name=f"ai_workforce_assignment_{task_id}.md",
        mime="text/markdown",
    )

    saved = get_task(task_id)
    if saved and saved["status"] != "Approved by you":
        st.warning(
            "This is a draft. Review it before approving. Approval records your "
            "decision; it does not publish, email, or execute anything."
        )
        if st.button("✅ I approve this result", type="primary"):
            approve_task(task_id)
            st.success("Your approval has been recorded.")
            st.rerun()
    elif saved:
        st.success("You approved this result.")

st.divider()
st.subheader("4 · Project memory")
st.caption(
    "Recent assignments are stored in the app's SQLite database. "
    "On free cloud hosting, local files may not survive every restart or rebuild. "
    "Download important reports to keep your own copy."
)

history = recent_tasks(20)
if history:
    display_rows = [
        {
            "ID": item["id"],
            "Created (UTC)": item["created_at"],
            "Status": item["status"],
            "Assignment": item["task"][:120],
        }
        for item in history
    ]
    st.dataframe(display_rows, use_container_width=True, hide_index=True)
else:
    st.info("Your task history will appear here after your first assignment.")

st.caption(
    "Safety: Agents can research, analyze, and draft. This Version 1 cannot "
    "send messages, spend money, publish content, or delete files."
)
