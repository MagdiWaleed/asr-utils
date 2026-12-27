"""Imports a tiny made-up annotation export, then reads it the way upload.py does. No network."""
import csv
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import import_annotations
import upload


def _export(root):
    # name, state, reference, model output, edit
    clips = [("clip1", "approved_ground_truth", "مرجع", "نموذج", "تعديل"),
             ("clip2", "approved_model_output", "مرجع", " نموذج ", "تعديل"),
             ("clip3", "approved_modified_transcription", "مرجع", "نموذج", "تعديل\nثان"),
             ("clip4", "ignored", "مرجع", "نموذج", "تعديل"),
             ("clip5", "pending", "مرجع", "نموذج", None),
             ("clip6", "in_progress", "مرجع", "نموذج", None),
             ("clip7", "skipped", "مرجع", "نموذج", None),
             ("clip8", "approved_modified_transcription", "مرجع", "نموذج", " "),
             ("clip10", "approved_ground_truth", "عاشر", "", None)]
    for name, state, reference, model, edit in clips:
        (root / name).mkdir(parents=True)
        (root / name / "clip.wav").write_bytes(name.encode())
        (root / name / "info.json").write_text(json.dumps(
            {"record": {"state": state, "ground_truth": reference, "transcription": model, "edited_transcription": edit},
             "modifier": {"email": "someone@example.com", "name": "Someone"}}), encoding="utf-8")


def test_import():
    with tempfile.TemporaryDirectory() as d:
        export, out, extra = Path(d) / "export", Path(d) / "out", Path(d) / "extra.csv"
        _export(export)
        with extra.open("w", encoding="utf-8", newline="") as f:
            csv.writer(f).writerows([["clip", "source_id", "subset"], *([f"clip{n}", f"seg_{n}", "Najdi"] for n in range(1, 11))])
        import_annotations.main([str(export), str(out), "--metadata", str(extra)])

        samples = upload.read_samples(out)
        assert [(s["audio"], s["text"]) for s in samples] == [
            ("clip1/audio.wav", "مرجع"), ("clip2/audio.wav", "نموذج"),
            ("clip3/audio.wav", "تعديل ثان"), ("clip10/audio.wav", "عاشر")]
        assert samples[1]["metadata"] == {"original_name": "seg_2", "subset": "Najdi", "status": "approved_model_output"}
        assert (out / "clip10/audio.wav").read_bytes() == b"clip10"
        assert "example.com" not in "".join(p.read_text(encoding="utf-8") for p in out.rglob("*") if p.is_file())

        try:
            import_annotations.main([str(export), str(out)])
        except SystemExit as e:
            assert "already exists" in str(e)
        else:
            raise AssertionError("overwrote an existing folder")


def test_metadata_must_cover_every_clip():
    with tempfile.TemporaryDirectory() as d:
        export, extra = Path(d) / "export", Path(d) / "extra.csv"
        _export(export)
        extra.write_text("clip,source_id\nclip1,a\n", encoding="utf-8")
        try:
            import_annotations.main([str(export), str(Path(d) / "out"), "--metadata", str(extra)])
        except SystemExit as e:
            assert "3 clips are not in" in str(e)
        else:
            raise AssertionError("accepted missing rows")
        assert not (Path(d) / "out").exists()


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
    print("ok")
