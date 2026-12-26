import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

import router


READ = router.ROOT / "examples" / "read-request.json"
BLOCKED = router.ROOT / "examples" / "approval-request.json"


class AuditTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)

    def cli(self, expected_exit, *args):
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            code = router.main(list(map(str, args)))
        self.assertEqual(code, expected_exit, stderr.getvalue())
        if stderr.getvalue():
            self.assertEqual(stdout.getvalue(), "")
            self.assertEqual(json.loads(stderr.getvalue()),
                             {"status": "invalid_input", "mode": "simulation_only"})
        return stdout.getvalue()

    def test_demo_matches_individual_audits_and_run_fingerprint(self):
        demo = json.loads(self.cli(0, "demo"))
        self.assertEqual(demo["read"], json.loads(self.cli(0, "audit", READ)))
        self.assertEqual(demo["blocked"], json.loads(self.cli(2, "audit", BLOCKED)))
        run = json.loads(self.cli(0, "run", READ))
        self.assertEqual(demo["read"]["plan_id"], run["plan"]["plan_id"])
        self.assertEqual(demo["read"]["status"], "completed_mock")
        self.assertEqual([step["id"] for step in demo["read"]["steps"]],
                         ["docs", "issue", "support", "inventory"])

    def test_deterministic_redacted_export(self):
        request = self.directory / "request.json"
        dataset = self.directory / "dataset.json"
        request.write_text(json.dumps({"steps": [{
            "id": "find", "capability": "docs.search", "arguments": {"query": "arg-marker"}
        }]}), encoding="utf-8")
        dataset.write_text(json.dumps({"handbook": [
            {"title": "arg-marker", "text": "result-marker"}
        ]}), encoding="utf-8")
        self.assertIn("result-marker", self.cli(0, "run", request, "--dataset", dataset))
        exports = []
        for name in ("first.json", "second.json"):
            path = self.directory / name
            stdout = self.cli(0, "audit", request, "--dataset", dataset, "--output", path)
            exports.append(path.read_bytes())
            self.assertEqual(exports[-1], stdout.encode("utf-8"))
        self.assertEqual(*exports)
        self.assertNotIn(b"arg-marker", exports[0])
        self.assertNotIn(b"result-marker", exports[0])
        audit = json.loads(exports[0])
        self.assertEqual(set(audit), {"mode", "status", "plan_id", "steps"})
        self.assertEqual(audit["steps"], [{
            "id": "find", "capability": "docs.search", "provider": "handbook::search",
            "status": "mock_ready", "reason": "explicit_read_binding",
        }])

    def test_blocked_export_calls_no_adapters(self):
        path = self.directory / "blocked.json"
        adapter = Mock(side_effect=AssertionError("blocked batch executed"))
        with patch.dict(router.MOCK_ADAPTERS, dict.fromkeys(router.MOCK_ADAPTERS, adapter)):
            stdout = self.cli(2, "audit", BLOCKED, "--output", path)
        adapter.assert_not_called()
        self.assertEqual(path.read_bytes(), stdout.encode("utf-8"))
        self.assertNotIn("Synthetic follow-up ticket", stdout)
        audit = json.loads(stdout)
        self.assertEqual(audit["status"], "approval_required")
        self.assertEqual([step["status"] for step in audit["steps"]],
                         ["mock_ready", "approval_required"])
        self.assertEqual(audit["steps"][1]["provider"], "operations::create_ticket")
        self.assertNotIn("results", audit)

    def test_executor_denial_takes_precedence_over_ready_plan(self):
        dataset = self.directory / "empty.json"
        dataset.write_text("{}", encoding="utf-8")
        audit = json.loads(self.cli(2, "audit", READ, "--dataset", dataset))
        self.assertEqual(audit["status"], "denied")
        self.assertEqual(audit["reason"], "invalid_mock_dataset")

    def test_existing_output_is_preserved(self):
        path = self.directory / "existing.json"
        path.write_bytes(b"keep me")
        self.assertEqual(self.cli(2, "audit", READ, "--output", path), "")
        self.assertEqual(path.read_bytes(), b"keep me")

    def test_invalid_input_creates_no_export(self):
        request = self.directory / "invalid.json"
        request.write_text('{"steps": [], "steps": []}', encoding="utf-8")
        output = self.directory / "audit.json"
        self.assertEqual(self.cli(2, "audit", request, "--output", output), "")
        self.assertFalse(output.exists())
