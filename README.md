# Synapse AI 🧠

A study app that turns lecture PDFs into summaries, flashcards and practice questions.

## Features
- **PDF upload:** pulls the text out of your notes
- **AI summaries:** key points from your material
- **AI flashcards:** rate cards as "Know it" or "Review again"
- **Practice questions:** multiple choice with explanations
- **Saved progress:** stays after you refresh
- **Backup mode:** a basic local generator takes over if the AI fails

## Tech stack
Python, Streamlit, Supabase, Gemini API, pypdf, regular expressions

## What I learned
- My progress reset because it was only stored in the session, so I saved it to a Supabase database.
- I kept API keys in Streamlit secrets and out of GitHub.
- Debugging deployment errors, like missing libraries and keys.

## Status
The live app is private for now, since it doesn't have user accounts yet. Next up: logins and retrying missed questions.

Built as a personal project, with help from AI.
