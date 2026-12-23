"""Index the separate AITAM library directory. Place this file beside rag.py."""
import hashlib
from collections import defaultdict
from pathlib import Path

from docx import Document


PROJECT = Path(__file__).resolve().parent.parent
SOURCE = "AITAM Library Rack Signs"
FILENAME = "AITAM_Library_Racks.docx"
HEADERS = ("Rack label", "Subject on the sign", "Listed title or topic", "Call no. / label")


def read_records(path):
    records = []
    for table in Document(path).tables:
        rows = iter(table.rows)
        header = next(rows, None)
        if header is None or tuple(cell.text.strip() for cell in header.cells) != HEADERS:
            continue
        for row in rows:
            fields = tuple(cell.text.strip() for cell in row.cells)
            if len(fields) != 4 or not all(fields):
                raise ValueError(f"Incomplete rack directory row: {fields!r}")
            records.append(fields)
    if not records:
        raise ValueError("No rack records found. Check the four column headings in the directory.")
    return records


def pack(lines, heading, limit=720):
    """Keep complete records together so a title and its shelf cannot be split."""
    text = heading
    for line in lines:
        if len(text) > len(heading) and len(text) + len(line) + 1 > limit:
            yield text
            text = heading
        text += "\n" + line
    if text != heading:
        yield text


def make_passages(records):
    # A title can appear in several locations. Keep all of them in the same lookup.
    by_title = defaultdict(list)
    by_rack = defaultdict(list)
    for rack, subject, title, call_number in records:
        shelf = f"{rack}, {subject}"
        if call_number == "—" and title == "No titles listed on the sign":
            by_rack[shelf].append(title)
            continue
        location = f"rack {rack} ({subject}), call number or label {call_number}"
        by_title[title].append(location)
        by_rack[shelf].append(f"{title} ({call_number})")
    topics = (f"{title}: " + "; ".join(by_title[title])
              for title in sorted(by_title, key=str.casefold))
    yield from pack(topics, "AITAM library: shelf locations by title or topic.")
    for shelf, items in by_rack.items():
        yield from pack(items, f"AITAM library rack {shelf}. Topics and printed call numbers:")


def index_racks():
    import chromadb
    from embeddings import create_embedding
    from rag import DB_PATH

    path = PROJECT / "documents" / FILENAME
    records = read_records(path)
    passages = list(make_passages(records))
    current = {"library_rack_" + hashlib.sha256(p.encode()).hexdigest(): p for p in passages}

    client = chromadb.PersistentClient(path=str(DB_PATH))
    collection = client.get_or_create_collection(name="aitam_college_information")
    existing = set(collection.get(where={"source": SOURCE}, include=[])["ids"])
    missing = [key for key in current if key not in existing]
    print(f"Library directory: {len(records)} rows. New or changed passages: {len(missing)}.")
    # Old passages are removed only after all new embeddings have been stored.
    # Content-based IDs make an interrupted run safe to retry.
    for offset in range(0, len(missing), 16):
        ids = missing[offset:offset + 16]
        texts = [current[key] for key in ids]
        vectors = [create_embedding(text) for text in texts]
        collection.upsert(ids=ids, documents=texts, embeddings=vectors,
                          metadatas=[{"source": SOURCE, "file": FILENAME} for _ in ids])
        print(f"Stored {offset + len(ids)} of {len(missing)} new library passages.")
    stale = existing.difference(current)
    if stale:
        collection.delete(ids=sorted(stale))
    print(f"SUCCESS: {len(current)} library rack passages are ready.")


if __name__ == "__main__":
    index_racks()
