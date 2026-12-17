"""Builds a tiny fake benchmark, then loads it with the download step faked. No network."""
import csv
import json
import math
import os
import shutil
import struct
import sys
import tempfile
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import upload
from asr_utils.data import asr_data
from asr_utils.data import data as loader


def _clip(folder, text="نص تجريبي", seconds=1.0):
    folder.mkdir(parents=True)
    with wave.open(str(folder / "audio.wav"), "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(16000)
        w.writeframes(b"".join(struct.pack("<h", int(9000 * math.sin(i / 9))) for i in range(int(16000 * seconds))))
    if text is not None:
        (folder / "transcription.txt").write_text(text + "\n", encoding="utf-8")


def _build(tmp):
    """Two benchmarks: "demo" (manifest, clip 2 missing on purpose) and "bare" (no manifest)."""
    root, out = tmp / "root", tmp / "out"
    out.mkdir()
    for n, seconds in ((1, 1.0), (3, 2.0), (10, 3.0)):
        _clip(root / "demo" / f"clip{n}", f"جملة {n}", seconds)
    with (root / "demo/manifest.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["clip", "source_id", "subset", "source_audio", "gender"])
        w.writerows([["clip1", "orig_a", "Egypt", "/old/a.wav", "female"], ["clip3", "orig_b", "Yemen", "/old/b.wav", ""],
                     ["clip10", "orig_c", "Egypt", "/old/c.wav", "male"]])
    _clip(root / "bare" / "clip1")
    index = {n: upload.build(n, {"folder": n, "metadata": m}, root, out)
             for n, m in (("demo", {"title": "Demo"}), ("bare", {}))}
    (out / "metadata.json").write_text(json.dumps(index), encoding="utf-8")
    return root, out, index


def _with_fake_hub(fn):
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        root, out, index = _build(tmp)
        calls = []

        def fake_download(repo_id, filename, repo_type=None, local_dir=None):
            calls.append(filename)
            if local_dir is None:
                return str(out / filename)
            Path(local_dir).mkdir(parents=True, exist_ok=True)
            return shutil.copy(out / filename, Path(local_dir) / filename)

        original, loader.hf_hub_download = loader.hf_hub_download, fake_download
        os.environ["ASR_DATA_CACHE"] = str(tmp / "cache")
        try:
            fn(root, out, index, calls)
        finally:
            loader.hf_hub_download = original
            del os.environ["ASR_DATA_CACHE"]


def _raises(error, fn, *args):
    try:
        fn(*args)
    except error as e:
        return str(e) or True
    return False


def test_load_shape_and_sample_metadata():
    def check(root, out, index, calls):
        demo = asr_data("demo")["demo"]
        assert [s["text"] for s in demo["data"]] == ["جملة 1", "جملة 3", "جملة 10"]     # numeric clip order
        assert demo["data"][0]["metadata"] == {
            "original_name": "orig_a", "subset": "Egypt", "gender": "female", "duration_seconds": 1.0}
        assert "gender" not in demo["data"][1]["metadata"]      # an empty cell is left out
        assert Path(demo["data"][0]["audio_path"]).read_bytes() == (root / "demo/clip1/audio.wav").read_bytes()
        meta = demo["metadata"]
        assert meta["title"] == "Demo" and meta["samples"] == 3 and meta["mean_seconds"] == 2.0
        assert meta["subsets"]["Egypt"]["samples"] == 2
    _with_fake_hub(check)


def test_benchmark_without_manifest_has_empty_sample_metadata():
    def check(root, out, index, calls):
        bare = asr_data("bare")["bare"]
        assert bare["data"][0]["metadata"] == {}
        assert bare["metadata"]["samples"] == 1
    _with_fake_hub(check)


def test_several_all_and_bad_names():
    def check(root, out, index, calls):
        assert list(asr_data("bare", "demo")) == ["bare", "demo"]
        assert set(asr_data("all")) == {"demo", "bare"}
        assert "available" in _raises(ValueError, asr_data, "nope")
        assert _raises(ValueError, asr_data)
    _with_fake_hub(check)


def test_second_load_uses_the_cache_and_an_update_downloads_again():
    def check(root, out, index, calls):
        asr_data("demo"), asr_data("demo")
        assert calls.count("demo.zip") == 1
        (root / "demo/clip1/transcription.txt").write_text("نص جديد", encoding="utf-8")
        index["demo"] = upload.build("demo", {"folder": "demo", "metadata": {}}, root, out)
        (out / "metadata.json").write_text(json.dumps(index), encoding="utf-8")
        assert asr_data("demo")["demo"]["data"][0]["text"] == "نص جديد"
        assert calls.count("demo.zip") == 2
    _with_fake_hub(check)


def test_build_is_deterministic():
    def check(root, out, index, calls):
        again = upload.build("demo", {"folder": "demo", "metadata": {"title": "Demo"}}, root, out)
        assert again == index["demo"]
    _with_fake_hub(check)


def test_missing_text_stops_the_build():
    with tempfile.TemporaryDirectory() as d:
        _clip(Path(d) / "demo/clip1")
        _clip(Path(d) / "demo/clip2", text=None)
        assert "clip2" in _raises(ValueError, upload.read_samples, Path(d) / "demo")


def test_link_from_another_system_is_resolved_under_the_mount():
    with tempfile.TemporaryDirectory() as d:
        mount = Path(d) / "mnt"
        (mount / "home/someone").mkdir(parents=True)
        (mount / "home/someone/real.wav").write_bytes(b"x")
        link = mount / "data/clip1/audio.wav"
        link.parent.mkdir(parents=True)
        link.symlink_to("/home/someone/real.wav")
        assert upload.resolve_audio(link) == mount / "home/someone/real.wav"


if __name__ == "__main__":
    for _name, _test in list(globals().items()):
        if _name.startswith("test_"):
            _test()
    print("ok")
