from __future__ import annotations

import json
import unittest

from newsletter_brief.http_get import HttpError
from newsletter_brief.pulse import fetch_pulse

HN = {
    "hits": [
        {
            "title": "Ask HN: what did you automate this year that actually stuck?",
            "url": "https://news.ycombinator.com/item?id=1",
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
                    "title": "Which coworking spaces still have desks in January?",
                    "url": "https://www.reddit.com/r/berlin/comments/abc/desks/",
                    "score": 88,
                    "num_comments": 64,
                    "permalink": "/r/berlin/comments/abc/desks/",
                }
            }
        ]
    }
}


class PulseTests(unittest.TestCase):
    def test_hn_and_reddit_are_combined(self) -> None:
        def get(url: str) -> bytes:
            if "algolia" in url:
                return json.dumps(HN).encode()
            if "reddit.com/r/berlin" in url and url.endswith(".json?limit=1&raw_json=1") or (
                "berlin/hot.json" in url
            ):
                return json.dumps(REDDIT).encode()
            raise HttpError("offline")

        items = fetch_pulse(
            hn=True,
            hn_limit=2,
            subreddits=("berlin",),
            per_subreddit=1,
            timeout=2,
            get=get,
        )
        self.assertEqual(
            ["Hacker News", "Hacker News", "r/berlin"],
            [item.source for item in items],
        )
        self.assertEqual(412, items[0].points)
        self.assertEqual(238, items[0].comments)
        self.assertTrue(items[1].url.startswith("https://news.ycombinator.com/item?id=99"))
        self.assertEqual(88, items[2].points)

    def test_a_down_source_does_not_drop_the_other(self) -> None:
        def get(url: str) -> bytes:
            if "algolia" in url:
                return json.dumps(HN).encode()
            raise HttpError("rate limited")

        items = fetch_pulse(
            hn=True,
            hn_limit=1,
            subreddits=("startups", "technology"),
            per_subreddit=1,
            timeout=2,
            get=get,
        )
        self.assertEqual(1, len(items))
        self.assertEqual("Hacker News", items[0].source)


if __name__ == "__main__":
    unittest.main()
