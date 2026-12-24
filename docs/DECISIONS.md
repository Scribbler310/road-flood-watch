# Decisions

## 2026-12-24, proposed after Phase 0, waiting for approval

1. **Main live source: ATXfloods, not TxDOT.** Its cameras point at the crossings that flood. TxDOT highway cameras mostly do not, and their pictures may not be stored.
2. **Closure record: ATXfloods instead of DriveTexas**, whose service is empty. Use status changes seen while running, because old closures are not always cleared.
3. **Do not store ATXfloods pictures until the City of Austin's terms are known.** Ask them, and ask whether they keep past flood pictures.
4. **Go or no-go before building:** enough pictures of flooded roads, from sources not used in training, to test on. If they cannot be found, stop.
5. **Hand labels for testing only, as few as possible.** The brief asks for 300; decide the number after the literature review.

Phase 1 has not started. The literature review comes first (docs/LIT_REVIEW_BRIEF.md).
