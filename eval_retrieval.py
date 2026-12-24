import re
import time
from ask import retrieve, retrieve_expanded, _exp_cache, _key

# Set to True only when you have Gemini quota. Rewrites are cached on disk,
# so after one full run, later runs cost zero API calls.
RUN_EXPANDED = True


def norm(s):
    s = s.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    s = re.sub(r"-\s+", "-", s)  # "high- voltage" -> "high-voltage"
    return " ".join(s.split()).lower()


# (question, phrase or tuple of phrases that must ALL appear in what Gemini receives)
tests = [
    ("What are the steps of lockout/tagout?", "Verify the isolation and deenergization"),
    ("What type of gloves protect against acids?", "Butyl gloves"),
    ("How high before fall protection is required in construction?", "6 feet or greater"),
    ("What are the 16 sections of a safety data sheet?", "Section 16"),
    ("What are the hard hat classes?", "Class B"),
    ("How many signal words are used on a chemical label?", "only two words"),
    ("How often must lockout/tagout procedures be reviewed?", "at least once a year"),
    ("How high must a guardrail top rail be?", "42 inches"),
    ("What does a Class B hard hat protect against?", "high-voltage shock and burn protection"),
    ("If the noise around my machine hits 115 dB, how long can I stay there before I need hearing protection?", "anticipated exposure exceeds 15 minutes"),
    ("Can I keep wearing my conductive shoes after leaving an area with explosion risk from static electricity?", "shoes must be removed when"),
    ("How strong must a tagout device's attachment be?", "50 pounds"),
    ("What must the employer record on the lockout/tagout training certification?", "must contain each employee's name"),
    ("How fast must a supplier update a chemical label after learning of new hazards?", "revise the label within six months"),
    ("Does OSHA enforce all 16 sections of a safety data sheet?", "not be enforcing Sections 12 through"),
    ("How close to an unsupported edge can I fire a high-velocity powder-actuated tool into brick or concrete?", "3 inches (7.62 centimeters) from an unsupported edge"),
    ("What PPE do I need for welding?", ("Welding shields", "intense light associated with welding", "welding sparks")),
    ("Do I need fall protection on a 5-foot ladder?", "Stairways and Ladders"),
]


def missing_in(blob, phrase):
    phrases = [phrase] if isinstance(phrase, str) else phrase
    return [p for p in phrases if norm(p) not in blob]


def blob_of(hits):
    return norm(" ".join(doc for doc, meta, dist in hits))


def missing(question, phrase, k):
    return missing_in(blob_of(retrieve(question, k)), phrase)


_cache = {}

def missing_expanded(question, phrase):
    if question not in _cache:
        was_cached = _key(question) in _exp_cache  # rewrites saved on disk cost no API call
        _cache[question] = retrieve_expanded(question)
        if not was_cached:
            time.sleep(5)  # stay under the free-tier rate limit
    return missing_in(blob_of(_cache[question]), phrase)

KNOWN_GAPS = {"Do I need fall protection on a 5-foot ladder?"}  # documented limitation, see README


def mark(q, m):
    if not m:
        return "✅"
    return "⚠️ known gap" if q in KNOWN_GAPS else "❌"


if __name__ == "__main__":
    print("Normal search (no Gemini calls):")
    for k in (5, 10, 15):
        print(f"top-{k}: {sum(not missing(q, p, k) for q, p in tests)}/{len(tests)}")
    print()
    for q, p in tests:
        m = missing(q, p, 15)
        print(mark(q, m), q, "" if not m else f"   missing: {m}")

    if RUN_EXPANDED:
        print("\nExpanded search (what the chatbot uses):")
        results = [(q, missing_expanded(q, p)) for q, p in tests]
        print(f"expanded: {sum(not m for q, m in results)}/{len(tests)}\n")
        for q, m in results:
            print(mark(q, m), q, "" if not m else f"   missing: {m}")
    else:
        print("\n(Expanded search skipped: RUN_EXPANDED = False)")