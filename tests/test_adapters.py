import sqlite3
import tempfile
import unittest
from pathlib import Path

from alpha_pipeline.domain import AlphaCandidate, RunProgress, SimulationResult
from alpha_pipeline.forms import SQLiteFormRepository, SQLiteFormWriter
from alpha_pipeline.generation import AlphaExpressionGenerator, FieldDescriptor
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

    def test_form_writer_bulk_inserts_only_new_expressions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            writer = SQLiteFormWriter(Path(tmp) / "forms.db")
            self.assertEqual(writer.insert_many(["expr-a", "expr-b", "expr-a"]), 2)
            self.assertEqual(writer.insert_many(["expr-b", "expr-c"]), 1)

    def test_generator_is_reproducible_validates_vector_fields_and_caps_per_field(self) -> None:
        fields = [
            FieldDescriptor("close", "MATRIX", value_score=2.0),
            FieldDescriptor("news_vector", "VECTOR", value_score=1.0),
        ]
        first = AlphaExpressionGenerator(fields, seed=13, per_field_limit=2).generate(4)
        second = AlphaExpressionGenerator(fields, seed=13, per_field_limit=2).generate(4)
        self.assertEqual(first, second)
        self.assertEqual(len(first), 4)
        self.assertTrue(any("vec_avg(news_vector)" in expression for expression in first))

    def test_progress_store_persists_cursor_and_rejects_stale_update(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = SQLiteProgressStore(Path(tmp) / "state.db")
            store.save("USA::1", RunProgress(8))
            self.assertEqual(store.load("USA::1").cursor, 8)
            with self.assertRaises(ValueError):
                store.save("USA::1", RunProgress(3))

    def test_quick_payload_disables_visualization_and_super_payload_has_settings(self) -> None:
        config = BrainSimulationConfig("USA", "TOP3000", delay=1, simulation_mode="QUICK", visualization=True)
        regular = AlphaPayloadFactory.regular("rank(close)", config)
        super_alpha = AlphaPayloadFactory.super_alpha("rank(close)", "1", config, selection_limit=10)
        self.assertFalse(regular["settings"]["visualization"])
        self.assertEqual(super_alpha["type"], "SUPER")
        self.assertEqual(super_alpha["settings"]["selectionLimit"], 10)
        with self.assertRaises(ValueError):
            AlphaPayloadFactory.super_alpha("rank(close)", "1", config, selection_limit=1)

    def test_quality_gate_fails_closed_for_missing_required_metric(self) -> None:
        candidate = AlphaCandidate("rank(close)", "USA", 1)
        result = SimulationResult(candidate, "id-1", sharpe=2.0, fitness=None)
        decision = ThresholdEvaluator(QualityThresholds(min_sharpe=1.5, min_fitness=1.0)).evaluate(result)
        self.assertFalse(decision.approved)
        self.assertIn("Fitness is missing", decision.reason)


if __name__ == "__main__":
    unittest.main()
