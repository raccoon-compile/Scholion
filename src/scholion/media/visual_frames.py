"""Bounded local FFmpeg sampling with actual presentation timestamps."""

from __future__ import annotations

import json
import math
import re
import struct
import subprocess
import tempfile
import time
import zlib
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO

from scholion.media.errors import UnsupportedMediaError
from scholion.media.tools import resolve_media_tool

WIDTH = 480
HEIGHT = 270
FRAME_BYTES = WIDTH * HEIGHT * 3
MAX_SAMPLES = 300
MAX_IMAGE_BYTES = FRAME_BYTES + HEIGHT + 4096
MAX_LOG_BYTES = 2 * 1024 * 1024
_TIMEOUT = 600
# Only self-contained media containers, not playlists/manifests or concat scripts.
_CONTAINERS = frozenset(
    {
        "mov",
        "mp4",
        "m4a",
        "3gp",
        "3g2",
        "mj2",
        "matroska",
        "webm",
        "avi",
        "mpeg",
        "mpegts",
    }
)
_TIME_BASE = re.compile(r"config in time_base: (\d+)/(\d+)")
_FRAME_TIME = re.compile(r"\bn:\s*(\d+)\s+pts:\s*(-?\d+)\s+pts_time:")
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


@dataclass(frozen=True, slots=True)
class VideoTrack:
    index: int
    audio_start: float


def _run_metadata(source: Path) -> object:
    command = [
        resolve_media_tool("ffprobe"),
        "-v",
        "error",
        "-protocol_whitelist",
        "file",
        "-show_entries",
        "stream=index,codec_type,start_time:stream_disposition=attached_pic",
        "-of",
        "json",
        str(source),
    ]
    try:
        # Redirect both streams to private temporary files. Monitor while the
        # probe runs, and validate again after exit before reading any JSON.
        with tempfile.TemporaryDirectory(prefix="scholion-visual-probe-") as folder:
            output = Path(folder) / "metadata.json"
            log = Path(folder) / "ffprobe.log"
            with output.open("xb") as stdout, log.open("xb") as stderr:
                _run_bounded(
                    command,
                    output,
                    log,
                    stderr,
                    stdout=stdout,
                    timeout=15,
                    max_bytes=MAX_LOG_BYTES,
                )
            return json.loads(output.read_bytes())
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        raise UnsupportedMediaError(
            "Video track timing could not be verified", cause=exc
        ) from exc


def select_video_track(source: Path, container: str, audio_index: int) -> VideoTrack:
    if not set(container.split(",")).issubset(_CONTAINERS):
        raise UnsupportedMediaError(
            "Visual evidence requires a supported self-contained video container"
        )
    payload = _run_metadata(source)
    try:
        if not isinstance(payload, dict) or not isinstance(
            payload.get("streams"), list
        ):
            raise ValueError("invalid stream list")
        streams = payload["streams"]
        videos = [
            s
            for s in streams
            if s["codec_type"] == "video"
            and s.get("disposition", {}).get("attached_pic") == 0
        ]
        audios = [
            s
            for s in streams
            if s["codec_type"] == "audio" and s["index"] == audio_index
        ]
        if len(videos) != 1 or len(audios) != 1:
            raise ValueError("ambiguous or missing stream")
        start = float(audios[0]["start_time"])
        index = videos[0]["index"]
        if not math.isfinite(start) or type(index) is not int or index < 0:
            raise ValueError("invalid stream timing")
        return VideoTrack(index, start)
    except (KeyError, TypeError, ValueError, AttributeError) as exc:
        raise UnsupportedMediaError(
            "Visual evidence requires one non-cover video track and known audio timing",
            cause=exc,
        ) from exc


def sample_interval(duration: float, requested: float) -> float:
    """Spread bounded sampling across a recording rather than silently stopping early."""
    if (
        not math.isfinite(duration)
        or duration <= 0
        or not math.isfinite(requested)
        or not 1 <= requested <= 60
    ):
        raise ValueError(
            "Sampling interval must be 1–60 seconds and duration must be positive"
        )
    return max(requested, duration / (MAX_SAMPLES - 1))


def _timestamps(log: str, count: int, track: VideoTrack) -> tuple[float, ...]:
    bases = _TIME_BASE.findall(log)
    entries = _FRAME_TIME.findall(log)
    if len(bases) != 1 or len(entries) != count:
        raise UnsupportedMediaError("Video sample timestamps could not be reconciled")
    num, den = map(int, bases[0])
    if num <= 0 or den <= 0:
        raise UnsupportedMediaError("Video time base is invalid")
    times: list[float] = []
    for i, (ordinal, pts) in enumerate(entries):
        timestamp = int(pts) * num / den - track.audio_start
        if (
            int(ordinal) != i
            or not math.isfinite(timestamp)
            or (times and timestamp <= times[-1])
        ):
            raise UnsupportedMediaError(
                "Video samples have invalid or discontinuous timestamps"
            )
        times.append(timestamp)
    return tuple(times)


def decode_samples(
    source: Path, track: VideoTrack, interval: float, staging: Path
) -> tuple[Path, tuple[float, ...]]:
    """Decode at most 300 fixed-size RGB frames to bounded private temporary storage."""
    raw = staging / "samples.rgb"
    log = staging / "ffmpeg.log"
    filters = (
        f"select='isnan(prev_selected_t)+gte(t-prev_selected_t,{interval:.9f})',"
        f"scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=decrease,"
        f"pad={WIDTH}:{HEIGHT}:(ow-iw)/2:(oh-ih)/2,setsar=1,format=rgb24,showinfo"
    )
    command = [
        resolve_media_tool("ffmpeg"),
        "-nostdin",
        "-hide_banner",
        "-nostats",
        "-v",
        "info",
        "-protocol_whitelist",
        "file",
        "-threads",
        "2",
        "-filter_threads",
        "1",
        "-copyts",
        "-i",
        str(source),
        "-map",
        f"0:{track.index}",
        "-an",
        "-sn",
        "-dn",
        "-vf",
        filters,
        "-frames:v",
        str(MAX_SAMPLES),
        "-fps_mode",
        "passthrough",
        "-c:v",
        "rawvideo",
        "-threads",
        "1",
        "-pix_fmt",
        "rgb24",
        "-f",
        "rawvideo",
        "-n",
        str(raw),
    ]
    try:
        with log.open("xb") as stderr:
            _run_bounded(command, raw, log, stderr)
        size = raw.stat().st_size
        if (
            size == 0
            or size % FRAME_BYTES
            or size > MAX_SAMPLES * FRAME_BYTES
            or log.stat().st_size > MAX_LOG_BYTES
        ):
            raise ValueError("invalid sample output")
        return raw, _timestamps(
            log.read_text(errors="replace"), size // FRAME_BYTES, track
        )
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        raise UnsupportedMediaError(
            "Bounded video frame extraction failed", cause=exc
        ) from exc


def _run_bounded(
    command: list[str],
    raw: Path,
    log: Path,
    stderr: BinaryIO,
    *,
    stdout: BinaryIO | int = subprocess.DEVNULL,
    timeout: float = _TIMEOUT,
    max_bytes: int = MAX_SAMPLES * FRAME_BYTES,
) -> None:
    deadline = time.monotonic() + timeout

    def over_budget() -> bool:
        return log.stat().st_size > MAX_LOG_BYTES or (
            raw.exists() and raw.stat().st_size > max_bytes
        )

    with subprocess.Popen(  # noqa: S603
        command, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr
    ) as child:
        try:
            while child.poll() is None:
                if time.monotonic() >= deadline or over_budget():
                    raise ValueError(
                        "Video decoding exceeded its time or storage budget"
                    )
                try:
                    child.wait(timeout=0.1)
                except subprocess.TimeoutExpired:
                    continue
            if over_budget():
                raise ValueError("Video subprocess exceeded its storage budget")
            if child.returncode != 0:
                raise ValueError("Video subprocess did not complete")
        finally:
            if child.poll() is None:
                child.kill()
                child.wait()


def materially_changed(previous: bytes, current: bytes, threshold: float) -> bool:
    """Mean RGB absolute difference (% of full range), against last retained frame."""
    if len(previous) != FRAME_BYTES or len(current) != FRAME_BYTES:
        raise ValueError("Unexpected RGB sample length")
    if not math.isfinite(threshold) or not 0.1 <= threshold <= 100:
        raise ValueError("Change threshold must be 0.1–100 percent")
    difference = sum(abs(a - b) for a, b in zip(previous, current, strict=True))
    return difference * 100 >= threshold * FRAME_BYTES * 255


def _png_chunk(kind: bytes, content: bytes) -> bytes:
    return (
        struct.pack(">I", len(content))
        + kind
        + content
        + struct.pack(">I", zlib.crc32(kind + content))
    )


def encode_png(rgb: bytes) -> bytes:
    if len(rgb) != FRAME_BYTES:
        raise ValueError("Unexpected RGB sample length")
    stride = WIDTH * 3
    scanlines = b"".join(
        b"\x00" + rgb[i : i + stride] for i in range(0, len(rgb), stride)
    )
    header = struct.pack(">IIBBBBB", WIDTH, HEIGHT, 8, 2, 0, 0, 0)
    return (
        PNG_MAGIC
        + _png_chunk(b"IHDR", header)
        + _png_chunk(b"IDAT", zlib.compress(scanlines))
        + _png_chunk(b"IEND", b"")
    )


def validate_png(png: bytes) -> None:
    """Accept only the bounded, noninterlaced RGB PNG format produced here."""
    header = struct.pack(">IIBBBBB", WIDTH, HEIGHT, 8, 2, 0, 0, 0)
    prefix = PNG_MAGIC + _png_chunk(b"IHDR", header)
    suffix = _png_chunk(b"IEND", b"")
    if (
        len(png) > MAX_IMAGE_BYTES
        or not png.startswith(prefix)
        or not png.endswith(suffix)
    ):
        raise ValueError("Invalid visual evidence PNG format")
    chunk = png[len(prefix) : -len(suffix)]
    if len(chunk) < 12 or chunk[4:8] != b"IDAT":
        raise ValueError("Invalid visual evidence PNG data")
    data = chunk[8:-4]
    if chunk != _png_chunk(b"IDAT", data):
        raise ValueError("Invalid visual evidence PNG checksum")
    expected = FRAME_BYTES + HEIGHT
    decoder = zlib.decompressobj()
    try:
        scanlines = decoder.decompress(data, expected + 1)
    except zlib.error as exc:
        raise ValueError("Invalid visual evidence PNG compression") from exc
    if (
        len(scanlines) != expected
        or not decoder.eof
        or decoder.unused_data
        or decoder.unconsumed_tail
        or any(scanlines[:: WIDTH * 3 + 1])
    ):
        raise ValueError("Invalid visual evidence PNG scanlines")
