import struct
import zlib
from pathlib import Path

import pytest

from scholion.media import visual_frames as visual
from scholion.media.errors import UnsupportedMediaError


def test_actual_pts_use_time_base_and_audio_origin() -> None:
    log = "config in time_base: 1/1000\nn: 0 pts: 1250 pts_time:1.25\nn: 1 pts: 2450 pts_time:2.45"
    assert visual._timestamps(log, 2, visual.VideoTrack(0, 0.25)) == (1, 2.2)


@pytest.mark.parametrize(
    "log,count",
    [
        ("", 1),
        ("config in time_base: 1/0\nn: 0 pts: 0 pts_time:0", 1),
        ("config in time_base: 1/1000\nn: 1 pts: 0 pts_time:0", 1),
        (
            "config in time_base: 1/1000\nn: 0 pts: 1 pts_time:0\nn: 1 pts: 1 pts_time:0",
            2,
        ),
        ("config in time_base: 1/1000\nn: 0 pts: 0 pts_time:0", 2),
    ],
)
def test_timestamp_reconciliation_rejects_invalid_output(log: str, count: int) -> None:
    with pytest.raises(UnsupportedMediaError):
        visual._timestamps(log, count, visual.VideoTrack(0, 0))


def test_sampling_and_rgb_bounds() -> None:
    assert visual.sample_interval(10, 2) == 2
    assert visual.sample_interval(2990, 2) == 10
    for duration, interval in [
        (0, 1),
        (1, 0),
        (1, 61),
        (float("inf"), 1),
        (1, float("nan")),
    ]:
        with pytest.raises(ValueError):
            visual.sample_interval(duration, interval)
    first = bytes(visual.FRAME_BYTES)
    changed = bytes([26]) * visual.FRAME_BYTES
    assert visual.materially_changed(first, changed, 10)
    assert not visual.materially_changed(first, changed, 11)
    with pytest.raises(ValueError):
        visual.materially_changed(first, changed, 0)
    with pytest.raises(ValueError):
        visual.materially_changed(b"a", changed, 10)
    with pytest.raises(ValueError):
        visual.encode_png(b"a")
    assert visual.encode_png(first).startswith(visual.PNG_MAGIC)


def test_track_selection_excludes_cover_art_and_requires_known_audio(
    monkeypatch, tmp_path: Path
) -> None:
    audio = {"index": 2, "codec_type": "audio", "start_time": "0.25"}
    video = {"index": 3, "codec_type": "video", "disposition": {"attached_pic": 0}}
    cover = {"index": 4, "codec_type": "video", "disposition": {"attached_pic": 1}}
    monkeypatch.setattr(
        visual, "_run_metadata", lambda _: {"streams": [audio, video, cover]}
    )
    assert visual.select_video_track(tmp_path, "matroska,webm", 2) == visual.VideoTrack(
        3, 0.25
    )
    with pytest.raises(UnsupportedMediaError, match="self-contained"):
        visual.select_video_track(tmp_path, "hls", 2)
    with pytest.raises(UnsupportedMediaError, match="known audio timing"):
        visual.select_video_track(tmp_path, "matroska", 1)
    for streams in [
        [audio, cover],
        [audio, video, {**video, "index": 5}],
        [{**audio, "start_time": "NaN"}, video],
        [audio, {**video, "index": -1}],
    ]:
        monkeypatch.setattr(
            visual, "_run_metadata", lambda _, records=streams: {"streams": records}
        )
        with pytest.raises(UnsupportedMediaError):
            visual.select_video_track(tmp_path, "matroska", 2)
    monkeypatch.setattr(visual, "_run_metadata", lambda _: {})
    with pytest.raises(UnsupportedMediaError):
        visual.select_video_track(tmp_path, "matroska", 2)


def test_bounded_png_validation() -> None:
    png = visual.encode_png(bytes(visual.FRAME_BYTES))
    visual.validate_png(png)
    header = png[:33]
    end = png[-12:]
    overlong = zlib.compress(bytes(visual.FRAME_BYTES + visual.HEIGHT + 1))
    for corrupted in [
        png[:-1],
        png[:29] + b"bad!" + png[33:],
        visual.PNG_MAGIC
        + visual._png_chunk(
            b"IHDR", struct.pack(">IIBBBBB", 100000, 100000, 8, 2, 0, 0, 0)
        )
        + png[33:],
        header + visual._png_chunk(b"IDAT", overlong) + end,
        header + visual._png_chunk(b"IDAT", b"bad") + end,
        header
        + visual._png_chunk(
            b"IDAT", zlib.compress(bytes(visual.FRAME_BYTES + visual.HEIGHT)) + b"junk"
        )
        + end,
    ]:
        with pytest.raises(ValueError):
            visual.validate_png(corrupted)


@pytest.mark.parametrize("stream", ["stdout", "stderr"])
def test_probe_output_budget_rejects_even_fast_exit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, stream: str
) -> None:
    import sys

    monkeypatch.setattr(visual, "MAX_LOG_BYTES", 64)
    output, log = tmp_path / "data", tmp_path / "log"
    command = [sys.executable, "-c", f"import sys; sys.{stream}.write('x' * 65)"]
    with (
        output.open("xb") as stdout,
        log.open("xb") as stderr,
        pytest.raises(ValueError, match="budget"),
    ):
        visual._run_bounded(
            command, output, log, stderr, stdout=stdout, timeout=5, max_bytes=64
        )


def test_probe_timeout_and_success(tmp_path: Path) -> None:
    import sys

    output, log = tmp_path / "data", tmp_path / "log"
    with output.open("xb") as stdout, log.open("xb") as stderr:
        visual._run_bounded(
            [sys.executable, "-c", "print('{}')"],
            output,
            log,
            stderr,
            stdout=stdout,
            timeout=5,
            max_bytes=64,
        )
    assert output.read_bytes().strip() == b"{}"
    with (
        output.open("wb") as stdout,
        log.open("wb") as stderr,
        pytest.raises(ValueError, match="budget"),
    ):
        visual._run_bounded(
            [sys.executable, "-c", "import time; time.sleep(10)"],
            output,
            log,
            stderr,
            stdout=stdout,
            timeout=0.1,
            max_bytes=64,
        )
