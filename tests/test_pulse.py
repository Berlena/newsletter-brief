from __future__ import annotations

import json
import unittest

from newsletter_brief.http_get import HttpError
from newsletter_brief.pulse import fetch_pulse

HN = {
    "hits": [
        {
            "title": "Ask HN: what did you automate this year that actually stuck?",
            "url": "https://example.com/article",
            "points": 412,
            "num_comments": 238,
            "objectID": "1",
        },
        {
            "title": "A small SQLite trick",
            "url": "",
            "points": 20,
            "num_comments": 4,
            "objectID": "99",
        },
    ]
}

REDDIT = {
    "data": {
        "children": [
            {
                "data": {
                    "title": "Quiet post that should be filtered",
                    "url": "https://outbound.example/quiet",
                    "score": 5,
                    "num_comments": 1,
                    "permalink": "/r/LocalLLaMA/comments/quiet/post/",
                }
            },
            {
                "data": {
                    "title": "Which coworking spaces still have desks in January?",
                    "url": "https://outbound.example/article",
                    "score": 88,
                    "num_comments": 64,
                    "permalink": "/r/LocalLLaMA/comments/abc/desks/",
                }
            },
        ]
    }
}


class PulseTests(unittest.TestCase):
    def test_hn_and_reddit_are_combined(self) -> None:
        def get(url: str) -> bytes:
            if "algolia" in url:
                return json.dumps(HN).encode()
            if "LocalLLaMA/hot.json" in url:
                return json.dumps(REDDIT).encode()
            raise HttpError("offline")

        items = fetch_pulse(
            hn=True,
            hn_limit=2,
            subreddits=("LocalLLaMA",),
            per_subreddit=1,
            min_score=25,
            timeout=2,
            get=get,
        )
        self.assertEqual(
            ["Hacker News", "Hacker News", "r/LocalLLaMA"],
            [item.source for item in items],
        )
        self.assertEqual(412, items[0].points)
        self.assertEqual(238, items[0].comments)
        self.assertEqual(
            "https://news.ycombinator.com/item?id=1",
            items[0].url,
        )
        self.assertTrue(items[1].url.startswith("https://news.ycombinator.com/item?id=99"))
        self.assertEqual(88, items[2].points)
        self.assertEqual(
            "https://www.reddit.com/r/LocalLLaMA/comments/abc/desks/",
            items[2].url,
        )

    def test_min_score_skips_quiet_reddit_posts(self) -> None:
        def get(url: str) -> bytes:
            if "algolia" in url:
                return json.dumps({"hits": []}).encode()
            if "LocalLLaMA/hot.json" in url:
                return json.dumps(REDDIT).encode()
            raise HttpError("offline")

        items = fetch_pulse(
            hn=False,
            subreddits=("LocalLLaMA",),
            per_subreddit=2,
            min_score=50,
            timeout=2,
            get=get,
        )
        self.assertEqual(1, len(items))
        self.assertEqual("Which coworking spaces still have desks in January?", items[0].title)

    def test_a_down_source_does_not_drop_the_other(self) -> None:
        def get(url: str) -> bytes:
            if "algolia" in url:
                return json.dumps(HN).encode()
            raise HttpError("rate limited")

        items = fetch_pulse(
            hn=True,
            hn_limit=1,
            subreddits=("LocalLLaMA", "MachineLearning"),
            per_subreddit=1,
            min_score=25,
            timeout=2,
            get=get,
        )
        self.assertEqual(1, len(items))
        self.assertEqual("Hacker News", items[0].source)

    def test_min_score_skips_rss_when_json_is_down(self) -> None:
        def get(url: str) -> bytes:
            if "hot.json" in url:
                raise HttpError("blocked")
            if ".rss" in url:
                return (
                    b'<?xml version="1.0"?><feed xmlns="http://www.w3.org/2005/Atom">'
                    b"<entry><title>Should not appear</title>"
                    b'<link href="https://www.reddit.com/r/LocalLLaMA/comments/x/y/"/>'
                    b"</entry></feed>"
                )
            raise HttpError("offline")

        items = fetch_pulse(
            hn=False,
            subreddits=("LocalLLaMA",),
            per_subreddit=1,
            min_score=25,
            timeout=2,
            get=get,
        )
        self.assertEqual((), items)


if __name__ == "__main__":
    unittest.main()
