#!/usr/bin/env bash
# Regenerate every T16 revision 1 artefact (80-par) from the approved data. Run from AA/:  bash tests/T16/run_rev1.sh
# Every step must exit 0; `set -e` stops at the first non-zero exit. Evidence goes to tests/T16/evidence/$RUN/{w1,w2} (default RUN=rev1).
# T16's own headline evidence, T16.md and its page are read (regression gate) and never written.
# A rerun is a NEW run directory: RUN=rev1b bash tests/T16/run_rev1.sh; never overwrite a run that was read.
set -euo pipefail
RUN="${RUN:-rev1}"

python data/check_approved_data.py                 # the data on disk is the data Manu approved; non-zero = stop and ask
python tests/T16/rev1/check_prereg.py              # T16_rev1.md sections 1-3 unchanged since the freeze
python tests/T16/check_prereg.py                   # and T16.md's too

mkdir -p tests/T16/logs/rev1
python analysis/t16_rev1_engine.py --window both --run "$RUN" --workers 4 > tests/T16/logs/rev1/step_5_run.log 2>&1

python analysis/verify_t16_rev1.py --run "$RUN"    # writes evidence/$RUN/{w1,w2}/verify_t16_rev1.json; exit 0 only if rows were compared, none failed, every planted corruption was caught
python tests/T16/rev1/analyse.py --run "$RUN" --require-v1   # exits 1 on any failed gate (V1 included) and then prints no result; writes evidence/$RUN/analysis.log
python tests/T16/rev1/fill_writeup.py --log "tests/T16/evidence/$RUN/analysis.log"   # section 4 of T16_rev1.md; refuses unless sections 1-3 and 5-8 stay byte-identical
python tests/T16/rev1/check_prereg.py              # fill_writeup.py must not have touched sections 1-3
python tests/T16/rev1/report.py --run "$RUN"       # evidence/$RUN/report.html
python tests/T16/rev1/check_page.py --run "$RUN" --selftest   # every number, string, date and chart point re-derived from the evidence; tampered copies must fail
python tests/T16/rev1/check_prereg.py              # last look
python tests/T16/check_prereg.py
