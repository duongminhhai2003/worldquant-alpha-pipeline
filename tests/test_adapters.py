import sqlite3
import tempfile
import unittest
from pathlib import Path

from alpha_pipeline.domain import AlphaCandidate, SimulationResult
from alpha_pipeline.forms import SQLiteFormRepository
from alpha_pipeline.payloads import AlphaPayloadFactory, BrainSimulationConfig
from alpha_pipeline.progress import SQLiteProgressStore
from alpha_pipeline.quality import QualityThresholds, ThresholdEvaluator


class AdapterTests(unittest.TestCase):
    def test_form_repository_uses_row_id_cursor_and_preserves_expression_order(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "forms.db"
            with sqlite3.connect(path) as connection:
                connection.execute("CREATE TABLE mytable (id INTEGER PRIMARY KEY, object_data TEXT)")
                connection.executemany(
                    "INSERT INTO mytable(id, object_data) VALUES (?, ?)",
                    [(2, "expr-a"), (7, "expr-b"), (12, "expr-c")],
                )

            rows = SQLiteFormRepository(path).get_batch(cursor=2, limit=2)

            self.assertEqual([(row.cursor, row.expression) for row in rows], [(7, "expr-b"), (12, "expr-c")])

    def test_progress_store_persists_cursor_and_rejects_stale_update(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = SQLiteProgressStore(Path(tmp) / "state.db")
            store.save("USA::1", __import__("alpha_pipeline.domain", fromlist=["RunProgress"]).RunProgress(8))
            self.assertEqual(store.load("USA::1").cursor, 8)
            with self.assertRaises(ValueError):
                store.save("USA::1", __import__("alpha_pipeline.domain", fromlist=["RunProgress"]).RunProgress(3))

    def test_quick_payload_disables_visualization_and_super_payload_has_settings(self) -> None:
        config = BrainSimulationConfig("USA", "TOP3000", delay=1, simulation_mode="QUICK", visualization=True)
        regular = AlphaPayloadFactory.regular("rank(close)", config)
        super_alpha = AlphaPayloadFactory.super_alpha("rank(close)", "1", config, selection_limit=10)
        self.assertFalse(regular["settings"]["visualization"])
        self.assertEqual(super_alpha["type"], "SUPER")
        self.assertEqual(super_alpha["settings"]["selectionLimit"], 10)

    def test_quality_gate_fails_closed_for_missing_required_metric(self) -> None:
        candidate = AlphaCandidate("rank(close)", "USA", 1)
        result = SimulationResult(candidate, "id-1", sharpe=2.0, fitness=None)
        decision = ThresholdEvaluator(QualityThresholds(min_sharpe=1.5, min_fitness=1.0)).evaluate(result)
        self.assertFalse(decision.approved)
        self.assertIn("Fitness is missing", decision.reason)


if __name__ == "__main__":
    unittest.main()
