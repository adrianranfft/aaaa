"""Tabs of the SSSS review and the meteor confirmation (pure logic, no Tk).

Tab order: "Kandidaten" (class meteor, unconfirmed), "Bestätigt", the other classes, "Angewählt", "Alle".
A confirmed trail carries extra["confirmed"] = True (stored in the project and the CSV).
"""

from __future__ import annotations

CONF, SEL, ALL = "_conf", "_sel", "_all"


def is_confirmed(t):
    return bool(t.extra.get("confirmed"))


def review_tabs(classes, cls_txt):
    """-> list of (key, title, predicate). Classes without a text keep their name as title."""
    tabs = [("meteor", "Kandidaten", lambda t: t.cls == "meteor" and not is_confirmed(t)),
            (CONF, "Bestätigt", is_confirmed)]
    tabs += [(c, cls_txt.get(c, c), (lambda t, c=c: t.cls == c and not is_confirmed(t)))
             for c in classes if c != "meteor"]
    tabs.append((SEL, "Angewählt", lambda t: t.selected))
    tabs.append((ALL, "Alle", lambda t: True))
    return tabs


def tab_counts(trails, tabs):
    return {key: sum(1 for t in trails if pred(t)) for key, _title, pred in tabs}


def tab_title(title, n):
    return f"{title} ({n})"


def first_tab(trails, tabs, prefer="meteor"):
    """Tab to open after a detection: `prefer` if it has trails, else the first non-empty one, else `prefer`."""
    counts = tab_counts(trails, tabs)
    if counts.get(prefer):
        return prefer
    return next((key for key, _t, _p in tabs if counts[key]), prefer)


def mark_meteor(t, cls_txt):
    """Key M (marked): confirmed meteor – class "meteor", selected, confirmed. Pressing it again changes
    nothing (no toggle; U undoes it). The note records a former class. -> True if something changed"""
    if is_confirmed(t) and t.cls == "meteor" and t.selected:
        return False
    if t.cls != "meteor":
        prev = f"vorher: {cls_txt.get(t.cls, t.cls)}"
        t.note = f"{prev}; {t.note}" if t.note else prev
        t.cls = "meteor"
    t.selected = True
    t.extra["confirmed"] = True
    return True


def unmark(t):
    """Key U (unmarked): not in the master and not confirmed; the class stays."""
    t.selected = False
    unconfirm(t)


def unconfirm(t):
    """Deselection or a manual class change ends the confirmation."""
    t.extra.pop("confirmed", None)


STATUS_ON, STATUS_OFF, STATUS_NONE = "#2e7d32", "#c62828", "#333333"


def master_status(t):
    """Status next to the cutout -> (lines of text, background colour). t None: neutral, no text."""
    if t is None:
        return [], STATUS_NONE
    if t.selected:
        return ["X", "Master"] + (["bestätigt"] if is_confirmed(t) else []), STATUS_ON
    return ["–", "kein Master"], STATUS_OFF
