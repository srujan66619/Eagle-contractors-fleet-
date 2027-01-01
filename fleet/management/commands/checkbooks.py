"""Read-only consistency checks. Never infer an opening balance."""
from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils.timezone import localdate
from fleet.models import Posting, Movement, Payroll, Trip, Receipt, Expense, Transaction


class Command(BaseCommand):
    help = "Reconcile source records to journals and replay stock costing."

    @transaction.atomic
    def handle(self, **options):
        errors = []
        def check(condition, obj, message):
            if not condition:
                errors.append(f"{obj._meta.label} #{obj.pk} {message}")

        def match(entry, date, debit, credit, amount):
            check((entry.date, entry.debit, entry.credit, entry.amount) ==
                  (date, debit, credit, amount), entry, "source mismatch")

        rows = Posting.objects.select_related("movement","payroll","transaction","receipt",
                                              "expense","reversal_of")
        count = 0
        for entry in rows:
            count += 1
            links = [getattr(entry,k,None) for k in
                     ("movement","payroll","transaction","receipt","expense","reversal_of")]
            check(sum(v is not None for v in links)==1,entry,"invalid source count")
            check(entry.date <= localdate() and entry.amount >= 0 and entry.debit != entry.credit,
                  entry,"invalid journal")
            _, pay, manual, receipt, expense, original = links
            if pay:
                check(pay.status=="Paid" and pay.paid_on, pay, "invalid pay status")
                match(entry,pay.paid_on,"Expense · Payroll","Bank",pay.net)
            if manual:
                head = manual.kind+" · "+manual.head
                debit,credit = (manual.account,head) if manual.kind=="Revenue" else (head,manual.account)
                match(entry,manual.date,debit,credit,manual.amount)
            if receipt:
                match(entry,receipt.date,receipt.method,"Trip revenue",receipt.amount)
            if expense:
                check(expense.review=="Approved" and expense.payment_account in ("","Cash","Bank","UPI"),
                      expense,"review status or account")
                match(entry,expense.date,"Expense · "+expense.category,expense.payment_account or "Cash",expense.amount)
            if original:
                check(original.date<=entry.date and not original.reversal_of_id and
                      not hasattr(original,"movement") and not hasattr(original,"payroll"),
                      entry,"invalid reversal")
                match(entry,entry.date,original.credit,original.debit,original.amount)

        balances = defaultdict(lambda:[0,Decimal(0)])
        returns = defaultdict(lambda:[0,Decimal(0)])
        for move in Movement.objects.select_related("journal").order_by("date","pk"):
            qty, cost = balances[move.item_id]
            if move.kind=="Transfer":
                check(not move.journal_id and move.destination_id and move.quantity>0 and qty>=move.quantity,
                      move,"invalid transfer")
                if qty>0 and move.destination_id:
                    value=(cost*move.quantity/qty).quantize(Decimal(".01"),rounding=ROUND_HALF_UP)
                    check(value==move.transfer_value,move,"transfer value mismatch")
                    other,worth=balances[move.destination_id]
                    balances[move.destination_id]=[other+move.quantity,worth+value]
                    balances[move.item_id]=[qty-move.quantity,cost-value]
                continue
            check(move.journal_id and move.quantity>0,move,"missing valuation or invalid quantity")
            if move.kind=="Return":
                issue=move.original_issue
                if not issue or not issue.journal_id or issue.kind!="Issue" or not issue.quantity:
                    check(False,move,"missing original issue")
                    continue
                returned,refunded=returns[issue.pk]
                returned+=move.quantity
                check(issue.vehicle_id==move.vehicle_id and issue.item_id==move.item_id and returned<=issue.quantity,
                      move,"mismatched return")
                total=(issue.journal.amount*returned/issue.quantity).quantize(Decimal(".01"),rounding=ROUND_HALF_UP)
                value=total-refunded
                returns[issue.pk]=[returned,total]
                if move.journal_id:
                    match(move.journal,move.date,"Inventory","Expense · Parts",value)
                balances[move.item_id]=[qty+move.quantity,cost+value]
                continue
            if move.kind=="Receive":
                check(move.unit_cost and move.unit_cost>0,move,"missing purchase cost")
                value = (move.unit_cost or Decimal(0))*move.quantity
                if move.journal_id:
                    match(move.journal,move.date,"Inventory","Bank",value)
                balances[move.item_id]=[qty+move.quantity,cost+value]
            else:
                check(qty>=move.quantity,move,"negative inventory")
                if qty>0:
                    value=(cost*move.quantity/qty).quantize(Decimal(".01"),rounding=ROUND_HALF_UP)
                    if move.journal_id:
                        match(move.journal,move.date,"Expense · Parts","Inventory",value)
                    balances[move.item_id]=[qty-move.quantity,cost-value]
        from fleet.models import Item
        for part in Item.objects.all():
            quantity, value = balances[part.pk]
            check(quantity==part.available and value==part.stock_value and quantity>=0 and value>=0,
                  part,"quantity or valuation mismatch")
        for pay in Payroll.objects.filter(status="Paid",journal=None):
            check(False,pay,"paid without journal")
        for trip in Trip.objects.filter(receipt__isnull=False).distinct():
            check(not trip.paid or (trip.status=="Completed" and trip.paid<=trip.fare),trip,"receipt mismatch")
        drafts = Transaction.objects.filter(posting=None).count()+Receipt.objects.filter(posting=None).count()+Expense.objects.filter(
            review="Approved",posting=None).count()
        self.stdout.write(f"{count} journals, {len(balances)} stock items, {drafts} drafts")
        if errors:
            raise CommandError("\n".join(errors))
        self.stdout.write("Internal checks passed. Confirm opening balances and external statements separately.")
