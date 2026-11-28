"""Tests for the training-data path handling of ``scripts/voice/check_round1.py``.

The script used to hard-code a machine drive letter and probe a fixed drive.
It now accepts ``--androids-repo`` / ``$ANDROIDS_REPO`` with a repository-relative
default; these tests use temporary directories only (no real machine paths).
"""

from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_SPEC = importlib.util.spec_from_file_location(
    "voice_check_round1", ROOT / "scripts" / "voice" / "check_round1.py"
)
assert _SPEC is not None and _SPEC.loader is not None
check_round1 = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(check_round1)


class TrainingDataPathTests(unittest.TestCase):
    def test_configured_valid_directory_reports_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            corpus = Path(tmp) / "androids-corpus"
            (corpus / "Reading-Task" / "audio").mkdir(parents=True)
            (corpus / "fold-lists.csv").write_text("fold\n", encoding="utf-8")
            status, detail = check_round1.describe_training_data(
                corpus, "--androids-repo"
            )
            self.assertEqual(status, check_round1.STATUS_PASS)
            self.assertIn("fold-lists.csv 存在: True", detail)
            self.assertIn(str(corpus), detail)

    def test_configured_missing_directory_reports_blocked_without_crash(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "not-created"
            status, detail = check_round1.describe_training_data(
                missing, "$ANDROIDS_REPO"
            )
            self.assertEqual(status, check_round1.STATUS_BLOCKED)
            self.assertIn("训练数据目录不存在", detail)
            self.assertIn("--androids-repo", detail)
            self.assertIn("$ANDROIDS_REPO", detail)

    def test_resolution_precedence_cli_env_default(self):
        with tempfile.TemporaryDirectory() as tmp:
            cli_path = Path(tmp) / "cli"
            env_path = Path(tmp) / "env"
            resolved, source = check_round1.resolve_androids_repo(
                str(cli_path), {"ANDROIDS_REPO": str(env_path)}
            )
            self.assertEqual(resolved, cli_path)
            self.assertEqual(source, "--androids-repo")

            resolved, source = check_round1.resolve_androids_repo(
                None, {"ANDROIDS_REPO": str(env_path)}
            )
            self.assertEqual(resolved, env_path)
            self.assertIn("ANDROIDS_REPO", source)

            resolved, source = check_round1.resolve_androids_repo(None, {})
            self.assertEqual(
                resolved,
                check_round1.PROJECT_ROOT / check_round1.DEFAULT_ANDROIDS_REPO_RELATIVE,
            )
            self.assertEqual(source, "仓库相对默认路径")

    def test_default_path_reports_blocked_cleanly(self):
        resolved, source = check_round1.resolve_androids_repo(None, {})
        status, detail = check_round1.describe_training_data(resolved, source)
        # The default directory is not expected inside a clean checkout; the
        # important property is a clear BLOCKED report and no exception.
        self.assertEqual(status, check_round1.STATUS_BLOCKED)
        self.assertIn("训练数据目录不存在", detail)


if __name__ == "__main__":
    unittest.main()
