import streamlit as st
import pymupdf as fitz
import plotly.graph_objects as go
import re
import json
import sqlite3
from datetime import datetime
from collections import defaultdict

st.set_page_config(
    page_title="TrustChain AI",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded"
)

DB_NAME = "trustchain.db"

st.markdown("""
<style>
.stApp {
    background-color: #f4f6fa;
    color: #17263c;
}

[data-testid="stHeader"] {
    background: #f4f6fa;
}

.block-container {
    max-width: 1450px;
    padding: 2.5rem 3rem;
}

[data-testid="stSidebar"] {
    background-color: #101e32;
    border-right: 1px solid #243750;
}

[data-testid="stSidebar"] * {
    color: #e2e8f0 !important;
}

[data-testid="stSidebar"] [role="radiogroup"] {
    gap: 7px;
}

[data-testid="stSidebar"] [role="radiogroup"] label {
    padding: 12px 15px;
    border-radius: 7px;
    transition: background 0.2s;
}

[data-testid="stSidebar"] [role="radiogroup"] label:hover {
    background: #243750;
}

[data-testid="stSidebar"] label:has(input:checked) {
    background: #29496c;
}

[data-testid="stSidebar"] hr {
    border-color: #34465e;
}

h1, h2, h3 {
    color: #14243a !important;
    letter-spacing: -0.5px;
}

h1 {
    font-size: 34px !important;
    font-weight: 700 !important;
}

h2 {
    font-size: 23px !important;
}

[data-testid="stMetric"] {
    background: white;
    border: 1px solid #dfe5ee;
    border-radius: 12px;
    padding: 22px;
    min-height: 115px;
    box-shadow: 0 3px 12px rgba(20,36,58,0.035);
}

[data-testid="stMetricValue"] {
    color: #173f76;
    font-weight: 700;
}

[data-testid="stMetricLabel"] {
    color: #64748b;
}

[data-testid="stFileUploaderDropzone"] {
    background: white;
    border: 1px dashed #8ca3bf;
    border-radius: 10px;
}

[data-testid="stVerticalBlockBorderWrapper"] {
    background: white;
    border-radius: 12px;
}

.stButton > button {
    background: #204e83;
    color: white;
    border: none;
    border-radius: 7px;
    padding: 10px 22px;
    font-weight: 500;
}

.stButton > button:hover {
    background: #163b68;
    color: white;
}

.stDownloadButton > button {
    background: #204e83;
    color: white;
    border: none;
    border-radius: 7px;
}

[data-testid="stExpander"] {
    background: white;
    border-radius: 8px;
}

[data-testid="stDataFrame"] {
    border-radius: 8px;
}

[data-testid="stCaptionContainer"] {
    color: #64748b;
}

.brand {
    font-size: 29px;
    font-weight: 750;
    letter-spacing: -1px;
    color: white;
    margin-bottom: 2px;
}

.brand-sub {
    color: #91a7c1;
    font-size: 12px;
    letter-spacing: 0.5px;
}

.workspace-label {
    font-size: 11px;
    letter-spacing: 1.8px;
    color: #91a7c1;
    font-weight: 600;
    margin-top: 15px;
}

.page-kicker {
    color: #64748b;
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 1.7px;
    text-transform: uppercase;
    margin-bottom: 8px;
}

.status-review {
    display: inline-block;
    background: #fff4db;
    color: #986600;
    padding: 8px 15px;
    border-radius: 6px;
    font-size: 13px;
    font-weight: 650;
}

.status-approved {
    display: inline-block;
    background: #e5f5ed;
    color: #157347;
    padding: 8px 15px;
    border-radius: 6px;
    font-size: 13px;
    font-weight: 650;
}

.status-rejected {
    display: inline-block;
    background: #fde8e8;
    color: #b42318;
    padding: 8px 15px;
    border-radius: 6px;
    font-size: 13px;
    font-weight: 650;
}

.footer {
    color: #8491a3;
    font-size: 12px;
    margin-top: 35px;
    padding-top: 15px;
    border-top: 1px solid #dfe5ee;
}

#MainMenu {
    visibility: hidden;
}

footer {
    visibility: hidden;
}
</style>
""", unsafe_allow_html=True)


def init_db():
    conn = sqlite3.connect(DB_NAME)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS feedback (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            decision TEXT,
            actual_outcome TEXT,
            confidence INTEGER,
            feedback_date TEXT
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS analysis (
            id INTEGER PRIMARY KEY,
            trace_json TEXT
        )
    """)

    conn.commit()
    conn.close()


def load_analysis():
    conn = sqlite3.connect(DB_NAME)

    row = conn.execute(
        "SELECT trace_json FROM analysis WHERE id = 1"
    ).fetchone()

    conn.close()

    if row:
        return json.loads(row[0])

    return None


def save_analysis(result):
    conn = sqlite3.connect(DB_NAME)

    conn.execute(
        """
        INSERT OR REPLACE INTO analysis (id, trace_json)
        VALUES (1, ?)
        """,
        (json.dumps(result, ensure_ascii=False),)
    )

    conn.commit()
    conn.close()


def get_feedback():
    conn = sqlite3.connect(DB_NAME)

    rows = conn.execute("""
        SELECT decision, actual_outcome, confidence, feedback_date
        FROM feedback
        ORDER BY id DESC
    """).fetchall()

    conn.close()

    return rows


def normalize_amount(number, unit):
    value = float(number.replace(",", ""))

    if unit:
        unit = unit.lower()

        if unit in ["lakh", "lakhs", "lac", "lacs"]:
            value *= 100000

        elif unit in ["crore", "crores", "cr"]:
            value *= 10000000

    return round(value, 2)


def extract_claims(text, filename, page_number):
    claims = []

    amount_pattern = (
        r"(?:₹|Rs\.?|INR)?\s*"
        r"([\d,]+(?:\.\d+)?)\s*"
        r"(crores?|cr|lakhs?|lacs?)?"
    )

    revenue_pattern = (
        r"(?:annual\s+revenue|yearly\s+revenue|"
        r"revenue|annual\s+turnover|turnover)"
        r"\s*(?:is|:|=|-)?\s*" + amount_pattern
    )

    for match in re.finditer(
        revenue_pattern,
        text,
        re.IGNORECASE
    ):
        value = normalize_amount(
            match.group(1),
            match.group(2)
        )

        claims.append({
            "field": "Annual Revenue",
            "value": value,
            "display_value": f"₹{value:,.2f}",
            "source": filename,
            "page": page_number,
            "original_text": match.group(0)
        })

    bank_pattern = (
        r"(?:total\s+credits|credit\s+turnover|"
        r"annual\s+credits|total\s+income)"
        r"\s*(?:is|:|=|-)?\s*" + amount_pattern
    )

    for match in re.finditer(
        bank_pattern,
        text,
        re.IGNORECASE
    ):
        value = normalize_amount(
            match.group(1),
            match.group(2)
        )

        claims.append({
            "field": "Bank Credits",
            "value": value,
            "display_value": f"₹{value:,.2f}",
            "source": filename,
            "page": page_number,
            "original_text": match.group(0)
        })

    gstin_pattern = (
        r"\b\d{2}[A-Z]{5}\d{4}[A-Z]"
        r"[A-Z0-9]Z[A-Z0-9]\b"
    )

    for match in re.finditer(
        gstin_pattern,
        text,
        re.IGNORECASE
    ):
        value = match.group(0).upper()

        claims.append({
            "field": "GSTIN",
            "value": value,
            "display_value": value,
            "source": filename,
            "page": page_number,
            "original_text": match.group(0)
        })

    registration_pattern = (
        r"(?:company\s+registration\s+(?:no|number)|"
        r"registration\s+(?:no|number)|CIN)"
        r"\s*[:#-]?\s*([A-Z0-9/-]{5,25})"
    )

    for match in re.finditer(
        registration_pattern,
        text,
        re.IGNORECASE
    ):
        value = match.group(1).strip().upper()

        claims.append({
            "field": "Registration Number",
            "value": value,
            "display_value": value,
            "source": filename,
            "page": page_number,
            "original_text": match.group(0)
        })

    return claims


def read_pdf(uploaded_file):
    pages = []

    with fitz.open(
        stream=uploaded_file.getvalue(),
        filetype="pdf"
    ) as pdf:

        for page_index, page in enumerate(pdf):
            pages.append({
                "page": page_index + 1,
                "text": page.get_text()
            })

    return pages


def detect_conflicts(claims):
    grouped = defaultdict(list)

    for claim in claims:
        grouped[claim["field"]].append(claim)

    conflicts = []

    for field, field_claims in grouped.items():
        unique_values = {
            str(claim["value"])
            for claim in field_claims
        }

        if len(unique_values) > 1:
            conflicts.append({
                "field": field,
                "values": [
                    {
                        "value": claim["display_value"],
                        "source": claim["source"],
                        "page": claim["page"]
                    }
                    for claim in field_claims
                ]
            })

    return conflicts


def make_decision(claims, conflicts):
    extracted_fields = {
        claim["field"] for claim in claims
    }

    required_fields = [
        "Annual Revenue",
        "GSTIN",
        "Registration Number"
    ]

    missing = [
        field for field in required_fields
        if field not in extracted_fields
    ]

    if conflicts:
        decision = "REQUIRES REVIEW"
        reason = "Conflicting values were found in the evidence."
        action = "Verify conflicting information before approval."

    elif missing:
        decision = "REQUIRES REVIEW"
        reason = "Some required information is missing."
        action = "Request the missing documents or information."

    else:
        decision = "APPROVE"
        reason = "All required fields were found and no conflicts were detected."
        action = "Proceed to human verification and final approval."

    confidence = (
        95
        - len(missing) * 15
        - len(conflicts) * 25
    )

    if not claims:
        confidence = 10

    conn = sqlite3.connect(DB_NAME)

    total, matches = conn.execute("""
        SELECT COUNT(*),
        COALESCE(SUM(
            CASE WHEN decision = actual_outcome
            THEN 1 ELSE 0 END
        ), 0)
        FROM feedback
        WHERE decision IN ('APPROVE', 'REJECT')
        AND actual_outcome IN ('APPROVE', 'REJECT')
    """).fetchone()

    conn.close()

    if total > 0 and claims:
        reliability = (matches + 2) / (total + 4)

        adjustment = round(
            (reliability - 0.5) * 20
        )

        confidence += adjustment

    if conflicts or missing:
        confidence = min(confidence, 85)

    confidence = max(10, min(95, confidence))

    return decision, reason, action, missing, confidence


def page_heading(title, description):
    st.markdown(
        '<div class="page-kicker">TrustChain / Workspace</div>',
        unsafe_allow_html=True
    )

    st.title(title)
    st.caption(description)
    st.write("")


def decision_status(decision):
    if decision == "APPROVE":
        css_class = "status-approved"

    elif decision == "REJECT":
        css_class = "status-rejected"

    else:
        css_class = "status-review"

    st.markdown(
        f'<div class="{css_class}">{decision}</div>',
        unsafe_allow_html=True
    )


def navigate(destination):
    st.session_state.navigation = destination


def require_analysis():
    if not st.session_state.analysis:
        st.info(
            "No assessment is available. Upload evidence "
            "to begin a vendor assessment."
        )

        st.button(
            "Go to Evidence Intake",
            on_click=navigate,
            args=("Evidence Intake",)
        )

        return False

    return True


def render_graph(result):
    claims = result.get("evidence_claims", [])

    if not claims:
        st.info("No evidence relationships are available.")
        return

    conflict_fields = {
        conflict["field"]
        for conflict in result.get("conflicts_detected", [])
    }

    labels = []
    colors = []
    node_map = {}

    sources = []
    targets = []
    values = []
    link_colors = []

    def add_node(key, label, color):
        if key not in node_map:
            node_map[key] = len(labels)
            labels.append(label)
            colors.append(color)

        return node_map[key]

    for claim in claims:
        source_name = claim["source"]

        short_name = source_name.replace(
            "TrustChain_Vendor_", ""
        )

        source_id = add_node(
            ("source", source_name),
            short_name,
            "#3267b1"
        )

        is_conflict = claim["field"] in conflict_fields

        claim_color = (
            "#dc5555" if is_conflict
            else "#15968c"
        )

        claim_label = (
            f'{claim["field"]}: '
            f'{claim["display_value"]}'
        )

        claim_id = add_node(
            (
                "claim",
                claim["field"],
                str(claim["value"])
            ),
            claim_label,
            claim_color
        )

        decision_color = (
            "#15968c"
            if result["decision"] == "APPROVE"
            else "#dc5555"
            if result["decision"] == "REJECT"
            else "#d99a26"
        )

        decision_id = add_node(
            ("decision", result["decision"]),
            result["decision"],
            decision_color
        )

        color = (
            "rgba(220,85,85,0.35)"
            if is_conflict
            else "rgba(21,150,140,0.25)"
        )

        sources.extend([source_id, claim_id])
        targets.extend([claim_id, decision_id])
        values.extend([1, 1])
        link_colors.extend([color, color])

    for field in result.get("missing_information", []):
        missing_id = add_node(
            ("missing", field),
            f"Missing: {field}",
            "#d99a26"
        )

        decision_id = add_node(
            ("decision", result["decision"]),
            result["decision"],
            "#d99a26"
        )

        sources.append(missing_id)
        targets.append(decision_id)
        values.append(1)
        link_colors.append("rgba(217,154,38,0.3)")

    fig = go.Figure(
        go.Sankey(
            arrangement="snap",
            node=dict(
                pad=28,
                thickness=18,
                line=dict(width=0),
                label=labels,
                color=colors
            ),
            link=dict(
                source=sources,
                target=targets,
                value=values,
                color=link_colors
            )
        )
    )

    fig.update_layout(
        height=520,
        font=dict(
            family="Arial",
            size=12,
            color="#243750"
        ),
        paper_bgcolor="white",
        plot_bgcolor="white",
        margin=dict(l=20, r=20, t=30, b=20)
    )

    st.plotly_chart(
        fig,
        use_container_width=True,
        config={"displaylogo": False}
    )

    st.caption(
        "Blue: evidence sources  |  "
        "Teal: consistent claims  |  "
        "Red: conflicting claims  |  "
        "Amber: review or missing information"
    )


init_db()

if "analysis" not in st.session_state:
    st.session_state.analysis = load_analysis()

if "navigation" not in st.session_state:
    st.session_state.navigation = "Overview"

result = st.session_state.analysis
feedback_rows = get_feedback()

with st.sidebar:

    st.markdown(
        '<div class="brand">TrustChain<span '
        'style="color:#78a9e8">.</span></div>',
        unsafe_allow_html=True
    )

    st.markdown(
        '<div class="brand-sub">'
        'DECISION ASSURANCE PLATFORM</div>',
        unsafe_allow_html=True
    )

    st.divider()

    st.markdown(
        '<div class="workspace-label">WORKSPACE</div>',
        unsafe_allow_html=True
    )

    page = st.radio(
        "Navigation",
        [
            "Overview",
            "Evidence Intake",
            "Evidence Explorer",
            "Risk & Conflicts",
            "Decision Audit",
            "Outcome Analytics"
        ],
        key="navigation",
        label_visibility="collapsed"
    )

    st.divider()

    st.markdown(
        '<div class="workspace-label">'
        'ASSESSMENT STATUS</div>',
        unsafe_allow_html=True
    )

    if result:
        st.write(
            result["decision"].replace("_", " ").title()
        )

        st.caption(
            f'{result["documents_analyzed"]} documents analyzed'
        )

    else:
        st.caption("Awaiting evidence")

    st.divider()

    st.caption("Vendor Verification Workspace")
    st.caption("TrustChain AI · Version 1.0")
    st.caption("SpectoV Hackathon")


if page == "Overview":

    page_heading(
        "Decision Overview",
        "Monitor evidence integrity, assessment risks "
        "and decision reliability."
    )

    c1, c2, c3, c4 = st.columns(4)

    c1.metric(
        "Evidence Claims",
        len(result.get("evidence_claims", []))
        if result else 0
    )

    c2.metric(
        "Conflicts Detected",
        len(result.get("conflicts_detected", []))
        if result else 0
    )

    c3.metric(
        "Pending Review",
        1 if result and
        result["decision"] == "REQUIRES REVIEW"
        else 0
    )

    c4.metric(
        "Feedback Records",
        len(feedback_rows)
    )

    st.write("")

    if result:

        left, right = st.columns([1.4, 1])

        with left:
            with st.container(border=True):

                st.subheader("Current Assessment")

                decision_status(result["decision"])

                st.write("")

                st.metric(
                    "Evidence Reliability Score",
                    f'{result["confidence"]}%'
                )

                st.progress(
                    result["confidence"] / 100
                )

                st.caption(
                    "Rule-based reliability indicator, "
                    "not a calibrated probability."
                )

                st.write("**Assessment rationale**")
                st.write(result["reason"])

                st.write("**Recommended action**")
                st.write(result["recommended_action"])

                st.button(
                    "View Decision Audit",
                    on_click=navigate,
                    args=("Decision Audit",)
                )

        with right:
            with st.container(border=True):

                st.subheader("Evidence Integrity")

                claims = result.get(
                    "evidence_claims", []
                )

                fields = {
                    claim["field"]
                    for claim in claims
                }

                conflict_fields = {
                    conflict["field"]
                    for conflict in result.get(
                        "conflicts_detected", []
                    )
                }

                for field in [
                    "Annual Revenue",
                    "GSTIN",
                    "Registration Number"
                ]:

                    if field in conflict_fields:
                        st.error(
                            f"{field} — Conflict detected"
                        )

                    elif field not in fields:
                        st.warning(
                            f"{field} — Missing"
                        )

                    else:
                        st.success(
                            f"{field} — Consistent"
                        )

                st.button(
                    "Inspect Evidence",
                    on_click=navigate,
                    args=("Evidence Explorer",)
                )

        st.write("")

        with st.container(border=True):

            st.subheader("Evidence Sources")

            source_counts = defaultdict(int)

            for claim in result.get(
                "evidence_claims", []
            ):
                source_counts[claim["source"]] += 1

            source_data = [
                {
                    "Document": source,
                    "Extracted Claims": count
                }
                for source, count in source_counts.items()
            ]

            if source_data:
                st.dataframe(
                    source_data,
                    hide_index=True,
                    use_container_width=True
                )

            else:
                st.info("No supported claims extracted.")

            st.caption(
                "Last assessment: "
                + result.get("timestamp", "").replace(
                    "T", " "
                )[:19]
            )

    else:

        with st.container(border=True):

            st.subheader("Start a Vendor Assessment")

            st.write(
                "Upload vendor documents to identify "
                "conflicting claims, missing information "
                "and evidence reliability."
            )

            st.button(
                "Start New Assessment",
                on_click=navigate,
                args=("Evidence Intake",)
            )


elif page == "Evidence Intake":

    page_heading(
        "Evidence Intake",
        "Upload and process supporting documents "
        "for vendor verification."
    )

    left, right = st.columns([2, 1])

    with left:

        with st.container(border=True):

            st.subheader("Upload Documents")

            uploaded_files = st.file_uploader(
                "Supporting evidence",
                type=["pdf"],
                accept_multiple_files=True
            )

            manual_text = st.text_area(
                "Additional evidence",
                placeholder=(
                    "Annual Revenue: Rs. 8 lakh\n"
                    "GSTIN: 22AAAAA0000A1Z5"
                ),
                height=160
            )

            if st.button(
                "Analyze Evidence",
                type="primary",
                use_container_width=True
            ):

                if not uploaded_files and not manual_text.strip():

                    st.warning(
                        "Upload at least one PDF or "
                        "provide evidence text."
                    )

                else:

                    all_claims = []
                    document_count = 0
                    errors = []

                    with st.spinner(
                        "Extracting and validating evidence..."
                    ):

                        for uploaded_file in uploaded_files or []:

                            try:
                                pages = read_pdf(uploaded_file)

                                document_count += 1

                                for document_page in pages:

                                    all_claims.extend(
                                        extract_claims(
                                            document_page["text"],
                                            uploaded_file.name,
                                            document_page["page"]
                                        )
                                    )

                            except Exception as error:

                                errors.append(
                                    f"{uploaded_file.name}: {error}"
                                )

                        if manual_text.strip():

                            all_claims.extend(
                                extract_claims(
                                    manual_text,
                                    "Manually supplied evidence",
                                    1
                                )
                            )

                        if errors:

                            for error in errors:
                                st.error(error)

                            st.warning(
                                "Assessment not saved. "
                                "Resolve the document errors "
                                "and try again."
                            )

                        else:

                            conflicts = detect_conflicts(
                                all_claims
                            )

                            decision, reason, action, missing, confidence = make_decision(
                                all_claims,
                                conflicts
                            )

                            trace = {
                                "project": "TrustChain AI",
                                "timestamp": datetime.now().isoformat(),
                                "decision": decision,
                                "confidence": confidence,
                                "reason": reason,
                                "recommended_action": action,
                                "documents_analyzed": document_count,
                                "evidence_claims": all_claims,
                                "conflicts_detected": conflicts,
                                "missing_information": missing
                            }

                            save_analysis(trace)

                            st.session_state.analysis = trace

                            st.success(
                                "Assessment completed successfully."
                            )

                            st.rerun()

    with right:

        with st.container(border=True):

            st.subheader("Required Evidence")

            st.write("**Registration certificate**")
            st.caption(
                "Company registration number and GSTIN"
            )

            st.divider()

            st.write("**Financial report**")
            st.caption(
                "Declared annual revenue and company details"
            )

            st.divider()

            st.write("**Bank statement**")
            st.caption(
                "Supporting financial evidence"
            )

            st.divider()

            st.caption(
                "Supported format: text-based PDF. "
                "Scanned documents may require manual input."
            )

    if st.session_state.analysis:

        st.write("")

        with st.container(border=True):

            st.subheader("Latest Assessment")

            decision_status(
                st.session_state.analysis["decision"]
            )

            st.write(
                st.session_state.analysis["reason"]
            )

            st.button(
                "Open Assessment Overview",
                on_click=navigate,
                args=("Overview",)
            )


elif page == "Evidence Explorer":

    page_heading(
        "Evidence Explorer",
        "Inspect extracted claims, source documents "
        "and evidence relationships."
    )

    if require_analysis():

        claims = result.get("evidence_claims", [])

        c1, c2, c3 = st.columns(3)

        c1.metric(
            "Extracted Claims",
            len(claims)
        )

        c2.metric(
            "Documents Analyzed",
            result.get("documents_analyzed", 0)
        )

        c3.metric(
            "Unique Evidence Fields",
            len({
                claim["field"]
                for claim in claims
            })
        )

        st.write("")

        tab1, tab2, tab3 = st.tabs([
            "Evidence Registry",
            "Source Provenance",
            "Relationship Graph"
        ])

        with tab1:

            st.subheader("Extracted Evidence")

            field_options = ["All fields"] + sorted({
                claim["field"]
                for claim in claims
            })

            selected_field = st.selectbox(
                "Filter by evidence field",
                field_options
            )

            filtered_claims = [
                claim for claim in claims
                if selected_field == "All fields"
                or claim["field"] == selected_field
            ]

            conflict_fields = {
                conflict["field"]
                for conflict in result.get(
                    "conflicts_detected", []
                )
            }

            table_data = [
                {
                    "Evidence Field": claim["field"],
                    "Extracted Value": claim["display_value"],
                    "Source Document": claim["source"],
                    "Page": claim["page"],
                    "Status": (
                        "Conflict"
                        if claim["field"] in conflict_fields
                        else "Consistent"
                    )
                }
                for claim in filtered_claims
            ]

            if table_data:

                st.dataframe(
                    table_data,
                    hide_index=True,
                    use_container_width=True
                )

            else:
                st.info("No evidence claims available.")

        with tab2:

            st.subheader("Source Provenance")

            st.caption(
                "Every claim is linked to its original "
                "source document and page."
            )

            for claim in claims:

                with st.expander(
                    f'{claim["field"]} — '
                    f'{claim["display_value"]}'
                ):

                    st.write(
                        "**Source document:**",
                        claim["source"]
                    )

                    st.write(
                        "**Page number:**",
                        claim["page"]
                    )

                    st.write("**Original extracted text**")

                    st.code(
                        claim["original_text"],
                        language=None
                    )

        with tab3:

            st.subheader("Evidence Relationship Graph")

            st.caption(
                "Trace the relationship between evidence "
                "sources, extracted claims and the decision."
            )

            render_graph(result)


elif page == "Risk & Conflicts":

    page_heading(
        "Risk & Conflicts",
        "Identify inconsistencies and incomplete "
        "evidence before approval."
    )

    if require_analysis():

        conflicts = result.get(
            "conflicts_detected", []
        )

        missing = result.get(
            "missing_information", []
        )

        c1, c2, c3 = st.columns(3)

        c1.metric(
            "Conflicting Fields",
            len(conflicts)
        )

        c2.metric(
            "Missing Fields",
            len(missing)
        )

        c3.metric(
            "Reliability Score",
            f'{result["confidence"]}%'
        )

        st.write("")

        tab1, tab2 = st.tabs([
            "Conflict Detection",
            "Missing Information"
        ])

        with tab1:

            if conflicts:

                for conflict in conflicts:

                    with st.container(border=True):

                        st.subheader(conflict["field"])

                        st.error(
                            "Inconsistent values detected "
                            "across evidence sources."
                        )

                        conflict_data = [
                            {
                                "Reported Value": item["value"],
                                "Source Document": item["source"],
                                "Page": item["page"]
                            }
                            for item in conflict["values"]
                        ]

                        st.dataframe(
                            conflict_data,
                            hide_index=True,
                            use_container_width=True
                        )

                        st.caption(
                            "Recommended action: request "
                            "independent verification."
                        )

            else:

                st.success(
                    "No conflicting values were detected."
                )

        with tab2:

            with st.container(border=True):

                st.subheader("Evidence Completeness")

                required_fields = [
                    "Annual Revenue",
                    "GSTIN",
                    "Registration Number"
                ]

                completeness = (
                    len(required_fields) - len(missing)
                ) / len(required_fields)

                st.metric(
                    "Required Fields Present",
                    f"{round(completeness * 100)}%"
                )

                st.progress(completeness)

                for field in required_fields:

                    if field in missing:

                        st.warning(
                            f"{field} — Missing"
                        )

                    else:

                        st.success(
                            f"{field} — Present"
                        )

                if missing:

                    st.write(
                        "**Recommended action:** "
                        "Request the missing evidence "
                        "before final approval."
                    )


elif page == "Decision Audit":

    page_heading(
        "Decision Audit",
        "Review the decision rationale and export "
        "a machine-readable audit trail."
    )

    if require_analysis():

        left, right = st.columns([1.5, 1])

        with left:

            with st.container(border=True):

                st.subheader("Decision Intelligence")

                decision_status(result["decision"])

                st.write("")

                st.write("**Decision rationale**")
                st.write(result["reason"])

                st.write("**Recommended action**")
                st.write(result["recommended_action"])

                st.write("**Assessment timestamp**")
                st.write(
                    result["timestamp"].replace(
                        "T", " "
                    )[:19]
                )

        with right:

            with st.container(border=True):

                st.subheader("Reliability Assessment")

                st.metric(
                    "Evidence Reliability Score",
                    f'{result["confidence"]}%'
                )

                st.progress(
                    result["confidence"] / 100
                )

                st.caption(
                    "Based on evidence completeness, "
                    "conflict penalties and eligible "
                    "historical feedback."
                )

                st.caption(
                    "This score is a heuristic, not a "
                    "statistically calibrated probability."
                )

        st.write("")

        with st.container(border=True):

            st.subheader("Machine-Readable Decision Trace")

            st.caption(
                "Structured audit record containing "
                "evidence, provenance, conflicts, "
                "missing information and the decision."
            )

            trace_json = json.dumps(
                result,
                indent=4,
                ensure_ascii=False
            )

            st.download_button(
                "Export Decision Trace · JSON",
                data=trace_json,
                file_name="trustchain_decision_trace.json",
                mime="application/json"
            )

            with st.expander(
                "Inspect JSON audit record"
            ):

                st.code(
                    trace_json,
                    language="json"
                )

        st.write("")

        with st.container(border=True):

            st.subheader("Human Verification")

            st.write(
                "Record the independently verified "
                "outcome of this assessment."
            )

            actual_outcome = st.selectbox(
                "Verified outcome",
                [
                    "APPROVE",
                    "REJECT",
                    "REQUIRES REVIEW"
                ]
            )

            if st.button(
                "Submit Verified Outcome"
            ):

                conn = sqlite3.connect(DB_NAME)

                conn.execute("""
                    INSERT INTO feedback
                    (
                        decision,
                        actual_outcome,
                        confidence,
                        feedback_date
                    )
                    VALUES (?, ?, ?, ?)
                """, (
                    result["decision"],
                    actual_outcome,
                    result["confidence"],
                    datetime.now().isoformat()
                ))

                conn.commit()
                conn.close()

                st.success(
                    "Verified outcome recorded successfully."
                )

            st.button(
                "View Outcome Analytics",
                on_click=navigate,
                args=("Outcome Analytics",)
            )


elif page == "Outcome Analytics":

    page_heading(
        "Outcome Analytics",
        "Monitor historical decisions and "
        "verified outcome feedback."
    )

    feedback_rows = get_feedback()

    total = len(feedback_rows)

    eligible_rows = [
        row for row in feedback_rows
        if row[0] in ["APPROVE", "REJECT"]
        and row[1] in ["APPROVE", "REJECT"]
    ]

    eligible_total = len(eligible_rows)

    matches = sum(
        1 for row in eligible_rows
        if row[0] == row[1]
    )

    mismatches = eligible_total - matches

    review_records = total - eligible_total

    match_rate = (
        round(matches / eligible_total * 100, 1)
        if eligible_total else None
    )

    c1, c2, c3, c4 = st.columns(4)

    c1.metric(
        "Feedback Records",
        total
    )

    c2.metric(
        "Matching Decisions",
        matches
    )

    c3.metric(
        "Review Records",
        review_records
    )

    c4.metric(
        "Final Decision Match Rate",
        f"{match_rate}%"
        if match_rate is not None
        else "N/A"
    )

    st.write("")

    if feedback_rows:

        left, right = st.columns([1, 1.2])

        with left:

            with st.container(border=True):

                st.subheader("Outcome Distribution")

                fig = go.Figure(
                    data=[
                        go.Pie(
                            labels=[
                                "Matching",
                                "Non-matching",
                                "Review / Unresolved"
                            ],
                            values=[
                                matches,
                                mismatches,
                                review_records
                            ],
                            hole=0.68,
                            marker=dict(
                                colors=[
                                    "#15968c",
                                    "#dc5555",
                                    "#d99a26"
                                ]
                            ),
                            textinfo="percent"
                        )
                    ]
                )

                fig.update_layout(
                    height=330,
                    paper_bgcolor="white",
                    margin=dict(
                        l=10,
                        r=10,
                        t=20,
                        b=20
                    ),
                    legend=dict(
                        orientation="h",
                        y=-0.15
                    ),
                    font=dict(
                        color="#243750"
                    )
                )

                st.plotly_chart(
                    fig,
                    use_container_width=True,
                    config={"displayModeBar": False}
                )

        with right:

            with st.container(border=True):

                st.subheader("Adaptive Reliability")

                reliability = (
                    (matches + 2)
                    / (eligible_total + 4)
                )

                adjustment = round(
                    (reliability - 0.5) * 20
                )

                st.metric(
                    "Historical Score Adjustment",
                    f"{adjustment:+d} points"
                )

                st.write(
                    "Verified final decisions contribute "
                    "to future reliability assessments."
                )

                st.caption(
                    "Review decisions are excluded from "
                    "final-decision match calculations "
                    "because requesting a review is not "
                    "the same as predicting rejection."
                )

                st.caption(
                    "Historical adjustment uses smoothed "
                    "feedback statistics. It does not "
                    "retrain a machine-learning model."
                )

                st.write(
                    f"Eligible final outcomes: "
                    f"{eligible_total}"
                )

        st.write("")

        with st.container(border=True):

            st.subheader("Feedback History")

            history_data = []

            for row in feedback_rows:

                if (
                    row[0] == "REQUIRES REVIEW"
                    or row[1] == "REQUIRES REVIEW"
                ):
                    status = "Review / Unresolved"

                elif row[0] == row[1]:
                    status = "Matching"

                else:
                    status = "Non-matching"

                history_data.append({
                    "System Decision": row[0],
                    "Verified Outcome": row[1],
                    "Reliability Score": f"{row[2]}%",
                    "Status": status,
                    "Recorded At": row[3].replace(
                        "T", " "
                    )[:19]
                })

            st.dataframe(
                history_data,
                hide_index=True,
                use_container_width=True
            )

    else:

        with st.container(border=True):

            st.subheader("No Feedback Recorded")

            st.write(
                "Submit a verified outcome from the "
                "Decision Audit page to begin tracking "
                "historical reliability."
            )

            st.button(
                "Open Decision Audit",
                on_click=navigate,
                args=("Decision Audit",)
            )


st.markdown("""
<div class="footer">
TrustChain AI &nbsp; / &nbsp; Decision Assurance Platform
&nbsp; · &nbsp; v1.0
<br>
Evidence-based auditing prototype.
Final decisions require independent human verification.
</div>
""", unsafe_allow_html=True)