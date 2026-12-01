# george-manual-check

Checks the SE 212 [george user manual](https://student.cs.uwaterloo.ca/~se212/george/george-docs-1/index.html) against george itself, so the manual and the checker can't drift apart unnoticed.

```
python check_manual.py --out report.md
```

Python 3.9+, standard library only. Takes about two minutes (one request to Ask George per example, 1.5 s apart).

## What it does

1. Downloads every manual page and runs each example (`#check ...` block) through Ask George.
2. Sends every rule name listed on the TP, ND, ST and PC pages to george and reports the names george does not recognize.
3. Examples the manual shows as failing on purpose (expected error in a comment, `by magic`, "incorrect version", the unfinished ST proof) must still fail. If one starts passing, that is reported too.

Exit code is 0 when nothing unexpected is found and 1 otherwise, so it can run after each george or manual update.

## Results so far (George Version 2026-09-28)

- First run, 29 Nov 2026: 41 checks, 2 problems. The PC page listed a rule name george does not recognize (`log_var_intro`; george wants `hist_var_intro`), and the second TP example on the Sets page stopped one step before its goal. Both were reported on Piazza (@161, @163) and fixed in the manual the same day.
- Rerun after the fixes: 41 checks, 0 problems (`report.md`).

`--save DIR` writes each example as a `.grg` file.
