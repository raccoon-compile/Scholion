# Sampled visual context for video

A transcript of a lecture, demonstration or interview can omit visual information. Scholion can explicitly build a bounded set of thumbnail frames from the original verified video, then display a retained sample near a transcript passage. No new model or hosted service is used. Neither the recording nor canonical transcript is modified.

## Build and inspect

Use a **current indexed transcript** whose original recording is available and verifies against its canonical source digest. The transcript must have one audio track (matching the canonical stream) and one non-cover video track with known audio timing. File/container compatibility and exact playback are separate from this feature.

```shell
scholion library show TRANSCRIPT_ID --json
scholion library visual build TRANSCRIPT_ID --canonical-sha256 CANONICAL_SHA256
scholion library visual at TRANSCRIPT_ID --canonical-sha256 CANONICAL_SHA256 --seconds 120
```

The build returns a path-free JSON manifest (sample timestamps, source/canonical hashes, FFmpeg identity, selected streams, method, coverage and individual PNG digests). `at` returns one PNG as base64 JSON plus its timestamp and coverage, or an explicit `not_built` / `outside_coverage` status. In the desktop Evidence reader, choose **Show sampled frame** at the desired recording cursor. The request is read-only; use the CLI to build/rebuild. No extraction runs automatically, including when opening a transcript, moving the cursor or playing the recording.

## What sampling means

- FFmpeg selects original decoded frames by presentation timestamp (not an interpolated constant frame-rate grid). The selected video's time base is mapped relative to the canonical audio stream's reported start; unknown or discontinuous timestamps fail closed. This does not compensate for unusual edit lists, audio discontinuities or other container-specific alignment differences; the frame is contextual, not a verified exact playback image.
- The first eligible sample is retained. Each following sample is compared with the **last retained frame**, using normalized mean absolute RGB difference at 480 × 270 pixels with aspect-preserving padding. Small changes accumulate rather than resetting the reference on every candidate. There is no OCR, slide recognition, claim extraction or semantic inference.
- `--interval-seconds` defaults to 5 (1–60 requested), automatically widened to limit sampling to 300 frames per build. `--change-percent` defaults to 2 (0.1–100), and `--max-frames` defaults to 60 (1–120). A higher threshold or longer interval reduces noisy talking-head footage; lower values can capture more subtle changes. Brief changes between samples may be missed; large motion can exhaust the retained-frame cap. The manifest records actual examined coverage, and lookup never extends beyond the last examined sample or selects a future frame.
- Decoding is explicitly local, single-task, limited to 300 fixed-size frames (~117 MB temporary raw pixels), two decoder threads, one filter/output thread and a 10-minute FFmpeg deadline. Track metadata probing is limited to 15 seconds, with stdout and stderr monitored against 2 MiB per stream and checked again before reading; transient disk output can exceed those limits between polls. These bounds are per extraction, not global resource admission. The full source may still need decoding; large/complex video can be expensive. There is no claim of comprehensive scene detection.

## Private, disposable data

Each generation's thumbnails are a private, atomically replaced cache archive under the configured cache directory, separate from source, canonical and research authority. The archive stores a versioned path-free manifest and bounded PNGs. Source and canonical bytes are checked before publication and when a cached sample is requested; image bytes are checked against their cache digest. A cache digest is an integrity check, not proof of visual truth or authenticity independent of the original recording. A failed rebuild does not replace the prior archive.

To remove one generation without touching originals or research:

```shell
scholion library visual clear TRANSCRIPT_ID --canonical-sha256 CANONICAL_SHA256
```

The existing derived-artifact/canonical deletion plan also lists the selected generation's cache if present. Earlier generations' caches remain until explicitly cleared or the entire private visual cache is removed; this is not secure erasure. Do not share the PNGs or cache unless you intend to disclose their potentially sensitive visual content. A future authoritative project backup should not include this rebuildable cache.
