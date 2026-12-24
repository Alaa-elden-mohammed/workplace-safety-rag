import chromadb
from sentence_transformers import SentenceTransformer
from config import MODEL_NAME, QUERY_PREFIX

model = SentenceTransformer(MODEL_NAME)
col = chromadb.PersistentClient(path="chroma_db").get_collection("osha_docs")

q = "What are the steps of lockout/tagout?"
phrase = "Prepare for shutdown"

# Rank ALL 384 chunks for this question
res = col.query(
    query_embeddings=model.encode([QUERY_PREFIX + q], normalize_embeddings=True).tolist(),
    n_results=col.count(),
)

for rank, (doc, meta, dist) in enumerate(
    zip(res["documents"][0], res["metadatas"][0], res["distances"][0]), start=1
):
    if phrase.lower() in " ".join(doc.split()).lower():
        print(f"FOUND at rank {rank}: {meta['source']} p.{meta['page']} dist={dist:.2f}\n")
        print(doc[:500])
        break
else:
    print("Phrase is NOT in any chunk, so a chunk boundary probably cut it.")