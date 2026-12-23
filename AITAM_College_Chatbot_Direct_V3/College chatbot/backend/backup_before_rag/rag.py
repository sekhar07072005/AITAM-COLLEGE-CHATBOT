
from pathlib import Path
import chromadb

from document_loader import load_document
from embeddings import create_embedding

# Database location
DB_PATH = Path(__file__).parent.parent / "database" / "chroma_db"

# Chunks configuration
CHUNK_SIZE = 800
CHUNK_OVERLAP = 150


def split_text(text):
    """Split college information into smaller overlapping chunks."""

    chunks = []
    start = 0

    while start < len(text):
        end = start + CHUNK_SIZE
        chunk = text[start:end].strip()

        if chunk:
            chunks.append(chunk)

        start += CHUNK_SIZE - CHUNK_OVERLAP

    return chunks


def store_college_information():

    print("Loading college document...")

    college_text = load_document()

    print("Splitting document into chunks...")

    chunks = split_text(college_text)

    print("Total chunks:", len(chunks))

    # Connect to persistent ChromaDB
    client = chromadb.PersistentClient(path=str(DB_PATH))

    collection = client.get_or_create_collection(
        name="aitam_college_information",
        metadata={"description": "AITAM college information"}
    )

    # Remove previous records from this source before reloading
    collection.delete(where={"source": "College Information"})

    print("Generating embeddings and storing data...")

    for i, chunk in enumerate(chunks):

        embedding = create_embedding(chunk)

        collection.add(
            ids=[f"aitam_chunk_{i}"],
            documents=[chunk],
            embeddings=[embedding],
            metadatas=[{
                "source": "College Information",
                "chunk": i
            }]
        )

        print(f"Stored chunk {i + 1}/{len(chunks)}")

    print("\nSUCCESS: College information stored in ChromaDB!")
    print("Total stored records:", collection.count())


if __name__ == "__main__":
    store_college_information()
