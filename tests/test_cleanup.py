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


    def host(self, body):
        """Run test code in its own process, so that real signals cannot reach the test run."""
        code = ("import os, signal, subprocess, sys, time\n"
                "from pathlib import Path\n"
                f"sys.path.insert(0, {str(SCRIPTS)!r})\n"
                "import ask, runner\n"
                f"tmp = Path({str(self.tmp)!r})\n"
                "runner.stop_on_signals()\n" + body)
        return subprocess.run([sys.executable, "-c", code], env=self.env, capture_output=True, text=True, timeout=30)

    def assert_early_signal_stops_guest(self, call):
        done = self.host(
            "class Early(subprocess.Popen):\n"
            "    def __init__(self, *args, **kwargs):\n"
            "        super().__init__(*args, **kwargs)\n"
            "        (tmp / 'guest.pid').write_text(str(self.pid))\n"
            "        os.kill(os.getpid(), signal.SIGTERM)\n"     # before the caller holds the handle
            "        time.sleep(0.1)\n"
            "subprocess.Popen = Early\n"
            "try:\n"
            f"    {call}\n"
            "except (KeyboardInterrupt, runner.RunError):\n"
            "    pass\n")
        pid = int(self.pid_file.read_text())
        self.addCleanup(lambda: alive(pid) and os.kill(pid, signal.SIGKILL))
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertTrue(wait_for(lambda: not alive(pid), 5), "the guest outlived its runner")

    def test_a_signal_while_the_ask_guest_starts_still_stops_it(self):
        self.assert_early_signal_stops_guest("ask.run(['sleep', '60'], str(tmp), None, tmp / 'o', tmp / 'e', 30)")

    def test_a_signal_while_the_review_guest_starts_still_stops_it(self):
        self.assert_early_signal_stops_guest("runner.execute(['sleep', '60'], '', tmp, tmp, 30)")

    def test_cleanup_reaches_the_group_of_a_guest_that_already_exited(self):
        guest = subprocess.Popen(["sh", "-c", "sleep 60 >/dev/null 2>&1 & echo $!"], stdout=subprocess.PIPE,
                                 text=True, start_new_session=True)
        helper = int(guest.stdout.readline())
        guest.stdout.close()
        guest.wait()
        self.addCleanup(lambda: alive(helper) and os.kill(helper, signal.SIGKILL))
        self.assertTrue(ask.kill_tree(guest))
        self.assertTrue(wait_for(lambda: not alive(helper), 5), "the helper survived")

    def test_review_cleans_up_even_if_the_lock_cannot_be_removed(self):
        code = ("import subprocess; from pathlib import Path; "
                "p = subprocess.Popen(['sleep', '60'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); "
                f"Path({str(self.pid_file)!r}).write_text(str(p.pid))")
        with patch.object(Path, "unlink", side_effect=OSError("read-only folder")):
            with self.assertRaises(OSError):
                runner.execute([sys.executable, "-c", code], "", self.tmp, self.tmp, 30)
        helper = int(self.pid_file.read_text())
        self.addCleanup(lambda: alive(helper) and os.kill(helper, signal.SIGKILL))
        self.assertTrue(wait_for(lambda: not alive(helper), 5), "the helper survived")

    def test_later_signals_do_not_cut_the_cleanup_short(self):
        done = self.host(
            "try:\n"
            "    os.kill(os.getpid(), signal.SIGTERM); time.sleep(1)\n"
            "except KeyboardInterrupt:\n"
            "    for later in (signal.SIGHUP, signal.SIGINT):\n"
            "        os.kill(os.getpid(), later); time.sleep(0.2)\n")
        self.assertEqual(done.returncode, 0, done.stderr)


class CheckWaitTests(unittest.TestCase):
    def test_check_waits_in_short_steps_so_that_ctrl_c_is_seen(self):
        # Windows with Python 3.10 cannot deliver Ctrl+C while a join without a timeout blocks.
        waits = []
        join = ask.threading.Thread.join

        def record(thread, timeout=None):
            waits.append(timeout)
            join(thread, timeout)

        with tempfile.TemporaryDirectory() as home, \
                patch.dict(os.environ, {"COUNCIL_HOME": home}), \
                patch.object(ask.plan_runner, "seats_report", return_value={
                    "seats": {s: {"installed": s == "codex", "signed_in": True, "works": None}
                              for s in ask.plan_runner.PROVIDERS},
                    "default_guest": None, "usable_guests": [], "same_family_fallback": False,
                    "needs_setup": False}), \
                patch.object(ask, "work", side_effect=lambda a: time.sleep(0.5) or {"ok": True}), \
                patch.object(ask.threading.Thread, "join", record):
            ask.check(ask.argparse.Namespace(host="claude", timeout=5), lambda argv: None)
        self.assertTrue(waits)
        self.assertNotIn(None, waits)

if __name__ == "__main__":
    unittest.main()
