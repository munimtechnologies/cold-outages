# SPDX-License-Identifier: Apache-2.0
"""Parsing of ERCOT 60-Day SCED Disclosure generation-resource CSVs, copied unchanged from
outage/truth3_core.py (truth-3) so truth-4 reads and caches days exactly as truth-3 did.

MV2 of Munim, Inc. (mv2@munimtech.com). Made with AI agents working in MV2's name. Apache-2.0.
"""
import csv
import datetime as dt

UTC = dt.timezone.utc


def guess_op_day(publish):
    """ERCOT posts each 60-day SCED file 60 days after its operating day."""
    return dt.date.fromisoformat(publish[:10]) - dt.timedelta(days=60)


def _nth_sunday(year, month, n):
    first = dt.date(year, month, 1)
    return first + dt.timedelta(days=(6 - first.weekday()) % 7 + 7 * (n - 1))


def central_to_utc(local, repeated=False):
    """Naive US Central prevailing time -> aware UTC. `repeated` marks the second 01:xx
    hour on the day daylight time ends (ERCOT's Repeated Hour Flag = Y)."""
    y = local.year
    start = dt.datetime.combine(_nth_sunday(y, 3, 2), dt.time(2))
    amb = dt.datetime.combine(_nth_sunday(y, 11, 1), dt.time(1))
    if local < start:
        off = 6
    elif local < amb:
        off = 5
    elif local < amb + dt.timedelta(hours=1):
        off = 6 if repeated else 5
    else:
        off = 6
    return (local + dt.timedelta(hours=off)).replace(tzinfo=UTC)


NEEDED = ("SCED Time Stamp", "Resource Name", "Resource Type", "HSL",
          "Telemetered Resource Status", "Telemetered Net Output")
REPEAT = "Repeated Hour Flag"   # optional; treated as "N" when a file lacks it


def norm(name):
    return " ".join(str(name).split())


def to_float(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def iter_gen_rows(lines):
    """Rows of a 60d_SCED_Gen_Resource_Data CSV (an iterable of text lines) as
    (utc_epoch_seconds, resource, type, status, hsl, net_output, local_date_text)."""
    reader = csv.reader(lines)
    header = [norm(h) for h in next(reader)]
    idx = {h: i for i, h in enumerate(header)}
    missing = [c for c in NEEDED if c not in idx]
    if missing:
        raise ValueError("missing columns: %s" % missing)
    its, iname, ityp, ihsl, ist, iout = (idx[c] for c in NEEDED)
    irep = idx.get(REPEAT)
    width = max(its, iname, ityp, ihsl, ist, iout, irep if irep is not None else 0) + 1
    cache = {}
    for row in reader:
        if len(row) < width:
            continue
        ts = row[its].strip()
        if not ts:
            continue
        key = (ts, irep is not None and row[irep].strip().upper() == "Y")
        e = cache.get(key)
        if e is None:
            local = dt.datetime.strptime(ts, "%m/%d/%Y %H:%M:%S")
            e = int(central_to_utc(local, key[1]).timestamp())
            cache[key] = e
        yield (e, row[iname].strip(), row[ityp].strip().upper(), row[ist].strip().upper(),
               to_float(row[ihsl].strip()), to_float(row[iout].strip()), ts[:10])
