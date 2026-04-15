import os
import io
import fitz
import requests
import streamlit as st
from groq import Groq
from dotenv import load_dotenv
import pytesseract
from pdf2image import convert_from_bytes
from PIL import Image
from docx import Document as DocxDocument

load_dotenv()

client = Groq(api_key=os.getenv("GROQ_API_KEY"))

def extract_text(uploaded_file):
    filename = uploaded_file.name.lower()

    if filename.endswith(".txt"):
        return uploaded_file.read().decode("utf-8")

    elif filename.endswith(".docx"):
        doc = DocxDocument(io.BytesIO(uploaded_file.read()))
        return "\n".join([p.text for p in doc.paragraphs])

    else:
        file_bytes = uploaded_file.read()
        doc = fitz.open(stream=file_bytes, filetype="pdf")
        text = "".join([page.get_text() for page in doc])
        if not text.strip():
            st.info("🔎 Scanned PDF detected — running OCR...")
            images = convert_from_bytes(file_bytes)
            text = "".join([pytesseract.image_to_string(img) for img in images])
        return text

def analyze_document(text):
    chat_completion = client.chat.completions.create(
        messages=[
            {
                "role": "user",
                "content": f"""You are an expert legal analyst. Analyze the following legal document and return a structured analysis.

Return your analysis in exactly this format:

RISK LEVEL:
[Must be exactly one of: HIGH, MEDIUM, or LOW]

RISK REASON:
[One sentence explaining the risk level]

DOCUMENT TYPE:
[What type of document this is]

WHAT THIS DOCUMENT IS TRYING TO DO:
[Main purpose and goals of this document]

WHAT IS MISSING:
[List key missing elements, clauses, or information]

WHAT FACTS NEED PROOF:
[List facts and claims that require evidence or verification]

DEADLINES AND TRIGGERS:
[List all dates, deadlines, and triggering events mentioned]

WEAK OR AMBIGUOUS ISSUES:
[List clauses or arguments that are weak, vague, or contradictory]

DOCUMENTS TO GATHER NEXT:
[Checklist of supporting documents the user should collect]

Here is the document:

{text}
"""
            }
        ],
        model="llama-3.3-70b-versatile",
    )
    return chat_completion.choices[0].message.content

def extract_legal_query(analysis):
    issues = []
    if "WHAT IS MISSING:" in analysis:
        section = analysis.split("WHAT IS MISSING:")[1].split("\n\n")[0]
        issues.append(section[:200])
    if "WEAK OR AMBIGUOUS ISSUES:" in analysis:
        section = analysis.split("WEAK OR AMBIGUOUS ISSUES:")[1].split("\n\n")[0]
        issues.append(section[:200])
    if "DOCUMENT TYPE:" in analysis:
        doc_type = analysis.split("DOCUMENT TYPE:")[1].strip().split("\n")[0].strip()
        issues.insert(0, doc_type)
    return " ".join(issues)[:300]

def search_case_law(query):
    api_key = os.getenv("MIDPAGE_API_KEY")
    if not api_key:
        return None, "no_key"
    try:
        response = requests.post(
            "https://app.midpage.ai/api/v1/search",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json"
            },
            json={
                "query": query,
                "mode": "hybrid",
                "page": 1,
                "page_size": 3
            },
            timeout=15
        )
        if response.status_code == 200:
            data = response.json()
            results = data.get("results", [])
            formatted = []
            for r in results:
                formatted.append({
                    "name": r.get("case_name", "Unknown Case"),
                    "court": r.get("court_abbreviation", r.get("court_name", "")),
                    "year": r.get("date_filed", "")[:4] if r.get("date_filed") else "",
                    "summary": r.get("snippet", "No snippet available."),
                    "url": f"https://app.midpage.ai/opinions/{r.get('opinion_id', '')}"
                })
            return formatted, "ok"
        elif response.status_code == 401:
            return None, "invalid_key"
        elif response.status_code == 429:
            return None, "rate_limited"
        else:
            return None, f"error_{response.status_code}"
    except Exception as e:
        return None, "timeout"

# ── PAGE CONFIG ──────────────────────────────────────────────
st.set_page_config(page_title="LegalLens", page_icon="🔍", layout="centered")

# ── GLOBAL CSS ───────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Playfair+Display:wght@700;900&family=DM+Sans:wght@300;400;500;600&display=swap');

html, body, [data-testid="stAppViewContainer"], [data-testid="stMain"] {
    background: #0e1a14 !important;
    font-family: 'DM Sans', sans-serif !important;
}

#MainMenu, footer, header,
[data-testid="stToolbar"],
[data-testid="stDecoration"],
[data-testid="stStatusWidget"] { display: none !important; }

[data-testid="block-container"] {
    padding-top: 0 !important;
    padding-bottom: 0 !important;
    max-width: 860px !important;
}

p, li, label, div { color: #8aaa90 !important; }

[data-testid="stFileUploader"] {
    background: rgba(100,180,120,0.04) !important;
    border: 2px dashed rgba(100,180,120,0.35) !important;
    border-radius: 16px !important;
    padding: 8px !important;
}
[data-testid="stFileUploaderDropzoneInstructions"] span { color: #5db87a !important; }
[data-testid="stFileUploaderDropzoneInstructions"] small { color: #3a5a45 !important; }

[data-testid="stButton"] > button {
    background: linear-gradient(135deg, #3d8f55 0%, #2a6b3d 100%) !important;
    color: #e8f5ec !important;
    border: none !important;
    border-radius: 12px !important;
    font-family: 'DM Sans', sans-serif !important;
    font-weight: 700 !important;
    font-size: 15px !important;
    letter-spacing: 0.04em !important;
    padding: 14px 32px !important;
    box-shadow: 0 4px 28px rgba(60,140,80,0.3) !important;
    transition: all 0.2s ease !important;
    width: 100% !important;
}
[data-testid="stButton"] > button:hover {
    box-shadow: 0 8px 36px rgba(60,140,80,0.45) !important;
    transform: translateY(-1px) !important;
}

[data-testid="stDownloadButton"] > button {
    background: rgba(100,180,120,0.08) !important;
    color: #5db87a !important;
    border: 1px solid rgba(100,180,120,0.35) !important;
    border-radius: 12px !important;
    font-family: 'DM Sans', sans-serif !important;
    font-weight: 600 !important;
    width: 100% !important;
}
[data-testid="stDownloadButton"] > button:hover {
    background: rgba(100,180,120,0.15) !important;
}

[data-testid="stExpander"] {
    background: rgba(255,255,255,0.02) !important;
    border: 1px solid rgba(100,180,120,0.12) !important;
    border-radius: 14px !important;
    margin-bottom: 10px !important;
}
[data-testid="stExpander"] summary {
    font-weight: 600 !important;
    font-size: 14px !important;
    color: #c8e8cc !important;
    padding: 16px 20px !important;
}
[data-testid="stExpander"] summary:hover {
    background: rgba(100,180,120,0.05) !important;
}

hr { border-color: rgba(100,180,120,0.1) !important; margin: 32px 0 !important; }
</style>
""", unsafe_allow_html=True)

# ═══════════════════════════════════════════════
# HERO
# ═══════════════════════════════════════════════
st.markdown("""
<div style="text-align:center; padding:80px 24px 56px; background:linear-gradient(180deg,rgba(60,140,80,0.1) 0%,transparent 100%); border-bottom:1px solid rgba(100,180,120,0.12); margin-bottom:48px;">

  <div style="display:inline-block; background:rgba(100,180,120,0.1); border:1px solid rgba(100,180,120,0.3); border-radius:999px; padding:5px 16px; font-size:11px; font-weight:600; letter-spacing:0.18em; text-transform:uppercase; color:#5db87a; margin-bottom:28px;">
    ⚡ AI · Legal Intelligence · Document Analysis
  </div>

  <div style="font-family:'Playfair Display',serif; font-size:72px; font-weight:900; line-height:1; letter-spacing:-0.02em; margin-bottom:6px; color:#e8f5ec;">
    Legal<span style="background:linear-gradient(135deg,#5db87a,#a8e6b8,#5db87a);-webkit-background-clip:text;-webkit-text-fill-color:transparent;background-clip:text;">Lens</span>
  </div>

  <div style="font-size:12px; letter-spacing:0.28em; text-transform:uppercase; color:#3a5a45; margin-bottom:24px;">
    Clarity Through Legal Tech
  </div>

  <p style="font-size:17px; font-weight:300; color:#6a8a70; max-width:480px; margin:0 auto 32px; line-height:1.7;">
    Most legal tools summarize.<br>
    <span style="color:#c8e8cc; font-weight:500;">LegalLens tells you what's wrong.</span>
  </p>

  <div style="display:flex; flex-wrap:wrap; gap:8px; justify-content:center;">
    <span style="background:rgba(100,180,120,0.06);border:1px solid rgba(100,180,120,0.15);border-radius:999px;padding:5px 14px;font-size:12px;color:#4a7a55;">📄 Demand Letters</span>
    <span style="background:rgba(100,180,120,0.06);border:1px solid rgba(100,180,120,0.15);border-radius:999px;padding:5px 14px;font-size:12px;color:#4a7a55;">⚖️ Complaints</span>
    <span style="background:rgba(100,180,120,0.06);border:1px solid rgba(100,180,120,0.15);border-radius:999px;padding:5px 14px;font-size:12px;color:#4a7a55;">📋 Subpoenas</span>
    <span style="background:rgba(100,180,120,0.06);border:1px solid rgba(100,180,120,0.15);border-radius:999px;padding:5px 14px;font-size:12px;color:#4a7a55;">🏠 Leases</span>
    <span style="background:rgba(100,180,120,0.06);border:1px solid rgba(100,180,120,0.15);border-radius:999px;padding:5px 14px;font-size:12px;color:#4a7a55;">💼 Employment Agreements</span>
  </div>
</div>
""", unsafe_allow_html=True)

# ═══════════════════════════════════════════════
# UPLOAD
# ═══════════════════════════════════════════════
st.markdown("""
<div style="text-align:center; margin-bottom:24px;">
  <div style="font-family:'Playfair Display',serif; font-size:30px; font-weight:700; color:#e8f5ec; margin-bottom:8px;">Analyze Your Document</div>
  <p style="font-size:14px; color:#3a5a45;">Upload a PDF, Word doc, or text file. Results appear instantly below.</p>
</div>
""", unsafe_allow_html=True)

uploaded_file = st.file_uploader(
    "Upload your legal document",
    type=["pdf", "docx", "txt"],
    help="Supports PDF, Word documents (.docx), and plain text files (.txt)",
    label_visibility="collapsed"
)

if uploaded_file:
    ext = uploaded_file.name.split(".")[-1].upper()
    badge_colors = {"PDF": "#e05555", "DOCX": "#3a7bd5", "TXT": "#5db87a"}
    badge_color = badge_colors.get(ext, "#5db87a")
    st.markdown(f"""
    <div style="display:flex; align-items:center; gap:10px; margin-bottom:12px;">
      <span style="background:{badge_color}22; border:1px solid {badge_color}55; border-radius:6px; padding:3px 10px; font-size:11px; font-weight:700; color:{badge_color}; letter-spacing:0.08em;">{ext}</span>
      <span style="font-size:14px; color:#8aaa90;">✅ <strong style="color:#c8e8cc;">{uploaded_file.name}</strong> ready for analysis</span>
    </div>
    """, unsafe_allow_html=True)
    analyze_clicked = st.button("🔍  Run LegalLens Analysis", use_container_width=True)
else:
    analyze_clicked = False

# ═══════════════════════════════════════════════
# RESULTS
# ═══════════════════════════════════════════════
if uploaded_file and analyze_clicked:

    with st.spinner("Extracting document text..."):
        text = extract_text(uploaded_file)

    if not text.strip():
        st.error("Could not extract text from this file. Please try another document.")
    else:
        with st.spinner("Running AI legal analysis..."):
            analysis = analyze_document(text)

        risk_level = "UNKNOWN"
        risk_reason = ""
        if "RISK LEVEL:" in analysis:
            try:
                risk_level = analysis.split("RISK LEVEL:")[1].strip().split("\n")[0].strip().upper()
            except: pass
        if "RISK REASON:" in analysis:
            try:
                risk_reason = analysis.split("RISK REASON:")[1].strip().split("\n")[0].strip()
            except: pass

        st.markdown("<br>", unsafe_allow_html=True)
        st.markdown(f"""
        <div style="text-align:center; margin-bottom:28px;">
          <div style="font-family:'Playfair Display',serif; font-size:28px; font-weight:700; color:#e8f5ec; margin-bottom:4px;">Analysis Complete</div>
          <div style="font-size:12px; color:#2a4a35; letter-spacing:0.1em; text-transform:uppercase;">{uploaded_file.name}</div>
        </div>
        """, unsafe_allow_html=True)

        if "HIGH" in risk_level:
            bg="rgba(220,60,60,0.08)"; border="rgba(220,60,60,0.35)"; dot="🔴"; label="HIGH RISK"; lc="#e05555"
        elif "MEDIUM" in risk_level:
            bg="rgba(220,160,40,0.08)"; border="rgba(220,160,40,0.35)"; dot="🟡"; label="MEDIUM RISK"; lc="#d4a030"
        else:
            bg="rgba(60,180,100,0.08)"; border="rgba(60,180,100,0.35)"; dot="🟢"; label="LOW RISK"; lc="#3db46a"

        st.markdown(f"""
        <div style="background:{bg};border:1px solid {border};border-radius:16px;padding:24px 28px;display:flex;align-items:center;gap:16px;margin-bottom:32px;">
          <div style="font-size:32px;flex-shrink:0;">{dot}</div>
          <div>
            <div style="font-family:'Playfair Display',serif;font-size:20px;font-weight:700;color:{lc};margin-bottom:4px;">{label}</div>
            <div style="font-size:14px;color:#6a8a70;line-height:1.5;">{risk_reason}</div>
          </div>
        </div>
        """, unsafe_allow_html=True)

        st.divider()

        sections = [
            ("DOCUMENT TYPE", "📄"),
            ("WHAT THIS DOCUMENT IS TRYING TO DO", "🎯"),
            ("WHAT IS MISSING", "❌"),
            ("WHAT FACTS NEED PROOF", "🔍"),
            ("DEADLINES AND TRIGGERS", "⏰"),
            ("WEAK OR AMBIGUOUS ISSUES", "⚠️"),
            ("DOCUMENTS TO GATHER NEXT", "📋"),
        ]

        for section, icon in sections:
            if section in analysis:
                parts = analysis.split(section)
                if len(parts) > 1:
                    next_section_start = len(parts[1])
                    for s, _ in sections:
                        if s != section and s in parts[1]:
                            idx = parts[1].index(s)
                            if idx < next_section_start:
                                next_section_start = idx
                    content = parts[1][:next_section_start].strip().lstrip(":").strip()
                    with st.expander(f"{icon}  {section}", expanded=True):
                        st.markdown(content)

        st.divider()

        report_text = f"LEGALLENS — ANALYSIS REPORT\n{'='*50}\nFile: {uploaded_file.name}\nRisk: {risk_level}\n{'='*50}\n\n{analysis}"
        st.download_button(
            label="📥  Download Full Report",
            data=report_text,
            file_name=f"legallens_{uploaded_file.name.rsplit('.', 1)[0]}.txt",
            mime="text/plain",
            use_container_width=True
        )

        # ═══════════════════════════════════════════════
        # MIDPAGE CASE LAW
        # ═══════════════════════════════════════════════
        st.divider()
        st.markdown("""
        <div style="margin-bottom:20px;">
          <div style="font-family:'Playfair Display',serif; font-size:24px; font-weight:700; color:#e8f5ec; margin-bottom:4px;">⚖️ Related Case Law</div>
          <div style="font-size:13px; color:#3a5a45;">Powered by Midpage — 13.8M US court opinions</div>
        </div>
        """, unsafe_allow_html=True)

        with st.spinner("Searching Midpage for relevant cases..."):
            legal_query = extract_legal_query(analysis)
            cases, status = search_case_law(legal_query)

        if status == "no_key":
            st.markdown("""
            <div style="background:rgba(100,180,120,0.04);border:1px solid rgba(100,180,120,0.15);border-radius:12px;padding:20px 24px;">
              <div style="font-size:14px;color:#5db87a;font-weight:600;margin-bottom:6px;">🔑 Add Midpage API Key to enable case law search</div>
              <div style="font-size:13px;color:#3a5a45;">Get free hackathon access at <strong>app.midpage.ai/developers</strong> then add <code>MIDPAGE_API_KEY=your_key</code> to your .env file</div>
            </div>
            """, unsafe_allow_html=True)

        elif status == "invalid_key":
            st.warning("⚠️ Midpage API key is invalid. Check your .env file.")

        elif status == "rate_limited":
            st.warning("⚠️ Midpage rate limit hit — wait a few seconds and try again.")

        elif status == "timeout":
            st.warning("⚠️ Midpage search timed out. Try again.")

        elif cases:
            for case in cases:
                name = case.get("name", "Unknown Case")
                court = case.get("court", "")
                year = case.get("year", "")
                summary = case.get("summary", "No snippet available.")
                url = case.get("url", "")
                with st.expander(f"📚 {name} — {court} {year}", expanded=False):
                    st.markdown(summary)
                    if url:
                        st.markdown(f"[Read full opinion on Midpage →]({url})")
        else:
            st.info("No matching cases found for this document.")

# ═══════════════════════════════════════════════
# FOOTER
# ═══════════════════════════════════════════════
st.markdown("<br><br>", unsafe_allow_html=True)
st.markdown("""
<div style="text-align:center; padding:32px 24px; border-top:1px solid rgba(100,180,120,0.1); margin-top:40px;">
  <div style="font-family:'Playfair Display',serif; font-size:22px; color:#5db87a; margin-bottom:6px;">LegalLens</div>
  <div style="font-size:11px; color:#2a3a2d; letter-spacing:0.14em; text-transform:uppercase;">Clarity Through Legal Tech · LLM × Law Hackathon 2026</div>
</div>
""", unsafe_allow_html=True)