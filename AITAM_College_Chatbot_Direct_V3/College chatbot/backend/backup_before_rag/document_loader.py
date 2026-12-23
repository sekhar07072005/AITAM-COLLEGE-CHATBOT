
from docx import Document
from pathlib import Path

FILE_PATH = (
    Path(__file__).parent.parent
    / "documents"
    / "College_Information_Detailed.docx"
)

def load_document():

    if not FILE_PATH.exists():
        raise FileNotFoundError(f"File not found: {FILE_PATH}")

    doc = Document(FILE_PATH)

    text = []

    for paragraph in doc.paragraphs:
        if paragraph.text.strip():
            text.append(paragraph.text.strip())

    for table in doc.tables:
        for row in table.rows:
            text.append(" | ".join(cell.text.strip() for cell in row.cells))

    return "\n".join(text)


if __name__ == "__main__":
    college_text = load_document()

    print("SUCCESS: College document loaded!")
    print("Total characters:", len(college_text))
    print(college_text[:1000])
