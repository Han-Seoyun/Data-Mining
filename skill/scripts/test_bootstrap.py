"""Environment bootstrap tests. No package installation or model calls."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import bootstrap
import reproduce


class BootstrapTests(unittest.TestCase):
    def test_current_ready_interpreter_is_reused(self):
        with patch.object(bootstrap, "interpreter", return_value=(True, True)) as check, \
             patch.object(bootstrap, "install") as install:
            self.assertEqual(bootstrap.ensure(Path("work")), Path(bootstrap.sys.executable))
        check.assert_called_once_with(Path(bootstrap.sys.executable))
        install.assert_not_called()

    def test_ready_alternate_prevents_install(self):
        alternate = Path("local-3.12")
        with patch.object(bootstrap, "candidates", return_value=[alternate]), \
             patch.object(bootstrap, "interpreter", side_effect=[(False, False), (True, True)]), \
             patch.object(bootstrap, "install") as install:
            self.assertEqual(bootstrap.ensure(Path("work")), alternate)
            install.assert_not_called()

    def test_local_python_builds_external_environment(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            current = Path("current-python")
            python312 = Path("python312")
            environment = root / "unique" / "venv"
            target = environment / bootstrap.venv_python_name()
            with patch.object(bootstrap.sys, "executable", str(current)), \
                 patch.object(bootstrap, "interpreter", side_effect=[(False, False), (True, False), (True, True)]), \
                 patch.object(bootstrap, "candidates", return_value=[python312]), \
                 patch.object(bootstrap, "transport_available", return_value=True), \
                 patch.object(bootstrap, "environment_folder", return_value=environment), \
                 patch("scratch.configure", return_value=root) as configure, \
                 patch.object(bootstrap, "install") as install:
                selected = bootstrap.ensure(root)
            self.assertEqual(selected, target)
            configure.assert_called_once_with(min_free=2 * 1024**3)
            install.assert_called_once_with(python312, environment)

    def test_missing_transport_does_not_install(self):
        with patch.object(bootstrap, "interpreter", side_effect=[(False, False), (True, False)]), \
             patch.object(bootstrap, "candidates", return_value=[Path("python312")]), \
             patch.object(bootstrap, "transport_available", return_value=False), \
             patch.object(bootstrap, "install") as install:
            with self.assertRaisesRegex(RuntimeError, "authentication"):
                bootstrap.ensure(Path("work"))
        install.assert_not_called()

    def test_opt_out_never_installs(self):
        with patch.dict(os.environ, {bootstrap.OPT_OUT: "1"}), \
             patch.object(bootstrap, "interpreter", return_value=(True, False)), \
             patch.object(bootstrap, "install") as install:
            with self.assertRaisesRegex(RuntimeError, bootstrap.OPT_OUT):
                bootstrap.ensure(Path("work"))
        install.assert_not_called()

    def test_missing_python_312_is_actionable(self):
        with patch.object(bootstrap, "interpreter", return_value=(False, False)), \
             patch.object(bootstrap, "candidates", return_value=[]):
            with self.assertRaisesRegex(RuntimeError, "Python 3.12"):
                bootstrap.ensure(Path("work"))

    def test_generate_relaunches_before_creating_a_job(self):
        alternate = Path("alternate-python").resolve()
        with patch("scratch.configure", return_value=Path("work")), \
             patch.object(bootstrap, "ensure", return_value=alternate), \
             patch.object(reproduce.tempfile, "mkdtemp") as create_job, \
             patch.object(reproduce.subprocess, "run") as launch:
            launch.return_value.returncode = 7
            self.assertEqual(reproduce.main(["--generate"]), 7)
        create_job.assert_not_called()
        command = launch.call_args.args[0]
        self.assertEqual(Path(command[0]), alternate)
        self.assertEqual(command[-1], "--generate")

    def test_offline_check_never_enters_bootstrap(self):
        with patch("scratch.configure", return_value=Path("work")), \
             patch.object(bootstrap, "ensure") as ensure, \
             patch.object(reproduce.tempfile, "mkdtemp", return_value="offline-job"), \
             patch.object(reproduce.subprocess, "run") as launch, \
             patch("builtins.print"):
            launch.return_value.returncode = 0
            self.assertEqual(reproduce.main([]), 0)
        ensure.assert_not_called()
        self.assertEqual(launch.call_args.args[0][-2], "check")


if __name__ == "__main__":
    unittest.main()
