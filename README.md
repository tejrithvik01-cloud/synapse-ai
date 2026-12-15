# Synapse AI

An AI-powered study assistant that transforms lecture PDFs into personalized learning materials.

**Live Demo:** https://synapse-ai-study.streamlit.app  
**GitHub:** https://github.com/tejrithvik01-cloud/synapse-ai

### Features
- PDF uploads and text extraction using PyPDF.
- AI-generated summaries, flashcards, and practice questions using Google Gemini.
- User authentication and persistent data storage with Supabase.
- Study dashboard and progress tracking.
- Local fallback generators and API retry handling.

### Tech Stack
Python, Streamlit, Google Gemini API, Supabase, PyPDF, Git, GitHub.

### Key Development Challenges
- Resolved Gemini API 503 errors by switching models and implementing retry logic.
- Implemented Supabase authentication and persistent storage.
- Configured database security through Row Level Security.
- Managed API secrets and resolved Git deployment issues.

### Run Locally

```bash
git clone https://github.com/tejrithvik01-cloud/synapse-ai.git
cd synapse-ai
pip install -r requirements.txt
python3 -m streamlit run app.py
```

Configure your Supabase and Gemini credentials in `.streamlit/secrets.toml` before running.

**Status:** Version 1.0 deployed.
