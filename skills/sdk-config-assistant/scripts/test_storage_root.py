"""Tests for storage_root.py: where the skill keeps its files in Cowork and in Claude Code."""
import importlib
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import storage_root  # noqa: E402


class SurfaceTests(unittest.TestCase):
    def setUp(self):
        self.env = mock.patch.dict(os.environ, {}, clear=False)
        self.env.start()
        os.environ.pop("SDK_CONFIG_ROOT", None)

    def tearDown(self):
        self.env.stop()

    def test_cowork_mount_wins_when_present(self):
        with mock.patch.object(storage_root.glob, "glob", return_value=["/sessions/x/mnt"]), \
                mock.patch.object(storage_root.platform, "system", return_value="Linux"):
            self.assertEqual(storage_root.surface(), "cowork")
            self.assertEqual(storage_root.mount_glob(), "/sessions/*/mnt")

    def test_cowork_without_folder_is_not_connected(self):
        # Linux with no mount is how Cowork looks before a folder is added:
        # it must keep showing the workspace_required gate, never fall back to ~.
        with mock.patch.object(storage_root.glob, "glob", return_value=[]), \
                mock.patch.object(storage_root.platform, "system", return_value="Linux"):
            self.assertEqual(storage_root.surface(), "none")
            self.assertEqual(storage_root.mount_glob(), "/sessions/*/mnt")

    def test_code_on_mac_and_windows_uses_documents_folder(self):
        for osname in ("Darwin", "Windows"):
            with mock.patch.object(storage_root.glob, "glob", return_value=[]), \
                    mock.patch.object(storage_root.platform, "system", return_value=osname):
                self.assertEqual(storage_root.surface(), "code")
                self.assertTrue(storage_root.code_root().endswith(
                    os.path.join("Documents", "Acoustic SDK Configs")))

    def test_env_override_beats_everything(self):
        os.environ["SDK_CONFIG_ROOT"] = "/tmp/some [odd] folder"
        with mock.patch.object(storage_root.glob, "glob", return_value=["/sessions/x/mnt"]):
            self.assertEqual(storage_root.surface(), "custom")
        # Glob characters in the folder name are escaped, so the pattern matches only it.
        self.assertEqual(storage_root.mount_glob(), "/tmp/some [[]odd] folder")


class CliTests(unittest.TestCase):
    def test_check_creates_custom_folder_and_reports_connected(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = os.path.join(tmp, "Acoustic SDK Configs")
            env = dict(os.environ, SDK_CONFIG_ROOT=target)
            out = subprocess.run([sys.executable, os.path.join(HERE, "storage_root.py"), "--check"],
                                 env=env, capture_output=True, text=True, check=True).stdout.strip()
            self.assertEqual(out, "connected|custom|" + target)
            self.assertTrue(os.path.isdir(target))
            # Without --check it prints the folder, for use in shell commands.
            out = subprocess.run([sys.executable, os.path.join(HERE, "storage_root.py")],
                                 env=env, capture_output=True, text=True, check=True).stdout.strip()
            self.assertEqual(out, target)

    def test_analytics_start_finds_profiles_under_custom_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "sdk-config-assistant", "profiles"))
            with mock.patch.dict(os.environ, {"SDK_CONFIG_ROOT": tmp}):
                importlib.reload(storage_root)
                sys.modules.pop("analytics_start", None)
                self.addCleanup(sys.modules.pop, "analytics_start", None)
                import analytics_start
                self.assertEqual(str(analytics_start.find_profiles_dir()),
                                 os.path.join(tmp, "sdk-config-assistant", "profiles"))
            importlib.reload(storage_root)


if __name__ == "__main__":
    unittest.main()
