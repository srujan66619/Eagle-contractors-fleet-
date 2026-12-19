from datetime import timedelta
from django.db.models import Count


def activity(trips, today, period):
    """Summarise the current status of trips by dispatch date."""
    days = 14 if period == "14" else 7
    first = today - timedelta(days=days-1)
    rows = trips.filter(date__range=(first,today)).order_by().values("date","status").annotate(n=Count("pk"))
    counts = {(row["date"],row["status"]):row["n"] for row in rows}
    dates = [first+timedelta(days=i) for i in range(days)]
    totals = [sum(v for (d,_),v in counts.items() if d==day) for day in dates]
    peak = max(1,max(totals))
    points = []
    for i,(date,total) in enumerate(zip(dates,totals)):
        points.append(dict(date=date,total=total,x=round(600*i/(days-1)),y=135-round(122*total/peak)))
    return dict(days=days,points=points,total=sum(totals),
        completed=sum(v for (_,s),v in counts.items() if s=="Completed"))
