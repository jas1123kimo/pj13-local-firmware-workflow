import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import workflow as w


class TestWorkflow(unittest.TestCase):
    def check_run(self, mode, count, ready, once=False):
        with tempfile.TemporaryDirectory() as d:
            report, folder = w.run(mode, "mock", once, Path(d))
            self.assertEqual(len(report["attempts"]), count)
            self.assertEqual(report["status"], "READY_FOR_REVIEW" if ready else "HOLD")
            self.assertEqual((folder / "candidate.h").exists(), ready)
            self.assertEqual(json.loads((folder / "report.json").read_text()), report)
            return report

    def test_pass(self):
        self.check_run("pass", 1, True)

    def test_retry(self):
        self.check_run("retry", 2, True)

    def test_limit(self):
        self.check_run("fail", 3, False)

    def test_once(self):
        self.check_run("retry", 1, False, True)

    def test_invalid(self):
        for bad in [0, True, 1.5, 65536, "63;"]:
            with self.assertRaises(ValueError):
                w.validate(json.dumps(dict(program_ticks=bad, erase_ticks=201)))

    @patch("workflow.propose", return_value="bad JSON")
    def test_no_build(self, mock):
        with patch("workflow.verify") as build:
            self.check_run("local", 1, False)
            build.assert_not_called()

    @patch("workflow.urllib.request.build_opener")
    def test_feedback(self, client):
        from io import BytesIO
        def reply(mode):
            data = dict(choices=[dict(message=dict(content=w.propose(mode, "", "")))])
            return BytesIO(json.dumps(data).encode())
        api = client.return_value.open
        api.side_effect = [reply("fail"), reply("pass")]
        self.check_run("local", 2, True)
        self.assertIn("actual_us=1240 FAIL", api.call_args.args[0].data.decode())
