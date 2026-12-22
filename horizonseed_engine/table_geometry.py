"""Conservative alignment of layout rows to Poppler word boxes.

Boxes describe text in PDF points, with origin at the top left. They do not
establish table borders, merged cells or reading order.
"""
import re
import unicodedata


def _norm(s):
    return unicodedata.normalize("NFKC", s).strip().casefold()


def _center(word, axis):
    b = word["bbox"]
    return (b[axis] + b[axis + 2]) / 2


def _bounds(words):
    if not words:
        return None
    return [min(w["bbox"][0] for w in words), min(w["bbox"][1] for w in words),
            max(w["bbox"][2] for w in words), max(w["bbox"][3] for w in words)]


def align_row(words, label, values, years, roles):
    if not words:
        return None
    bands = []
    for word in sorted(words, key=lambda w: (_center(w, 1), _center(w, 0))):
        if not bands or abs(_center(word, 1) - _center(bands[-1][0], 1)) > 3:
            bands.append([])
        bands[-1].append(word)
    wanted = [_norm(v) for v in values]
    label_tokens = set(re.findall(r"\w{3,}", _norm(label)))
    matches = []
    for band in bands:
        band.sort(key=lambda w: _center(w, 0))
        indices, cursor = [], 0
        for token in wanted:
            found = next((i for i in range(cursor, len(band)) if _norm(band[i]["text"]) == token), None)
            if found is None:
                break
            indices.append(found)
            cursor = found + 1
        if len(indices) != len(wanted):
            continue
        words_here = set(re.findall(r"\w{3,}", _norm(" ".join(w["text"] for w in band[:indices[0]]))))
        score = len(label_tokens & words_here)
        if score:
            matches.append((score, band, indices))
    if not matches:
        return None
    best = max(m[0] for m in matches)
    winners = [m for m in matches if m[0] == best]
    if len(winners) != 1:
        return None
    _, band, indices = winners[0]
    cells = []
    for idx, year, role in zip(indices, years, roles):
        cell = band[idx]
        x, y = _center(cell, 0), _center(cell, 1)
        role_words = [w for w in words if _norm(w["text"]) == role and _center(w, 1) < y
                      and abs(_center(w, 0) - x) < 35]
        candidates = []
        for rw in role_words:
            for yw in words:
                if (_norm(yw["text"]) == str(year) and 0 <= _center(rw, 1) - _center(yw, 1) < 20
                        and abs(_center(yw, 0) - x) < 35):
                    candidates.append((y - _center(rw, 1), rw, yw))
        candidates.sort(key=lambda c: c[0])
        if not candidates or (len(candidates) > 1 and abs(candidates[0][0] - candidates[1][0]) < 1):
            return None
        _, rw, yw = candidates[0]
        cells.append({"cell_word_bbox": _bounds([cell]), "year_word_bbox": _bounds([yw]),
                      "role_word_bbox": _bounds([rw]), "row_text_bbox": _bounds(band)})
    return cells
