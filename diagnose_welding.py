from ask import retrieve, embedder, collection
from eval_retrieval import norm
from config import QUERY_PREFIX

q = "What PPE do I need for welding?"
phrases = ["Welding shields", "intense light associated with welding", "welding sparks"]

# 1. Which phrases reach Gemini today (top 15)?
hits = retrieve(q, 15)
blob = norm(" ".join(doc for doc, meta, dist in hits))
for p in phrases:
    print("✅" if norm(p) in blob else "❌", p)

# 2. Where does each phrase's chunk rank among ALL chunks?
print()
emb = embedder.encode([QUERY_PREFIX + q], normalize_embeddings=True).tolist()
res = collection.query(query_embeddings=emb, n_results=collection.count())
for p in phrases:
    for rank, (doc, meta) in enumerate(zip(res["documents"][0], res["metadatas"][0]), start=1):
        if norm(p) in norm(doc):
            print(f"'{p}' first appears at rank {rank} ({meta['source']} p.{meta['page']})")
            break
    else:
        print(f"'{p}' is in NO single chunk (a boundary may split it)")