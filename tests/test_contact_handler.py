"""Contact form: the hidden spam trap must not catch people whose browser autofills."""
import json
import os

os.environ.setdefault("FROM_EMAIL", "noreply@example.com")
os.environ.setdefault("TO_EMAIL", "owner@example.com")

import contact_handler  # noqa: E402

from test_site_html import INDEX, parse  # noqa: E402


class FakeSES:
    def __init__(self):
        self.sent = []

    def send_email(self, **kw):
        self.sent.append(kw)


def post(monkeypatch, **fields):
    ses = FakeSES()
    monkeypatch.setattr(contact_handler, "ses", ses)
    body = {"name": "Ann", "email": "ann@example.com", "message": "hi", **fields}
    resp = contact_handler.handler({"body": json.dumps(body)}, None)
    return resp, ses


def test_plain_message_is_sent(monkeypatch):
    resp, ses = post(monkeypatch)
    assert resp["statusCode"] == 200 and len(ses.sent) == 1


def test_autofilled_phone_or_website_no_longer_drops_the_message(monkeypatch):
    # old trap names: a browser fills these for real people
    resp, ses = post(monkeypatch, phone="+1 555 0100", website="https://ann.dev")
    assert len(ses.sent) == 1


def test_filled_trap_field_is_dropped_and_logged(monkeypatch, capsys):
    resp, ses = post(monkeypatch, hp_field_a="spam")
    assert resp["statusCode"] == 200 and ses.sent == []
    assert "hp_field_a" in capsys.readouterr().out


def test_trap_fields_give_autofill_nothing_to_match():
    tags = parse(INDEX).tags
    traps = [a for t, a in tags if t == "input" and (a.get("name") or "").startswith("hp_")]
    assert {a["name"] for a in traps} == {"hp_field_a", "hp_field_b"}
    for a in traps:
        assert a.get("autocomplete") == "new-password"
    assert 'id="hp-website"' not in INDEX and 'id="hp-phone"' not in INDEX
    assert ">Website</label>" not in INDEX and ">Phone</label>" not in INDEX


def test_visitor_text_is_escaped_in_the_html_email(monkeypatch):
    resp, ses = post(monkeypatch, name="<b>Ann</b>", message='<a href="x">click</a>\nline2')
    html = ses.sent[0]["Message"]["Body"]["Html"]["Data"]
    assert "<b>Ann</b>" not in html and "&lt;b&gt;Ann&lt;/b&gt;" in html
    assert '<a href="x">' not in html and "line2" in html and "<br>" in html


def test_newlines_in_name_do_not_reach_the_subject(monkeypatch):
    resp, ses = post(monkeypatch, name="Ann\r\nBcc: x@y.z")
    assert "\n" not in ses.sent[0]["Message"]["Subject"]["Data"]
