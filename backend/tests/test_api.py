import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.games import GAMES
from app.main import app
from app.services.importer import parse_line
from app.services.prediction import build_ml_dataset
from app.services.validation import DrawValidationError, validate_draw


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:  # triggers lifespan -> create tables + seed
        yield c


# ---------------------------------------------------------------- validation / parsing
def test_validate_rejects_duplicates_and_range():
    mega, lotto = GAMES["mega645"], GAMES["lotto535"]
    with pytest.raises(DrawValidationError, match="Trùng"):
        validate_draw(mega, [1, 1, 2, 3, 4, 5], None)
    with pytest.raises(DrawValidationError, match="01-45"):
        validate_draw(mega, [1, 2, 3, 4, 5, 46], None)
    with pytest.raises(DrawValidationError, match="đặc biệt"):
        validate_draw(lotto, [1, 2, 3, 4, 5], 13)
    assert validate_draw(lotto, [9, 3, 1, 30, 22], 12)[0] == [1, 3, 9, 22, 30]


def test_parse_line_formats():
    mega, lotto = GAMES["mega645"], GAMES["lotto535"]
    r = parse_line(mega, "#1200 | 27/11/2026 | 45 02 13 07 33 21 | 15.250.000.000")
    assert r.draw_id == "01200" and r.numbers == [2, 7, 13, 21, 33, 45] and r.jackpot_value == 15_250_000_000
    r = parse_line(lotto, "2026-11-27,00999,1,5,9,22,35,7")
    assert r.draw_id == "00999" and r.special_num == 7


# ---------------------------------------------------------------- API
def test_seeded_and_listing(client):
    for g in ("mega645", "lotto535"):
        res = client.get(f"/api/{g}/results", params={"page_size": 10})
        assert res.status_code == 200
        body = res.json()
        assert body["total"] >= 50 and len(body["items"]) == 10
        assert body["items"][0]["draw_date"] >= body["items"][-1]["draw_date"]


def test_create_validation_and_duplicates(client):
    payload = {"draw_id": "99001", "draw_date": "2026-11-29", "numbers": [3, 8, 15, 22, 31], "special_num": 4}
    assert client.post("/api/lotto535/results", json=payload).status_code == 201
    assert client.post("/api/lotto535/results", json=payload).status_code == 409
    bad = {**payload, "draw_id": "99002", "numbers": [3, 3, 15, 22, 31]}
    assert client.post("/api/lotto535/results", json=bad).status_code == 422
    found = client.get("/api/lotto535/results", params={"search": "99001"}).json()
    assert found["total"] == 1 and found["items"][0]["special_num"] == 4


def test_bulk_text_import(client):
    text = "99010 2026-12-01 1 2 3 4 5 6 1000000\n99011 2026-12-02 1 2 3 4 5 99\n99010 2026-12-01 1 2 3 4 5 6"
    rep = client.post("/api/mega645/import/text", json={"text": text}).json()
    assert rep["inserted"] == 1 and rep["skipped"] == 1 and len(rep["errors"]) == 1


def test_file_import(client):
    csv = "draw_id,draw_date,num_1,num_2,num_3,num_4,num_5,special_num\n99050,2026-12-05,4,9,16,25,33,2\n"
    rep = client.post(
        "/api/lotto535/import/file", files={"file": ("x.csv", csv.encode(), "text/csv")}, data={"on_conflict": "skip"}
    ).json()
    assert rep["inserted"] == 1, rep


def test_analytics(client):
    a = client.get("/api/mega645/analytics", params={"window": 30}).json()
    assert a["window"] == 30
    assert len(a["frequency"]["items"]) == 45
    assert sum(i["count"] for i in a["frequency"]["items"]) == 30 * 6
    assert len(a["pairs"]["matrix"]) == 45
    assert sum(x["count"] for x in a["structure"]["even_odd"]) == 30
    lotto = client.get("/api/lotto535/analytics").json()
    assert len(lotto["special"]["frequency"]["items"]) == 12


@pytest.mark.parametrize("mode", ["weighted", "balanced", "ml"])
@pytest.mark.parametrize("game", ["mega645", "lotto535"])
def test_predict(client, game, mode):
    cfg = GAMES[game]
    res = client.post(f"/api/{game}/predict", json={"mode": mode, "count": 5, "seed": 1})
    assert res.status_code == 200, res.text
    body = res.json()
    assert len(body["tickets"]) == 5
    for t in body["tickets"]:
        nums = t["numbers"]
        assert len(set(nums)) == cfg.main_count and nums == sorted(nums)
        assert all(1 <= n <= cfg.main_max for n in nums)
        assert t["explanation"]
        if cfg.special_max:
            assert 1 <= t["special_num"] <= cfg.special_max


def test_ml_dataset_has_no_lookahead():
    rng = np.random.default_rng(0)
    oh = np.zeros((30, 45), dtype=np.int8)
    for t in range(30):
        oh[t, rng.choice(45, 6, replace=False)] = 1
    X, y = build_ml_dataset(oh, 6)
    assert X.shape[0] == y.shape[0] + 1  # last row = next draw features
    # 'in_last_draw' feature for target t must equal draw t-1
    assert (X[0][:, 7] == oh[4]).all()


def test_scraper_html_parser_and_sync_idempotency(client, monkeypatch):
    from app.services import scraper

    mega_html = """
    <table>
      <tr><th>Ngày</th><th>Kỳ</th><th>Bộ số</th></tr>
      <tr>
        <td>29/11/2026</td><td>#98001</td>
        <td><span class="bong_tron">45</span><span class="bong_tron">03</span><span class="bong_tron">21</span>
            <span class="bong_tron">11</span><span class="bong_tron">33</span><span class="bong_tron">07</span></td>
      </tr>
    </table>
    """
    lotto_html = """
    <table>
      <tr><th>Ngày</th><th>Kỳ</th><th>Bộ số</th></tr>
      <tr>
        <td>29/11/2026</td><td>98002</td>
        <td><span class="bong_tron">35</span><span class="bong_tron">02</span><span class="bong_tron">19</span>
            <span class="bong_tron">08</span><span class="bong_tron">24</span><span class="bong_tron">11</span></td>
      </tr>
    </table>
    """
    recs_m = scraper.parse_vietlott_html(GAMES["mega645"], mega_html)
    assert len(recs_m) == 1 and recs_m[0].draw_id == "98001" and recs_m[0].numbers == [3, 7, 11, 21, 33, 45]

    recs_l = scraper.parse_vietlott_html(GAMES["lotto535"], lotto_html)
    assert len(recs_l) == 1 and recs_l[0].numbers == [2, 8, 19, 24, 35] and recs_l[0].special_num == 11

    monkeypatch.setattr(scraper, "fetch_draws", lambda game, backfill_pages=1: recs_m if game.key == "mega645" else recs_l)

    r1 = client.post("/api/mega645/sync", json={"backfill_pages": 2})
    assert r1.status_code == 200 and r1.json()["log"]["inserted_count"] == 1
    r2 = client.post("/api/mega645/sync", json={"backfill_pages": 1})
    assert r2.status_code == 200 and r2.json()["log"]["inserted_count"] == 0 and r2.json()["log"]["skipped_count"] == 1

    st = client.get("/api/mega645/sync/status").json()
    assert st["last_synced"] is not None and len(st["logs"]) >= 2
    assert len(st["scheduler_jobs"]) == 2

    def _boom(*_a, **_kw):
        raise scraper.ScrapeError("HTML changed")

    monkeypatch.setattr(scraper, "fetch_draws", _boom)
    r_err = client.post("/api/lotto535/sync", json={"backfill_pages": 1})
    assert r_err.status_code == 200 and r_err.json()["log"]["status"] == "error"
    assert "HTML changed" in r_err.json()["log"]["error_message"]
