
# TrustChain AI

### Self-Auditing AI Decision Engine

**SpectoV Hackathon | SNH-AI-05**

## Overview

TrustChain AI is an evidence-based decision assurance platform designed to make automated decisions transparent, traceable and accountable.

The platform demonstrates enterprise vendor verification by analyzing documents, identifying contradictory information, tracking evidence provenance and generating explainable decisions with structured audit trails.

## Key Features

- **Evidence Extraction:** Extracts supported information from uploaded PDF documents.
- **Evidence Provenance:** Links extracted claims to their original documents and page numbers.
- **Conflict Detection:** Identifies contradictory values across multiple evidence sources.
- **Missing Information Detection:** Identifies unavailable mandatory information.
- **Decision Intelligence:** Generates evidence-based recommendations and reliability scores.
- **Decision Audit:** Produces machine-readable JSON decision traces.
- **Outcome Feedback:** Records verified outcomes and maintains historical decision statistics.
- **Evidence Relationship Graph:** Visualizes relationships between documents, claims, conflicts and decisions.
- **Interactive Dashboard:** Provides a dedicated workspace for evidence analysis, risk assessment and outcome analytics.

## System Architecture

```mermaid
flowchart TD
    A[Evidence Documents] --> B[Information Extraction]
    B --> C[Evidence Provenance]
    C --> D[Conflict and Completeness Analysis]
    D --> E[Decision Engine]
    E --> F[Decision Audit Trail]
    E --> G[Evidence Relationship Graph]
    F --> H[Verified Outcome Feedback]
    H --> I[Reliability History]
```

## Technologies Used

- Python
- Streamlit
- PyMuPDF
- SQLite
- Plotly
- HTML and CSS
- JSON

## Installation and Execution

Clone the repository:

```bash
git clone https://github.com/Venisha4/TrustChain-AI.git
cd TrustChain-AI
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Run the application:

```bash
python -m streamlit run app.py
```

## Demonstration Scenario

A vendor submits three documents:

- Registration Certificate
- Financial Report
- Bank Statement

When comparable financial claims contain contradictory revenue values, TrustChain identifies the discrepancy, traces the conflicting claims to their sources and recommends further verification instead of blindly approving the vendor.

## Limitations

The current implementation is a rule-based decision auditing prototype focused on supported vendor verification fields. Reliability scores are heuristic indicators rather than statistically calibrated probabilities. Final decisions require independent human verification.

## Future Scope

- Semantic evidence extraction using language models
- OCR support for scanned documents
- Advanced source reliability assessment
- Integration with enterprise decision systems
- Statistically calibrated confidence estimation
