
import requests

OLLAMA_URL = "http://localhost:11434/api/embeddings"
MODEL_NAME = "nomic-embed-text"

def create_embedding(text):
    response = requests.post(
        OLLAMA_URL,
        json={
            "model": MODEL_NAME,
            "prompt": text
        },
        timeout=120
    )

    response.raise_for_status()

    return response.json()["embedding"]


if __name__ == "__main__":
    sample_text = "AITAM was established in 2001."

    embedding = create_embedding(sample_text)

    print("SUCCESS: Embedding created!")
    print("Embedding dimensions:", len(embedding))
    print("First 5 values:", embedding[:5])
