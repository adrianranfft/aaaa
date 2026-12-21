"""Class tabs and meteor confirmation of the SSSS review (ssss.review_tabs)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from ssss import meteors as M  # noqa: E402
from ssss import review_tabs as R  # noqa: E402

TXT = {"meteor": "Meteor", "satellit": "Satellit", "flugzeug": "Flugzeug", "unsicher": "unsicher"}


def _t(cls, selected=False, note="", confirmed=False):
    return M.Trail(0, "", "", 0, 0, 10, 10, 15, 3, 1, 1, cls=cls, selected=selected, note=note,
                   extra={"confirmed": True} if confirmed else {})


def test_tabs_order_and_counts():
    tabs = R.review_tabs(M.CLASSES, TXT)
    assert [k for k, _t2, _p in tabs] == (["meteor", R.CONF, R.REJ] + [c for c in M.CLASSES if c != "meteor"]
                                          + [R.SEL, R.ALL])
    trails = [_t("meteor", True), _t("meteor", True, confirmed=True), _t("meteor", False), _t("satellit"),
              _t("flugzeug", True), _t("unsicher")]
    c = R.tab_counts(trails, tabs)
    assert c == {"meteor": 1, R.CONF: 1, R.REJ: 1, "satellit": 1, "flugzeug": 1, "unsicher": 1, "artefakt": 0,
                 R.SEL: 3, R.ALL: 6}
    assert R.tab_title("Satellit", 96) == "Satellit (96)"


def test_new_class_gets_a_tab():
    tabs = R.review_tabs(("meteor", "artefakt"), TXT)
    assert [(k, t) for k, t, _p in tabs][:4] == [("meteor", "Kandidaten"), (R.CONF, "Bestätigt"),
                                                 (R.REJ, "Abgelehnt"), ("artefakt", "artefakt")]
    assert R.tab_counts([_t("artefakt")], tabs)["artefakt"] == 1


def test_first_tab():
    tabs = R.review_tabs(M.CLASSES, TXT)
    assert R.first_tab([_t("satellit"), _t("meteor", True)], tabs) == "meteor"   # new meteor trails are selected
    assert R.first_tab([_t("flugzeug")], tabs) == "flugzeug"
    assert R.first_tab([], tabs) == "meteor"


def test_mark_rescued_meteor_no_toggle():
    tabs = R.review_tabs(M.CLASSES, TXT)
    t = _t("satellit", note="Nachbarbild")
    assert R.mark_meteor(t, TXT)
    assert (t.cls, t.selected, t.note, R.is_confirmed(t)) == ("meteor", True, "vorher: Satellit; Nachbarbild", True)
    assert R.tab_counts([t], tabs)[R.CONF] == 1 and R.tab_counts([t], tabs)["meteor"] == 0
    assert not R.mark_meteor(t, TXT)                            # second M: no toggle, nothing changes
    assert (t.cls, t.selected, R.is_confirmed(t), t.note) == ("meteor", True, True, "vorher: Satellit; Nachbarbild")


def test_mark_in_meteor_tab_and_unmark():
    tabs = R.review_tabs(M.CLASSES, TXT)
    m = _t("meteor", selected=False)
    assert R.mark_meteor(m, TXT)
    assert m.selected and m.note == "" and R.is_confirmed(m)
    R.unmark(m)
    assert (m.cls, m.selected, R.is_confirmed(m)) == ("meteor", False, False)
    c = R.tab_counts([m], tabs)
    assert (c["meteor"], c[R.REJ]) == (0, 1)                      # U: no longer a candidate, now rejected


def test_reject_and_mark_again():
    tabs = R.review_tabs(M.CLASSES, TXT)
    trails = [_t("meteor", True), _t("meteor", True)]
    R.unmark(trails[0])                                           # U in "Kandidaten"
    c = R.tab_counts(trails, tabs)
    assert (c["meteor"], c[R.REJ], c[R.CONF]) == (1, 1, 0)
    assert trails[0].cls == "meteor"                              # the class stays
    R.mark_meteor(trails[0], TXT)                                 # M in "Abgelehnt"
    c = R.tab_counts(trails, tabs)
    assert (c["meteor"], c[R.REJ], c[R.CONF]) == (1, 0, 1)


def test_csv_has_confirmation(tmp_path):
    p = tmp_path / "spuren.csv"
    M.save_csv(str(p), [_t("meteor", True, confirmed=True), _t("satellit")])
    rows = p.read_text(encoding="utf-8").splitlines()
    head = rows[0].split(";")
    k = head.index("bestaetigt")
    assert [r.split(";")[k] for r in rows[1:]] == ["True", "False"]
    assert rows[1].endswith(";" * (len(head) - k - 1))           # measures empty when missing


def test_master_status():
    assert R.master_status(None) == ([], R.STATUS_NONE)
    assert R.master_status(_t("meteor", True)) == (["X", "Master"], R.STATUS_ON)
    assert R.master_status(_t("meteor", True, confirmed=True)) == (["X", "Master", "bestätigt"], R.STATUS_ON)
    assert R.master_status(_t("satellit", False)) == (["–", "kein Master"], R.STATUS_OFF)
