"""El hook de vuelo.py: frena la fila al terminar el turno y la devuelve cuando la sesión sigue.
Uso: python3 -m unittest discover -s tests -p 'test_*.py'"""
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "skill"))
import maestro  # noqa: E402
import vuelo  # noqa: E402


class Hook(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.sent = []
        for p in (mock.patch.dict(os.environ, {"HOME": tmp.name, "BM_SESSION_ID": "s-1", "CLAUDE_CODE_HOST_SESSION_ID": ""}),
                  mock.patch.object(maestro, "config", lambda: {"BM_SECRET": "x"}),
                  mock.patch.object(maestro, "rpc", lambda name, body: self.sent.append((name, body["p_estado"] if "p_estado" in body else None)))):
            p.start()
            self.addCleanup(p.stop)

    def cli(self, *args):
        with mock.patch.object(sys, "stdout", io.TextIOWrapper(io.BytesIO())):
            self.assertEqual(vuelo.main(list(args)), 0)

    def event(self, name):
        with mock.patch.object(sys, "stdin", io.StringIO(json.dumps({"hook_event_name": name}))):
            self.cli("hook")

    def states(self):
        return [s for _, s in self.sent]

    def test_stop_blocks_and_activity_resumes(self):
        self.cli("anotar", "hace", "sigue", "--titulo", "T")
        for name in ("PostToolUse", "Stop", "Stop", "UserPromptSubmit", "PostToolUse"):
            self.event(name)
        self.assertEqual(self.states(), ["trabajando", "esperando", "trabajando"])

    def test_a_row_set_to_waiting_by_hand_stays(self):
        self.cli("anotar", "hace", "sigue", "--titulo", "T", "--estado", "esperando")
        self.event("Stop")
        self.event("PostToolUse")
        self.assertEqual(self.states(), ["esperando"])

    def test_a_session_without_a_row_or_closed_sends_nothing(self):
        self.event("Stop")
        self.cli("anotar", "hace", "sigue", "--titulo", "T")
        self.cli("cerrar")
        self.event("Stop")
        self.assertEqual([n for n, _ in self.sent], ["bm_vuelo_anotar", "bm_vuelo_cerrar"])


if __name__ == "__main__":
    unittest.main()
