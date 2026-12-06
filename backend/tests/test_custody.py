"""Chain of custody: after the enrolled band is off the wrist for CUSTODY_GAP_MS, returning data is quarantined."""
from app import main


def _state():
    s = main.AppState()
    s.engine.template = object()        # any enrolled template
    return s


def _frame(status):
    return {"status": status}


def _run(s, t, status):
    f = _frame(status)
    s.track_custody(f, t)
    return f


def test_brief_dropout_does_not_break_custody():
    s = _state()
    _run(s, 0, "VERIFIED")
    for t in range(1000, 6000, 1000):              # 5 s without pulse (Bluetooth drop-out)
        _run(s, t, "NO_PULSE")
    f = _run(s, 7000, "VERIFIED")
    assert f["status"] == "VERIFIED" and f["custody_break_at"] is None


def test_removal_then_new_signal_is_unknown_source_until_confirmed():
    s = _state()
    _run(s, 0, "VERIFIED")
    for t in range(1000, 13000, 1000):             # off the wrist for 12 s
        assert _run(s, t, "NO_PULSE")["status"] == "NO_PULSE"
    assert _run(s, 14000, "ACQUIRING")["custody_break_at"] == 1000
    f = _run(s, 16000, "VERIFIED")                 # even a good pulse match can't vouch for who put it back on
    assert f["status"] == "UNVERIFIED_WEARER" and f["custody_break_at"] == 1000
    assert main.STATUS_MAP[f["status"]] == "QUARANTINED"
    s.clear_custody()                              # coordinator confirms the wearer
    assert _run(s, 17000, "VERIFIED")["status"] == "VERIFIED"


def test_motion_does_not_break_custody_and_not_enrolled_never_flags():
    s = _state()
    for t in range(0, 15000, 1000):                # 15 s of movement while wearing it
        _run(s, t, "MOTION_GATED")
    assert _run(s, 16000, "VERIFIED")["status"] == "VERIFIED"
    s2 = main.AppState()                           # nobody enrolled
    for t in range(0, 20000, 1000):
        _run(s2, t, "NO_PULSE")
    assert _run(s2, 21000, "NOT_ENROLLED")["custody_break_at"] is None


def test_long_noisy_signal_counts_as_band_off():
    s = _state()
    for t in range(0, 25000, 1000):                # 25 s with no clean pulse (band off, read as noise)
        _run(s, t, "MOTION_GATED")
    f = _run(s, 26000, "VERIFIED")
    assert f["status"] == "UNVERIFIED_WEARER" and f["custody_break_at"] == 0


def test_confirm_endpoint_and_enroll_clear_custody():
    from fastapi.testclient import TestClient
    with TestClient(main.app) as c:                # startup resets state, so break custody after it
        main.S.custody_break_at = 123.0
        r = c.post("/api/custody/confirm")
        assert r.status_code == 200 and r.json() == {"ok": True, "cleared": True}
        assert c.get("/api/state").json()["custody_break_at"] is None
        main.S.custody_break_at = 123.0
        main.S.clear_custody()                     # what enroll / enroll_clear call
        assert main.S.custody_break_at is None and main.S.off_since is None
