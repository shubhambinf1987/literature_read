# NGS/ML Upskilling Project

## My background
Clinical bioinformatician at Mayo Clinic. Expert in Oxford Nanopore long-read sequencing,
SMN1/SMN2 copy number analysis, Paraphase haplotype-resolved workflows, Nextflow, SLURM HPC.

## Goal
Daily automated literature review of AI/ML applied to NGS. For each paper: extract methods,
data, code, and generate a reproducible exercise in a simple Word document.

## Output rules
- Always output to simple .docx Word files. No HTML, no notebooks, no elaborate formatting.
- Keep exercises concise: summary, methods, data source, annotated code, expected output, key figure code.
- Explain code line-by-line for learning purposes.
- Flag if code is directly runnable in WSL2/Python vs. requires HPC.

## Search terms (PubMed)
("machine learning" OR "deep learning" OR "transformer" OR "foundation model") AND
("Oxford Nanopore" OR "long-read sequencing" OR "copy number" OR "structural variant" OR
"haplotype" OR "methylation" OR "NGS" OR "clinical genomics")

## Credit efficiency
- Batch all paper processing in one Claude session, not one session per paper.
- Summarize in plain text first, only call Claude for exercise generation.
- Max 3 papers per daily run to stay within limits.