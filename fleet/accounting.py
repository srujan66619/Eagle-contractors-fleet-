from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP
from django import forms
from django.contrib.auth.decorators import login_required, permission_required
from django.shortcuts import render
from django.utils.timezone import localdate
from .models import Posting, Payroll, Movement, Expense, Receipt

CENT = Decimal("0.01")


def integrate(row, operator):
    """Called inside the editor's immediate transaction, before saving the source."""
    if isinstance(row, Payroll):
        if row.status != "Paid":
            return
        if row.date > localdate() or row.net >= 10**10:
            raise forms.ValidationError("Check the payroll month and net payment.")
        row.paid_on = localdate()
        debit, credit, value = "Expense · Payroll", "Bank", row.net
        reference = f"Payroll {row.date} / {row.employee.code}"
        date = row.paid_on
    else:
        reference, date = row.reference, row.date
        if row.kind == "Receive":
            debit, credit, value = "Inventory", "Bank", row.quantity * row.unit_cost
        elif row.kind=="Return":
            from django.db.models import Sum
            issue=row.original_issue
            previous=issue.returns.aggregate(q=Sum("quantity"),amount=Sum("journal__amount"))
            qty=(previous["q"] or 0)+row.quantity
            original=(issue.journal.amount*qty/issue.quantity).quantize(CENT, rounding=ROUND_HALF_UP)
            value=original-(previous["amount"] or 0)
            row.vehicle=issue.vehicle
            debit,credit="Inventory","Expense · Parts"
        else:
            value=(row.item.stock_value*row.quantity/row.item.available).quantize(CENT,rounding=ROUND_HALF_UP)
            if value<0 or value>=10**10:
                raise forms.ValidationError("Movement value outside accounting range.")
            if row.kind=="Transfer":
                row.transfer_value=value
                return
            debit,credit="Expense · Parts","Inventory"
    row.journal = Posting.objects.create(date=date, reference=reference, operator=operator,
        amount=value, debit=debit, credit=credit)


class Statement(forms.Form):
    date = forms.DateField(widget=forms.DateInput(attrs={"type":"date"}))
    account = forms.ChoiceField(choices=[(a,a) for a in ("Bank","Cash","UPI")])
    closing = forms.DecimalField(required=False, decimal_places=2, max_digits=18)


@login_required
@permission_required(["fleet.view_posting","fleet.view_receipt","fleet.view_expense"], raise_exception=True)
def statement(request):
    form = Statement(request.GET or {"date":localdate(),"account":"Bank"})
    from .reconciliation import Reconcile
    comparison = Reconcile(request.POST if request.method == "POST" else None, request.FILES or None, auto_id="compare_%s")
    context = dict(form=form, key="statement", comparison=comparison)
    if comparison.is_valid():
        context["result"] = comparison.compare()
    if form.is_valid():
        end = form.cleaned_data["date"]
        balances = defaultdict(Decimal)
        income = expenses = Decimal(0)
        for entry in Posting.objects.filter(date__lte=end):
            for name, value in [(entry.debit,entry.amount),(entry.credit,-entry.amount)]:
                if name == "Trip revenue" or name.startswith("Revenue · "):
                    income -= value
                elif name.startswith("Expense · "):
                    expenses += value
                else:
                    balances[name] += value
        assets = {k:v for k,v in balances.items() if v>0}
        debt = {k:-v for k,v in balances.items() if v<0}
        net = income-expenses
        book = balances[form.cleaned_data["account"]]
        closing = form.cleaned_data["closing"]
        context.update(assets=assets, debt=debt, book=book, net=net, income=income, expenses=expenses,
            total=sum(assets.values()), right=sum(debt.values())+net,
            variance=None if closing is None else closing-book,
            legacy=Movement.objects.filter(journal=None,date__lte=end).exclude(kind="Transfer").count(),
            old_pay=Payroll.objects.filter(status="Paid",journal=None,date__lte=end).count(),
            drafts=Expense.objects.filter(review="Approved",posting=None,date__lte=end).count()
                + Receipt.objects.filter(posting=None,date__lte=end).count())
    return render(request,"statement.html",context)
