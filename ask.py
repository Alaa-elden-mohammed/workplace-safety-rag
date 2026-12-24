import os
import re
import json
import chromadb
from dotenv import load_dotenv
from google import genai
from google.genai import types
from sentence_transformers import SentenceTransformer
from config import MODEL_NAME, QUERY_PREFIX, GEMINI_MODEL, EXPAND_MODEL
import time

load_dotenv()
embedder = SentenceTransformer(MODEL_NAME)
collection = chromadb.PersistentClient(path="chroma_db").get_collection("osha_docs")
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

def generate_with_retry(**kwargs):
    """Call Gemini, retrying briefly on temporary 503 overload errors only."""
    delays = [2, 5]
    for attempt in range(len(delays) + 1):
        try:
            return client.models.generate_content(**kwargs)
        except Exception as e:
            temporary = "503" in str(e) or "UNAVAILABLE" in str(e)
            if temporary and attempt < len(delays):
                time.sleep(delays[attempt])
                continue
            raise



SYSTEM_PROMPT = """You are a workplace-safety assistant. Answer ONLY using the numbered sources provided.

Rules:
- If the sources do not contain the answer, reply exactly: "I can't find that in the provided documents." Never use outside knowledge.
- Cite every claim with its source number, like [1] or [2][3].
- Be concise. Use short bullets for steps or lists.
- The sources cover different scopes (for example, construction vs. general industry). When a rule depends on that, say which document it comes from.
- The sources are OSHA publications, some of them old. Do not present your answer as legal advice.
- Keep steps in the same order and under the same stage the source uses. Never merge steps from different stages into one list.
- If the sources only partly answer the question, give what they say, then add one line: "The excerpts I retrieved don't mention: ..." naming what is missing. You only see a few excerpts, never the full documents, so never claim that the documents as a whole lack something. Do this only when the sources actually address the topic. If they don't, use the "can't find" reply. Never imply a list is complete unless the source says it is.
- For comparison or "what do I need" questions, cover every item the sources list, not just the first few.
- For first-aid or emergency questions, share only what the sources say, then add this sentence: This comes from sample label text, not a first-aid guide. Check the product's Safety Data Sheet (Section 4) and get medical help right away.
- Answer the question that was actually asked. If the sources give a general rule but do not address the specific situation or equipment in the question, say that first (for example: the sources don't address X) and do not present the general rule as the answer to it. Never suggest that something is allowed or not required just because a threshold is not met or a topic is not mentioned.
- Keep the strength of the source's wording. Do not turn may, should, often or commonly into must or required.
- When the sources do not address the specific situation asked about, limit background to at most two short bullets, and end by naming any other standard or document the sources point to for that situation."""


def with_next_chunk(chunk_id, meta):
    """Append the following chunk so lists split at a boundary arrive whole."""
    n = int(chunk_id.split("_")[1]) + 1
    nxt = collection.get(ids=[f"chunk_{n}"])
    if not nxt["ids"] or nxt["metadatas"][0]["source"] != meta["source"]:
        return ""
    text = nxt["documents"][0]
    same_page = nxt["metadatas"][0]["page"] == meta["page"]
    return " " + (text[200:] if same_page else text)  # only same-page chunks overlap


def retrieve(question, k=15):
    """Plain single search (no Gemini call). Used by the eval for comparison."""
    emb = embedder.encode([QUERY_PREFIX + question], normalize_embeddings=True).tolist()
    res = collection.query(query_embeddings=emb, n_results=k)
    hits = []
    for cid, doc, meta, dist in zip(res["ids"][0], res["documents"][0], res["metadatas"][0], res["distances"][0]):
        hits.append((doc + with_next_chunk(cid, meta), meta, dist))
    return hits


def search_raw(query, k):
    emb = embedder.encode([QUERY_PREFIX + query], normalize_embeddings=True).tolist()
    res = collection.query(query_embeddings=emb, n_results=k)
    return list(zip(res["ids"][0], res["documents"][0], res["metadatas"][0], res["distances"][0]))


def _key(q):
    """Make the cache ignore case and trailing punctuation."""
    return re.sub(r"[\s?.!]+$", "", q.strip()).lower()


CACHE_FILE = "expansion_cache.json"
_exp_cache = {}
try:
    with open(CACHE_FILE, encoding="utf-8") as f:
        for k, v in json.load(f).items():
            _exp_cache.setdefault(_key(k), v)  # if two entries collapse into one key, keep the first
except Exception:
    pass


def expand_query(question):
    key = _key(question)
    if key in _exp_cache:
        return _exp_cache[key]  # saved rewrites cost zero API calls
    prompt = (
        "Rewrite this workplace-safety question as 3 short search queries that look at it from "
        "different angles (for example different hazards, body parts, equipment or document sections). "
        "Output only the 3 queries, one per line, with no numbering.\n\n"
        f"Question: {question}"
    )
    try:
        response = generate_with_retry(
            model=EXPAND_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(temperature=0.2),
        )
        lines = [re.sub(r"^[\-\*\•\d\.\)\s]+", "", l).strip() for l in response.text.splitlines()]
        queries = [l for l in lines if l][:3]
        if queries:
            _exp_cache[key] = queries
            with open(CACHE_FILE, "w", encoding="utf-8") as f:
                json.dump(_exp_cache, f, indent=2)
        return queries
    except Exception as e:
        print(f"[query expansion failed, using the original question only: {e}]")
        return []


def retrieve_expanded(question, k_per_query=8, max_total=18):
    best = {}
    for q in [question] + expand_query(question):
        for cid, doc, meta, dist in search_raw(q, k_per_query):
            if cid not in best or dist < best[cid][3]:
                best[cid] = (cid, doc, meta, dist)
    ranked = sorted(best.values(), key=lambda x: x[3])[:max_total]
    return [(doc + with_next_chunk(cid, meta), meta, dist) for cid, doc, meta, dist in ranked]


def answer(question, expand=True, max_total=18):
    if expand:
        hits = retrieve_expanded(question, max_total=max_total)
    else:
        hits = retrieve(question, k=max_total)  # plain search, no rewrite call
    context = "\n\n".join(
        f"[{i}] ({meta['source']}, PDF page {meta['page']})\n{' '.join(doc.split())}"
        for i, (doc, meta, dist) in enumerate(hits, start=1)
    )
    response = generate_with_retry(
        model=GEMINI_MODEL,
        contents=f"Sources:\n{context}\n\nQuestion: {question}",
        config=types.GenerateContentConfig(system_instruction=SYSTEM_PROMPT, temperature=0.1),
    )
    return response.text, hits

def build_contents(question, hits):
    context = "\n\n".join(
        f"[{i}] ({meta['source']}, PDF page {meta['page']})\n{' '.join(doc.split())}"
        for i, (doc, meta, dist) in enumerate(hits, start=1)
    )
    return f"Sources:\n{context}\n\nQuestion: {question}"


def stream_answer(question, hits):
    """Yield the answer piece by piece. Retries briefly if Google is overloaded before streaming starts."""
    import time

    config = types.GenerateContentConfig(system_instruction=SYSTEM_PROMPT, temperature=0.1)
    contents = build_contents(question, hits)
    delays = [2, 5]
    for attempt in range(len(delays) + 1):
        try:
            iterator = iter(client.models.generate_content_stream(model=GEMINI_MODEL, contents=contents, config=config))
            first = next(iterator, None)  # the request is actually sent here
            break
        except Exception as e:
            temporary = "503" in str(e) or "UNAVAILABLE" in str(e)
            if temporary and attempt < len(delays):
                time.sleep(delays[attempt])
                continue
            raise
    if first is not None:
        yield first.text or ""
    for chunk in iterator:
        yield chunk.text or ""


if __name__ == "__main__":
    print("Workplace Safety Assistant. Type 'quit' to exit.")
    while True:
        q = input("\nQuestion: ").strip()
        if q.lower() in ("quit", "exit", ""):
            break
        try:
            text, hits = answer(q)
        except Exception as e:
            print(f"Error: {e}")
            continue
        print(f"\n{text}\n")
        print(f"(best match distance: {hits[0][2]:.2f})")
        print("Sources retrieved:")
        for i, (doc, meta, dist) in enumerate(hits, start=1):
            print(f"  [{i}] {meta['source']} p.{meta['page']}  dist={dist:.2f}")