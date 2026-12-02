# One place for the listening holds. Logged at owner start. Tunable after the smoke.
# Endpoint timing is Brian's Phase 2 verdict (c), recorded in the progress doc.

PROVISIONAL_SILENCE_S = 0.3
FIRST_HOLD_S = 1.8
RESUME_HOLD_S = 2.5
CAPTURE_PRE_ROLL_S = 0.5
ENDPOINT_ONSET_PAD_S = 0.3
ENDPOINT_POST_PAD_S = 0.2
PLAYBACK_TAIL_S = 0.220
MAX_CAPTURE_S = 120.0
NO_SPEECH_S = 15.0
WAKE_HOLD_S = 2.0
WAKE_COOLDOWN_S = 2.0
MIN_SPEECH_S = 0.16
SAMPLE_RATE = 16000
MAX_CANDIDATE_CHARS = 8000
AUDIO_QUEUE_FRAMES = 32
VAD_WINDOW = 512
# Shared-mode capture buffer requested from WASAPI. The grant is logged at mic open.
# R2, after the Phase 6 smoke: request 1.0 s. The smoke itself ran at 0.200 s.
CAPTURE_BUFFER_S = 1.0
# After mic_lost, try to reopen at least this often while Windows still reports a default input.
MIC_REOPEN_S = 2.0
# Noise filter. Peak floor is the enforce gate (Phase 7 re-test).
# NOISE_MIN_VAD_SPEECH_S is kept as a named constant for logging/secondary checks;
# peak alone separates coughs from Yes/No/Bebo in the re-test.
NOISE_FILTER_MODE = "enforce"
NOISE_MIN_PEAK_VAD = 0.95
NOISE_MIN_VAD_SPEECH_S = 0.300
NOISE_MAX_TOKENS_WEAK = 1
NOISE_WEAK_SPEECH_S = 0.192

# Provisional, unvalidated, tunable after the smoke (Brian, 2026-12-01).
# The floor is the 220 ms tail plus the measured 10.4 µs clock spread.
# Do not add the margin a second time.
CLOCK_MARGIN_NS = 10_400
PREROLL_FLOOR_NS = 220_000_000 + CLOCK_MARGIN_NS
WAKE_START_BEFORE_NS = 450_000_000
# Today's Hermes sensitivity 0.6, mapped the same way Hermes maps it.
KEYWORDS_THRESHOLD = 0.05 + 0.4 * 0.6
# Brian, 2026-12-01, verbatim: "Boost 3.0 (Recommended)".
# Phase 7 fallback if the smoke shows false wakes: score 2.0, paths 8.
KEYWORDS_SCORE = 3.0
MAX_ACTIVE_PATHS = 8
# Sherpa's own default. Passed explicitly so the log shows it.
NUM_TRAILING_BLANKS = 1
