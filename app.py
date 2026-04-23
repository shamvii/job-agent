import os
import time
import tempfile
import requests
from bs4 import BeautifulSoup
from pypdf import PdfReader
import gradio as gr
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from groq import Groq

# ── Config ────────────────────────────────────────────────────────────────────
MODEL_NAME = "llama-3.3-70b-versatile"

# ── Setup ─────────────────────────────────────────────────────────────────────
groq_client = Groq(api_key=os.environ["GROQ_API_KEY"])


# ── Helpers ───────────────────────────────────────────────────────────────────

def extract_cv(pdf_path: str) -> str:
    reader = PdfReader(pdf_path)
    return "\n".join(p.extract_text() or "" for p in reader.pages)


def extract_from_url(url: str) -> str:
    try:
        headers  = {"User-Agent": "Mozilla/5.0"}
        response = requests.get(url, headers=headers, timeout=10)
        soup     = BeautifulSoup(response.text, "html.parser")
        for tag in soup(["script", "style", "nav", "footer", "header"]):
            tag.decompose()
        return soup.get_text(separator="\n", strip=True)[:4000]
    except Exception as e:
        return f"Could not scrape URL: {str(e)}"


def call_groq(system: str, user: str) -> str:
    response = groq_client.chat.completions.create(
        model=MODEL_NAME,
        messages=[
            {"role": "system", "content": system},
            {"role": "user",   "content": user},
        ],
        temperature=0.3,
        max_tokens=4096,
    )
    return response.choices[0].message.content


# ── 4 Chains ──────────────────────────────────────────────────────────────────

def run_gap_analysis(cv: str, job: str) -> str:
    return call_groq(
        "You are an expert career coach and talent acquisition specialist.",
        f"""Analyze the gap between this candidate's CV and the job description.

CV:
{cv}

JOB DESCRIPTION:
{job}

## ✅ Strong Matches
List skills and experience that strongly match. Be specific.

## ⚠️ Partial Matches
Areas with some overlap that could be strengthened.

## ❌ Missing Requirements
Skills or experience absent from the CV.

## 💡 Key Recommendations
3-5 actionable recommendations to bridge the gap.

## 📊 Match Score
Score out of 100 with one-line justification."""
    )


def run_cv_rewrite(cv: str, job: str, gap: str) -> str:
    return call_groq(
        "You are an expert CV writer with 15 years of experience.",
        f"""Rewrite this CV tailored to the specific job.

ORIGINAL CV:
{cv}

TARGET JOB:
{job}

GAP ANALYSIS:
{gap}

Rules:
1. Keep all facts accurate — never invent experience
2. Reframe existing experience to highlight relevance
3. Use keywords from the job description naturally
4. Strengthen bullets with metrics and impact
5. Write a powerful 3-sentence professional summary

Sections: Professional Summary · Core Skills · Experience · Education · Certifications"""
    )


def run_cover_letter(cv: str, job: str, gap: str) -> str:
    return call_groq(
        "You are an expert cover letter writer.",
        f"""Write a compelling cover letter.

CV: {cv}
JOB: {job}
GAP: {gap}

4 paragraphs: Opening hook · Specific achievements · Role fit · Confident close
Rules: Never start with "I am writing to apply" · Under 350 words · Human and confident"""
    )


def run_interview_tips(cv: str, job: str, gap: str) -> str:
    return call_groq(
        "You are an expert interview coach.",
        f"""Create an interview prep guide.

CV: {cv}
JOB: {job}
GAP: {gap}

## 🎯 5 Likely Interview Questions
Each with a suggested answer approach using their actual experience.

## 💪 How to Address Gaps
Strategy for each gap if raised in interview.

## 🌟 3 STAR Stories to Prepare
Specific stories from their CV using Situation, Task, Action, Result.

## ❓ Smart Questions to Ask
5 thoughtful questions showing genuine interest.

## ⚡ Final Tips
3 role-specific tips."""
    )


# ── .docx generation ──────────────────────────────────────────────────────────

def create_docx(gap: str, cv: str, letter: str, tips: str) -> str:
    doc   = Document()
    title = doc.add_heading("Job Application Package", 0)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for heading, content in [
        ("Gap Analysis", gap), ("Tailored CV", cv),
        ("Cover Letter", letter), ("Interview Preparation", tips),
    ]:
        doc.add_page_break()
        doc.add_heading(heading, level=1)
        for line in content.split("\n"):
            if not line.strip(): continue
            if line.startswith("## "): doc.add_heading(line[3:], level=2)
            elif line.startswith("# "): doc.add_heading(line[2:], level=1)
            else: doc.add_paragraph(line)
    path = tempfile.mktemp(suffix=".docx")
    doc.save(path)
    return path


# ── Main pipeline ─────────────────────────────────────────────────────────────

def run_agent(cv_file, job_text, job_url, progress=gr.Progress()):
    if cv_file is None:
        return "⚠️ Please upload your CV.", "", "", "", None

    job_description = ""
    if job_url and job_url.strip():
        progress(0.05, desc="🔍 Scraping job description from URL...")
        job_description = extract_from_url(job_url.strip())
    if job_text and job_text.strip():
        job_description += "\n\n" + job_text.strip()

    if not job_description.strip():
        return "⚠️ Please provide a job description or URL.", "", "", "", None

    try:
        progress(0.10, desc="📄 Reading your CV...")
        cv_text = extract_cv(cv_file.name)

        progress(0.25, desc="🔬 Running gap analysis — comparing CV to job requirements...")
        gap = run_gap_analysis(cv_text, job_description)

        progress(0.45, desc="✍️  Rewriting your CV for this specific role...")
        cv_rewritten = run_cv_rewrite(cv_text, job_description, gap)

        progress(0.65, desc="✉️  Crafting your cover letter...")
        letter = run_cover_letter(cv_text, job_description, gap)

        progress(0.82, desc="🎯 Preparing your interview guide...")
        tips = run_interview_tips(cv_text, job_description, gap)

        progress(0.95, desc="📦 Compiling your .docx package...")
        docx_path = create_docx(gap, cv_rewritten, letter, tips)

        progress(1.00, desc="✅ Done! Your application package is ready.")
        return gap, cv_rewritten, letter, tips, docx_path

    except Exception as e:
        return f"✗ Error: {str(e)}", "", "", "", None


# ── Gradio UI ─────────────────────────────────────────────────────────────────

CSS = """
@import url('https://fonts.googleapis.com/css2?family=Syne:wght@400;600;700&family=JetBrains+Mono:wght@300;400;500&display=swap');


body, .gradio-container {
    background: #0a0010 !important;
    color: #e8d5f5 !important;
    font-family: 'JetBrains Mono', monospace !important;
}

.gradio-container {
    max-width: 1080px !important;
    margin: 0 auto !important;
    padding: 2rem !important;
    background: #0a0010 !important;
}

/* ── Neon glow variables ── */
:root {
    --pink:   #ff2d78;
    --purple: #bf5fff;
    --glow-pink:   0 0 8px #ff2d78, 0 0 20px #ff2d7855;
    --glow-purple: 0 0 8px #bf5fff, 0 0 20px #bf5fff55;
    --bg:     #0a0010;
    --bg2:    #120020;
    --border: #2a0a3a;
    --text:   #e8d5f5;
    --muted:  #7a5a8a;
}

/* ── Header ── */
#header {
    text-align: center;
    padding: 3rem 0 2.5rem;
    border-bottom: 1px solid var(--border);
    margin-bottom: 2.5rem;
    position: relative;
}
#header::after {
    content: '';
    position: absolute;
    bottom: -1px; left: 50%;
    transform: translateX(-50%);
    width: 200px; height: 1px;
    background: linear-gradient(90deg, transparent, var(--pink), var(--purple), transparent);
}
#header h1 {
    font-family: 'Syne', sans-serif !important;
    font-size: 2.8rem !important;
    font-weight: 700 !important;
    letter-spacing: -0.02em !important;
    margin-bottom: 0.6rem !important;
    color: #ff2d78 !important;
    text-shadow: 0 0 8px #ff2d78, 0 0 20px #ff2d7855 !important;
}
#header p {
    font-size: 0.65rem;
    color: var(--muted);
    letter-spacing: 0.2em;
    text-transform: uppercase;
}

/* ── Labels ── */
label span {
    font-size: 0.65rem !important;
    letter-spacing: 0.15em !important;
    text-transform: uppercase !important;
    color: var(--muted) !important;
    font-family: 'JetBrains Mono', monospace !important;
}

/* ── Inputs ── */
textarea, input {
    background: var(--bg2) !important;
    border: 1px solid var(--border) !important;
    border-radius: 6px !important;
    color: var(--text) !important;
    font-family: 'JetBrains Mono', monospace !important;
    font-size: 0.82rem !important;
    transition: border-color 0.2s, box-shadow 0.2s !important;
}
textarea:focus, input:focus {
    border-color: var(--purple) !important;
    box-shadow: var(--glow-purple) !important;
    outline: none !important;
}

/* ── Upload ── */
.upload-container, [data-testid="upload-box"] {
    border: 1px dashed var(--border) !important;
    background: var(--bg2) !important;
    border-radius: 8px !important;
    transition: border-color 0.2s !important;
}
.upload-container:hover { border-color: var(--pink) !important; }

/* ── Run button ── */
#run-btn {
    background: linear-gradient(135deg, var(--pink), var(--purple)) !important;
    color: #fff !important;
    border: none !important;
    border-radius: 6px !important;
    font-family: 'JetBrains Mono', monospace !important;
    font-weight: 500 !important;
    font-size: 0.78rem !important;
    letter-spacing: 0.12em !important;
    text-transform: uppercase !important;
    width: 100% !important;
    padding: 0.9rem !important;
    box-shadow: var(--glow-pink) !important;
    transition: opacity 0.2s, box-shadow 0.2s !important;
}
#run-btn:hover {
    opacity: 0.9 !important;
    box-shadow: 0 0 16px #ff2d78, 0 0 40px #ff2d7866 !important;
}

/* ── Tabs ── */
.tab-nav { border-bottom: 1px solid var(--border) !important; background: transparent !important; }
.tab-nav button {
    font-family: 'JetBrains Mono', monospace !important;
    font-size: 0.65rem !important;
    letter-spacing: 0.12em !important;
    text-transform: uppercase !important;
    color: var(--muted) !important;
    background: transparent !important;
    border: none !important;
    padding: 0.7rem 1rem !important;
    transition: color 0.2s !important;
}
.tab-nav button.selected {
    color: var(--pink) !important;
    border-bottom: 2px solid var(--pink) !important;
    text-shadow: var(--glow-pink) !important;
}
.tab-nav button:hover { color: var(--purple) !important; }

/* ── Markdown output ── */
.markdown-body, [class*="Markdown"], .prose {
    background: var(--bg) !important;
    color: var(--text) !important;
    font-size: 0.87rem !important;
    line-height: 1.85 !important;
    padding: 1rem !important;
}
[class*="Markdown"] h1, [class*="Markdown"] h2, [class*="Markdown"] h3 {
    font-family: 'Syne', sans-serif !important;
    font-weight: 600 !important;
    background: linear-gradient(135deg, var(--pink), var(--purple)) !important;
    -webkit-background-clip: text !important;
    -webkit-text-fill-color: transparent !important;
    background-clip: text !important;
    margin: 1.2rem 0 0.5rem !important;
}
[class*="Markdown"] p, [class*="Markdown"] li { color: var(--text) !important; }
[class*="Markdown"] strong { color: #fff !important; }

/* ── Progress bar ── */
.progress-bar { background: linear-gradient(90deg, var(--pink), var(--purple)) !important; }

/* ── File download ── */
.file-preview {
    background: var(--bg2) !important;
    border: 1px solid var(--border) !important;
    border-radius: 6px !important;
    color: var(--text) !important;
}

/* ── Scrollbar ── */
::-webkit-scrollbar { width: 6px; }
::-webkit-scrollbar-track { background: var(--bg); }
::-webkit-scrollbar-thumb { background: var(--border); border-radius: 3px; }
::-webkit-scrollbar-thumb:hover { background: var(--purple); }
"""

with gr.Blocks(title="Job Application Agent", css=CSS) as demo:

    gr.HTML("""
    <div id="header">
        <h1>Job Application Agent</h1>
        <p>Groq · Llama 3.3 · 4 Chains · Gap Analysis · CV · Cover Letter · Interview Prep</p>
    </div>
    """)

    with gr.Row():
        with gr.Column(scale=1):
            cv_file  = gr.File(label="Upload CV (PDF)", file_types=[".pdf"])
            job_url  = gr.Textbox(
                placeholder="https://company.com/jobs/role",
                label="Job URL (optional — agent scrapes it)",
            )
            job_text = gr.Textbox(
                placeholder="Or paste the job description here...",
                label="Job Description",
                lines=10,
            )
            run_btn = gr.Button("⚡ Analyse & Generate", elem_id="run-btn")

        with gr.Column(scale=2):
            with gr.Tabs():
                with gr.Tab("📊 Gap Analysis"):
                    gap_out    = gr.Markdown()
                with gr.Tab("📄 Rewritten CV"):
                    cv_out     = gr.Markdown()
                with gr.Tab("✉️ Cover Letter"):
                    letter_out = gr.Markdown()
                with gr.Tab("🎯 Interview Prep"):
                    tips_out   = gr.Markdown()
                with gr.Tab("⬇️ Download"):
                    gr.Markdown("### Your Complete Application Package")
                    gr.Markdown("All 4 outputs compiled into a single Word document ready to edit.")
                    docx_out = gr.File(label="Download .docx")

    run_btn.click(
        fn=run_agent,
        inputs=[cv_file, job_text, job_url],
        outputs=[gap_out, cv_out, letter_out, tips_out, docx_out],
    )

if __name__ == "__main__":
    demo.launch()
