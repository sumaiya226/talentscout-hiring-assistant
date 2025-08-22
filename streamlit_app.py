from __future__ import annotations
import os
import re
import time
import json
import sqlite3
from typing import Dict, List, Optional

import streamlit as st
from dotenv import load_dotenv

# Ollama-only wrapper
from llm_providers import LLM, LLMResponse

load_dotenv()

# --------------------------
# App & page configuration
# --------------------------
st.set_page_config(page_title="TalentScout Hiring Assistant", page_icon="🧭", layout="centered")

# --------------------------
# UI Prompts (English only)
# --------------------------
PROMPTS = {
    "title": "🧭 TalentScout Hiring Assistant",
    "start": "Start New Interview",
    "input_placeholder": "Type your response here…",
    "greet": "Hello! I’m TalentScout, your hiring assistant. I’ll collect a few details and then ask 3–5 technical questions based on your role and tech stack. You can type 'exit' anytime to end.",
    "ask_full_name": "Please share your **Full Name** (first and last).",
    "ask_email": "Thanks! What’s your **Email Address**?",
    "ask_phone": "Great. What’s your **Phone Number** (include country code if possible)?",
    "ask_yoe": "How many **Years of Experience** do you have? (e.g., 2, 3.5)",
    "ask_role": "What **Role/Position** are you applying for? (e.g., Full-Stack Developer, Data Scientist)",
    "ask_location": "What is your **Current Location**? (City/Country)",
    "ask_stack": "Finally, please list your **Tech Stack** (languages, frameworks, databases, tools) separated by commas.",
    "confirm_details": "Thanks! I’ll now generate tailored technical questions.",
    "bye": "Thanks for your time! We’ll review and get back to you with next steps.",
    "exit_notice": "Conversation ended. Have a great day!",
    "db_saved": "✅ Conversation saved to local database.",
}

EXIT_KEYWORDS = {"exit", "quit", "bye", "goodbye", "stop", "end", "finish", "done"}

# --------------------------
# Validators
# --------------------------
def validate_name(name: str) -> bool:
    return bool(re.match(r"^[A-Za-z][A-Za-z\.\'\-\s]{1,}$", (name or "").strip()))

def validate_email(email: str) -> bool:
    return bool(re.match(r"^[\w\.\+\-]+@[\w\.\-]+\.[A-Za-z]{2,}$", (email or "").strip()))

def validate_phone(phone: str) -> bool:
    return bool(re.match(r"^\+?\d{10,15}$", (phone or "").strip()))

def validate_yoe(yoe: str) -> bool:
    try:
        val = float((yoe or "").strip())
        return 0 <= val <= 50
    except Exception:
        return False

def non_empty(text: str) -> bool:
    return bool(text and str(text).strip())

# --------------------------
# Database helpers
# --------------------------
DB_PATH = "candidates.db"

def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute(
        """
        CREATE TABLE IF NOT EXISTS conversations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp INTEGER,
            name TEXT,
            email TEXT,
            phone TEXT,
            role TEXT,
            location TEXT,
            experience TEXT,
            tech_stack TEXT,
            transcript_json TEXT,
            qa_pairs_json TEXT
        )
        """
    )
    conn.commit()
    conn.close()

def save_conversation(collected: Dict, messages: List[Dict], qa_pairs: List[Dict]):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute(
        """
        INSERT INTO conversations
        (timestamp, name, email, phone, role, location, experience, tech_stack, transcript_json, qa_pairs_json)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            int(time.time()),
            collected.get("full_name") or "",
            collected.get("email") or "",
            collected.get("phone") or "",
            collected.get("desired_role") or "",
            collected.get("current_location") or "",
            collected.get("years_experience") or "",
            ", ".join(collected.get("tech_stack") or []),
            json.dumps(messages, ensure_ascii=False),
            json.dumps(qa_pairs, ensure_ascii=False),
        ),
    )
    conn.commit()
    conn.close()

# --------------------------
# LLM Prompts
# --------------------------
def llm_questions_prompt(role: str, tech_stack: List[str]) -> str:
    techs = ", ".join(tech_stack)
    return f"""
You are a technical interviewer.

Role: {role}
Stack: {techs}

Generate 3–5 short screening questions. 
One per line. No numbering, no explanations, no answers.
"""

def llm_closing_prompt() -> str:
    return "Write one short thank-you line for the candidate. No extras."

# --------------------------
# Session State
# --------------------------
if "messages" not in st.session_state:
    st.session_state.messages: List[Dict[str, str]] = []

if "collected" not in st.session_state:
    st.session_state.collected = {
        "full_name": None,
        "email": None,
        "phone": None,
        "years_experience": None,
        "desired_role": None,
        "current_location": None,
        "tech_stack": [],
    }

if "interview_active" not in st.session_state:
    st.session_state.interview_active = False

if "current_field" not in st.session_state:
    st.session_state.current_field = None

if "questions_queue" not in st.session_state:
    st.session_state.questions_queue: List[str] = []

if "current_question" not in st.session_state:
    st.session_state.current_question: Optional[str] = None

if "total_questions" not in st.session_state:
    st.session_state.total_questions: int = 0

if "qa_pairs" not in st.session_state:
    st.session_state.qa_pairs: List[Dict] = []

# --------------------------
# UI
# --------------------------
st.title(PROMPTS["title"])

with st.sidebar:
    st.caption("Exit anytime with: exit, quit, bye, stop, end, finish, done")
    st.markdown("---")
    st.caption("LLM: Ollama (local)")

init_db()

# --------------------------
# Helpers
# --------------------------
def add_assistant(msg: str):
    st.session_state.messages.append({"role": "assistant", "content": msg})

def add_user(msg: str):
    st.session_state.messages.append({"role": "user", "content": msg})

def parse_stack(text: str) -> List[str]:
    return [t.strip() for t in re.split(r"[,/]", text or "") if t.strip()]

def next_unfilled_field() -> Optional[str]:
    order = ["full_name", "email", "phone", "years_experience", "desired_role", "current_location"]
    for f in order:
        if not st.session_state.collected.get(f):
            return f
    if not st.session_state.collected.get("tech_stack"):
        return "tech_stack"
    return None

def ask_for_field(field: str):
    mapping = {
        "full_name": PROMPTS["ask_full_name"],
        "email": PROMPTS["ask_email"],
        "phone": PROMPTS["ask_phone"],
        "years_experience": PROMPTS["ask_yoe"],
        "desired_role": PROMPTS["ask_role"],
        "current_location": PROMPTS["ask_location"],
        "tech_stack": PROMPTS["ask_stack"],
    }
    add_assistant(mapping[field])

def safe_split_questions(text: str) -> List[str]:
    # split by newlines, then fallback to sentence-splitting if too few
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    if len(lines) >= 1:
        return lines
    # naive sentence split fallback
    parts = re.split(r'(?<=[\.\?\!])\s+', text.strip())
    parts = [p.strip() for p in parts if p.strip()]
    return parts

def store_and_prompt_next():
    nxt = next_unfilled_field()
    st.session_state.current_field = nxt
    if nxt:
        ask_for_field(nxt)
        return

    # All basics collected -> generate questions via Ollama
    add_assistant(PROMPTS["confirm_details"])

    role = st.session_state.collected["desired_role"]
    stack = st.session_state.collected["tech_stack"] or []

    llm = LLM()
    sys_prompt = "You are a concise technical interviewer."
    user_prompt = llm_questions_prompt(role, stack)

    resp = llm.chat(sys_prompt, user_prompt)
    qs_text = resp.text or ""

    # If resp indicates an Ollama error (we prefix errors with ⚠️ in wrapper), show it and stop
    if qs_text.startswith("⚠️ Ollama"):
        # show the error to the user and stop the interview
        add_assistant(qs_text)
        save_conversation(st.session_state.collected, st.session_state.messages, st.session_state.qa_pairs)
        st.session_state.interview_active = False
        return

    # parse questions
    questions = safe_split_questions(qs_text)
    # limit to max 5
    questions = questions[:5]

    if not questions:
        add_assistant("⚠️ Ollama returned no questions. Please check your model/server.")
        save_conversation(st.session_state.collected, st.session_state.messages, st.session_state.qa_pairs)
        st.session_state.interview_active = False
        return

    st.session_state.questions_queue = questions
    st.session_state.total_questions = len(questions)
    st.session_state.current_field = "questions_asked"
    st.session_state.current_question = st.session_state.questions_queue.pop(0)
    add_assistant(f"**Question 1 of {st.session_state.total_questions}:** {st.session_state.current_question}")

def validate_and_set(field: str, text: str) -> bool:
    llm = LLM()
    if field == "full_name":
        if validate_name(text):
            st.session_state.collected["full_name"] = text.strip(); return True
        add_assistant(llm.chat("You are HR.", f"Re-ask for full name: The provided value '{text}' looks invalid.").text); return False

    if field == "email":
        if validate_email(text):
            st.session_state.collected["email"] = text.strip(); return True
        add_assistant(llm.chat("You are HR.", f"Re-ask for email: The provided value '{text}' looks invalid.").text); return False

    if field == "phone":
        if validate_phone(text):
            st.session_state.collected["phone"] = text.strip(); return True
        add_assistant(llm.chat("You are HR.", f"Re-ask for phone: The provided value '{text}' looks invalid.").text); return False

    if field == "years_experience":
        if validate_yoe(text):
            st.session_state.collected["years_experience"] = text.strip(); return True
        add_assistant(llm.chat("You are HR.", f"Re-ask for years of experience: The provided value '{text}' looks invalid.").text); return False

    if field == "desired_role":
        if non_empty(text):
            st.session_state.collected["desired_role"] = text.strip(); return True
        add_assistant(llm.chat("You are HR.", "Re-ask for desired role: cannot be empty.").text); return False

    if field == "current_location":
        if non_empty(text):
            st.session_state.collected["current_location"] = text.strip(); return True
        add_assistant(llm.chat("You are HR.", "Re-ask for location: cannot be empty.").text); return False

    if field == "tech_stack":
        stack = parse_stack(text)
        if stack:
            st.session_state.collected["tech_stack"] = stack; return True
        add_assistant(llm.chat("You are HR.", "Re-ask for tech stack: please list technologies separated by commas.").text); return False

    return False

# --------------------------
# Start Button
# --------------------------
if st.button(PROMPTS["start"], type="primary"):
    st.session_state.messages = []
    st.session_state.collected = {
        "full_name": None,
        "email": None,
        "phone": None,
        "years_experience": None,
        "desired_role": None,
        "current_location": None,
        "tech_stack": [],
    }
    st.session_state.interview_active = True
    st.session_state.current_field = "full_name"
    st.session_state.questions_queue = []
    st.session_state.current_question = None
    st.session_state.total_questions = 0
    st.session_state.qa_pairs = []
    add_assistant(PROMPTS["greet"])
    ask_for_field("full_name")

# --------------------------
# Chat input
# --------------------------
user_text = st.chat_input(PROMPTS["input_placeholder"]) if st.session_state.interview_active else None

if user_text is not None:
    # Add user's message
    add_user(user_text)

    # Exit handling
    if user_text.strip().lower() in EXIT_KEYWORDS:
        add_assistant(PROMPTS["exit_notice"])
        save_conversation(st.session_state.collected, st.session_state.messages, st.session_state.qa_pairs)
        st.session_state.interview_active = False

    elif st.session_state.current_field == "questions_asked":
        # Save Q&A
        if st.session_state.current_question:
            st.session_state.qa_pairs.append({"question": st.session_state.current_question, "answer": user_text})

        # Next question immediately
        if st.session_state.questions_queue:
            st.session_state.current_question = st.session_state.questions_queue.pop(0)
            q_num = len(st.session_state.qa_pairs) + 1
            add_assistant(f"**Question {q_num} of {st.session_state.total_questions}:** {st.session_state.current_question}")
        else:
            # Closing line via Ollama (optional; if Ollama fails, show message from wrapper)
            closing = LLM().chat("You are HR.", llm_closing_prompt()).text.strip()
            add_assistant(closing)
            save_conversation(st.session_state.collected, st.session_state.messages, st.session_state.qa_pairs)
            add_assistant(PROMPTS["db_saved"])
            st.session_state.interview_active = False

    else:
        # Standard info collection flow
        if st.session_state.current_field is None:
            st.session_state.current_field = next_unfilled_field()

        if st.session_state.current_field:
            accepted = validate_and_set(st.session_state.current_field, user_text)
            if accepted:
                store_and_prompt_next()

# --------------------------
# Render history
# --------------------------
for m in st.session_state.messages:
    with st.chat_message(m["role"]):
        st.markdown(m["content"])

st.markdown("---")
st.caption("© 2025 TalentScout (Fictional). Built with Streamlit + Python. LLM: Ollama (local).")
