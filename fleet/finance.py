from collections import defaultdict
from decimal import Decimal
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.timezone import localdate
from .models import Expense, Receipt, Posting
from .views import Period, modules, review_token


@login_required
def ledger(request):
    user = request.user
    if not user.has_perms(["fleet.view_posting","fleet.view_receipt","fleet.view_expense"]):
        raise PermissionDenied
    sources = {
        "receipt": Receipt.objects.filter(posting__isnull=True),
        "expense": Expense.objects.filter(posting__isnull=True, review="Approved"),
    }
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
                obj = get_object_or_404(sources[kind],pk=pk)
                if review_token(obj)!=request.POST.get("token"):
                    return HttpResponse("Record changed. Refresh before posting.",status=409)
                if obj.date > localdate():
                    return HttpResponse("Future entries cannot be posted.",status=409)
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
    drafts=[(kind,obj,review_token(obj)) for kind,items in sources.items()
            for obj in period.restrict(items).select_related().order_by("-date")]
    entries=period.restrict(Posting.objects.select_related("reversal")).order_by("date","pk")
    balances=defaultdict(lambda:[Decimal("0.00"),Decimal("0.00")])
    total=Decimal("0.00")
    for item in entries:
        balances[item.debit][0]+=item.amount
        balances[item.credit][1]+=item.amount
        total+=item.amount
    accounts=[(name,d,c,d-c) for name,(d,c) in sorted(balances.items())]
    return render(request,"ledger.html",dict(nav=modules,key="ledger",period=period,
        drafts=drafts,entries=entries,accounts=accounts,total=total))
