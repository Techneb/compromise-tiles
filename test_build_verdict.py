"""build_verdict.py's rule (no network): a run ends green while failed cities stay within the share, red above it or on a
store or feed error."""
import build_verdict as v


def job(name, conclusion="success", failed_step=None):
    steps = [{"name": failed_step, "conclusion": "failure"}] if failed_step else []
    return {"name": name, "conclusion": conclusion, "steps": steps}


CITIES = [job(f"build (C{i})") for i in range(40)]


def test_few_failures_stay_green():
    jobs = CITIES[:38] + [job("build (Oslo)", "failure"), job("build (Rome)", "failure"), job("feed"), job("plan")]
    ok, text = v.verdict(jobs, 0.05)
    assert ok and "Oslo" in text and "Rome" in text and "2 of 40" in text


def test_too_many_failures_turn_red():
    jobs = CITIES[:37] + [job(f"build (F{i})", "failure") for i in range(3)]
    assert not v.verdict(jobs, 0.05)[0], "3 of 40 is over 5 %"
    assert not v.verdict(CITIES[:39] + [job("build (X)", "failure")], 0)[0], "a dispatch tolerates none"


def test_store_or_feed_error_is_red():
    assert not v.verdict(CITIES + [job("feed", "failure")], 0.05)[0]
    store = CITIES[:39] + [job("build (Oslo)", "failure", "Upload tiles to R2")]
    ok, text = v.verdict(store, 0.05)
    assert not ok and "store" in text


def test_clean_run():
    ok, text = v.verdict(CITIES + [job("verdict", None)], 0.05)
    assert ok and "0 of 40" in text


def test_store_not_listed():
    ok, text = v.verdict([job("remote", "failure"), job("build (${{ matrix.city }})", "skipped")], 0.05)
    assert not ok and "listed" in text


if __name__ == "__main__":
    for name, f in list(globals().items()):
        if name.startswith("test_"):
            f()
    print("ok")
