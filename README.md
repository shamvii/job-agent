---
title: Job Application Agent
emoji: 💼
colorFrom: yellow
colorTo: gray
sdk: gradio
sdk_version: 5.23.0
app_file: app.py
pinned: false
---

# Job Application Agent

An agentic AI system that analyses your CV against a job description and generates a complete application package using LangChain.

## What it does

Upload your CV + paste a job description (or URL) → get:
- **Gap Analysis** — what matches, what's missing, match score
- **Rewritten CV** — tailored to the specific role
- **Cover Letter** — specific, compelling, under 350 words
- **Interview Tips** — questions, STAR stories, smart questions to ask
- **Download** — everything as a .docx file

## How it works

```
CV (PDF) + Job Description
        ↓
Chain 1: Gap Analysis      (LangChain + Gemini)
        ↓
Chain 2: CV Rewrite        (LangChain + Gemini)
        ↓
Chain 3: Cover Letter      (LangChain + Gemini)
        ↓
Chain 4: Interview Tips    (LangChain + Gemini)
        ↓
Output: Markdown preview + .docx download
```

## Stack
- LangChain (chain orchestration)
- Gemini 2.5 Flash (free tier)
- Gradio 5.23
- python-docx (document generation)
- BeautifulSoup (URL scraping)

## Setup

```bash
pip install -r requirements.txt
export GEMINI_API_KEY="your-key"
python3 app.py
```
