def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200

def test_channels_returns_seed_data(client):
    r = client.get("/api/channels")
    assert r.status_code == 200
    ids = [ch["channel_id"] for ch in r.get_json()]
    assert "chan_test_001" in ids
    assert "chan_test_002" in ids

def test_videos_returns_seed_data(client):
    r = client.get("/api/videos")
    assert r.status_code == 200
    ids = [v["video_id"] for v in r.get_json()]
    assert "vid_test_001" in ids

def test_claims_returns_seed_data(client):
    r = client.get("/api/claims")
    assert r.status_code == 200
    assert len(r.get_json()) >= 3

def test_transcripts_returns_seed_data(client):
    r = client.get("/api/transcripts")
    assert r.status_code == 200
    assert len(r.get_json()) >= 3

def test_narratives_returns_seed_data(client):
    r = client.get("/api/narratives")
    assert r.status_code == 200
    assert len(r.get_json()) >= 1

def test_db_claims_match_extracted_video(db):
    rows = db.execute(
        "SELECT * FROM claims WHERE video_id = 'vid_test_001'"
    ).fetchall()
    assert len(rows) == 3

def test_db_unprocessed_video_has_no_claims(db):
    rows = db.execute(
        "SELECT * FROM claims WHERE video_id = 'vid_test_002'"
    ).fetchall()
    assert len(rows) == 0

def test_db_comments_exist_for_scraped_video(db):
    rows = db.execute(
        "SELECT * FROM comments WHERE video_id = 'vid_test_003'"
    ).fetchall()
    assert len(rows) == 3
