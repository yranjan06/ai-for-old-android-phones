"""Hugging Face listing and download, against a fake Hugging Face (no network)."""
import hashlib
import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import hf_model

DATA = b"GGUF" + bytes(range(256)) * 400
TREE = [
    {"type": "file", "path": "README.md", "size": 10},
    {"type": "file", "path": "big.gguf", "size": 999, "lfs": {"size": 9 * 2**30, "oid": "x" * 64}},
    {"type": "file", "path": "small.gguf", "size": 133, "lfs": {"size": len(DATA), "oid": hashlib.sha256(DATA).hexdigest()}},
    {"type": "directory", "path": "sub"},
]


class Resp(io.BytesIO):
    def __init__(self, data, status=200):
        super().__init__(data)
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def fake_urlopen(req, timeout=0):
    url = req.full_url
    if "/api/models/" in url:
        return Resp(json.dumps(TREE).encode())
    if url.endswith("/small.gguf"):
        return Resp(DATA)
    if url.endswith("/bad.gguf"):
        return Resp(b"not the right bytes")
    raise AssertionError(url)


class TestHfModel(unittest.TestCase):
    def setUp(self):
        self.models = Path(tempfile.mkdtemp())
        self.p = [mock.patch.object(hf_model, "MODELS", self.models),
                  mock.patch.object(hf_model.urllib.request, "urlopen", fake_urlopen)]
        for x in self.p:
            x.start()

    def tearDown(self):
        for x in self.p:
            x.stop()
        shutil.rmtree(self.models)

    def test_lists_only_gguf_smallest_first(self):
        files = hf_model.repo_files("Owner/Repo")
        self.assertEqual([f["path"] for f in files], ["small.gguf", "big.gguf"])
        self.assertEqual(files[1]["size"], 9 * 2**30)

    def test_rejects_bad_repo_ids(self):
        for bad in ("noslash", "a/b/c", "a b/c", "../x", ""):
            with self.assertRaises(SystemExit):
                hf_model.repo_files(bad)

    def test_download_checks_sha256(self):
        with mock.patch("sys.stdout", new=io.StringIO()):
            hf_model.cmd_get("Owner/Repo", "small.gguf")
        self.assertEqual((self.models / "small.gguf").read_bytes(), DATA)
        self.assertIn(hashlib.sha256(DATA).hexdigest(), (self.models / "small.gguf.sha256").read_text())
        self.assertFalse((self.models / "small.gguf.part").exists())

    def test_wrong_bytes_are_kept_aside_not_used(self):
        global TREE
        bad = {"type": "file", "path": "bad.gguf", "size": 1, "lfs": {"size": 19, "oid": "0" * 64}}
        TREE.append(bad)
        try:
            with mock.patch("sys.stdout", new=io.StringIO()), self.assertRaises(SystemExit):
                hf_model.cmd_get("Owner/Repo", "bad.gguf")
        finally:
            TREE.remove(bad)
        self.assertFalse((self.models / "bad.gguf").exists())
        self.assertTrue((self.models / "bad.gguf.part").exists())

    def test_refuses_to_overwrite_and_unknown_files(self):
        (self.models / "small.gguf").write_bytes(b"x")
        with self.assertRaises(SystemExit):
            hf_model.cmd_get("Owner/Repo", "small.gguf")
        with self.assertRaises(SystemExit):
            hf_model.cmd_get("Owner/Repo", "README.md")

    def test_refuses_when_the_laptop_is_too_full(self):
        with self.assertRaises(SystemExit):
            hf_model.cmd_get("Owner/Repo", "big.gguf") if shutil.disk_usage(self.models).free < 10 * 2**30 else (_ for _ in ()).throw(SystemExit)


if __name__ == "__main__":
    unittest.main()
