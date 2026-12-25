import hashlib
import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from core.updater import (
    LATEST_RELEASE_URL,
    UpdateManager,
    _is_allowed_release_asset_url,
    parse_stable_version,
)

ROOT = Path(__file__).resolve().parents[1]
HELPER_PATH = ROOT / "packaging" / "tools" / "atlas_update_helper.py"
HELPER_SPEC = importlib.util.spec_from_file_location("atlas_update_helper", HELPER_PATH)
atlas_update_helper = importlib.util.module_from_spec(HELPER_SPEC)
HELPER_SPEC.loader.exec_module(atlas_update_helper)


class FakeResponse:
    def __init__(self, body, url, headers=None):
        self.body = body
        self.url = url
        self.headers = headers or {}

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self, size=-1):
        if size < 0:
            size = len(self.body)
        body, self.body = self.body[:size], self.body[size:]
        return body

    def geturl(self):
        return self.url


class UpdaterTests(unittest.TestCase):
    def test_parse_stable_version_and_asset_url_allowlist(self):
        self.assertEqual(parse_stable_version("v1.2.3"), (1, 2, 3))
        self.assertIsNone(parse_stable_version("1.2.3-rc1"))
        self.assertIsNone(parse_stable_version("01.2.3"))
        self.assertTrue(
            _is_allowed_release_asset_url(
                "https://github.com/Nickolas-Costa/ATLAS/releases/download/v1.2.3/"
                "Atlas-Setup-1.2.3-x64.exe",
                "v1.2.3",
                "Atlas-Setup-1.2.3-x64.exe",
            )
        )
        self.assertFalse(
            _is_allowed_release_asset_url(
                "https://github.com.attacker.invalid/Nickolas-Costa/ATLAS/releases/download/"
                "v1.2.3/Atlas-Setup-1.2.3-x64.exe",
                "v1.2.3",
                "Atlas-Setup-1.2.3-x64.exe",
            )
        )
        self.assertFalse(
            _is_allowed_release_asset_url(
                "https://user@github.com/Nickolas-Costa/ATLAS/releases/download/v1.2.3/"
                "Atlas-Setup-1.2.3-x64.exe",
                "v1.2.3",
                "Atlas-Setup-1.2.3-x64.exe",
            )
        )

    def test_download_requires_published_digest_and_stages_helper(self):
        payload = b"official installer bytes"
        digest = hashlib.sha256(payload).hexdigest()
        release = {
            "tag_name": "v0.5.2",
            "draft": False,
            "prerelease": False,
            "html_url": "https://github.com/Nickolas-Costa/ATLAS/releases/tag/v0.5.2",
            "assets": [{
                "name": "Atlas-Setup-0.5.2-x64.exe",
                "browser_download_url": (
                    "https://github.com/Nickolas-Costa/ATLAS/releases/download/v0.5.2/"
                    "Atlas-Setup-0.5.2-x64.exe"
                ),
                "digest": f"sha256:{digest}",
                "size": len(payload),
            }],
        }

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            helper = root / "Atlas-Updater.exe"
            helper.write_bytes(b"helper")

            def opener(request, timeout=10):
                if request.full_url == LATEST_RELEASE_URL:
                    return FakeResponse(json.dumps(release).encode(), request.full_url)
                return FakeResponse(payload, "https://objects.githubusercontent.com/asset")

            launcher = mock.Mock()
            manager = UpdateManager(
                current_version="0.5.1",
                install_dir=root / "Programs" / "Atlas",
                data_dir=root / "AtlasData",
                helper_path=helper,
                opener=opener,
                signature_verifier=lambda _path: "NotSigned",
                process_launcher=launcher,
                clock=lambda: 1234,
            )
            manager._check_worker(auto_download=True)

            self.assertEqual(manager.get_status()["state"], "scheduled")
            self.assertTrue(manager.get_status()["pending"])
            self.assertTrue(launcher.called)
            installers = list(
                (root / "AtlasData" / "updates").glob("*/Atlas-Setup-0.5.2-x64.exe")
            )
            self.assertEqual(len(installers), 1)
            # O helper roda de uma cópia fora da pasta do app (senão o instalador
            # não consegue sobrescrevê-lo e aborta com código 5).
            launched = Path(launcher.call_args.args[0][0])
            self.assertEqual(launched.parent, (root / "AtlasData" / "updates").resolve())
            self.assertTrue(launched.name.startswith("helper-"))
            self.assertTrue(launched.is_file())

            quit_app = mock.Mock()
            manager.quit_callback = quit_app
            with mock.patch("core.updater.threading.Timer") as timer:
                timer.side_effect = lambda _delay, fn: SimpleNamespace(start=fn)
                status = manager.install_now()
            self.assertEqual(status["state"], "installing")
            quit_app.assert_called_once()
            self.assertEqual(len(list((root / "AtlasData").glob("update-relaunch-*"))), 1)

    def test_download_digest_mismatch_never_launches_helper(self):
        payload = b"installer bytes"
        release = {
            "tag_name": "v0.5.2",
            "draft": False,
            "prerelease": False,
            "assets": [{
                "name": "Atlas-Setup-0.5.2-x64.exe",
                "browser_download_url": (
                    "https://github.com/Nickolas-Costa/ATLAS/releases/download/v0.5.2/"
                    "Atlas-Setup-0.5.2-x64.exe"
                ),
                "digest": "sha256:" + ("0" * 64),
                "size": len(payload),
            }],
        }

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            helper = root / "Atlas-Updater.exe"
            helper.write_bytes(b"helper")

            def opener(request, timeout=10):
                if request.full_url == LATEST_RELEASE_URL:
                    return FakeResponse(json.dumps(release).encode(), request.full_url)
                return FakeResponse(payload, "https://objects.githubusercontent.com/asset")

            launcher = mock.Mock()
            manager = UpdateManager(
                current_version="0.5.1",
                install_dir=root / "Programs" / "Atlas",
                data_dir=root / "AtlasData",
                helper_path=helper,
                opener=opener,
                signature_verifier=lambda _path: "NotSigned",
                process_launcher=launcher,
            )
            with self.assertLogs(level="ERROR"):
                manager._check_worker(auto_download=True)

            self.assertEqual(manager.get_status()["state"], "error")
            self.assertFalse(launcher.called)

    def test_helper_rejects_install_paths_outside_per_user_atlas(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            local = root / "LocalAppData"
            data = local / "Atlas"
            args = SimpleNamespace(
                install_dir=str(local / "Programs" / "Atlas"),
                data_dir=str(data),
                installer=str(
                    data / "updates" / ("a" * 32) / "Atlas-Setup-1.2.3-x64.exe"
                ),
                cancel_file=str(data / ("update-cancel-" + ("a" * 32))),
                sha256="a" * 64,
                parent_pid=12345,
            )
            with mock.patch.dict(
                os.environ,
                {"LOCALAPPDATA": str(local), "ATLAS_DATA_DIR": str(data)},
            ):
                self.assertEqual(
                    atlas_update_helper._resolve_expected_paths(args)[0],
                    (local / "Programs" / "Atlas").resolve(),
                )
                args.install_dir = str(root / "arbitrary")
                with self.assertRaises(ValueError):
                    atlas_update_helper._resolve_expected_paths(args)

    def test_helper_revalidates_installer_after_waiting_for_atlas(self):
        payload = b"verified installer"
        digest = hashlib.sha256(payload).hexdigest()

        with tempfile.TemporaryDirectory() as tmp:
            local = Path(tmp) / "LocalAppData"
            data = local / "Atlas"
            transaction = data / "updates" / ("b" * 32)
            transaction.mkdir(parents=True)
            installer = transaction / "Atlas-Setup-1.2.3-x64.exe"
            installer.write_bytes(payload)
            args = SimpleNamespace(
                install_dir=str(local / "Programs" / "Atlas"),
                data_dir=str(data),
                installer=str(installer),
                cancel_file=str(data / ("update-cancel-" + ("b" * 32))),
                sha256=digest,
                parent_pid=12345,
            )

            def change_installer(_handle, _cancel_file):
                installer.write_bytes(b"changed after validation")
                return True

            with (
                mock.patch.dict(
                    os.environ,
                    {"LOCALAPPDATA": str(local), "ATLAS_DATA_DIR": str(data)},
                ),
                mock.patch.object(atlas_update_helper, "_verify_parent_process", return_value=None),
                mock.patch.object(
                    atlas_update_helper, "_wait_for_exit", side_effect=change_installer
                ),
                mock.patch.object(atlas_update_helper.subprocess, "run") as run_installer,
            ):
                with self.assertRaises(ValueError):
                    atlas_update_helper.apply_update(args)
            run_installer.assert_not_called()

    def test_install_now_without_pending_update_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manager = UpdateManager(
                current_version="0.5.1",
                install_dir=root / "Programs" / "Atlas",
                data_dir=root / "AtlasData",
                helper_path=root / "helper.exe",
            )
            with self.assertRaises(ValueError):
                manager.install_now()

    def test_helper_waits_for_atlas_windows_then_installs_and_relaunches(self):
        payload = b"verified installer"
        digest = hashlib.sha256(payload).hexdigest()
        with tempfile.TemporaryDirectory() as tmp:
            local = Path(tmp) / "LocalAppData"
            data = local / "Atlas"
            transaction = data / "updates" / ("c" * 32)
            transaction.mkdir(parents=True)
            installer = transaction / "Atlas-Setup-1.2.3-x64.exe"
            installer.write_bytes(payload)
            cancel = data / ("update-cancel-" + ("c" * 32))
            (data / ("update-relaunch-" + ("c" * 32))).write_text("relaunch")
            args = SimpleNamespace(
                install_dir=str(local / "Programs" / "Atlas"),
                data_dir=str(data),
                installer=str(installer),
                cancel_file=str(cancel),
                sha256=digest,
                parent_pid=12345,
            )
            held = iter([True, False])
            with (
                mock.patch.dict(os.environ, {"LOCALAPPDATA": str(local), "ATLAS_DATA_DIR": str(data)}),
                mock.patch.object(atlas_update_helper, "_verify_parent_process", return_value=None),
                mock.patch.object(atlas_update_helper, "_atlas_mutex_held", side_effect=lambda: next(held)),
                mock.patch.object(atlas_update_helper.time, "sleep"),
                mock.patch.object(atlas_update_helper.subprocess, "run",
                                  return_value=SimpleNamespace(returncode=0)) as run_installer,
                mock.patch.object(atlas_update_helper.subprocess, "Popen") as relaunch,
            ):
                self.assertEqual(atlas_update_helper.apply_update(args), 0)
            command = run_installer.call_args.args[0]
            self.assertIn("/SILENT", command)
            self.assertNotIn("/VERYSILENT", command)
            self.assertEqual(Path(run_installer.call_args.kwargs["cwd"]), transaction.resolve())
            self.assertEqual(Path(relaunch.call_args.args[0][0]).name, "Atlas.exe")
            self.assertFalse(installer.exists())
            self.assertFalse((data / ("update-relaunch-" + ("c" * 32))).exists())
            result = json.loads((data / "update-result.json").read_text(encoding="utf-8"))
            self.assertEqual(result["status"], "installed")

    def test_helper_postpones_when_user_cancels_while_atlas_is_open(self):
        payload = b"verified installer"
        digest = hashlib.sha256(payload).hexdigest()
        with tempfile.TemporaryDirectory() as tmp:
            local = Path(tmp) / "LocalAppData"
            data = local / "Atlas"
            transaction = data / "updates" / ("d" * 32)
            transaction.mkdir(parents=True)
            installer = transaction / "Atlas-Setup-1.2.3-x64.exe"
            installer.write_bytes(payload)
            args = SimpleNamespace(
                install_dir=str(local / "Programs" / "Atlas"),
                data_dir=str(data),
                installer=str(installer),
                cancel_file=str(data / ("update-cancel-" + ("d" * 32))),
                sha256=digest,
                parent_pid=12345,
            )
            with (
                mock.patch.dict(os.environ, {"LOCALAPPDATA": str(local), "ATLAS_DATA_DIR": str(data)}),
                mock.patch.object(atlas_update_helper, "_verify_parent_process", return_value=None),
                mock.patch.object(atlas_update_helper, "_atlas_mutex_held", return_value=True),
                mock.patch.object(atlas_update_helper, "_ask_retry", return_value=False),
                mock.patch.object(atlas_update_helper, "MUTEX_WAIT_SECONDS", 0),
                mock.patch.object(atlas_update_helper.subprocess, "run") as run_installer,
            ):
                self.assertEqual(atlas_update_helper._wait_for_other_instances(0), False)
                self.assertEqual(atlas_update_helper.apply_update(args), 0)
            run_installer.assert_not_called()
            self.assertFalse(installer.exists())

    def test_startup_purges_leftovers_but_keeps_files_of_running_helper(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = root / "AtlasData"
            updates = data / "updates"
            stale, busy = "a" * 32, "b" * 32
            for txid in (stale, busy):
                (updates / txid).mkdir(parents=True)
                (updates / txid / "Atlas-Setup-0.9.5-x64.exe").write_bytes(b"installer")
                (data / f"update-cancel-{txid}").write_text("x")
                (data / f"update-relaunch-{txid}").write_text("x")
            (updates / f"helper-{stale}.exe").write_bytes(b"helper")
            (updates / f"helper-{busy}.exe").write_bytes(b"helper")
            (data / "update-state.json").write_text("{}")
            (data / "update-result.json").write_text("{}")

            real_unlink = Path.unlink

            def unlink(path, *args, **kwargs):
                if path.name == f"helper-{busy}.exe":
                    raise PermissionError("helper em execução")
                return real_unlink(path, *args, **kwargs)

            with mock.patch.object(Path, "unlink", unlink):
                UpdateManager(
                    current_version="0.9.5",
                    install_dir=root / "Programs" / "Atlas",
                    data_dir=data,
                    helper_path=root / "Atlas-Updater.exe",
                )

            self.assertFalse((updates / stale).exists())
            self.assertFalse((updates / f"helper-{stale}.exe").exists())
            self.assertFalse((data / f"update-cancel-{stale}").exists())
            self.assertFalse((data / f"update-relaunch-{stale}").exists())
            self.assertTrue((updates / busy / "Atlas-Setup-0.9.5-x64.exe").exists())
            self.assertTrue((data / f"update-relaunch-{busy}").exists())
            self.assertTrue((data / f"update-cancel-{busy}").exists())
            self.assertTrue((data / "update-state.json").exists())
            self.assertTrue((data / "update-result.json").exists())


if __name__ == "__main__":
    unittest.main()
