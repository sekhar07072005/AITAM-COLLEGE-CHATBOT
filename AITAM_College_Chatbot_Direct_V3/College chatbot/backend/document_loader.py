from pathlib import Path
from docx import Document
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph
from docx.table import Table

DOCUMENTS = Path(__file__).resolve().parent.parent / "documents"
FILES = ("College_Profile", "Library", "Laboratories", "Hostels", "Admissions",
         "Fees_Scholarships", "Placements", "Academic_Regulations", "Syllabus", "Clubs_Events")

def load_documents():
    missing = [name+".docx" for name in FILES if not (DOCUMENTS/(name+".docx")).is_file()]
    if missing:
        raise FileNotFoundError("Missing documents: "+", ".join(missing))
    result = {}
    for name in FILES:
        doc = Document(DOCUMENTS/(name+".docx"))
        lines = []
        for node in doc.element.body:
            if node.tag == qn("w:p"):
                text = Paragraph(node, doc).text.strip()
                if text: lines.append(text)
            elif node.tag == qn("w:tbl"):
                rows = Table(node, doc).rows
                if not rows: continue
                headers = [c.text.strip() for c in rows[0].cells]
                lines.append(" | ".join(headers))
                for row in rows[1:]:
                    lines.append(" | ".join(f"{h}: {c.text.strip()}" for h,c in zip(headers,row.cells) if c.text.strip()))
        text = "\n".join(dict.fromkeys(line for line in lines if line.strip()))
        if not text: raise ValueError(name+".docx is empty")
        result[name+".docx"] = text
    return result

def load_document():
    return "\n\n".join(load_documents().values())

if __name__ == "__main__":
    for name,text in load_documents().items():
        print(f"{name}: {len(text)} characters")
    print("SUCCESS: All 10 Word documents loaded.")
