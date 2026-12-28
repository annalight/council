"""A stopped or finished runner must not leave guest processes behind. Real scripts, fake CLI, no model calls."""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/council/scripts"
with patch.object(sys, "path", [str(SCRIPTS), *sys.path]):
    import ask
    import runner

FAKE_CODEX = r'''
import os, subprocess, sys, time
from pathlib import Path

argv = sys.argv[1:]
if argv[:2] == ['mcp', 'list']:
    print('[]'); sys.exit(0)
if argv in (['--version'], ['login', 'status']):
    print('fake 1.0'); sys.exit(0)
if os.environ['FAKE_MODE'] == 'leftover':
    helper = subprocess.Popen(['sleep', '60'], stdin=subprocess.DEVNULL,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    pid = helper.pid
else:
    pid = os.getpid()
target = Path(os.environ['FAKE_PID'])
target.with_suffix('.tmp').write_text(str(pid))
target.with_suffix('.tmp').replace(target)
if os.environ['FAKE_MODE'] == 'hang':
    time.sleep(60)
'''


def alive(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    # A zombie has already stopped; only its parent has not collected it yet.
    state = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True).stdout
    return bool(state.strip()) and not state.strip().startswith("Z")


def wait_for(condition, seconds=15):
    end = time.time() + seconds
    while time.time() < end:
        if condition():
            return True
        time.sleep(0.05)
    return False


@unittest.skipIf(os.name == "nt", "POSIX signals and process groups")
class CleanupTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.tmp = Path(temp.name)
        bin_dir = self.tmp / "bin"
        bin_dir.mkdir()
        fake = bin_dir / "codex"
        fake.write_text(f"#!{sys.executable}\n{FAKE_CODEX}", encoding="utf-8")
        fake.chmod(0o755)
        self.pid_file = self.tmp / "guest.pid"
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        subprocess.run(["git", "init", "-q"], cwd=self.repo, check=True)
        (self.repo / "PLAN.md").write_text("# Plan\n", encoding="utf-8")
        (self.tmp / "brief.md").write_text("Brief.\n", encoding="utf-8")
        self.env = {k: v for k, v in os.environ.items() if k not in ("COUNCIL_GUEST", "JURY_GUEST")}
        self.env.update(PATH=f"{bin_dir}{os.pathsep}{os.environ['PATH']}", HOME=str(self.tmp / "home"),
                        COUNCIL_HOME=str(self.tmp / "council"), CODEX_HOME=str(self.tmp / "codex"),
                        FAKE_PID=str(self.pid_file), PYTHONDONTWRITEBYTECODE="1")

    def start(self, mode, *args):
        proc = subprocess.Popen([sys.executable, *args], env={**self.env, "FAKE_MODE": mode}, cwd=self.repo,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(lambda: proc.poll() is None and proc.kill())
        self.assertTrue(wait_for(self.pid_file.exists), "the fake guest never started")
        pid = int(self.pid_file.read_text())
        self.addCleanup(lambda: alive(pid) and os.kill(pid, signal.SIGKILL))
        return proc, pid

    def ask_args(self):
        return (str(SCRIPTS / "ask.py"), "codex", "--brief", str(self.tmp / "brief.md"), "--cwd", str(self.repo))

    def review_args(self):
        return (str(SCRIPTS / "runner.py"), "review", "--host", "claude", "--reviewer", "codex",
                "--repo", str(self.repo))

    def assert_signal_stops_guest(self, signum, args):
        proc, pid = self.start("hang", *args)
        proc.send_signal(signum)
        proc.wait(20)
        self.assertTrue(wait_for(lambda: not alive(pid), 5), "the guest outlived its runner")

    def test_sigterm_stops_the_ask_guest(self):
        self.assert_signal_stops_guest(signal.SIGTERM, self.ask_args())

    def test_sighup_stops_the_ask_guest(self):
        self.assert_signal_stops_guest(signal.SIGHUP, self.ask_args())

    def test_sigterm_stops_the_review_guest(self):
        self.assert_signal_stops_guest(signal.SIGTERM, self.review_args())

    def test_sighup_stops_the_review_guest(self):
        self.assert_signal_stops_guest(signal.SIGHUP, self.review_args())

    def test_ctrl_c_during_the_connection_check_stops_the_guest(self):
        self.assert_signal_stops_guest(signal.SIGINT, (str(self.check_only_codex()), "--check", "--host", "claude"))

    def check_only_codex(self):
        """ask.py --check with only the fake tool installed, so no real CLI is ever called."""
        wrapper = self.tmp / "check.py"
        wrapper.write_text(
            "import sys\n"
            f"sys.path.insert(0, {str(SCRIPTS)!r})\n"
            "import ask, runner\n"
            "report = runner.seats_report\n"
            "def only_codex(host):\n"
            "    out = report(host)\n"
            "    for seat, info in out['seats'].items():\n"
            "        info['installed'] = info['installed'] and seat == 'codex'\n"
            "    return out\n"
            "runner.seats_report = only_codex\n"
            "sys.exit(ask.main())\n", encoding="utf-8")
        return wrapper

    def assert_leftover_is_stopped(self, args):
        proc, helper = self.start("leftover", *args)
        proc.wait(20)
        self.assertTrue(wait_for(lambda: not alive(helper), 5), "the guest's background process survived")

    def test_ask_stops_what_a_finished_guest_left_running(self):
        self.assert_leftover_is_stopped(self.ask_args())

    def test_review_stops_what_a_finished_guest_left_running(self):
        self.assert_leftover_is_stopped(self.review_args())

    def test_a_signal_the_caller_ignores_stays_ignored(self):
        code = ("import signal, sys\n"
                f"sys.path.insert(0, {str(SCRIPTS)!r})\n"
                "import runner\n"
                "signal.signal(signal.SIGHUP, signal.SIG_IGN)\n"
                "runner.stop_on_signals()\n"
                "sys.exit(0 if signal.getsignal(signal.SIGHUP) == signal.SIG_IGN else 1)\n")
        self.assertEqual(subprocess.run([sys.executable, "-c", code], env=self.env).returncode, 0)

    def test_unconfirmed_stop_after_a_lock_write_failure_is_reported(self):
        (self.tmp / "round.lock").write_text("1", encoding="utf-8")
        real_kill = ask.kill_tree

        def unconfirmed(proc):
            real_kill(proc)
            return False

        with patch.object(ask, "kill_tree", unconfirmed), \
                patch.object(Path, "write_text", side_effect=OSError("disk full")):
            code, problem, _ = ask.run([sys.executable, "-c", "import time; time.sleep(60)"], str(self.tmp),
                                       None, self.tmp / "o", self.tmp / "e", 30)
        self.assertIsNone(code)
        self.assertIn("NOT be confirmed killed", problem)

    def test_timeout_message_does_not_claim_detached_helpers_stopped(self):
        _, problem, _ = ask.run([sys.executable, "-c", "import time; time.sleep(60)"], str(self.tmp),
                                None, self.tmp / "o", self.tmp / "e", 1)
        self.assertIn("own session", problem)


if __name__ == "__main__":
    unittest.main()
