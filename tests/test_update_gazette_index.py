import tempfile
import unittest
from pathlib import Path

from scripts.update_gazette_index import metadata_for, render_card, update_index


class UpdateGazetteIndexTests(unittest.TestCase):
    def test_metadata_is_extracted_and_escaped(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            issue_path = Path(directory) / "issue-009.html"
            issue_path.write_text(
                """<html><head><title>Gazette | April 2027</title></head><body>
                <div class="kicker">Local &amp; State</div>
                <h2 class="headline">Water &amp; <em>People</em></h2>
                <p class="deck">Facts &amp; context</p>
                <p class="byline">By Jane Doe</p>
                </body></html>""",
                encoding="utf-8",
            )

            issue = metadata_for(issue_path, 9)

        self.assertEqual(issue["headline"], "Water & People")
        self.assertEqual(issue["deck"], "Facts & context")
        self.assertEqual(issue["byline"], "Jane Doe")
        self.assertEqual(issue["date"], "April 2027")
        self.assertIn("Water &amp; People", render_card(issue))

    def test_latest_card_moves_to_top_and_update_is_idempotent(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            index_path = Path(directory) / "index.html"
            index_path.write_text(
                """<!doctype html><header>Keep page shell</header>
                <div class="issue-list">
                <a class="issue-card" href="issue-008.html">
                <div class="latest-badge">Latest</div>Old issue 8</a>
                <a class="issue-card" href="issue-007.html">Issue 7</a>
                </div>""",
                encoding="utf-8",
            )
            issue = {
                "number": "009",
                "href": "issue-009.html",
                "kicker": "Local",
                "headline": "New issue",
                "deck": "New deck",
                "byline": "Jane Doe",
                "date": "April 2027",
            }

            self.assertTrue(update_index(index_path, issue))
            first_result = index_path.read_text(encoding="utf-8")
            self.assertFalse(update_index(index_path, issue))

        self.assertEqual(first_result.count('<div class="latest-badge">Latest</div>'), 1)
        self.assertLess(first_result.index('href="issue-009.html"'), first_result.index('href="issue-007.html"'))
        self.assertIn("<!doctype html><header>Keep page shell</header>", first_result)
        self.assertIn('href="issue-008.html"', first_result)


if __name__ == "__main__":
    unittest.main()
