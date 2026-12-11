import csv
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BROKEN_CODES = {"EVIDENCE_MISSING", "DONE_NO_RERUN", "SCOPE_CHANGE"}


def run_python(*args, cwd):
    return subprocess.run(
        [sys.executable, "-B", *args],
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        timeout=10,
    )


class HandoffTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.work = Path(scratch.name).resolve()
        self.package = self.work / "copied package"
        shutil.copytree(ROOT / "example" / "complete", self.package)
        self.manifest_path = self.package / "evidence.json"
        self.manifest = json.loads(self.manifest_path.read_text(encoding="utf-8"))
        self.note = self.package / "change-request.md"

    def save_manifest(self):
        self.manifest_path.write_text(json.dumps(self.manifest), encoding="utf-8")

    def check_package(self, *expected, package=None):
        # A relative package argument exercises lookup from a different directory.
        arg = self.package.name if package is None else str(package)
        result = run_python(ROOT / "validate.py", arg, cwd=self.work)
        self.assertEqual(result.returncode, 1 if expected else 0, result.stdout)
        if expected:
            found = {line.partition(":")[0] for line in result.stdout.splitlines()}
            self.assertEqual(found, set(expected), result.stdout)
        else:
            self.assertEqual(result.stdout.strip(), "OK: package checks passed")

    def test_duplicate_manifest_fields_are_rejected(self):
        body = self.manifest_path.read_text(encoding="utf-8")
        for key in ("status", "script"):
            with self.subTest(key=key):
                field = json.dumps(key) + ":"
                self.manifest_path.write_text(
                    body.replace(field, field + ' "ignored", ' + field),
                    encoding="utf-8",
                )
                result = run_python(ROOT / "validate.py", self.package, cwd=self.work)
                self.assertEqual(result.returncode, 1, result.stdout)
                self.assertIn("MANIFEST: repeated field", result.stdout)

    def test_non_json_numbers_are_rejected(self):
        body = self.manifest_path.read_text(encoding="utf-8")
        for token in ("NaN", "Infinity", "-Infinity"):
            with self.subTest(token=token):
                self.manifest_path.write_text(
                    body.replace("{", '{"batch_count": ' + token + ",", 1),
                    encoding="utf-8",
                )
                result = run_python(ROOT / "validate.py", self.package, cwd=self.work)
                self.assertEqual(result.returncode, 1, result.stdout)
                self.assertIn("MANIFEST:", result.stdout)

    def test_oversized_numeric_status_returns_a_manifest_error(self):
        body = self.manifest_path.read_text(encoding="utf-8")
        self.manifest_path.write_text(body.replace('"done"', "9" * 5000), encoding="utf-8")
        result = run_python(ROOT / "validate.py", self.package, cwd=self.work)
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("MANIFEST:", result.stdout)
        self.assertNotIn("Traceback", result.stdout)

    def test_replay_arguments_must_be_text_the_process_can_receive(self):
        step = self.manifest["steps"][0]
        for arg in ("\ud800", "\x00"):
            with self.subTest(arg=arg):
                step["args"] = [arg]
                self.save_manifest()
                self.check_package("STEP", "DONE_NO_RERUN")
        step["args"] = ["", "two words", "\u25b3", "'quoted'"]
        self.save_manifest()
        self.check_package()

    def test_scope_error_is_readable_with_ascii_output(self):
        (self.package / "inputs" / "batch-\u25b3.csv").touch()
        result = subprocess.run(
            [sys.executable, "-B", ROOT / "validate.py", self.package],
            env=dict(os.environ, PYTHONIOENCODING="ascii"),
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn(r"SCOPE_CHANGE: missing change record + inputs/batch-\u25b3.csv", result.stdout)
        self.assertNotIn("Traceback", result.stderr)

    def test_complete_example(self):
        self.check_package()

    def test_baseline_rejects_a_drive_prefix_in_any_component(self):
        baseline = self.manifest["agreed_inputs"][:]
        original_note = self.note.read_text(encoding="utf-8")
        for path in ("inputs/Q:old.csv", "inputs/Q:/old.csv"):
            with self.subTest(path=path):
                self.manifest["agreed_inputs"] = baseline + [path]
                self.save_manifest()
                self.note.write_text(original_note + "- " + path + "\n", encoding="utf-8")
                self.check_package("MANIFEST")

    def test_broken_example(self):
        self.check_package(*BROKEN_CODES, package=ROOT / "example" / "broken")

    def test_runner_finds_suite_from_outside_an_oddly_named_checkout(self):
        test_dir = self.work / "checkout ending in newline\n" / "tests"
        test_dir.mkdir(parents=True)
        runner = test_dir / "run.sh"
        shutil.copy(ROOT / "tests/run.sh", runner)
        # A tiny stand-in lets us test the real shell entry without recursion.
        (test_dir / "test_validator.py").write_text("print('suite found')\n", encoding="utf-8")
        interpreter = self.work / "python with spaces"
        interpreter.symlink_to(sys.executable)
        result = subprocess.run(
            [str(runner.relative_to(self.work))], cwd=self.work,
            env=dict(os.environ, PYTHON=str(interpreter)),
            capture_output=True, text=True, timeout=10,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "suite found")

    def test_missing_evidence(self):
        (self.package / self.manifest["evidence"][0]).unlink()
        self.check_package("EVIDENCE_MISSING")

    def test_done_without_step(self):
        self.manifest["steps"] = []
        self.save_manifest()
        self.check_package("DONE_NO_RERUN")

    def test_done_with_missing_script(self):
        self.manifest["steps"][0]["script"] = "missing.py"
        self.save_manifest()
        self.check_package("STEP", "DONE_NO_RERUN")

    def test_validation_does_not_run_the_step(self):
        script = self.package / self.manifest["steps"][0]["script"]
        script.write_text(
            "from pathlib import Path\nPath(__file__).with_suffix('.ran').touch()\n",
            encoding="utf-8",
        )
        self.check_package()
        self.assertFalse(script.with_suffix(".ran").exists())

    def test_symlink_cannot_substitute_for_packaged_evidence(self):
        evidence = self.package / self.manifest["evidence"][0]
        external = evidence.rename(self.work / "external.csv")
        evidence.symlink_to(external)
        self.check_package("EVIDENCE_MISSING")

    def test_changed_scope_without_note(self):
        self.note.write_text("# Change request\n", encoding="utf-8")
        self.check_package("SCOPE_CHANGE")

    def test_stale_note(self):
        lines = self.note.read_text(encoding="utf-8").splitlines()
        lines = [
            "+ inputs/absent.csv" if line.startswith("+ ") else line for line in lines
        ]
        self.note.write_text("\n".join(lines) + "\n", encoding="utf-8")
        self.check_package("SCOPE_CHANGE")

    def test_added_nested_input_needs_note(self):
        path = self.package / "inputs" / "late" / "batch.csv"
        path.parent.mkdir()
        path.write_text("item,count\nring,1\n", encoding="utf-8")
        self.check_package("SCOPE_CHANGE")
        with self.note.open("a", encoding="utf-8") as note:
            note.write("\n+ inputs/late/batch.csv\n")
        self.check_package()

    def test_removed_input_needs_note(self):
        original = self.manifest["agreed_inputs"][0]
        (self.package / original).unlink()
        self.check_package("SCOPE_CHANGE")
        with self.note.open("a", encoding="utf-8") as note:
            note.write("\n- " + original + "\n")
        self.check_package()

    def test_replay_reads_files_inside_directory_named_csv(self):
        extra = self.package / "inputs/extra.csv"
        nested = self.package / "inputs/group.csv"
        nested.mkdir()
        extra.rename(nested / "batch.csv")
        result = run_python("convert.py", "--check", cwd=self.package)
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_replay_does_not_skip_an_unreadable_batch_directory(self):
        nested = self.package / "inputs/more"
        nested.mkdir()
        (nested / "batch.csv").write_text("shape,tiles\nbar,1\n", encoding="utf-8")
        nested.chmod(0)
        try:
            result = run_python("convert.py", "--check", cwd=self.package)
        finally:
            nested.chmod(0o700)
        # A privileged reader can still open the batch and must detect the changed count.
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("FAIL:", result.stdout)

    def test_replay_rejects_linked_inputs_and_results(self):
        for name in ("inputs", "inputs/extra.csv", "evidence", "evidence/result.csv"):
            with self.subTest(path=name):
                path = self.package / name
                moved = path.rename(self.work / "moved")
                path.symlink_to(moved, target_is_directory=moved.is_dir())
                result = run_python("convert.py", "--check", cwd=self.package)
                path.unlink()
                moved.rename(path)
                self.assertEqual(result.returncode, 1, result.stdout)
                self.assertIn("FAIL:", result.stdout)

    def test_replay_rejects_named_pipes_without_opening_them(self):
        for name in ("inputs/extra.csv", "evidence/result.csv"):
            with self.subTest(path=name):
                path = self.package / name
                moved = path.rename(self.work / "moved")
                os.mkfifo(path)
                try:
                    result = run_python("convert.py", "--check", cwd=self.package)
                finally:
                    path.unlink()
                    moved.rename(path)
                self.assertEqual(result.returncode, 1, result.stdout)
                self.assertIn("FAIL:", result.stdout)

    def test_printed_csv_round_trips_unicode_and_carriage_returns(self):
        (self.package / "inputs/odd.csv").write_bytes(
            'shape,tiles\r\n"\u25cb\rsmall",0\r\n'.encode("utf-8")
        )
        with (self.package / "evidence/result.csv").open("wb") as stream:
            result = subprocess.run(
                [sys.executable, "-B", "convert.py"],
                cwd=self.package, stdout=stream, stderr=subprocess.PIPE,
                env={**os.environ, "PYTHONIOENCODING": "ascii"}, timeout=10,
            )
        self.assertEqual(result.returncode, 0, result.stderr)
        result = run_python("convert.py", "--check", cwd=self.package)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("4 shape totals", result.stdout)

    def test_csv_replay_detects_edited_result(self):
        step = self.manifest["steps"][0]
        command = [step["script"], *step["args"]]
        result = run_python(*command, cwd=self.package)
        self.assertEqual(result.returncode, 0, result.stdout)

        output = self.package / self.manifest["evidence"][0]
        with output.open(newline="", encoding="utf-8") as stream:
            rows = list(csv.reader(stream))
        rows[1][-1] += "0"
        with output.open("w", newline="", encoding="utf-8") as stream:
            csv.writer(stream, lineterminator="\n").writerows(rows)
        result = run_python(*command, cwd=self.package)
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("differs from the computed tally", result.stdout)


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(HandoffTests)
    outcome = unittest.TestResult()
    suite.run(outcome)
    for _, detail in outcome.failures + outcome.errors:
        print(detail, file=sys.stderr)
    failures = len(outcome.failures) + len(outcome.errors)
    print(f"{outcome.testsRun} tests, {failures} failures, {len(outcome.skipped)} skipped")
    sys.exit(0 if outcome.wasSuccessful() and outcome.testsRun else 1)
