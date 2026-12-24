from ask import expand_query, retrieve_expanded
from eval_retrieval import norm

q = "What PPE do I need for welding?"
print("Rewritten searches:", expand_query(q), "\n")  # the only Gemini call (cached afterwards)

hits = retrieve_expanded(q)
blob = norm(" ".join(doc for doc, meta, dist in hits))
for p in ["Welding shields", "intense light associated with welding", "welding sparks"]:
    print("✅" if norm(p) in blob else "❌", p)

print()
for doc, meta, dist in hits:
    print(f"{meta['source']} p.{meta['page']} dist={dist:.2f}")