import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from ollama_setup import inspection, network, platforms, workflow


class WindowsPlatformTests(unittest.TestCase):
    def test_windows_arm64_reviews_the_official_per_user_installer(self):
        release = "v1.2.3"
        url = f"https://github.com/ollama/ollama/releases/download/{release}/OllamaSetup.exe"
        asset = {
            "name": "OllamaSetup.exe",
            "browser_download_url": url,
            "digest": "sha256:" + "a" * 64,
            "size": 1234,
        }
        models = {"inference_model": "local:chat", "embedding_model": "local:embed"}
        with (
            tempfile.TemporaryDirectory() as home,
            patch.dict(os.environ, {"LOCALAPPDATA": home}),
            patch.object(Path, "home", return_value=Path(home)),
            patch.object(platforms.platform, "system", return_value="Windows"),
            patch.object(platforms.platform, "machine", return_value="ARM64"),
            patch.object(
                platforms.sys,
                "getwindowsversion",
                return_value=SimpleNamespace(build=26100),
                create=True,
            ),
            patch.object(inspection, "runtime_status", return_value=""),
            patch.object(platforms.shutil, "which", return_value=None),
            patch.object(inspection, "model_size", return_value=100),
            patch.object(
                inspection, "read_json", return_value={"tag_name": release, "assets": [asset]}
            ) as read,
        ):
            review = inspection.inspect({**models, "include_release": True}, Mock())
            read.assert_called_once_with(network.RELEASE_API)
            self.assertEqual((review["platform"], review["architecture"]), ("windows", "arm64"))
            self.assertEqual(review["runtime_state"], "missing")
            self.assertTrue(review["native_approval_required"])
            self.assertEqual(review["install_path"], str(Path(home) / "Programs" / "Ollama"))
            self.assertEqual(
                (
                    review["asset_name"],
                    review["asset_url"],
                    review["asset_sha256"],
                    review["asset_bytes"],
                ),
                ("OllamaSetup.exe", url, asset["digest"], asset["size"]),
            )
            self.assertEqual({key: review[key] for key in models}, models)
            self.assertEqual(workflow.validate_plan(review), "windows")
            with self.assertRaises(network.SetupUnavailable):
                workflow.validate_plan({**review, "architecture": "amd64"})
            read.return_value = {
                "tag_name": release,
                "assets": [
                    {
                        **asset,
                        "name": "ollama-windows-amd64.zip",
                        "browser_download_url": url.replace(
                            "OllamaSetup.exe", "ollama-windows-amd64.zip"
                        ),
                    }
                ],
            }
            with self.assertRaises(network.SetupUnavailable):
                inspection.inspect({**models, "include_release": True}, Mock())

    def test_windows_architecture_and_build_boundaries(self):
        for machine, build, expected in (
            ("ARM64", 19045, ("windows", "arm64")),
            ("AMD64", 19045, ("windows", "amd64")),
            ("ARM64", 19044, ("unsupported", "arm64")),
            ("ARM", 26100, ("unsupported", "unsupported")),
        ):
            with (
                self.subTest(machine=machine, build=build),
                patch.object(platforms.platform, "system", return_value="Windows"),
                patch.object(platforms.platform, "machine", return_value=machine),
                patch.object(
                    platforms.sys,
                    "getwindowsversion",
                    return_value=SimpleNamespace(build=build),
                    create=True,
                ),
            ):
                self.assertEqual(platforms.host(), expected)
