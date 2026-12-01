# Audio / vocal stress module — DESIGN STUB, NOT IMPLEMENTED

CallStress v1 scores **text only**: the EX-99.1 earnings press release
(and, via `python -m src.cli transcript`, any transcript text a user
supplies). It does **not** analyse voices, and no number in this repo
comes from audio. This document exists so the roadmap item is honest
about what exists and what does not.

## What a real audio module would need

1. **Audio source** — earnings-call audio is not on EDGAR. Sources are
   company IR webcasts or paid transcript/audio vendors; scraping
   webcasts raises terms-of-service and storage issues we have not
   solved or licensed.
2. **Speaker diarisation** — separate CEO/CFO speech from analysts and
   the operator (e.g. pyannote — heavy, torch-based; excluded from v1
   by design).
3. **Features** — pitch (F0) mean/variance, jitter, shimmer, speech
   rate, pause ratio (librosa / parselmouth), computed per speaker per
   section (prepared remarks vs Q&A — stress shows in Q&A).
4. **Validation** — vocal features would need their own event study
   against the same forward-return design in `src/backtest.py` before
   being blended into the ESI. Published research (e.g. Mayew &
   Venkatachalam 2012 on vocal cues and market reaction) suggests an
   effect exists, but effect sizes are modest and sample-dependent.
5. **Consent/ethics** — analysing executives' voices from public calls
   is research on public speech; any commercial deployment should be
   reviewed for local biometric-privacy law (e.g. Illinois BIPA-style
   statutes treat voiceprints as biometric identifiers).

## Integration point (when built)

An `AudioStress` 0-100 sub-score would enter the ESI as a third
component and the published weights in `src/index.py` would be revised
and re-versioned — never silently. Until then the weights are
language 0.55 / market 0.45 and every score in this repo is text +
market only.
