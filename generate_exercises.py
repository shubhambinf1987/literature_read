# pip install google-cloud-aiplatform python-docx
#
# Auth setup (run once in WSL2):
#   gcloud auth application-default login
#
# Required env var (or edit the constant below):
#   GCP_PROJECT_ID  — your Mayo Clinic GCP project ID

import os
import glob
import datetime
import json
import re

import vertexai
from vertexai.generative_models import GenerativeModel
from docx import Document
from docx.shared import Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH

BASE_DIR       = os.path.dirname(os.path.abspath(__file__))
PAPERS_DIR     = os.path.join(BASE_DIR, "papers")
EXERCISES_DIR  = os.path.join(BASE_DIR, "exercises")
LOGS_DIR       = os.path.join(BASE_DIR, "logs")

os.makedirs(EXERCISES_DIR, exist_ok=True)
os.makedirs(LOGS_DIR, exist_ok=True)

GCP_PROJECT = os.environ.get("GCP_PROJECT_ID", "YOUR_PROJECT_ID")
GCP_REGION  = "us-central1"
MODEL_ID    = "gemini-2.0-flash-001"


def log(msg: str) -> None:
    log_file = os.path.join(LOGS_DIR, "fetch_log.txt")
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{timestamp}] {msg}"
    print(line)
    with open(log_file, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def load_latest_papers() -> tuple[str, list[dict]]:
    """Return (date_str, list of paper dicts) from the most recent papers/*.txt."""
    files = sorted(glob.glob(os.path.join(PAPERS_DIR, "*.txt")))
    if not files:
        raise FileNotFoundError("No paper files found in papers/")
    latest = files[-1]
    date_str = os.path.splitext(os.path.basename(latest))[0]
    log(f"Loading papers from {latest}")

    papers = []
    current: dict = {}
    abstract_lines: list[str] = []
    in_abstract = False

    with open(latest, encoding="utf-8") as f:
        for raw_line in f:
            line = raw_line.rstrip("\n")
            if line.startswith("=== Paper"):
                if current:
                    current["abstract"] = " ".join(abstract_lines)
                    papers.append(current)
                current = {}
                abstract_lines = []
                in_abstract = False
            elif line.startswith("PMID:"):
                current["pmid"] = line.split(":", 1)[1].strip()
                in_abstract = False
            elif line.startswith("Title:"):
                current["title"] = line.split(":", 1)[1].strip()
                in_abstract = False
            elif line.startswith("DOI:"):
                current["doi"] = line.split(":", 1)[1].strip()
                in_abstract = False
            elif line.startswith("PMC:"):
                current["pmc_id"] = line.split(":", 1)[1].strip()
                in_abstract = False
            elif line.startswith("Abstract:"):
                in_abstract = True
            elif in_abstract:
                abstract_lines.append(line)

    if current:
        current["abstract"] = " ".join(abstract_lines)
        papers.append(current)

    return date_str, papers


EXERCISE_SCHEMA = """\
Return a JSON array with one object per paper, in the same order as the input.
Each object must have exactly these keys:
  "pmid"                 : string — the PMID of the paper
  "summary"              : string — 3-sentence plain-text summary
  "methods"              : string — tools, algorithms, and languages used
  "data_source"          : string — accession numbers or download links if mentioned, else "Not specified"
  "code_walkthrough"     : string — annotated Python/R pseudocode with block-by-block explanations
  "expected_output"      : string — plain-text description of what the code produces
  "figure_reproduction"  : string — short Python/R code snippet to reproduce a key figure
  "clinical_relevance"   : string — 1-2 sentences on ONT/NGS clinical relevance
  "follow_up_questions"  : array of 3 strings

Output raw JSON only — no markdown fences, no extra text.\
"""


def build_prompt(papers: list[dict]) -> str:
    parts = [EXERCISE_SCHEMA, "\n\nPapers:\n"]
    for i, p in enumerate(papers, 1):
        parts.append(f"--- Paper {i} ---")
        parts.append(f"PMID: {p['pmid']}")
        parts.append(f"Title: {p['title']}")
        parts.append(f"DOI: {p.get('doi', '')}")
        parts.append(f"Abstract: {p['abstract']}\n")
    return "\n".join(parts)


def call_gemini(prompt: str) -> list[dict]:
    vertexai.init(project=GCP_PROJECT, location=GCP_REGION)
    model = GenerativeModel(MODEL_ID)
    response = model.generate_content(
        prompt,
        generation_config={"temperature": 0.2, "max_output_tokens": 8192},
    )
    raw = response.text.strip()
    # Strip accidental markdown fences if model adds them
    raw = re.sub(r"^```[a-z]*\n?", "", raw)
    raw = re.sub(r"\n?```$", "", raw)
    return json.loads(raw)


def add_heading(doc: Document, text: str, level: int = 1) -> None:
    p = doc.add_heading(text, level=level)
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT


def add_body(doc: Document, text: str) -> None:
    para = doc.add_paragraph(text)
    para.style.font.size = Pt(11)


def write_docx(exercise: dict, date_str: str) -> str:
    pmid = exercise.get("pmid", "UNKNOWN")
    filename = f"{pmid}_{date_str}.docx"
    out_path = os.path.join(EXERCISES_DIR, filename)

    doc = Document()
    doc.core_properties.author = "Literature Automation Pipeline"

    add_heading(doc, f"Paper {pmid} — Learning Exercises", level=1)
    add_heading(doc, "Paper Summary", level=2)
    add_body(doc, exercise.get("summary", ""))

    add_heading(doc, "Methods Used", level=2)
    add_body(doc, exercise.get("methods", ""))

    add_heading(doc, "Data Source", level=2)
    add_body(doc, exercise.get("data_source", ""))

    add_heading(doc, "Annotated Code Walkthrough", level=2)
    add_body(doc, exercise.get("code_walkthrough", ""))

    add_heading(doc, "Expected Output", level=2)
    add_body(doc, exercise.get("expected_output", ""))

    add_heading(doc, "Figure Reproduction Code", level=2)
    add_body(doc, exercise.get("figure_reproduction", ""))

    add_heading(doc, "Clinical Relevance", level=2)
    add_body(doc, exercise.get("clinical_relevance", ""))

    add_heading(doc, "Follow-Up Questions", level=2)
    for q in exercise.get("follow_up_questions", []):
        doc.add_paragraph(q, style="List Number")

    doc.save(out_path)
    return out_path


def main() -> None:
    log("generate_exercises.py started")

    date_str, papers = load_latest_papers()
    log(f"Loaded {len(papers)} papers dated {date_str}")

    if not papers:
        log("No papers to process. Exiting.")
        return

    prompt = build_prompt(papers)
    log(f"Calling Vertex AI ({MODEL_ID}) with {len(papers)} papers in one request...")
    exercises = call_gemini(prompt)
    log(f"Received {len(exercises)} exercise blocks from Gemini")

    for exercise in exercises:
        out_path = write_docx(exercise, date_str)
        log(f"Saved: {out_path}")

    log("generate_exercises.py completed successfully")


if __name__ == "__main__":
    main()
