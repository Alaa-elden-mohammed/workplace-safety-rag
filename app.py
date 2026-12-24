import html
import os
import re
import streamlit as st
from dotenv import load_dotenv

st.set_page_config(
    page_title="Workplace Safety Assistant",
    page_icon="assets/favicon.png",
    layout="wide",
    initial_sidebar_state="expanded",
)
load_dotenv()

if not os.environ.get("GEMINI_API_KEY"):
    st.error("This app isn't configured yet. Add GEMINI_API_KEY to the .env file and restart.")
    st.stop()

from ask import retrieve, retrieve_expanded, stream_answer  # imported after the key check

GITHUB_URL = "https://github.com/Alaa-elden-mohammed/workplace-safety-rag"
OFF_TOPIC_DISTANCE = None  # e.g. 1.0 skips the AI call when nothing in the documents looks related
BOT = None

DOCS = {
    "OSHA3151.pdf": {"icon": "▤", "number": "OSHA 3151", "name": "PPE Guide", "short": "PPE", "title": "Personal Protective Equipment"},
    "OSHA3120.pdf": {"icon": "▣", "number": "OSHA 3120", "name": "Lockout/Tagout", "short": "Lockout/Tagout", "title": "Lockout/Tagout"},
    "OSHA3146.pdf": {"icon": "↥", "number": "OSHA 3146", "name": "Fall Protection", "short": "Fall Protection", "title": "Fall Protection in Construction"},
    "OSHA3080.pdf": {"icon": "⌁", "number": "OSHA 3080", "name": "Power Tools", "short": "Power Tools", "title": "Hand and Power Tools"},
    "OSHA3636.pdf": {"icon": "▧", "number": "OSHA 3636", "name": "HazCom Labels", "short": "HazCom Labels", "title": "Hazard Communication: Labels"},
    "OSHA3493QUICKCARDSAFETYDATASHEET.pdf": {"icon": "≡", "number": "OSHA 3493", "name": "Data Sheets", "short": "SDS", "title": "Safety Data Sheets"},
}

PDF_URLS = {
    "OSHA3151.pdf": "https://www.osha.gov/sites/default/files/publications/OSHA3151.pdf",
    "OSHA3120.pdf": "https://www.osha.gov/sites/default/files/publications/OSHA3120.pdf",
    "OSHA3146.pdf": "https://www.osha.gov/sites/default/files/publications/OSHA3146.pdf",
    "OSHA3080.pdf": "https://www.osha.gov/sites/default/files/publications/OSHA3080.pdf",
    "OSHA3636.pdf": "https://www.osha.gov/sites/default/files/publications/OSHA3636.pdf",
    "OSHA3493QUICKCARDSAFETYDATASHEET.pdf": "https://www.osha.gov/sites/default/files/publications/OSHA3493QUICKCARDSAFETYDATASHEET.pdf",
}


def pdf_link(src, page):
    """Official OSHA PDF opened at the page the answer used. Built only from our own constants."""
    base = PDF_URLS.get(src)
    try:
        return f"{base}#page={int(page)}" if base else None
    except (TypeError, ValueError):
        return None
        

SUGGESTIONS = [
    "What are the steps of lockout/tagout?",
    "What PPE do I need for welding?",
    "What type of gloves protect against acids?",
    "How many signal words are used on a chemical label?",
]

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Manrope:wght@500;600;700;800&display=swap');

:root {
  --bg: #111315;
  --panel: #191c1f;
  --panel-raised: #202428;
  --panel-hover: #272c31;
  --line: rgba(255,255,255,.105);
  --line-strong: rgba(255,255,255,.18);
  --text: #f0f1f2;
  --muted: #a0a6ac;
  --subtle: #737b83;
  --accent: #f28a24;
  --accent-soft: rgba(242,138,36,.12);
  --accent-line: rgba(242,138,36,.42);
  --radius: 8px;
}

.stApp { background: var(--bg); color: var(--text); }
[data-testid="stMain"], [data-testid="stAppViewContainer"],
[data-testid="stMainBlockContainer"], .main {
  border: 0 !important; outline: 0 !important; box-shadow: none !important;
}
.stMarkdown, .stMarkdown *, .stCaption, h1, h2, h3, button,
[data-testid="stChatInput"] textarea {
  font-family: 'DM Sans', system-ui, -apple-system, 'Segoe UI', sans-serif;
}
h1, h2, h3, .brand-name, .title { font-family: 'Manrope', 'DM Sans', sans-serif; }
.block-container { max-width: 1180px; padding: 2.2rem 2.6rem 8rem; }
[data-testid="stHeader"] { background: transparent; }
[data-testid="stDecoration"], footer { display: none; visibility: hidden; }
a { color: var(--accent); }

/* Keep Streamlit's navigation controls available. */
[data-testid="stAppDeployButton"], [data-testid="stMainMenu"], .stDeployButton, #MainMenu {
  display: none !important;
}
[data-testid="stExpandSidebarButton"], [data-testid="stSidebarCollapsedControl"],
[data-testid="collapsedControl"] {
  display: flex !important; visibility: visible !important; opacity: 1 !important;
}
[data-testid="stExpandSidebarButton"] button, [data-testid="collapsedControl"] button {
  color: var(--accent) !important;
}

/* Sidebar */
[data-testid="stSidebar"] {
  background: #171a1d; border-right: 1px solid var(--line);
}
@media (min-width: 992px) {
  [data-testid="stSidebar"][aria-expanded="false"] {
    transform: none !important; margin-left: 0 !important; visibility: visible !important;
    min-width: 20rem !important; width: 20rem !important;
  }
  [data-testid="stSidebarCollapseButton"], [data-testid="stExpandSidebarButton"] { display: none !important; }
}
.brand { display: flex; align-items: center; gap: .9rem; margin: .45rem 0 1.8rem; }
.brand-mark {
  width: 42px; height: 42px; flex: none; position: relative; overflow: hidden;
  border: 1px solid var(--accent-line); background: #202326; border-radius: 7px;
}
.brand-mark:before, .brand-mark:after {
  content: ''; position: absolute; display: block; background: var(--accent);
  transform: skew(-28deg); width: 7px; height: 29px; top: 6px;
}
.brand-mark:before { left: 13px; }
.brand-mark:after { left: 23px; opacity: .72; }
.brand-name { font-weight: 800; font-size: 1.05rem; letter-spacing: -.035em; }
.brand-sub { font-size: .73rem; color: var(--muted); margin-top: .12rem; }
.section-label {
  font-size: .66rem; font-weight: 700; letter-spacing: .15em; text-transform: uppercase;
  color: var(--subtle); margin: 1.5rem 0 .65rem;
}
.doc {
  display: flex; align-items: center; gap: .75rem; padding: .58rem .55rem;
  border: 1px solid transparent; border-radius: 6px; transition: background .16s ease, border-color .16s ease;
}
.doc:hover { background: var(--panel-hover); border-color: var(--line); }
a.doc { text-decoration: none; cursor: pointer; }
a.doc:hover .doc-name { color: #ffffff; }
a.doc:hover .doc-num { color: var(--accent); }
.doc-ico {
  width: 25px; height: 25px; flex: none; display: flex; align-items: center; justify-content: center;
  color: var(--accent); font-size: 1rem; border: 1px solid var(--line); border-radius: 5px;
  background: #121517;
}
.doc-name { flex: 1; font-size: .83rem; font-weight: 600; line-height: 1.2; color: #e4e6e8; }
.doc-num { font-size: .67rem; color: var(--subtle); white-space: nowrap; }
.side-note { font-size: .72rem; color: var(--subtle); line-height: 1.55; margin-top: .9rem; }

/* Buttons */
.stButton > button {
  background: var(--panel); color: var(--text); border: 1px solid var(--line);
  border-radius: 6px; transition: background .16s ease, border-color .16s ease, transform .16s ease;
}
.stButton > button:hover { border-color: var(--accent-line); background: var(--panel-hover); color: white; }
[data-testid="stSidebar"] .stButton > button[kind="primary"],
[data-testid="stSidebar"] .stButton > button[data-testid="stBaseButton-primary"] {
  background: var(--accent); color: #17130e; border: 1px solid var(--accent); font-weight: 700; width: 100%;
}
[data-testid="stSidebar"] .stButton > button[kind="primary"]:hover,
[data-testid="stSidebar"] .stButton > button[data-testid="stBaseButton-primary"]:hover {
  background: #ff9b3c; border-color: #ff9b3c; color: #17130e;
}
.block-container .stButton, .block-container [data-testid="stButton"] { width: 100%; }
.block-container .stButton > button {
  width: 100%; min-height: 76px; height: auto; padding: .95rem 1.05rem;
  white-space: normal; justify-content: flex-start; text-align: left;
  border-radius: 6px; background: #191d20; border-color: var(--line);
}
.block-container .stButton > button:before {
  content: ''; width: 3px; height: 24px; background: var(--accent); opacity: .9;
  margin-right: .85rem; flex: none;
}
.block-container .stButton > button:hover { transform: translateY(-1px); box-shadow: 0 7px 18px rgba(0,0,0,.22); }
.stButton > button p { text-align: left; font-size: .88rem; line-height: 1.45; }
[data-testid="stHorizontalBlock"] { gap: 1rem; }

/* Compact conversation header */
.topbar {
  display: flex; align-items: center; gap: .8rem; padding-bottom: 1rem; margin-bottom: 1.1rem;
  border-bottom: 1px solid var(--line);
}
.topbar-title { font-weight: 700; font-size: .9rem; letter-spacing: -.01em; }
.topbar-pill {
  font-size: .68rem; color: var(--muted); border: 1px solid var(--line-strong);
  background: var(--panel); padding: .22rem .58rem; border-radius: 4px;
}

/* Welcome screen */
.hero { padding: .8rem 0 .65rem; animation: rise .32s ease both; }
.eyebrow {
  display: inline-flex; align-items: center; gap: .55rem; padding: .32rem .65rem;
  border: 1px solid var(--line); background: #191d20; border-radius: 4px;
  font-size: .7rem; color: var(--muted); letter-spacing: .025em;
}
.eyebrow .dot { width: 7px; height: 7px; background: var(--accent); display: inline-block; }
.title {
  font-size: clamp(2.25rem, 4vw, 3.35rem); font-weight: 800; letter-spacing: -.055em;
  line-height: 1.08; margin: 1.15rem 0 .8rem; color: #f4f4f3;
}
.title span { color: var(--accent); }
.lead { color: #aeb4b9; font-size: 1rem; line-height: 1.7; max-width: 720px; }
.label {
  font-size: .66rem; font-weight: 700; letter-spacing: .16em; text-transform: uppercase;
  color: var(--subtle); margin: 1.8rem 0 .8rem;
}
.facts { display: grid; grid-template-columns: repeat(3, 1fr); gap: .8rem; margin-top: 1.45rem; }
.fact { padding: .9rem 1rem; border: 1px solid var(--line); border-radius: 6px; background: #171a1d; }
.fact b { display: block; font-size: .88rem; color: var(--accent); margin-bottom: .2rem; }
.fact span { font-size: .75rem; color: var(--muted); }
@keyframes rise { from { opacity: 0; transform: translateY(6px); } to { opacity: 1; transform: none; } }

/* Chat messages */
[data-testid="stChatMessage"] { background: transparent; padding: .8rem .35rem; gap: .85rem; border-radius: 6px; }
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]),
[data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]) {
  background: rgba(242,138,36,.075); border: 1px solid rgba(242,138,36,.22);
  width: fit-content; max-width: 84%; margin-left: auto; padding: .7rem 1rem;
  border-radius: 7px 7px 2px 7px;
}
[data-testid="stChatMessageAvatarUser"], [data-testid="chatAvatarIcon-user"] { display: none; }
[data-testid="stChatMessage"] p, [data-testid="stChatMessage"] li { line-height: 1.72; font-size: .95rem; }
[data-testid="stChatMessage"] ol, [data-testid="stChatMessage"] ul { padding-left: 1.35rem; }
[data-testid="stChatMessage"] li { margin-bottom: .28rem; }

/* Citation markers and source cards */
sup.cite {
  display: inline-flex; align-items: center; justify-content: center; min-width: 1.1rem; height: 1.1rem;
  padding: 0 .25rem; margin: 0 .08rem; border-radius: 3px; background: var(--accent-soft);
  color: var(--accent); border: 1px solid var(--accent-line); font-size: .66rem;
  font-weight: 700; vertical-align: .22em; line-height: 1;
}
.chips { display: flex; flex-wrap: wrap; gap: .45rem; margin: .7rem 0 .5rem; }
.chip {
  display: inline-flex; align-items: center; gap: .4rem; padding: .32rem .6rem;
  border: 1px solid var(--line-strong); background: #191d20; border-radius: 4px;
  font-size: .75rem; color: var(--muted); transition: border-color .16s ease;
}
.chip:hover { border-color: var(--accent-line); }
.chip b { color: var(--accent); font-weight: 700; }
.chip .sep { opacity: .45; }
.src { padding: .85rem .95rem; border: 1px solid var(--line); border-radius: 6px; background: #1b1f22; margin: .55rem 0; }
.src-top { display: flex; align-items: center; gap: .6rem; flex-wrap: wrap; }
.num {
  width: 22px; height: 22px; display: inline-flex; align-items: center; justify-content: center;
  font-size: .7rem; font-weight: 700; background: var(--accent-soft); color: var(--accent);
  border: 1px solid var(--accent-line); border-radius: 4px;
}
.src-name { font-weight: 600; font-size: .85rem; }
.page { margin-left: auto; padding: .18rem .5rem; border-radius: 3px; font-size: .7rem; background: var(--accent-soft); color: var(--accent); }
a.chip { text-decoration: none; cursor: pointer; }
a.chip:hover { color: var(--text); background: var(--panel-hover); }
a.page { text-decoration: none; cursor: pointer; }
a.page:hover { filter: brightness(1.2); }
.snip { color: var(--muted); font-size: .82rem; line-height: 1.6; margin-top: .55rem; }

/* Input and utility components */
[data-testid="stBottom"] > div, [data-testid="stBottomBlockContainer"] { background: var(--bg); }
[data-testid="stChatInput"] {
  background: #1a1e21 !important; border: 1px solid var(--line-strong) !important;
  border-radius: 7px; transition: border-color .16s ease, box-shadow .16s ease;
}
[data-testid="stChatInput"] > div { background: transparent !important; border: none !important; }
[data-testid="stChatInput"]:focus-within { border-color: var(--accent) !important; box-shadow: 0 0 0 2px var(--accent-soft); }
[data-testid="stChatInput"] textarea { background: transparent !important; color: var(--text) !important; caret-color: var(--accent); }
[data-testid="stExpander"], [data-testid="stStatus"] { background: #191d20; border: 1px solid var(--line); border-radius: 6px; }
[data-testid="stExpander"] summary { font-size: .86rem; color: var(--muted); }
[data-testid="stExpander"] summary:hover { color: var(--text); }
.stCaption, [data-testid="stCaptionContainer"] { color: var(--subtle); }

@media (prefers-reduced-motion: reduce) { * { animation: none !important; transition: none !important; } }
@media (max-width: 760px) {
  .block-container { padding: 1.4rem 1rem 7rem; }
  .facts { grid-template-columns: 1fr; }
  .title { font-size: 2.15rem; }
}
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)

st.session_state.setdefault("messages", [])

CITE_RE = re.compile(r"\[(\d+)\]")


# ---------------- helpers ----------------
def esc(value):
    return html.escape(str(value), quote=True)


def doc_short(src):
    return DOCS.get(src, {}).get("short", src)


def doc_icon(src):
    return DOCS.get(src, {}).get("icon", "📄")


def doc_full(src):
    d = DOCS.get(src)
    return f"{d['title']} ({d['number']})" if d else src


def citation_groups(text, sources):
    """Number sources by (document, page) in order of first citation, so repeated pages share one badge."""
    n = len(sources)
    chunk_to_group, groups, index = {}, [], {}
    for m in CITE_RE.finditer(text):
        i = int(m.group(1))
        if not (1 <= i <= n) or i in chunk_to_group:
            continue
        src, page, snippet = sources[i - 1]
        key = (src, page)
        if key not in index:
            index[key] = len(groups) + 1
            groups.append({"src": src, "page": page, "snippet": snippet})
        chunk_to_group[i] = index[key]
    return chunk_to_group, groups


def format_answer(text, sources):
    """Escape the model's text, then turn runs of [n] citations into one small badge per source."""
    chunk_to_group, _ = citation_groups(text, sources)
    safe = html.escape(text, quote=False)

    def repl(m):
        seen = []
        for x in CITE_RE.findall(m.group(0)):
            g = chunk_to_group.get(int(x))
            if g and g not in seen:
                seen.append(g)
        if not seen:
            return m.group(0)
        return "".join(f'<sup class="cite">{g}</sup>' for g in seen)

    return re.sub(r"\[\d+\](?:\s*\[\d+\])*", repl, safe)


def render_sources(text, sources):
    _, groups = citation_groups(text, sources)
    if not groups:
        return  # a refusal like "I can't find that" cites nothing, so show nothing

    chips = ""
    for n, g in enumerate(groups, start=1):
        inner = (
            f'<b>{n}</b>{doc_icon(g["src"])} {esc(doc_short(g["src"]))}'
            f'<span class="sep">·</span>p.{esc(g["page"])}'
        )
        link = pdf_link(g["src"], g["page"])
        if link:
            chips += (
                f'<a class="chip" href="{esc(link)}" target="_blank" rel="noopener noreferrer" '
                f'title="Open the official PDF at page {esc(g["page"])}">{inner}</a>'
            )
        else:
            chips += f'<span class="chip">{inner}</span>'
    st.markdown(f'<div class="chips">{chips}</div>', unsafe_allow_html=True)

    label = "source" if len(groups) == 1 else "sources"
    with st.expander(f"View excerpts ({len(groups)} {label})"):
        cards = ""
        for n, g in enumerate(groups, start=1):
            link = pdf_link(g["src"], g["page"])
            page_text = f'PDF page {esc(g["page"])}'
            if link:
                page_html = (
                    f'<a class="page" href="{esc(link)}" target="_blank" rel="noopener noreferrer">'
                    f"{page_text} ↗</a>"
                )
            else:
                page_html = f'<span class="page">{page_text}</span>'
            cards += (
                '<div class="src">'
                f'<div class="src-top"><span class="num">{n}</span>'
                f'<span class="src-name">{esc(doc_full(g["src"]))}</span>{page_html}</div>'
                f'<div class="snip">{esc(g["snippet"])}…</div></div>'
            )
        st.markdown(cards, unsafe_allow_html=True)
        st.caption(
            "Click a source to open the official OSHA PDF at that page. "
            "Page numbers are PDF pages, which can differ from the printed page numbers."
        )


def friendly_error(e):
    s = str(e)
    if "429" in s or "RESOURCE_EXHAUSTED" in s:
        return "Today's free AI quota has been used up. Please try again later."
    if "503" in s or "UNAVAILABLE" in s:
        return "Google's AI service is busy right now. Please try again in a minute."
    return "Something went wrong. Please try again."


# ---------------- sidebar ----------------
with st.sidebar:
    st.markdown(
        '<div class="brand"><div class="brand-mark" aria-hidden="true"></div><div>'
        '<div class="brand-name">Safety Assistant</div>'
        '<div class="brand-sub">OSHA knowledge assistant</div></div></div>',
        unsafe_allow_html=True,
    )
    if st.button("＋  New chat", type="primary"):
        st.session_state.messages = []
        st.rerun()

    docs_html = "".join(
        f'<a class="doc" href="{esc(PDF_URLS[src])}" target="_blank" rel="noopener noreferrer" '
        f'title="Open the official PDF">'
        f'<div class="doc-ico">{d["icon"]}</div>'
        f'<div class="doc-name">{esc(d["name"])}</div>'
        f'<div class="doc-num">{esc(d["number"])}</div></a>'
        for src, d in DOCS.items()
        if src in PDF_URLS
    )
    st.markdown(f'<div class="section-label">Knowledge base</div>{docs_html}', unsafe_allow_html=True)
    st.markdown(
        '<div class="side-note">Click a document to open the official OSHA PDF. '
        'Documents date from 2002 to 2023. Answers are not legal advice.</div>',
        unsafe_allow_html=True,
    )

    st.markdown('<div class="section-label">Settings</div>', unsafe_allow_html=True)
    with st.expander("Advanced settings"):
        use_expansion = st.toggle(
            "Smart search",
            value=True,
            help="Rewrites broad questions into several searches. Finds more, but uses one extra AI call.",
        )
        n_sources = st.slider("Excerpts sent to the AI", 5, 18, 18)

    footer = "Built with Streamlit, ChromaDB and Gemini."
    if GITHUB_URL:
        footer += f' <a href="{esc(GITHUB_URL)}" target="_blank">Source code</a>'
    st.markdown(f'<div class="side-note">{footer}</div>', unsafe_allow_html=True)


# ---------------- input ----------------
prompt = st.chat_input("Ask about PPE, lockout/tagout, fall protection...")
pending = st.session_state.pop("pending", None)  # set when a suggestion card was clicked
prompt = prompt or pending

# ---------------- top bar + history ----------------
if st.session_state.messages or prompt:
    st.markdown(
        '<div class="topbar"><span class="topbar-title">Workplace Safety Assistant</span>'
        '<span class="topbar-pill">6 OSHA publications</span></div>',
        unsafe_allow_html=True,
    )

for m in st.session_state.messages:
    with st.chat_message(m["role"]):
        if m.get("sources"):
            st.markdown(format_answer(m["content"], m["sources"]), unsafe_allow_html=True)
            render_sources(m["content"], m["sources"])
        else:
            st.markdown(m["content"])

# ---------------- welcome screen ----------------
if not st.session_state.messages and not prompt:
    st.markdown(
        '<div class="hero">'
        '<div class="eyebrow"><span class="dot"></span>Grounded in 6 OSHA publications</div>'
        '<div class="title">Workplace Safety <span>Assistant</span></div>'
        '<div class="lead">Ask about PPE, lockout/tagout, fall protection, hand and power tools, '
        'and chemical labels. Every answer cites the pages it used, and says so when it can\'t find one.</div>'
        "</div>",
        unsafe_allow_html=True,
    )
    st.markdown('<div class="label">Try asking</div>', unsafe_allow_html=True)
    cols = st.columns(2)
    for i, question in enumerate(SUGGESTIONS):
        if cols[i % 2].button(question, key=f"suggestion_{i}"):
            st.session_state.pending = question
            st.rerun()
    st.markdown(
        '<div class="facts">'
        '<div class="fact"><b>6 sources</b><span>Public OSHA publications</span></div>'
        '<div class="fact"><b>Cited answers</b><span>Document and page for each claim</span></div>'
        '<div class="fact"><b>Honest refusals</b><span>Says when the documents don\'t cover it</span></div>'
        "</div>",
        unsafe_allow_html=True,
    )

# ---------------- new question ----------------
if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        try:
            with st.status("Searching the documents...", expanded=False) as status:
                if use_expansion:
                    hits = retrieve_expanded(prompt, max_total=n_sources)
                else:
                    hits = retrieve(prompt, k=n_sources)
                no_results = not hits
                off_topic = no_results or (
                    OFF_TOPIC_DISTANCE is not None and hits[0][2] > OFF_TOPIC_DISTANCE
                )
                if no_results:
                    status.update(label="No relevant excerpts were found", state="complete")
                elif off_topic:
                    status.update(label="Nothing in the documents looks related to that", state="complete")
                else:
                    n_docs = len({meta["source"] for doc, meta, dist in hits})
                    doc_word = "document" if n_docs == 1 else "documents"
                    status.update(label=f"Found {len(hits)} excerpts across {n_docs} {doc_word}", state="complete")

            if off_topic:
                text = "I can't find that in the provided documents."
                st.markdown(text)
                st.session_state.messages.append({"role": "assistant", "content": text})
            else:
                sources = [(meta["source"], meta["page"], " ".join(doc.split())[:300]) for doc, meta, dist in hits]
                holder = st.empty()
                with holder.container():
                    text = st.write_stream(stream_answer(prompt, hits))
                # swap the streamed text for the version with citation badges
                holder.markdown(format_answer(text, sources), unsafe_allow_html=True)
                render_sources(text, sources)
                st.session_state.messages.append({"role": "assistant", "content": text, "sources": sources})
        except Exception as e:
            print(e)  # the full error goes to the terminal only
            msg = friendly_error(e)
            st.markdown(msg)
            st.session_state.messages.append({"role": "assistant", "content": msg})

st.caption("AI-generated from OSHA publications. Check the cited pages before relying on an answer. Not legal advice.")