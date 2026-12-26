"""Compare a private statement to the journal without importing or updating rows."""
import csv
import io
import re
from collections import Counter
from datetime import date
from decimal import Decimal

from django import forms
from django.db.models import Q
from django.utils.timezone import localdate

from .models import Posting


class Reconcile(forms.Form):
    channel = forms.ChoiceField(choices=[(a, a) for a in ("Bank", "Cash", "UPI")])
    start = forms.DateField(widget=forms.DateInput(attrs={"type":"date"}))
    end = forms.DateField(widget=forms.DateInput(attrs={"type":"date"}))
    opening = forms.DecimalField(max_digits=18, decimal_places=2)
    closing = forms.DecimalField(max_digits=18, decimal_places=2)
    statement = forms.FileField(widget=forms.FileInput(attrs={"accept":".csv"}))

    def clean(self):
        data = super().clean()
        if self.errors:
            return data
        if not data["start"] <= data["end"] <= localdate():
            raise forms.ValidationError("Choose a valid period ending today or earlier.")
        upload = data["statement"]
        if upload.size > 1024 * 1024:
            raise forms.ValidationError("Use a CSV up to 1 MB.")
        rows = Counter()
        try:
            reader = csv.reader(io.StringIO(upload.read().decode("utf-8-sig")), strict=True)
            if next(reader, None) != ["date", "reference", "amount"]:
                raise forms.ValidationError("Expected date,reference,amount as the first row.")
            for number, row in enumerate(reader, 2):
                if number > 10001:
                    raise forms.ValidationError("Use up to 10,000 rows.")
                day, reference, amount = (cell.strip() for cell in row)
                when = date.fromisoformat(day)
                if (when.isoformat() != day or not data["start"] <= when <= data["end"]
                        or not 1 <= len(reference) <= 160 or "\x00" in reference
                        or not re.fullmatch(r"[+-]?[0-9]{1,16}(?:\.[0-9]{1,2})?", amount)):
                    raise forms.ValidationError(f"Check date, reference and amount at row {number}.")
                rows[when, reference, Decimal(amount)] += 1
        except (ValueError, csv.Error) as exc:
            raise forms.ValidationError("Use UTF-8 CSV, three columns per row and YYYY-MM-DD dates.") from exc
        data["rows"] = rows
        return data

    def compare(self):
        data = self.cleaned_data
        channel = data["channel"]
        entries = Posting.objects.filter(Q(debit=channel) | Q(credit=channel),
                                         date__range=(data["start"], data["end"]))
        ledger = Counter((p.date, p.reference.strip(), p.amount if p.debit == channel else -p.amount)
                         for p in entries.iterator())
        rows = data["rows"]
        def variance(items):
            return data["closing"] - data["opening"] - sum(k[2]*n for k, n in items.items())
        missing = []
        for source, diff in (("Only on statement", rows-ledger), ("Only in journal", ledger-rows)):
            missing.extend((source, *key, count) for key, count in sorted(diff.items()))
        return dict(matches=sum((rows & ledger).values()), differences=missing,
                    statement_gap=variance(rows), book_gap=variance(ledger))
