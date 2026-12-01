# vid_to_doc

Turn a slide-presentation screen recording (with Chinese narration) into a document:
one section per slide, with a screenshot and the transcribed narration for that slide.

- Slides: detected with OpenCV (frame differencing, ignores cursor and mid-transition frames)
- Speech: transcribed locally with [faster-whisper](https://github.com/SYSTRAN/faster-whisper) (Chinese)
- Output: `document.pdf`, `document.md` (+ `images/`) and `document.docx`, plus `transcript.json` (cached for re-runs)

No system ffmpeg is needed; audio decoding is bundled with the Python packages.

## Setup (macOS, virtual environment)

```bash
./setup.sh                 # creates .venv and installs requirements.txt
source .venv/bin/activate
```

## Usage

```bash
python -m vid_to_doc lecture.mp4
python -m vid_to_doc lecture.mp4 --model medium -o out/lecture --format docx
```

Options: `--model` (tiny/base/small/medium/large-v3), `--min-change`, `--stable-for`,
`--sample-every`, `--format md|docx|both`, `--title`.

Tips:
- Too many near-duplicate slides (animations/bullet builds)? Raise `--min-change` (e.g. 0.05) or `--stable-for`.
- Slides missed? Lower `--min-change` (e.g. 0.01).
- Better Chinese accuracy: `--model medium` or `large-v3` (slower; first run downloads the model).
- Delete `output/<name>/transcript.json` to force re-transcription.

## More options

- `--backend auto|mlx|faster-whisper`: `mlx` uses the Apple Silicon GPU (`pip install mlx-whisper`, much faster); `auto` picks it when available.
- `--format md|docx|pdf|both` (`both` = all three). PDF uses the macOS Arial Unicode font; override with a CJK `.ttf`.
- `--crop top,bottom,left,right`: trim black bars / player overlays, e.g. `--crop 0.13,0.13,0,0`.
- `--start SECONDS`: skip an intro (recording software, browser) for slides and transcript.
- `--terms "视野环球财经,CAPM,FOMO"`: vocabulary hint for names and jargon. With the MLX backend it only reliably
  affects the first 30 s of the audio (mlx-whisper drops the prompt after the first window), so use `--fix` for
  recurring mis-hearings.
- `--fix OLD=NEW` (repeatable): plain text replacement on the transcript, e.g. `--fix 指引=止盈`. Also applies to a
  cached `transcript.json`, so no re-transcription is needed.
- `--punct`: restore Chinese punctuation with FunASR's `ct-punc-c` model (CPU, small download on first use). Whisper
  stops writing punctuation after the first 30 s, so this is applied after transcription and `--fix`; it only
  inserts punctuation and works on a cached transcript.

Example used for the sample video:

```bash
python -m vid_to_doc v1.mp4 --model large-v3 --crop 0.13,0.13,0,0 --start 6 \
  --terms "视野环球财经,CAPM,FOMO,EPS,DCA,做市商,量化机构,特斯拉"
```
