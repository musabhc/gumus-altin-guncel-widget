import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import main
from piyasa import windows


class TestSingleInstance(unittest.TestCase):
    def setUp(self):
        # Never compete with the user's running application.
        self.name = rf"Local\PiyasaWidget-test-{uuid4()}"
        self.enterContext(patch.object(windows, "_INSTANCE_MUTEX", self.name))

    def test_duplicate_launch_skips_widget_and_normal_exit_allows_relaunch(self):
        with patch("piyasa.widget.main") as run:
            with windows.single_instance() as primary:
                self.assertTrue(primary)
                main.main()
                run.assert_not_called()
            main.main()
            main.main()
            self.assertEqual(run.call_count, 2)

    def test_other_process_is_blocked_during_widget_run(self):
        def check_second_launch():
            result = subprocess.run(
                [sys.executable, "-B", "-c", """
import sys
from piyasa import windows
windows._INSTANCE_MUTEX = sys.argv[1]
with windows.single_instance() as primary:
    sys.exit(1 if primary else 0)
""", self.name],
                cwd=Path(__file__).resolve().parents[1],
                timeout=15,
            )
            self.assertEqual(result.returncode, 0)

        with patch("piyasa.widget.main", side_effect=check_second_launch) as run:
            main.main()
            run.assert_called_once_with()

    def test_failed_startup_allows_retry(self):
        with patch("piyasa.widget.main", side_effect=[RuntimeError("startup"), None]) as run:
            with self.assertRaisesRegex(RuntimeError, "startup"):
                main.main()
            main.main()
            self.assertEqual(run.call_count, 2)
