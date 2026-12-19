#!/usr/bin/env python3
"""deepclean-book: was the deep clean actually the scope you paid for?

A deep-clean quote lists rooms and tasks. At the end you are told it is done.
This keeps the scope that was agreed, line by line, and what you found at
inspection: done, partial or not done. The report gives the coverage, the price
per completed line, and lists every line that was not done, so the next booking
is made on the last one's evidence.

Zero dependencies, Python 3.9+. Data is one JSON file, replaced atomically.
"""
import argparse
import json
import os
import re
import sys
import tempfile
from datetime import datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

DEFAULT_FILE = "deepclean-book.json"


class BookError(Exception):
    pass


def parse_date(text):
    try:
        return datetime.strptime(text, "%Y-%m-%d").date()
    except ValueError:
        raise BookError("bad date %r, use YYYY-MM-DD" % text)


def parse_amount(text):
    """Rupee amount to integer paise. Rejects negatives and >2 decimals."""
    try:
        value = Decimal(text)
    except InvalidOperation:
        raise BookError("bad amount %r" % text)
    if not value.is_finite() or value < 0:
        raise BookError("amount must be zero or more: %r" % text)
    paise = value * 100
    if paise != paise.to_integral_value():
        raise BookError("amount has more than 2 decimals: %r" % text)
    return int(paise)


def fmt_amount(paise):
    sign = "-" if paise < 0 else ""
    paise = abs(paise)
    return "Rs %s%d.%02d" % (sign, paise // 100, paise % 100)


def slug(name):
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    if not s:
        raise BookError("name needs letters or digits")
    return s


def load(path):
    if not os.path.exists(path):
        return {"jobs": {}, "lines": [], "next_line": 1}
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError) as exc:
        raise BookError("cannot read %s: %s" % (path, exc))
    for key in ("jobs", "lines", "next_line"):
        if key not in data:
            raise BookError("%s is not a deepclean-book file" % path)
    return data


def save(path, data):
    directory = os.path.dirname(os.path.abspath(path))
    fd, tmp = tempfile.mkstemp(prefix=".deepclean-book-", dir=directory)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2, sort_keys=True)
            fh.write("\n")
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def find_job(data, name):
    key = slug(name)
    if key not in data["jobs"]:
        raise BookError("no job %r, add it first" % name)
    return key


def find_line(data, line_id):
    for line in data["lines"]:
        if line["id"] == line_id:
            return line
    raise BookError("no scope line %r" % line_id)


def cmd_job(data, args):
    key = slug(args.name)
    if key in data["jobs"]:
        raise BookError("job %r already exists" % key)
    data["jobs"][key] = {
        "name": args.name,
        "provider": args.provider,
        "date": parse_date(args.on).isoformat(),
        "price": parse_amount(args.price),
        "note": args.note or "",
    }
    print("job %s: %s by %s on %s, %s"
          % (key, args.name, args.provider, data["jobs"][key]["date"],
             fmt_amount(data["jobs"][key]["price"])))


def cmd_line(data, args):
    key = find_job(data, args.job)
    line_id = "l%d" % data["next_line"]
    data["next_line"] += 1
    data["lines"].append({
        "id": line_id,
        "job": key,
        "room": args.room,
        "task": args.task,
        "status": "unchecked",
        "note": "",
    })
    print("line %s for %s: %s, %s" % (line_id, key, args.room, args.task))


def cmd_check(data, args):
    line = find_line(data, args.line)
    if args.status not in ("done", "partial", "no"):
        raise BookError("--status must be done, partial or no")
    if line["status"] != "unchecked":
        raise BookError("line %r was already checked as %s" % (line["id"], line["status"]))
    line["status"] = args.status
    line["note"] = args.note or ""
    print("line %s: %s %s marked %s" % (line["id"], line["room"], line["task"], args.status))


def cmd_report(data, args):
    as_of = parse_date(args.as_of)
    keys = sorted(data["jobs"])
    if args.job:
        keys = [find_job(data, args.job)]
    print("deepclean-book report as of %s" % as_of.isoformat())
    print("Only what you logged is counted. This is your own inspection, not a standard.")
    if not keys:
        print("no jobs yet")
        return
    for key in keys:
        job = data["jobs"][key]
        if parse_date(job["date"]) > as_of:
            continue
        lines = [l for l in data["lines"] if l["job"] == key]
        done = [l for l in lines if l["status"] == "done"]
        partial = [l for l in lines if l["status"] == "partial"]
        not_done = [l for l in lines if l["status"] == "no"]
        unchecked = [l for l in lines if l["status"] == "unchecked"]
        print("")
        print("%s (%s), %s on %s, paid %s" % (job["name"], key, job["provider"],
                                              job["date"], fmt_amount(job["price"])))
        if not lines:
            print("  no scope lines recorded, so nothing could be checked")
            continue
        total = len(lines)
        covered = len(done) + len(partial) * Decimal("0.5")
        percent = (Decimal(covered) * 100 / Decimal(total)).quantize(
            Decimal("1"), rounding=ROUND_HALF_UP)
        print("  scope lines: %d, done %d, partial %d, not done %d, unchecked %d"
              % (total, len(done), len(partial), len(not_done), len(unchecked)))
        print("  coverage: %d%% (a partial line counts as half)" % int(percent))
        if done:
            per_line = (Decimal(job["price"]) / Decimal(len(done))).quantize(
                Decimal("1"), rounding=ROUND_HALF_UP)
            print("  price per completed line: %s" % fmt_amount(int(per_line)))
        for line in not_done:
            print("  not done: %s %s, %s%s"
                  % (line["id"], line["room"], line["task"],
                     " (%s)" % line["note"] if line["note"] else ""))
        for line in partial:
            print("  partial: %s %s, %s%s"
                  % (line["id"], line["room"], line["task"],
                     " (%s)" % line["note"] if line["note"] else ""))
        if not_done:
            print("  ! NOT DONE: %d line(s) were paid for and not done" % len(not_done))
        if partial:
            print("  ! PARTIAL: %d line(s) only partly done" % len(partial))
        if unchecked:
            print("  ! UNCHECKED: %d line(s) have no result yet" % len(unchecked))
        if not done and not partial and not not_done:
            print("  ! NO CHECKS: nothing on this job has been inspected yet")


def build_parser():
    p = argparse.ArgumentParser(prog="deepclean_book.py",
                                description="Did the deep clean cover the scope you paid for?")
    p.add_argument("--file", default=DEFAULT_FILE, help="data file (default %s)" % DEFAULT_FILE)
    sub = p.add_subparsers(dest="command", required=True)

    j = sub.add_parser("job", help="add a deep-clean job")
    j.add_argument("name")
    j.add_argument("--provider", required=True, help="who did the work")
    j.add_argument("--on", required=True, help="date of the clean YYYY-MM-DD")
    j.add_argument("--price", required=True, help="what you paid")
    j.add_argument("--note")

    l = sub.add_parser("line", help="add one line of the agreed scope")
    l.add_argument("job")
    l.add_argument("room")
    l.add_argument("task")
    l.add_argument("--note")

    c = sub.add_parser("check", help="record what you found for a scope line")
    c.add_argument("line")
    c.add_argument("--status", required=True, choices=["done", "partial", "no"])
    c.add_argument("--note")

    r = sub.add_parser("report", help="coverage and what was missed")
    r.add_argument("job", nargs="?")
    r.add_argument("--as-of", required=True, help="date YYYY-MM-DD")
    return p


HANDLERS = {
    "job": cmd_job,
    "line": cmd_line,
    "check": cmd_check,
    "report": cmd_report,
}


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        data = load(args.file)
        HANDLERS[args.command](data, args)
        if args.command in ("job", "line", "check"):
            save(args.file, data)
    except BookError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
