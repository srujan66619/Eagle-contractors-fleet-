from collections import defaultdict
from decimal import Decimal
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Q, Sum
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.timezone import localdate
from .models import Account, Expense, Receipt, Posting, Transaction
from .views import Period, modules, review_token


def prepare_entry(entry, user, *, post):
    """Validate the account again on posting, including after a master change."""
    if entry.posting_id:
        raise PermissionDenied
    if Account.objects.exists() and not Account.objects.filter(
            kind=entry.kind, name=entry.head, active=True).exists():
        raise ValidationError("Choose an active account matching the transaction type.")
    if not post:
        return
    if not user.has_perm("fleet.add_posting"):
        raise PermissionDenied
    if entry.date > localdate():
        raise ValidationError("Future entries cannot be posted.")
    head = entry.kind+" · "+entry.head
    debit, credit = (entry.account, head) if entry.kind=="Revenue" else (head, entry.account)
    entry.posting = Posting.objects.create(reference=entry.reference, date=entry.date,
        amount=entry.amount, debit=debit, credit=credit, operator=user.username)


def draft_sources(user):
    sources = {
        "receipt": Receipt.objects.filter(posting__isnull=True),
        "expense": Expense.objects.filter(posting__isnull=True, review="Approved"),
    }
    if user.has_perm("fleet.view_transaction"):
        sources["manual"] = Transaction.objects.filter(posting=None)
    return sources


def statement(request, period, account, names):
    import csv
    from .owner import csv_row
    if not period.is_valid() or account not in names:
        return HttpResponse("Choose a valid account and date range.", status=400)
    records = Posting.objects.filter(Q(debit=account) | Q(credit=account))
    zero = Decimal("0.00")
    start = period.cleaned_data["start"]
    opening = zero
    if start:
        previous = records.filter(date__lt=start).aggregate(
            dr=Sum("amount", filter=Q(debit=account)), cr=Sum("amount", filter=Q(credit=account)))
        opening = (previous["dr"] or zero) - (previous["cr"] or zero)
    balance, dr, cr = opening, zero, zero
    rows = []
    for entry in period.restrict(records).order_by("date","pk"):
        debit = entry.amount if entry.debit==account else zero
        credit = entry.amount if entry.credit==account else zero
        balance += debit-credit
        dr += debit
        cr += credit
        other = entry.credit if entry.debit==account else entry.debit
        rows.append((entry.date, entry.pk, entry.reference, other, debit, credit, balance))
    if "csv" in request.GET:
        response = HttpResponse(content_type="text/csv", headers={
            "Content-Disposition": "attachment; filename=account-ledger.csv"})
        writer = csv.writer(response)
        writer.writerow(csv_row(["Account", account, "Start", start, "End", period.cleaned_data["end"]]))
        writer.writerow(["Date","Journal","Reference","Other account","Debit","Credit","Net debit"])
        writer.writerow(["","","Opening","","","",opening])
        writer.writerows(csv_row(row) for row in rows)
        writer.writerow(["","","Closing","",dr,cr,balance])
        return response
    return render(request,"account_ledger.html",dict(key="ledger",period=period,account=account,
        names=names,opening=opening,closing=balance,dr=dr,cr=cr,rows=rows))


@login_required
def ledger(request):
    user = request.user
    if not user.has_perms(["fleet.view_posting","fleet.view_receipt","fleet.view_expense"]):
        raise PermissionDenied
    sources = draft_sources(user)
    if request.method == "POST":
        kind = request.POST.get("kind")
        pk = request.POST.get("id","")
        if not pk.isdecimal() or len(pk)>18:
            return HttpResponse("Invalid record",status=400)
        with transaction.atomic():
            if kind == "reverse":
                if not user.has_perm("fleet.reverse_posting"):
                    raise PermissionDenied
                original = get_object_or_404(Posting,pk=pk,reversal__isnull=True,reversal_of__isnull=True)
                if hasattr(original,"movement") or hasattr(original,"payroll"):
                    return HttpResponse("Linked stock and payroll entries are locked.",status=409)
                reason = request.POST.get("reason","").strip()
                if not 1 <= len(reason) <= 100:
                    return HttpResponse("Provide a reversal reason",status=400)
                if original.receipt_id:
                    from .models import Trip
                    Trip.objects.filter(pk=original.receipt.trip_id).update(closed=False)
                Posting.objects.create(reversal_of=original,date=localdate(),amount=original.amount,
                    debit=original.credit,credit=original.debit,operator=user.username,
                    reference=f"Reverse #{pk} · {reason}")
            else:
                if not user.has_perm("fleet.add_posting") or kind not in sources:
                    raise PermissionDenied
                obj = get_object_or_404(sources[kind].select_for_update(),pk=pk)
                if review_token(obj)!=request.POST.get("token"):
                    return HttpResponse("Record changed. Refresh before posting.",status=409)
                if obj.date > localdate():
                    return HttpResponse("Future entries cannot be posted.",status=409)
                if kind=="manual":
                    try:
                        prepare_entry(obj, user, post=True)
                    except ValidationError as exc:
                        return HttpResponse(" ".join(exc.messages),status=409)
                    obj.save(update_fields=["posting"])
                    return redirect("/ledger/")
                if kind=="receipt":
                    debit,credit,ref=obj.method,"Trip revenue",obj.reference
                else:
                    if obj.payment_account not in ("","Cash","Bank","UPI"):
                        return HttpResponse("Review the payment account before posting.",status=409)
                    debit,credit,ref="Expense · "+obj.category,obj.payment_account or "Cash",f"Expense #{pk}"
                Posting.objects.create(**{kind:obj},date=obj.date,reference=ref,
                    debit=debit,credit=credit,amount=obj.amount,operator=user.username)
        return redirect("/ledger/")
    period=Period(request.GET)
    names=sorted(set(Posting.objects.values_list("debit",flat=True).union(
        Posting.objects.values_list("credit",flat=True))))
    if request.GET.get("account"):
        return statement(request,period,request.GET["account"],names)
    drafts=[(kind,obj,review_token(obj)) for kind,items in sources.items()
            for obj in period.restrict(items).select_related().order_by("-date")]
    entries=period.restrict(Posting.objects.select_related("reversal","movement","payroll")).order_by("date","pk")
    balances=defaultdict(lambda:[Decimal("0.00"),Decimal("0.00")])
    total=Decimal("0.00")
    for item in entries:
        balances[item.debit][0]+=item.amount
        balances[item.credit][1]+=item.amount
        total+=item.amount
    accounts=[(name,d,c,d-c) for name,(d,c) in sorted(balances.items())]
    return render(request,"ledger.html",dict(nav=modules,key="ledger",period=period,
        drafts=drafts,names=names,entries=entries,accounts=accounts,total=total))
