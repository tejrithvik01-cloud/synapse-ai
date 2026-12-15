# Synapse AI 🧠

A study assistant that transforms lecture PDFs into summaries, flashcards, and practice questions.

## Features

- **PDF Upload:** Extracts text from lecture notes and study materials.
- **AI Summaries:** Generates concise summaries highlighting key concepts.
- **AI Flashcards:** Creates interactive flashcards with "Know it" and "Review again" options.
- **Practice Questions:** Generates multiple-choice questions with explanations.
- **Saved Progress:** Stores study progress so it persists between sessions.
- **Backup Mode:** Uses a local content-based generator when AI services are unavailable.

## Tech Stack

Python, Streamlit, Supabase, Gemini API, pypdf, Regular Expressions

## What I Learned

- Implementing persistent storage with Supabase instead of relying on temporary session data.
- Managing API keys securely through Streamlit Secrets.
- Integrating AI APIs into a Python application.
- Building PDF text extraction and processing workflows.
- Debugging deployment issues, including missing dependencies and configuration errors.

## Project Status

The core application is functional. User authentication and account-based study spaces are planned for future development.

## Live Demo

[Try Synapse AI](https://synapse-ai-study.streamlit.app)

## Source Code

[View on GitHub](https://github.com/tejrithvik01-cloud/synapse-ai)

---

Built as a personal project, with help from AI.
