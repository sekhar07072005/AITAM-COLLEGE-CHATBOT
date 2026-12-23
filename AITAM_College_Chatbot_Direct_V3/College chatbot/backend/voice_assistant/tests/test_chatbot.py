from src.ollama_runtime import ensure_ollama
from src.chatbot_engine import ChatbotEngine

if __name__ == "__main__":
    ensure_ollama()
    chatbot = ChatbotEngine()
    for question in ("What departments are available in AITAM?",
                     "What is artificial intelligence?", "What is today's date?",
                     "What is today's weather?"):
        print("\nQuestion:", question)
        print("Answer:", chatbot.answer(question))
    print("\nVerify college facts against your documents and general answers for correctness.")
