"""Aggregate only the petitions already visible to this staff member."""
from datetime import date, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))


def bucket(day, period, back=0):
    if period == "monthly":
        year, month = divmod(day.year * 12 + day.month - 1 - back, 12)
        return date(year, month + 1, 1)
    if period == "weekly":
        return day - timedelta(days=day.weekday() + 7 * back)
    return day - timedelta(days=back)


def metrics(name):
    return dict(name=name, total=0, resolved=0, rejected=0, open=0, overdue=0,
                timed=0, seconds=0, ratings=0, points=0, feedback=0)


def finish(row):
    seconds, points = row.pop("seconds"), row.pop("points")
    row["mean_hours"] = round(seconds / row["timed"] / 3600, 2) if row["timed"] else None
    row["satisfaction"] = round(points / row["ratings"], 2) if row["ratings"] else None
    return row


def performance(records, now, days):
    today = now.astimezone(IST).date()
    trends = {
        period: {bucket(today, period, i): dict(submitted=0, resolved=0)
                 for i in reversed(range(count))}
        for period, count in (("daily", 14), ("weekly", 12), ("monthly", 12))
    }
    total = metrics("All visible petitions")
    groups = {}
    for record in records:
        submitted, resolved = record["submitted"], record["first_resolution"]
        done = record["status"] in ("RESOLVED", "CLOSED")
        name = record["department__name"]
        if name not in groups:
            groups[name] = metrics(name or "Unassigned")
        for row in (total, groups[name]):
            row["total"] += 1
            if done:
                row["resolved"] += 1
                if resolved and submitted and resolved >= submitted:
                    row["timed"] += 1
                    row["seconds"] += (resolved - submitted).total_seconds()
                if record["has_feedback"]:
                    row["feedback"] += 1
                if record["rating"] is not None:
                    row["ratings"] += 1
                    row["points"] += record["rating"]
            elif record["status"] == "REJECTED":
                row["rejected"] += 1
            else:
                row["open"] += 1
                if submitted and now - submitted >= timedelta(days=days):
                    row["overdue"] += 1
        for key, stamp in (("submitted", submitted), ("resolved", resolved if done else None)):
            if not stamp:
                continue
            day = stamp.astimezone(IST).date()
            for period, series in trends.items():
                start = bucket(day, period)
                if start in series:
                    series[start][key] += 1
    return dict(as_of=now.isoformat(), days=days, overall=finish(total),
                departments=sorted(map(finish, groups.values()), key=lambda row: -row["open"]),
                trends={period: [dict(start=k.isoformat(), **v) for k, v in series.items()]
                        for period, series in trends.items()})
