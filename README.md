# 🦺 Workplace Safety Assistant (RAG)

A retrieval-augmented chatbot that answers workplace-safety questions **only from six public OSHA publications**, cites the exact pages it used (each citation links to the official PDF), and says "I can't find that" when the documents don't contain the answer.

> ⚠️ Not legal advice and not a substitute for a qualified safety professional. Some source documents date from 2002 to 2023.

**Stack:** Python · Streamlit · ChromaDB · sentence-transformers (`bge-small`) · Gemini API

**Highlights**
- Every answer cites its sources, and each citation opens the official OSHA PDF at the exact page.
- An 18-question retrieval evaluation, with documented failures and the fixes they led to.
- LLM query rewriting raised retrieval on the eval set from 16/17 to 17/17.

## Screenshot

![Cited answer with source chips and excerpts](docs/answer-lockout.png)

## What it does

- Answers questions such as *"What are the steps of lockout/tagout?"* or *"What PPE do I need for welding?"* with numbered citations back to the PDF and page.
- Refuses off-topic or unsupported questions instead of guessing (for example, the maximum fine for a serious violation is not in these documents).
- Flags partial answers: it says what the retrieved excerpts don't mention, and never claims the full documents lack something.
- Keeps the source's strength of wording ("should" stays "should", "must" stays "must") and keeps steps in the stage the source puts them in.
- Every citation links to the official OSHA PDF, opened at the exact page the answer used, so you can verify it in one click.

## How it works

```
PDFs ──► extract text ──► chunk (1000 chars, 200 overlap) ──► embed (bge-small) ──► ChromaDB
                                                                                     │
question ──► Gemini Flash-Lite rewrites it into 3 searches ──► retrieve ◄────────────┘
                                                                  │
                      up to 18 chunks (+ the text that follows each chunk)
                                                                  │
                      Gemini Flash answers using ONLY those sources, with citations
```

| Step | Choice | Why |
|---|---|---|
| PDF text | `pypdf` | The PDFs contain real text (no OCR needed) |
| Cleaning | Drop office-directory, table-of-contents, and cover/copyright pages | They matched queries by keyword and attracted useless citations (a source link that opened a title page) |
| Chunking | 1000 characters, 200 overlap | Simple baseline; evaluated against alternatives below |
| Embeddings | `BAAI/bge-small-en-v1.5` (local, free) | Ranked a key chunk 10th instead of 19th versus `all-MiniLM-L6-v2` |
| Vector DB | ChromaDB (local) | No server needed |
| Next-chunk context | Each retrieved chunk is sent with the chunk that follows it | Fixed a real bug: a 6-step list was cut after step 5 |
| Query rewriting | A small Gemini model writes 3 search queries per question; results are cached on disk | Broad questions ("PPE for welding") need several angles |
| Answering | Gemini Flash, temperature 0.1, strict system prompt | Answers only from numbered sources |
| Interface | Streamlit with custom CSS, streamed answers, source chips linking to the PDF page | Citations are verifiable in one click |

## Evaluation

`eval_retrieval.py` checks whether the right text **reaches the model**, using exact phrases copied from the PDFs and verified by script. It makes no API calls when the query-rewrite cache is present.

| Stage | Questions | Result |
|---|---|---|
| MiniLM embeddings, top-10 | 8 | 7/8 |
| bge-small embeddings, top-10 | 8 | 8/8 (the lockout/tagout steps chunk was only found at rank 10) |
| + next-chunk context, top-10 | 16 | 16/16 |
| Added a broad question (welding PPE), plain search, top-15 | 17 | 16/17 |
| + LLM query rewriting | 17 | 17/17 |
| Added a ladder question | 18 | 17/18 (known gap, see below) |

How to read this honestly:

- **The test set grew over time, so rows are not directly comparable.** It is also small, and I wrote the first questions myself after reading the documents.
- **The welding test phrases were chosen after seeing the system fail on that question**, so that pass shows the fix works, not independent accuracy. The other questions were not tuned this way.
- **This measures retrieval only.** It does not prove the generated answer is correct. For that, I checked a small set of full answers by hand against the PDF pages (lockout/tagout steps, gloves, welding PPE, eye splash, trichloroethylene gloves, refusals). That is not a statistical sample.

### Problems found by testing (and what fixed them)

| Problem | Cause | Fix |
|---|---|---|
| Lockout/tagout answer dropped the last step ("verify isolation") | A chunk boundary cut the list in half | Send the following chunk with each hit; added a regression test |
| Welding answer cited only index pages | One search can't cover a broad question | LLM query rewriting (0/3 → 3/3 key phrases) |
| "Welders are required to wear hard hats" | The page says employers *should require* it for listed jobs and *must* require it under specific hazards | Prompt rule to keep the source's strength of wording |
| "The documents don't cover gloves/clothing" (false) | The model only sees excerpts, not the documents | Wording changed to "the excerpts I retrieved don't mention" |
| Ladder answer implied exemption from fall protection | General rule answered a neighbouring question | Prompt rule to answer the question actually asked |
| A source link opened a title page | Cover pages were indexed | Cover and copyright pages are dropped when building the index |

## Known limitations

- **Retrieval gap:** for *"Do I need fall protection on a 5-foot ladder?"*, the page that points to OSHA's separate ladder standard (Subpart X) ranks 31st or lower, so the answer correctly says the documents don't address ladders but does not name that standard.
- **Advice vs. legal duty:** these booklets mix recommendations with descriptions of mandatory standards (the PPE guide says so itself), and the bot cannot always tell which is which.
- **Answer wording can vary between runs**, even at low temperature (for example "should" vs "must"). The eval cannot catch this; manual checking can.
- **The documents are limited and aged** (2002 to 2023) and cover different scopes (construction vs. general industry). One booklet (OSHA 3080) contains a sentence about powder-actuated tools that appears to be a wording error; check the standard itself before relying on it.
- **PDF extraction is imperfect:** footers can land mid-sentence, some documents have split words, and tables are flattened (the glove chart worked in the cases I tested).
- **Free-tier dependency:** the Gemini free tier has small daily limits and occasional overload errors. The app retries short outages and shows a clear message otherwise.
- **Not deployed:** it runs locally. A public link on the free API tier would run out of daily quota after a few visitors.
- **Source links:** citations open the official OSHA PDFs at the page I indexed. If OSHA republishes a document, page numbers may shift, and some mobile browsers ignore the page jump.

## Setup

Tested with Python 3.13 on Windows. Package versions are pinned in `requirements.txt`, because the app's custom CSS depends on Streamlit's page structure.

```bash
git clone https://github.com/Alaa-elden-mohammed/workplace-safety-rag.git
cd workplace-safety-rag
python -m venv venv
venv\Scripts\activate          # Windows  (macOS/Linux: source venv/bin/activate)
pip install -r requirements.txt
```

1. Get a free API key at https://aistudio.google.com/apikey and create a `.env` file (copy `.env.example` to `.env` and fill in your key):
   ```
   GEMINI_API_KEY=your_key_here
   ```
2. Create a `data/` folder and download the six PDFs into it (links below), keeping their original file names.
3. Choose models in `config.py` (`GEMINI_MODEL` for answers, `EXPAND_MODEL` for query rewriting). Model names change, so check Google AI Studio for what is available on your tier.
4. Build the index (the first run downloads a ~130 MB embedding model):
   ```bash
   python embed_docs.py
   ```
5. Run the app:
   ```bash
   streamlit run app.py
   ```

Other commands: `python ask.py` (terminal chat), `python eval_retrieval.py` (retrieval eval; set `RUN_EXPANDED = True` to include the query-rewrite step).

`eval_retrieval.py` makes no API calls when the query-rewrite cache is present, but it still imports `ask.py`, so `GEMINI_API_KEY` must be set in `.env`.

After step 2, `data/` should contain exactly: `OSHA3151.pdf`, `OSHA3120.pdf`, `OSHA3146.pdf`, `OSHA3080.pdf`, `OSHA3636.pdf`, `OSHA3493QUICKCARDSAFETYDATASHEET.pdf`.

## Project structure

| File | Purpose |
|---|---|
| `chunk_docs.py` | Reads PDFs, drops junk and front-matter pages, splits text into chunks |
| `embed_docs.py` | Embeds the chunks and stores them in ChromaDB |
| `ask.py` | Retrieval, query rewriting, prompt and answer generation |
| `app.py` | Streamlit interface |
| `eval_retrieval.py` | Retrieval evaluation with exact-phrase checks |
| `config.py` | Model names and the embedding query prefix |
| `expansion_cache.json` | Saved query rewrites, so evals and repeat questions cost no API calls |
| `.streamlit/config.toml` | Dark theme and toolbar settings for the Streamlit app |
| `assets/favicon.png` | Browser tab icon |
| `docs/screenshot.png` | Screenshot used in this README |
| `find_text.py`, `check_phrases.py`, `diagnose*.py` | Debugging helpers used while building the eval |
| `.env.example` | Template for the API key file (copy to `.env`) |
| `requirements.txt` | Pinned dependencies |
| `.gitignore` | Keeps secrets, the venv, the index and the PDFs out of Git |
| `LICENSE` | MIT license |
| `assets/create_favicon.py` | Script that generated the favicon |

## Source documents

All are U.S. Department of Labor / OSHA publications. Confirm each file's public-domain notice before redistributing it; this repo does not include the PDFs.

| Document | Link |
|---|---|
| Personal Protective Equipment (OSHA 3151) | https://www.osha.gov/sites/default/files/publications/OSHA3151.pdf |
| Control of Hazardous Energy: Lockout/Tagout (OSHA 3120) | https://www.osha.gov/sites/default/files/publications/OSHA3120.pdf |
| Fall Protection in Construction (OSHA 3146) | https://www.osha.gov/sites/default/files/publications/OSHA3146.pdf |
| Hand and Power Tools (OSHA 3080) | https://www.osha.gov/sites/default/files/publications/OSHA3080.pdf |
| Hazard Communication: Labels and Pictograms (OSHA 3636) | https://www.osha.gov/sites/default/files/publications/OSHA3636.pdf |
| Hazard Communication: Safety Data Sheets (OSHA 3493) | https://www.osha.gov/sites/default/files/publications/OSHA3493QUICKCARDSAFETYDATASHEET.pdf |

## What I would improve next

- Sentence-aware chunking, so chunks don't start or end mid-word, measured against the current eval.
- Keyword + vector (hybrid) search, to reach pages like the ladder pointer.
- A larger evaluation set with questions written by someone who hasn't read the documents.
- An automatic check that flags "must/required" in an answer when the cited page says "should".
- A public demo with saved example answers and a per-visitor question limit.