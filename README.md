# 🧭 TalentScout Hiring Assistant

A **Streamlit + Python** application that conducts automated candidate screening interviews.  
The assistant collects candidate details, asks 3–5 tailored technical questions (powered by **Ollama**), and saves the entire transcript into a local SQLite database.

---

## ✨ Features
- Interactive chat interview (name, email, phone, experience, role, location, tech stack).
- Auto-generated **3–5 technical questions** from Ollama.
- Sequential Q&A flow (Question → Answer → Next Question).
- Stores full transcript and structured Q&A in **SQLite (`candidates.db`)**.
- Exit anytime with: `exit`, `quit`, `bye`, `stop`, `end`, `finish`, `done`.

---

## 🛠️ Requirements
- [Python 3.9+](https://www.python.org/downloads/)
- [Streamlit](https://streamlit.io/) (`pip install streamlit`)
- [Ollama](https://ollama.com/) installed locally

---

## 📦 Installation

1. **Clone this repo** or copy files into your project folder.

2. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

   Example `requirements.txt`:
   ```txt
   streamlit
   python-dotenv
   requests
   ```

3. **Install & run Ollama**:
   - Download and install Ollama from [ollama.com](https://ollama.com/).
   - Start the Ollama server:
     ```bash
     ollama serve
     ```
   - Pull the required model (default: `llama3.1`):
     ```bash
     ollama pull llama3.1
     ```

---

## 🚀 Running the App & Bot

### Step 1: Start Ollama (the bot)
In one terminal window:
```bash
ollama serve
```

This will start the Ollama server at `http://localhost:11434`.

---

### Step 2: Start the Streamlit Application
In another terminal window (same project folder):
```bash
streamlit run streamlit_app.py
```

This will open the TalentScout app at:  
👉 http://localhost:8501

---

## 📂 Data Storage
- All interview data is saved into **SQLite database (`candidates.db`)**.
- Each record contains:
  - Candidate details (name, email, phone, role, location, experience, tech stack)
  - Full transcript JSON
  - Structured Q&A JSON

---

## 🔄 Resetting the Database
If you want a fresh start (wipe all records):
```bash
rm candidates.db
```
The app will recreate the database automatically on next run.

---

## 📝 License
MIT
