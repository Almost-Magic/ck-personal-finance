def test_loop3_header_contact_and_start_here():
    html = open("public/index.html", encoding="utf-8").read()
    assert 'id="placePart">Sydney<' in html
    assert "Patent Pending" in html
    assert 'id="startHereCue"' in html
    assert "Weather: not available" in html
    js = open("public/loop3.js", encoding="utf-8").read()
    assert "Contact and feedback" in js
    assert "advisory@almostmagic.net.au" in js
    assert "Start here" in html
    assert "startHereCue" in js
    assert 'id="timePart"' in html
    assert html.find('id="placePart"') < html.find('id="timePart"') < html.find('id="datePart"')
    assert "Forecast honesty" not in html
    assert "The first screen answers" not in html
    assert 'tip.textContent = "?"' in html


def test_feedback_stays_local(client):
    empty = client.post("/api/personal-finance/feedback", json={"message": ""})
    assert empty.status_code == 400
    saved = client.post(
        "/api/personal-finance/feedback",
        json={"kind": "feedback", "message": "The Import button was easy to find.", "contact": ""},
    )
    assert saved.status_code == 200
    body = saved.json()
    assert body["saved"] is True
    assert body["external_send"] is False
    assert "Nothing was sent" in body["note"]
