import os
import fitz  # pymupdf
import anthropic
from dotenv import load_dotenv

load_dotenv()

client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))

def extract_text_from_pdf(pdf_path):
    doc = fitz.open(pdf_path)
    text = ""
    for page in doc:
        text += page.get_text()
    return text

def analyze_document(text):
    message = client.messages.create(
        model="claude-opus-4-6",
        max_tokens=2000,
        messages=[
            {
                "role": "user",
                "content": f"""You are an expert legal analyst. Analyze the following legal document and return a structured analysis.

Return your analysis in exactly this format:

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
        ]
    )
    return message.content[0].text

def main():
    pdf_path = input("Enter the path to your legal document (PDF): ").strip()
    
    if not os.path.exists(pdf_path):
        print("File not found. Please check the path.")
        return
    
    print("\nExtracting text from document...")
    text = extract_text_from_pdf(pdf_path)
    
    if not text.strip():
        print("Could not extract text from this PDF.")
        return
    
    print("Analyzing document with Claude...\n")
    analysis = analyze_document(text)
    
    print("=" * 60)
    print("CASE PACKET DOCTOR — ANALYSIS REPORT")
    print("=" * 60)
    print(analysis)
    print("=" * 60)

if __name__ == "__main__":
    main()