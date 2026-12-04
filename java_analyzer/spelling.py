def distance(a, b):
    n, m = len(a), len(b)
    d = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        d[i][0] = i
    for j in range(m + 1):
        d[0][j] = j
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            cost = 0 if a[i - 1] == b[j - 1] else 1
            d[i][j] = min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + cost)
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                d[i][j] = min(d[i][j], d[i - 2][j - 2] + 1)
    return d[n][m]


def threshold(word):
    n = len(word)
    if n <= 4:
        return 1
    if n <= 8:
        return 2
    return 3


def suggest(word, candidates, limit=None):
    if not word:
        return None
    limit = threshold(word) if limit is None else limit
    low = word.lower()
    best, best_score = None, None
    for cand in candidates:
        if cand == word:
            return None
        lc = cand.lower()
        if abs(len(lc) - len(low)) > limit:
            continue
        score = 0.5 if lc == low else distance(low, lc)
        if score > limit:
            continue
        key = (score, abs(len(cand) - len(word)), cand)
        if best_score is None or key < best_score:
            best, best_score = cand, key
    return best
