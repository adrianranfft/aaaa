"""Tabs of the SSSS review and the meteor confirmation (pure logic, no Tk).

Tab order: "Kandidaten" (class meteor, selected, unconfirmed), "Bestätigt", "Abgelehnt" (class meteor, deselected,
unconfirmed), the other classes, "Angewählt", "Alle". M moves a candidate to "Bestätigt", U to "Abgelehnt".
A confirmed trail carries extra["confirmed"] = True (stored in the project and the CSV).
Review decisions that survive a re-classification (change ssss-strictness-levels): extra["rejected"] (deselected
by the user), extra["picked"] (selected by hand outside the class meteor), extra["manual_cls"] (class set by hand).
"""

from __future__ import annotations

CONF, REJ, SEL, ALL = "_conf", "_rej", "_sel", "_all"


def is_confirmed(t):
    return bool(t.extra.get("confirmed"))


def is_rejected(t):
    """Rejected by the user: the flag, or (older projects) a deselected, unconfirmed meteor-class trail."""
    if is_confirmed(t):
        return False
    return bool(t.extra.get("rejected")) or (t.cls == "meteor" and not t.selected)


def set_selected(t, on):
    """A selection change by the user (bulk selections): keeps the decision flags consistent."""
    x = t.extra
    if on:
        x.pop("rejected", None)
        if t.cls != "meteor" and not is_confirmed(t):
            x["picked"] = True
    else:
        if t.selected or t.cls == "meteor":
            x["rejected"] = True
        x.pop("picked", None)
    t.selected = bool(on)


def review_tabs(classes, cls_txt):
    """-> list of (key, title, predicate). Classes without a text keep their name as title."""
    tabs = [("meteor", "Kandidaten", lambda t: t.cls == "meteor" and t.selected and not is_confirmed(t)),
            (CONF, "Bestätigt", is_confirmed),
            (REJ, "Abgelehnt", is_rejected)]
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
    t.extra.pop("rejected", None)
    t.extra.pop("picked", None)
    return True


def unmark(t):
    """Key U (unmarked): not in the master and not confirmed; the class stays. Stored as a rejection."""
    t.selected = False
    unconfirm(t)
    t.extra["rejected"] = True
    t.extra.pop("picked", None)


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


CLEAR_FILTER = (None, 0.25, 0.5, 0.75)     # review filter "mindestens N % klarer Himmel" (change ssss-clear-sky)


def clear_ok(t, minimum):
    """True if the trail's frame has at least `minimum` clear sky; trails without a measured share always pass."""
    c = (t.extra or {}).get("clear")
    return minimum is None or c is None or c >= minimum


def clear_text(t):
    """Clear-sky share for the list column: "85 %" or "–"."""
    c = (t.extra or {}).get("clear")
    return "–" if c is None else f"{c * 100:.0f} %"
