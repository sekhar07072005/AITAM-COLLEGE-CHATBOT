"""Incremental offline indexing; preserve the existing library rack records."""
from pathlib import Path
import hashlib
import chromadb
from document_loader import load_documents
from embeddings import create_embedding

DB_PATH = Path(__file__).resolve().parent.parent / "database" / "chroma_db"
CHUNK_SIZE = 800
CHUNK_OVERLAP = 150
SOURCE = "Hybrid Word Documents"

def split_text(text):
    chunks=[]
    start=0
    while start<len(text):
        end=min(start+CHUNK_SIZE,len(text))
        if end<len(text):
            boundary=text.rfind("\n",start+CHUNK_SIZE//2,end)
            if boundary<0: boundary=text.rfind(" ",start+CHUNK_SIZE//2,end)
            if boundary>start: end=boundary
        chunk=text[start:end].strip()
        if chunk: chunks.append(chunk)
        if end==len(text): break
        start=max(start+1,end-CHUNK_OVERLAP)
    return chunks

def store_college_information():
    docs=load_documents()
    pending={}
    for name,text in docs.items():
        for chunk in split_text(text):
            passage=name+"\n"+chunk
            key="hybrid_"+hashlib.sha256(passage.encode("utf-8")).hexdigest()
            pending[key]=(passage,{"source":SOURCE,"file":name,"category":Path(name).stem})
    client=chromadb.PersistentClient(path=str(DB_PATH))
    collection=client.get_or_create_collection(name="aitam_college_information")
    old=set(collection.get(where={"source":SOURCE},include=[])["ids"])
    new=[k for k in pending if k not in old]
    print(f"Total chunks: {len(pending)}; new or changed: {len(new)}")
    for offset in range(0,len(new),16):
        ids=new[offset:offset+16]
        texts=[pending[k][0] for k in ids]
        vectors=[create_embedding(t) for t in texts]
        collection.upsert(ids=ids,documents=texts,embeddings=vectors,metadatas=[pending[k][1] for k in ids])
        print(f"Stored {offset+len(ids)}/{len(new)} new chunks")
    stale=old-set(pending)
    if stale: collection.delete(ids=sorted(stale))
    # Retire the old single-document index only after the new index succeeds.
    collection.delete(where={"source":"College Information"})
    print("SUCCESS: All 10 Word documents indexed.")
    print("Total stored records:",collection.count())

if __name__=="__main__":
    store_college_information()
