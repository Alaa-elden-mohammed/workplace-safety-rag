from ask import search_raw, expand_query, collection, with_next_chunk
from eval_retrieval import norm

q = "Do I need fall protection on a 5-foot ladder?"
phrase = "Stairways and Ladders"

queries = [q] + expand_query(q)  # the rewrites come from the cache, no API call
for query in queries:
    ranked = search_raw(query, collection.count())
    for rank, (cid, doc, meta, dist) in enumerate(ranked, start=1):
        if norm(phrase) in norm(doc + with_next_chunk(cid, meta)):
            print(f"rank {rank:>3} (dist {dist:.2f}) {meta['source']} p.{meta['page']}  <- {query}")
            break
    else:
        print(f"NOT FOUND in any chunk  <- {query}")