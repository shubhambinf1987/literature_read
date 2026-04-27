# pip install requests
# stdlib only beyond requests: os, datetime, urllib.parse, xml.etree.ElementTree

import os
import datetime
import time
import xml.etree.ElementTree as ET
import requests

BASE_DIR   = os.path.dirname(os.path.abspath(__file__))
PAPERS_DIR = os.path.join(BASE_DIR, "papers")
LOGS_DIR   = os.path.join(BASE_DIR, "logs")
PDF_DIR    = os.path.join(BASE_DIR, "pdfs")

for d in (PAPERS_DIR, LOGS_DIR, PDF_DIR):
    os.makedirs(d, exist_ok=True)

ESEARCH_URL  = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
EFETCH_URL   = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"
PMC_OA_URL   = "https://www.ncbi.nlm.nih.gov/pmc/utils/oa/oa.fcgi"
MAX_RESULTS  = 3

QUERY = (
    '("machine learning" OR "deep learning" OR "transformer")'
    " AND "
    '("Oxford Nanopore" OR "long-read sequencing" OR "copy number"'
    ' OR "structural variant" OR "methylation" OR "clinical genomics")'
)


def log(msg: str, log_file: str) -> None:
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{timestamp}] {msg}"
    print(line)
    with open(log_file, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def esearch(query: str, days: int = 2) -> list[str]:
    mindate = (datetime.date.today() - datetime.timedelta(days=days)).strftime("%Y/%m/%d")
    maxdate = datetime.date.today().strftime("%Y/%m/%d")
    params = {
        "db": "pubmed",
        "term": query,
        "retmax": MAX_RESULTS,
        "retmode": "xml",
        "datetype": "edat",
        "mindate": mindate,
        "maxdate": maxdate,
        "sort": "relevance",
    }
    resp = requests.get(ESEARCH_URL, params=params, timeout=30)
    resp.raise_for_status()
    root = ET.fromstring(resp.text)
    return [id_el.text for id_el in root.findall(".//Id")]


def efetch_papers(pmids: list[str]) -> list[dict]:
    if not pmids:
        return []
    params = {
        "db": "pubmed",
        "id": ",".join(pmids),
        "retmode": "xml",
        "rettype": "abstract",
    }
    resp = requests.get(EFETCH_URL, params=params, timeout=30)
    resp.raise_for_status()
    root = ET.fromstring(resp.text)

    papers = []
    for article in root.findall(".//PubmedArticle"):
        pmid_el = article.find(".//PMID")
        title_el = article.find(".//ArticleTitle")
        abstract_parts = article.findall(".//AbstractText")
        doi_el = article.find(".//ArticleId[@IdType='doi']")
        pmc_el = article.find(".//ArticleId[@IdType='pmc']")

        pmid     = pmid_el.text if pmid_el is not None else "UNKNOWN"
        title    = "".join(title_el.itertext()) if title_el is not None else "No title"
        abstract = " ".join("".join(p.itertext()) for p in abstract_parts) if abstract_parts else "No abstract"
        doi      = doi_el.text if doi_el is not None else ""
        pmc_id   = pmc_el.text if pmc_el is not None else ""

        papers.append({"pmid": pmid, "title": title, "abstract": abstract, "doi": doi, "pmc_id": pmc_id})
    return papers


def download_pdf(pmc_id: str, pmid: str, log_file: str) -> str | None:
    """Return local PDF path if downloaded, else None."""
    if not pmc_id:
        return None
    try:
        resp = requests.get(PMC_OA_URL, params={"id": pmc_id}, timeout=20)
        resp.raise_for_status()
        root = ET.fromstring(resp.text)
        pdf_link = None
        for link in root.findall(".//link"):
            if link.get("format") == "pdf":
                pdf_link = link.get("href")
                break
        if not pdf_link:
            return None
        pdf_resp = requests.get(pdf_link, timeout=60, stream=True)
        pdf_resp.raise_for_status()
        pdf_path = os.path.join(PDF_DIR, f"{pmid}.pdf")
        with open(pdf_path, "wb") as f:
            for chunk in pdf_resp.iter_content(chunk_size=8192):
                f.write(chunk)
        log(f"PDF saved: {pdf_path}", log_file)
        return pdf_path
    except Exception as e:
        log(f"PDF download failed for {pmc_id}: {e}", log_file)
        return None


def save_papers(papers: list[dict], log_file: str) -> str:
    today = datetime.date.today().strftime("%Y-%m-%d")
    out_path = os.path.join(PAPERS_DIR, f"{today}.txt")
    with open(out_path, "w", encoding="utf-8") as f:
        for i, p in enumerate(papers, 1):
            f.write(f"=== Paper {i} ===\n")
            f.write(f"PMID: {p['pmid']}\n")
            f.write(f"Title: {p['title']}\n")
            f.write(f"DOI: {p['doi']}\n")
            f.write(f"PMC: {p['pmc_id']}\n")
            f.write(f"Abstract:\n{p['abstract']}\n\n")
    log(f"Saved {len(papers)} papers to {out_path}", log_file)
    return out_path


def main() -> None:
    log_file = os.path.join(LOGS_DIR, "fetch_log.txt")
    log("fetch_papers.py started", log_file)

    try:
        log("Searching PubMed...", log_file)
        pmids = esearch(QUERY, days=2)
        log(f"Found PMIDs: {pmids}", log_file)

        if not pmids:
            log("No papers found for date range. Widening to 7 days.", log_file)
            pmids = esearch(QUERY, days=7)
            log(f"Widened search PMIDs: {pmids}", log_file)

        papers = efetch_papers(pmids)
        log(f"Fetched metadata for {len(papers)} papers", log_file)

        for p in papers:
            time.sleep(0.4)  # respect NCBI rate limit (3 req/s without API key)
            download_pdf(p["pmc_id"], p["pmid"], log_file)

        save_papers(papers, log_file)
        log("fetch_papers.py completed successfully", log_file)

    except Exception as e:
        log(f"FATAL ERROR: {e}", log_file)
        raise


if __name__ == "__main__":
    main()
