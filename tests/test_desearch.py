import datetime as dt

from adapters.desearch import _engagement, _in_day, _parse_created_at, daily_factors


def _post(ts: str, likes=0, retweets=0, verified=False, pid="1"):
    return {"id": pid, "created_at": ts, "like_count": likes, "retweet_count": retweets,
            "reply_count": 0, "quote_count": 0, "bookmark_count": 0,
            "user": {"is_blue_verified": verified}}


def test_parse_twitter_created_at():
    ts = _parse_created_at("Wed Dec 23 08:17:53 +0000 2026")
    assert ts == int(dt.datetime(2026, 12, 23, 8, 17, 53, tzinfo=dt.timezone.utc).timestamp())


def test_daily_factors_aggregate():
    day = dt.date(2026, 12, 23)
    posts = [
        _post("Wed Dec 23 01:00:00 +0000 2026", likes=10, retweets=5, verified=True, pid="a"),
        _post("Wed Dec 23 12:00:00 +0000 2026", likes=20, retweets=0, verified=False, pid="b"),
        _post("Thu Dec 24 00:00:01 +0000 2026", likes=999, pid="c"),  # next day, excluded
    ]
    recs = daily_factors(posts, "bittensor", day)
    by_name = {r.factor_name: r for r in recs}
    assert by_name["x_posts"].value == 2.0
    assert by_name["x_avg_engagement"].value == (15 + 20) / 2
    assert by_name["x_verified_share"].value == 0.5
    ts = int(dt.datetime(2026, 12, 23, tzinfo=dt.timezone.utc).timestamp())
    assert all(r.timestamp == ts for r in recs)
    assert all(r.provenance == "subnet_output" and r.netuid == 22 for r in recs)


def test_in_day_filters_other_days():
    day = dt.date(2026, 12, 23)
    assert _in_day(_post("Wed Dec 23 10:00:00 +0000 2026"), day)
    assert not _in_day(_post("Fri Dec 25 10:00:00 +0000 2026"), day)


def test_engagement_sums_metrics():
    p = {"like_count": 5, "retweet_count": 3, "reply_count": 2,
         "quote_count": 1, "bookmark_count": 4}
    assert _engagement(p) == 15
