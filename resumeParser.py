from langgraph.graph import StateGraph, END
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import HumanMessage
import pdfplumber
import json
from typing import TypedDict, List
import os
from dotenv import load_dotenv


load_dotenv()

api_key = os.getenv("Gemini_API")



llm = ChatGoogleGenerativeAI(
    model="gemini-2.5-flash",
    api_key=api_key,
    temperature=0
)


## states of the graph
class ResumeState(TypedDict):
    pdf_paths: List[str]
    results: List[dict]


def extract_pdf_text(pdf_path: str) -> str:
    """Return the text for the given PDF.

    pdfplumber works fine for normal PDFs that contain selectable
    text, but some of the resumes (in particular the SDE one) are
    essentially scans/images and ``page.extract_text()`` comes back
    ``None``.  In that case we fall back to simple OCR using
    ``pytesseract`` and ``pdf2image``.  The latter converts the page to
    a PIL image which ``pytesseract`` can read.

    If the OCR libraries are not installed we just emit a warning and
    continue so that the rest of the graph can still run; you'll need
    to install ``pytesseract`` and ``pdf2image`` (and the Tesseract
    binary) to get the fallback behaviour.
    """

    text_content = ""

    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text()
            if page_text:
                text_content += page_text + "\n"
            else:
                # fallback to OCR for scanned pages
                try:
                    from pdf2image import convert_from_path
                    import pytesseract
                except ImportError:  # pragma: no cover - optional deps
                    print(f"warning: no text extracted from {pdf_path} and OCR libs not installed")
                    continue

                # ``page.to_image()`` already gives us a PIL image; we can
                # skip the convert_from_path step entirely, but for
                # completeness we ensure a reasonable DPI.
                pil_img = page.to_image(resolution=300).original
                ocr_text = pytesseract.image_to_string(pil_img)
                text_content += ocr_text + "\n"

    result = text_content.strip()
    if not result:
        print(f"warning: no text could be extracted from {pdf_path}")
    return result

# node 1 
def process_resumes(state: ResumeState) -> ResumeState:
    results = []

    for path in state["pdf_paths"]:

        # Extract role from filename
        filename = os.path.basename(path)
        role = filename.replace("Resume.pdf", "").replace(".pdf", "")

        # Extract text
        resume_text = extract_pdf_text(path)
        if not resume_text:
            # nothing to send to the LLM, warn and continue with an empty
            # keywords list.  In practice this shouldn't happen now that we
            # have OCR fallback, but it makes the behaviour more
            # predictable if a PDF is completely unreadable.
            print(f"warning: extracted no text from {path}, skipping LLM prompt")
            results.append({
                "role": role,
                "keywords": []
            })
            continue

        # Gemini prompt
        prompt = f"""
        Extract key technical skills, tools, technologies,
        and professional keywords from this resume.

        Return ONLY comma-separated keywords.

        Resume:
        {resume_text}
        """

        response = llm.invoke([HumanMessage(content=prompt)])

        keywords = [
            kw.strip()
            for kw in response.content.split(",")
            if kw.strip()
        ]

        results.append({
            "role": role,
            "keywords": keywords
        })

    return {"results": results}


# node 2
def save_json(state: ResumeState) -> ResumeState:
    with open("output.json", "w") as f:
        json.dump(state["results"], f, indent=4)

    return {}


## Buidling the graph
builder = StateGraph(ResumeState)

builder.add_node("process_resumes", process_resumes)
builder.add_node("save_json", save_json)

builder.set_entry_point("process_resumes")

builder.add_edge("process_resumes", "save_json")
builder.add_edge("save_json", END)

graph = builder.compile()

if __name__ == "__main__":
    graph.invoke({
        "pdf_paths": [
            "Resume-data/AIResume.pdf",
            "Resume-data/DataScienceResume.pdf",
            "Resume-data/MLEngineer.pdf",
            "Resume-data/SDEResume.pdf"
        ]
    })