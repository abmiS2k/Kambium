import time
import unittest
from unittest.mock import patch

import test_core

import fast_job as job
from app import QApplication, Window


class Home(unittest.TestCase):
    def setUp(self):
        test_core.Core.setUp(self)
        self.app = QApplication.instance() or QApplication([])
        self.w = Window(self.root)
        self.addCleanup(self.w.close)
        self.w.resize(1024, 640)
        self.w.show()
        self.w.navigate(2)
        self.app.processEvents()
        self.home = self.w.flow.home

    def configure(self):
        (self.root / "hermes-mcp.enabled").touch()
        job.write(
            self.root, job.CONFIG, dict(model="Test", vision=False, runtime="hermes")
        )
        self.home.refresh()

    def test_start(self):
        h = self.home
        self.assertEqual(h.primary.text(), "Hermes einrichten")
        with patch("fast_job.command") as call:
            self.configure()
            call.assert_not_called()
            slider = h.limit
            h.inventory["scopes"]["open"] = 5725
            slider.setTotal(5725)
            slider.resize(820, 70)
            for i, point in enumerate(slider.points):
                self.assertEqual(slider.pick(24 + i * slider.stepWidth() + 5), point)
            for n in [3, 37, 100, 0]:
                slider.setTotal(5725)
                slider.setValue(n or slider.maximum())
                h.primary.click()
                call.assert_called_with(self.root, "start", n)
            call.side_effect = ValueError("Start fehlgeschlagen")
            h.primary.click()
            self.assertTrue(h.error.isVisible())
            self.assertEqual(self.w.flow.horizontalScrollBar().maximum(), 0)

    def test_external_job(self):
        self.configure()
        h = self.home
        state = dict(
            phase="Analyse",
            run="a",
            library=2,
            indexed=2,
            total=1,
            attempted=0,
            saved=0,
            input_tokens=0,
            output_tokens=0,
            calls=0,
            elapsed=1,
            started=time.time(),
            limit=1,
            **job.metrics.initial(),
        )
        with patch("fast_job.command") as call:
            job.write(self.root, job.STATE, state)
            h.primary.click()
            call.assert_not_called()
            self.assertEqual(h.primary.text(), "Pausieren")
            h.primary.click()
            call.assert_called_once_with(self.root, "pause", None)
            with self.db:
                self.db.execute(
                    "insert into hermes_drafts select doc,number,'Entwurf' from pages where number=1"
                )
            state.update(
                phase="Vernetzung", indexed=1, attempted=1, saved=1, graph_only=True
            )
            job.write(self.root, job.STATE, state)
            h.refresh()
            self.assertEqual((h.bar.value(), h.bar.maximum()), (1, 2))
            self.assertEqual(h.coverage.value(), 1)
            self.assertTrue(h.results.isVisible())
            h.more.click()
            self.assertTrue(h.metrics.isVisible())
            job.write(self.root, job.STATE, state | dict(phase="Pausiert"))
            h.refresh()
            h.primary.click()
            call.assert_called_with(self.root, "resume", None)
            job.write(
                self.root,
                job.STATE,
                state
                | dict(
                    phase="Pausiert",
                    attempted=5, total=5, saved=4, limit=5,
                    deferred=1, graph_only=False,
                    rejections=[dict(ref="doc:2", model="local", pixels=None,
                                     characters=12, seconds=0.2, attempt=1,
                                     category="Unbekannt")],
                    network_updated=True,
                    task="example",
                ),
            )
            h.refresh()
            self.assertEqual(h.selection[0], "resume")
            self.assertEqual(h.status.text(), "Durchgang beendet · 4 gespeichert · 1 erneut versuchen")
            self.assertIn("S. 2", h.failures.toPlainText())
            h.search.setText("S. 3")
            self.assertEqual(h.failures.toPlainText(), "Keine Treffer")

            job.write(
                self.root,
                job.STATE,
                state | dict(phase="Fehler", run="b", error="HTTP 422"),
            )
            h.refresh()
            call.reset_mock()
            h.plan.click()
            self.assertTrue(h.scope.isEnabled())
            self.assertTrue(h.limit.isVisible())
            h.refresh()
            self.assertEqual(h.selection[0], "start")
            h.plan.click()
            self.assertEqual(h.selection[0], "resume")
            call.assert_not_called()

    def test_reanalysis(self):
        self.configure()
        h = self.home
        with self.db:
            self.db.execute(
                "insert into hermes_drafts select doc,number,'Entwurf' from pages"
            )
            self.db.execute("update analysis_source set model='ChatGPT',partial=0")
        h.refresh()
        self.assertEqual(h.primary.text(), "Zum Wissensnetz")
        h.scope.setCurrentIndex(h.scope.findData("other"))
        h.limit.setValue(1)
        with patch("fast_job.command") as call:
            h.primary.click()
            call.assert_called_once_with(
                self.root, "start", 1 if h.limit.maximum() > 1 else 0, scope="other"
            )

    def test_routes(self):
        self.w.flow.history()
        self.w.flow.show_step(self.w.flow.previous)
        self.assertEqual(self.w.flow.step, 6)
        self.w.flow.custom()
        self.assertEqual(self.w.flow.step, 0)
        self.w.flow.enter()
        with self.db:
            self.db.execute(
                "insert into hermes_drafts select doc,number,'Entwurf' from pages"
            )
        h = self.w.flow.home
        h.refresh()
        h.primary.click()
        self.assertEqual(self.w.stack.currentIndex(), 7)
