import chromadb
from sentence_transformers import SentenceTransformer
from chunk_docs import all_chunks  # re-uses your chunking (it will print its summary too)
from config import MODEL_NAME, QUERY_PREFIX


model = SentenceTransformer(MODEL_NAME)


# 2. Create a fresh local vector database
client = chromadb.PersistentClient(path="chroma_db")
try:
    client.delete_collection("osha_docs")  # so re-running doesn't duplicate
except Exception:
    pass
collection = client.create_collection("osha_docs")

# 3. Embed every chunk and store it with its source + page
texts = [c["text"] for c in all_chunks]
embeddings = model.encode(texts, normalize_embeddings=True, show_progress_bar=True).tolist()

collection.add(
    ids=[f"chunk_{i}" for i in range(len(texts))],
    documents=texts,
    embeddings=embeddings,
    metadatas=[{"source": c["source"], "page": c["page"]} for c in all_chunks],
)
print(f"Stored {collection.count()} chunks")

# 4. Test retrieval with real questions
questions = [
    "What type of gloves protect against acids?",
    "What are the steps of lockout/tagout?",
    "How high before fall protection is required in construction?",
]
for q in questions:
    results = collection.query(
    query_embeddings=model.encode([QUERY_PREFIX + q], normalize_embeddings=True).tolist(),
    n_results=5,)
    print(f"\n=== {q} ===")
    for doc, meta, dist in zip(results["documents"][0], results["metadatas"][0], results["distances"][0]):
        print(f"[{meta['source']} p.{meta['page']}] dist={dist:.2f}\n{doc[:500]}\n")