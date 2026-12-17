"""Usage examples for asr-data. Run directly: python example.py

Needs access to the private repo (HF_TOKEN or `hf auth login`). Downloads
about 330 MB the first time. See example.md for the same examples with their
real output shown inline.
"""

from pathlib import Path

from asr_utils.data import asr_data


def main():
    # One benchmark
    data = asr_data("common_voice_ar")
    print(list(data))
    print(len(data["common_voice_ar"]["data"]))

    # Benchmark metadata
    metadata = data["common_voice_ar"]["metadata"]
    print(metadata["title"])
    print(metadata["samples"], metadata["hours"])

    # One sample: audio_path is a real file on disk
    sample = data["common_voice_ar"]["data"][0]
    print(sorted(sample))
    print(Path(sample["audio_path"]).is_file())
    print(sample["text"])
    print(sample["metadata"])

    # Several benchmarks; asr_data("all") returns every one
    print({name: len(b["data"]) for name, b in asr_data("common_voice_ar", "internal").items()})

    # An unknown name lists what's available
    try:
        asr_data("nope")
    except ValueError as e:
        print(e)


if __name__ == "__main__":
    main()
