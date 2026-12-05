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
- `--split TIME[,TIME...]`: one recording that contains several episodes is written as one document per episode,
  in an `episodes/` subfolder and named after the episode title: `episodes/1_<title>.pdf/.md/.docx`,
  `episodes/2_<title>.*`, … instead of `document.*` (characters not allowed in file names become `_`). Times are seconds or `MM:SS` / `HH:MM:SS`; a
  slide that starts at or after a split time goes to the next episode, and so does the narration spoken after it
  (speech before an episode's first slide change is put on its first slide). The episode number is zero-padded
  (`01_…`, `02_…`) when there are 10 or more episodes, so files sort in order. Page numbers restart at 1 in each
  episode (timestamps still refer to the full video). Pick the time from the `## 第 N 页（HH:MM:SS）`
  heading of the next episode's first slide in an unsplit `document.md`. The cached `transcript.json` is reused, so
  splitting afterwards doesn't re-transcribe (slides are detected again, which takes a few minutes).
- `--titles "Title 1|Title 2"`: titles for the split episodes, used as the document heading and the file name (default: `<title> (1)`,
  `<title> (2)`, …).

Example used for the sample video:

```bash
python -m vid_to_doc v1.mp4 --model large-v3 --crop 0.13,0.13,0,0 --start 6 \
  --terms "视野环球财经,CAPM,FOMO,EPS,DCA,做市商,量化机构,特斯拉"
```

Splitting a recording that holds two episodes (the second starts at 00:41:34):

```bash
python -m vid_to_doc 5.mp4 --model large-v3 --crop 0.13,0.13,0,0 --start 6 --punct \
  --split 41:33 --titles "会员第302期：胜率最高的9种买点|支撑、压力、强弱如何判断？重要原则和经验分享"
```

## Combining a series into one document

`python -m vid_to_doc.combine` merges episode `.md` files (from `--split`, or any `document.md`) into one series
document: a cover with a linked table of contents, then one chapter per episode (PDF bookmarks included). Episodes
can come from different videos; screenshots are read from each video's `images/` folder. List the files in chapter
order:

```bash
python -m vid_to_doc.combine -o "output/series/3_趋势判断重要辅助指标系列" \
  --title "趋势判断重要辅助指标系列（RSI、MACD、KDJ）" \
  output/7/episodes/18_*.md output/7/episodes/17_*.md output/7/episodes/16_*.md
```

Writes `<output>.md`, `.pdf` and `.docx` (`--format md|docx|pdf|both`). The `.md` links to the original
`images/` folders, so keep `output/` together.
