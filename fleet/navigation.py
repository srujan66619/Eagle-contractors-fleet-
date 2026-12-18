def navigation(request):
    user=request.user
    if not user.is_authenticated:
        return {}
    groups = {
        "Operations":[("trips","Trips","trip"),("vehicles","Vehicles","vehicle"),
                      ("drivers","Drivers","driver"),("maintenance","Maintenance","maintenance"),
                      ("documents","Documents","document"),("rates","Rate cards","rate")],
        "Finance":[("expenses","Expenses","expense"),("invoices","Invoices","invoice"),
                   ("receipts","Receipts","receipt"),("cashbook","Cashbook","receipt","expense"),
                   ("ledger","General ledger","posting","receipt","expense")],
        "People":[("attendance","Attendance","attendance"),("sites","Sites","site"),
                  ("checkins","Site check-in","checkin"),("tickets","Support","ticket")],
    }
    menu={}
    for group,links in groups.items():
        visible=[(key,label) for key,label,*models in links
                 if user.has_perms(["fleet.view_"+model for model in models])]
        if visible:
            menu[group]=visible
    return {"menu":menu}
