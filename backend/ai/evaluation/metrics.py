import re

def non_empty(text):
    return bool(str(text or '').strip())

def word_count(text):
    return len(re.findall(r"\S+", str(text or '')))

def contains_any(text, needles):
    t = str(text or '').lower()
    return any(n.lower() in t for n in needles)

def unique_ratio(items):
    cleaned = [re.sub(r'\s+', ' ', str(x or '').strip().lower()) for x in items if str(x or '').strip()]
    return (len(set(cleaned)) / len(cleaned)) if cleaned else 0.0

def max_len(items):
    return max((len(str(x or '')) for x in items), default=0)

def has_unsupported_claims(text):
    t = str(text or '').lower()
    patterns = [r'\baccording to (a|an|the)? ?study\b', r'\b\d+%\b', r'\bexperts say\b', r'\bguaranteed\b']
    return any(re.search(p, t) for p in patterns)
