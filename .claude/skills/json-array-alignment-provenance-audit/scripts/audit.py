#!/usr/bin/env python3
"""Read-only audit of claimed original-to-new JSON array position mappings."""
import json
import os
import re
import stat
import sys

MAX_BYTES = 1_000_000
MAX_IDS = 10_000
MAX_CLAIMS = 20_000
ID_RE = re.compile(r"[A-Za-z0-9._:-]{1,128}\Z")


class Invalid(ValueError):
    pass


def read_stable(path):
    """Fail closed on final-component links, special files, and observed changes."""
    if os.name != "posix" or not hasattr(os, "O_NOFOLLOW") or not hasattr(os, "O_NONBLOCK"):
        raise Invalid("POSIX O_NOFOLLOW/O_NONBLOCK required")

    def signature(s):
        return s.st_dev, s.st_ino, s.st_mode, s.st_size, s.st_mtime_ns, s.st_ctime_ns

    before = os.lstat(path)
    if not stat.S_ISREG(before.st_mode) or before.st_size > MAX_BYTES:
        raise Invalid("expected bounded regular file")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        opened = os.fstat(fd)
        if not stat.S_ISREG(opened.st_mode) or signature(before) != signature(opened):
            raise Invalid("file changed during admission")
        parts, size = [], 0
        while True:
            block = os.read(fd, min(65536, MAX_BYTES + 1 - size))
            if not block:
                break
            parts.append(block)
            size += len(block)
            if size > MAX_BYTES:
                raise Invalid("file exceeds byte limit")
        after = os.fstat(fd)
        final = os.lstat(path)
        if signature(before) != signature(after) or signature(before) != signature(final) or size != before.st_size:
            raise Invalid("file changed while reading")
        return b"".join(parts)
    finally:
        os.close(fd)


def unique_keys(items):
    out = {}
    for k, v in items:
        if k in out:
            raise Invalid("duplicate object key")
        out[k] = v
    return out


def integer(s):
    if len(s.lstrip("-")) > 10:
        raise Invalid("integer digit bound exceeded")
    return int(s)


def no_float(s):
    raise Invalid("floats, exponents and nonfinite constants are forbidden")


def expect_keys(obj, keys):
    if type(obj) != dict or set(obj) != set(keys):
        raise Invalid("unexpected or missing object fields")


def id_value(v):
    if type(v) != str or not ID_RE.fullmatch(v):
        raise Invalid("ID must be a nonempty bounded ASCII stable key")
    return v


def index_by_id(xs):
    if type(xs) != list or len(xs) > MAX_IDS:
        raise Invalid("expected bounded array of string IDs")
    out = {}
    for i, raw in enumerate(xs):
        key = id_value(raw)
        if key in out:
            raise Invalid("duplicate source-array ID")
        out[key] = i
    return out


def audit(data):
    expect_keys(data, ("original", "new", "alignment"))
    original = index_by_id(data["original"])
    new = index_by_id(data["new"])
    claims = data["alignment"]
    if type(claims) != list or len(claims) > MAX_CLAIMS:
        raise Invalid("expected bounded alignment array")
    # Validate all structural data before verdict; bool is not int.
    prepared = []
    for row in claims:
        expect_keys(row, ("id", "new_index"))
        key = id_value(row["id"])
        idx = row["new_index"]
        if idx is not None and type(idx) != int:
            raise Invalid("new_index requires JSON integer or null")
        prepared.append((key, idx))

    errors = []
    review = []
    claimed_ids = set()
    claimed_indices = {}
    correct = set()
    for pos, (key, idx) in enumerate(prepared):
        if key in claimed_ids:
            errors.append({"claim": pos, "id": key, "reason": "duplicate_claim_id"})
        claimed_ids.add(key)
        if idx is not None:
            if idx in claimed_indices:
                errors.append({"claim": pos, "id": key, "reason": "duplicate_claim_index", "index": idx})
            claimed_indices[idx] = key
        if key not in original:
            review.append({"id": key, "reason": "unknown_claim_id"})
        if idx is not None:
            if idx < 0 or idx >= len(new):
                errors.append({"claim": pos, "id": key, "reason": "index_out_of_range", "index": idx})
            elif data["new"][idx] != key:
                errors.append({"claim": pos, "id": key, "reason": "wrong_index", "index": idx})
            elif key in original:
                correct.add(key)
        elif key in original and key in new:
            errors.append({"claim": pos, "id": key, "reason": "false_missing"})
    for key in original:
        if key not in new:
            review.append({"id": key, "reason": "missing_in_new"})
        if key not in claimed_ids:
            review.append({"id": key, "reason": "missing_claim"})
    for key in new:
        if key not in original:
            review.append({"id": key, "reason": "new_only_id"})
    status = "FAIL" if errors else "REVIEW" if review else "PASS"
    return {"status": status, "original_count": len(original), "new_count": len(new),
            "alignment_count": len(prepared), "correct_present_count": len(correct),
            "contradictions": errors,
            "review": sorted(review, key=lambda v:(v["id"], v["reason"]))}


def main(argv):
    try:
        if len(argv) != 2:
            raise Invalid("usage: audit.py INPUT.json")
        raw = read_stable(argv[1])
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_keys,
                          parse_int=integer, parse_float=no_float, parse_constant=no_float)
        result = audit(data)
    except (OSError, UnicodeError, ValueError, RecursionError) as exc:
        result = {"status": "INVALID", "error": str(exc)}
    print(json.dumps(result, sort_keys=True, ensure_ascii=True))
    return {"PASS":0, "FAIL":1, "REVIEW":2, "INVALID":3}[result["status"]]


if __name__ == "__main__":
    sys.exit(main(sys.argv))
