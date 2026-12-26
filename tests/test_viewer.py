"""The page builder, the time rules (Node) and the page in a real browser (Playwright and Chrome)."""

from __future__ import annotations

import copy
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src/viewer"))

from build import build

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None
CHROME = shutil.which("google-chrome") or shutil.which("chromium")


def example(name: str = "project-week") -> dict:
    return json.loads((ROOT / f"examples/{name}.json").read_text("utf-8"))


def embedded(page: str) -> dict:
    return json.loads(re.search(r'id="view">(.*?)</script>', page, re.S)[1])


class BuildTests(unittest.TestCase):
    def test_embeds_the_whole_document(self) -> None:
        for name in ("project-week", "valid-view"):
            view = example(name)
            shown = embedded(build(view))
            self.assertEqual([item["value"] for item in shown["series"]], [item["value"] for item in view["series"]])
            self.assertEqual([item["summary"] for item in shown["events"]], [item["summary"] for item in view["events"]])

    def test_writes_every_time_in_one_form(self) -> None:
        view = example()
        view["series"][0]["timestamp"] = "20261214T100000+01:00"
        self.assertEqual(embedded(build(view))["series"][0]["timestamp"], "2026-12-14T09:00:00.000Z")

    def test_refuses_what_it_cannot_show(self) -> None:
        def broken(change) -> dict:
            view = copy.deepcopy(example())
            change(view)
            return view

        for message, change in {
            "ATLAS-005": lambda v: v["series"][4].update(value=0),
            "outside the range": lambda v: v["events"][0].update(timestamp="2026-12-01T00:00:00Z"),
            "without a zone": lambda v: v["events"][0].update(timestamp="2026-12-15T00:00:00"),
            "outside the scale": lambda v: v["radar"]["dimensions"][0].update(value=101),
        }.items():
            with self.subTest(message), self.assertRaisesRegex(ValueError, message):
                build(broken(change))

    @unittest.skipUnless(shutil.which("node"), "Node is not installed")
    def test_time_rules(self) -> None:
        done = subprocess.run(["node", "--test", str(ROOT / "tests/viewer_model.test.cjs")], capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)


@unittest.skipUnless(sync_playwright and CHROME, "Playwright or Chrome is not installed")
class BrowserTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.driver = sync_playwright().start()
        cls.addClassCleanup(cls.driver.stop)
        cls.browser = cls.driver.chromium.launch(executable_path=CHROME)
        cls.addClassCleanup(cls.browser.close)

    def open(self, view: dict, width: int = 1280):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name) / "view.html"
        path.write_text(build(view), "utf-8")
        context = self.browser.new_context(viewport={"width": width, "height": 900}, locale="en-GB")
        self.addCleanup(context.close)
        page = context.new_page()
        self.problems: list[str] = []
        page.on("pageerror", lambda error: self.problems.append(str(error)))
        page.on("console", lambda message: self.problems.append(message.text))
        page.goto(path.as_uri())
        self.addCleanup(lambda: self.assertEqual(self.problems, []))
        return page

    @staticmethod
    def widths(page) -> tuple[float, float]:
        return tuple(page.eval_on_selector_all("main > *", "items => items.map(item => item.getBoundingClientRect().width)"))

    def test_layouts(self) -> None:
        page = self.open(example())
        left, right = self.widths(page)
        self.assertAlmostEqual(left / (left + right), 0.7, delta=0.01)
        page.get_by_role("button", name="Side by side").click()
        left, right = self.widths(page)
        self.assertAlmostEqual(left, right, delta=1)
        narrow = self.open(example(), 360)
        self.assertLessEqual(narrow.evaluate("document.documentElement.scrollWidth"), 360)

    def test_scale_range_and_fixed_axis(self) -> None:
        page = self.open(example())
        axis = "[...document.querySelectorAll('#chart text')].filter(t => t.getAttribute('text-anchor') === 'end' && t.getAttribute('x') === '42').map(t => t.textContent)"
        fixed = ["0", "25", "50", "75", "100"]
        for scale in ("Hour", "Week", "Month", "Day"):
            page.get_by_role("button", name=scale, exact=True).click()
            self.assertEqual(page.evaluate(axis), fixed)
        page.locator("#from").fill("2026-12-15T00:00")
        page.locator("#to").fill("2026-12-16T00:00")
        page.locator("#to").blur()
        self.assertEqual(page.evaluate(axis), fixed)
        self.assertEqual(page.locator("#chart [data-event]").count(), 2)
        page.get_by_role("button", name="Whole range").click()
        self.assertEqual(page.locator("#chart [data-event]").count(), 10)

    def test_missing_is_not_zero_and_the_record_is_marked(self) -> None:
        page = self.open(example())
        self.assertIn("Incomplete record.", page.locator("#notice").inner_text())
        self.assertEqual(page.locator("#chart .hole").count(), 1)
        self.assertIn("no data", page.locator("#radar").inner_html())
        page.locator("#seek").fill("500")
        self.assertEqual(page.locator("#value").inner_text(), "no data")
        view = example()
        view["series"][4] = {"timestamp": view["series"][4]["timestamp"], "value": 0, "state": "observed"}
        page = self.open(view)
        self.assertEqual(page.locator("#chart .hole").count(), 0)
        page.locator("#seek").fill("500")
        self.assertEqual(page.locator("#value").inner_text(), "0 %")

    def test_playback(self) -> None:
        page = self.open(example())
        page.evaluate("window.moves = []; new MutationObserver(() => moves.push(performance.now())).observe(document.querySelector('#clock'), { childList: true })")
        page.get_by_role("button", name="Play").click()
        page.wait_for_timeout(1800)
        page.get_by_role("button", name="Pause").click()
        moves = page.evaluate("moves")
        self.assertAlmostEqual((moves[6] - moves[1]) / 5, 200, delta=40)
        stopped = page.locator("#clock").inner_text()
        page.wait_for_timeout(450)
        self.assertEqual(page.locator("#clock").inner_text(), stopped)

    def test_legend_and_keyboard(self) -> None:
        page = self.open(example())
        page.get_by_role("button", name="Decision", exact=True).click()
        self.assertEqual(page.locator("#chart [data-event]").count(), 7)
        page.locator('[data-event="ev-05"]').focus()
        page.keyboard.press("Enter")
        self.assertIn("Result: 1", page.locator("#kinds").inner_text())
        self.assertEqual(page.evaluate("document.activeElement.dataset.event"), "ev-05")

    def test_text_from_the_document_never_runs(self) -> None:
        view = example()
        attack = "</script><img src=x onerror=\"document.title='run'\"><script>document.title='run'</script>"
        view["viewId"] = view["events"][9]["summary"] = view["participants"][0]["role"] = attack
        page = self.open(view)
        self.assertEqual(page.locator("img").count(), 0)
        self.assertEqual(page.locator("#title").inner_text(), attack)
        self.assertEqual(page.title(), attack)


if __name__ == "__main__":
    unittest.main()
