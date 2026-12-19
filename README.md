# deepclean-book

A deep-clean quote is a list of rooms and tasks. At the end you are told it is
done. This keeps the scope that was agreed, line by line, and what you found at
inspection: done, partial or not done. The report gives the coverage, the price
per completed line, and lists every line that was not done, so the next booking
is made on the last one's evidence instead of on trust.

Zero dependencies. Python 3.9+. Single file. Data lives in one JSON store
written with atomic replace.

## The itch

Razorpay's [Fix My Itch](https://razorpay.com/m/fix-my-itch/) initiative
lists (Home Services category, itch score 60.8, verified on the live page on
2026-12-19):

> Why do home deep cleaning services lack quality standards?

That list is AI-curated from crowdsourced problems; inclusion is not proof of
market demand. This repo is one small take on one entry. It does not set a
standard, does not grade anyone and does not clean anything. It gives a
household one place to write the scope down before the work and the result
after it, so "they said it was done" becomes a count.

## What exists already

A dated look at the landscape (2026-12-19): a web search that day surfaced
guides and printable checklists for deep cleaning in India (TheSaral's
site-visit-to-sign-off guide and room-by-room checklist, AiSevak's
housekeeping playbook, a Facilities4u printable checklist, a Homish costs and
checklist article), a cleaning marketplace (Urban Company), and several
photo-proof inspection apps for cleaning businesses (CleanScout, SpotlessProof,
TidyFlow, MoreKnocks, CleanVerify). By their titles, the guides and checklists
tell you what a deep clean should include, the apps are for the cleaning
company to prove its work to a client, and the marketplace sells the service.
None of them was installed or tested for this note, so this repo does not
compare features. It makes no uniqueness claim. It differs only in scope, as
far as their descriptions go: free, offline, one file, no account, no photos,
no marketplace, and it is the household's own record of what was agreed and
what was found, with the arithmetic done.

## Install

Python 3.9 or newer. No dependencies, nothing to install:

```
curl -O https://raw.githubusercontent.com/mehul82099/deepclean-book/main/deepclean_book.py
python3 deepclean_book.py --help
```

## Commands

Use `--file PATH` before the command to pick the store (default
`deepclean-book.json` in the current folder). The store is created by the first
command that writes.

| Command | What it does |
|---|---|
| `job NAME --provider P --on D --price AMT [--note T]` | add a deep-clean job; the id is the name in lowercase with dashes |
| `line JOB ROOM TASK` | add one line of the agreed scope; prints `l1`, `l2`, ... |
| `check LINE --status done\|partial\|no [--note T]` | record what you found for that line, once |
| `report [JOB] --as-of D` | coverage, price per completed line and what was missed; read-only |

Rules, all explicit:

- A scope line starts unchecked and can be checked once. A second check is
  rejected, so a line's result is not quietly overwritten.
- Coverage = (done + half of partial) / total lines, as a whole percent. The
  half for a partial line is this tool's rule, not a standard.
- Price per completed line = the price you paid / the number of lines marked
  done. It is shown only when at least one line is done.
- NOT DONE, PARTIAL and UNCHECKED count the lines in each state; the lines
  themselves are listed with their notes.
- A job with no scope lines says so, because nothing could be checked.
- Jobs dated after `--as-of` are left out. The tool never reads the clock.

## A run

Quoted arguments are shown as typed in a shell; the output is verbatim from a
real run (error text goes to stderr and is shown after the command).

```
$ python3 deepclean_book.py job "Festival clean" --provider "Sparkle Home Care" --on 2026-12-10 --price 4000
job festival-clean: Festival clean by Sparkle Home Care on 2026-12-10, Rs 4000.00
$ python3 deepclean_book.py line "Festival clean" kitchen "degrease tiles and chimney"
line l1 for festival-clean: kitchen, degrease tiles and chimney
$ python3 deepclean_book.py line "Festival clean" kitchen "inside cabinets"
line l2 for festival-clean: kitchen, inside cabinets
$ python3 deepclean_book.py line "Festival clean" "bathroom 1" "descaling taps and tiles"
line l3 for festival-clean: bathroom 1, descaling taps and tiles
$ python3 deepclean_book.py line "Festival clean" "living room" "sofa and carpet vacuum"
line l4 for festival-clean: living room, sofa and carpet vacuum
$ python3 deepclean_book.py line "Festival clean" balcony "floor scrub"
line l5 for festival-clean: balcony, floor scrub
$ python3 deepclean_book.py check l1 --status done
line l1: kitchen degrease tiles and chimney marked done
$ python3 deepclean_book.py check l2 --status done
line l2: kitchen inside cabinets marked done
$ python3 deepclean_book.py check l3 --status partial --note "taps skipped"
line l3: bathroom 1 descaling taps and tiles marked partial
$ python3 deepclean_book.py check l4 --status no --note "sofa not touched"
line l4: living room sofa and carpet vacuum marked no
$ python3 deepclean_book.py report --as-of 2026-12-12
deepclean-book report as of 2026-12-12
Only what you logged is counted. This is your own inspection, not a standard.

Festival clean (festival-clean), Sparkle Home Care on 2026-12-10, paid Rs 4000.00
  scope lines: 5, done 2, partial 1, not done 1, unchecked 1
  coverage: 50% (a partial line counts as half)
  price per completed line: Rs 2000.00
  not done: l4 living room, sofa and carpet vacuum (sofa not touched)
  partial: l3 bathroom 1, descaling taps and tiles (taps skipped)
  ! NOT DONE: 1 line(s) were paid for and not done
  ! PARTIAL: 1 line(s) only partly done
  ! UNCHECKED: 1 line(s) have no result yet
$ python3 deepclean_book.py check l1 --status no
error: line 'l1' was already checked as done
```

The last command exits with code 2.

## Limits

- It records what you type. It does not set a cleaning standard, inspect
  anything, or store photos as proof.
- "Done" is your judgement on the day. A clean that looks fine can still miss
  something you only notice later.
- Coverage counts lines, not effort. Five easy lines and one hard line weigh the
  same.
- The price per completed line is arithmetic on the price you paid, nothing
  more. It is not a market rate and not a refund you are owed.
- Amounts are in rupees, kept as integer paise. No GST, no invoices.
- Single user, one local file. No sync, no backups, no encryption. Room names,
  task names and notes are stored in plain text in the JSON file.
- Durability is limited to this: the store is written to a temp file and
  swapped in with an atomic replace, so a failed write leaves the old store in
  place. This is tested. Nothing more is claimed.

## Tests

```
python -m unittest -v
```

23 tests, standard library only, no clock or timezone dependence. CI runs on
ubuntu-24.04 and windows-latest with Python 3.9 and 3.13.

## License

MIT. See LICENSE.
