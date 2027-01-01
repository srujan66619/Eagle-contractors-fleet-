def navigation(request):
    user=request.user
    if not user.is_authenticated:
        return {}
    groups = {
        "Fleet":[("live","Live trips","trip"),("driverboard","Driver dashboard","trip","driver"),("parties","Party masters","party"),("partytypes","Party types","partytype"),("stops","Pickup & drop locations","routestop"),("routes","Live routes","trackpoint","trip"),("tickets","Support","ticket"),("trips","Trips","trip"),("vehicles","Vehicles","vehicle"),
                      ("drivers","Drivers","driver"),("maintenance","Maintenance","maintenance"),
                      ("documents","Documents","document"),("renewals","Expiry alerts","document"),("rates","Rate cards","rate"),("services","Trip additional services","additionalservice"),("expenses","Vehicle expenses","expense")],
        "HRM":[("mobileprofiles","Mobile assignments","mobileprofile"),("shiftreview","Attendance approvals","mobileshift"),("organization","Organization","organizationentry"),("salaries","Salary structures","salaryplan"),("shiftpolicies","Attendance policies","attendancepolicy"),("policies","Leave policies","leavepolicy"),("holidays","Holidays","holiday"),("payslips","Payslips","payroll"),("departments","Departments","department"),("employees","Employees","employee"),
               ("timesheets","Timesheets","timesheet"),("calendar","Monthly calendar","employee","timesheet","leave"),("leaves","Leave requests","leave"),("credits","Leave credits","leavecredit","employee","leave"),("monthlyhours","Monthly hours","employee","timesheet","payroll"),
               ("payroll","Payroll","payroll"),("attendance","Driver attendance","attendance"),
               ("sites","Geofences & sites","site"),("locations","Employee live locations","employeeposition","site"),("punches","Punch details","mobileshift"),("checkins","Site check-in","checkin")],
        "Inventory Management":[("warehouses","Warehouses","warehouse"),("suppliers","Suppliers","supplier"),
               ("items","Stock levels","item"),("movements","Stock movements","movement")],
        "Simple Finance Operations":[("orchestration","Orchestration","posting","receipt","expense"),("paymentaccounts","Payment accounts","paymentaccount"),("trial","Trial balance","posting"),("tripreport","Trip finance report","trip","expense","receipt"),("accounts","Chart of accounts","account"),("analysis","Profit & party reports","posting","trip","expense","receipt"),("transactions","Manual entries","transaction"),("overheads","Overheads","overhead"),("expenses","Expenses","expense"),("invoices","Invoices","invoice"),
                   ("receipts","Receipts","receipt"),("cashbook","Cashbook","receipt","expense"),
                   ("performance","Fleet performance","trip","expense"),("statement","Balance sheet","posting","receipt","expense"),("daybook","Daily balances","posting","receipt","expense"),("ledger","General ledger","posting","receipt","expense")],
    }
    from .models import MobileProfile
    linked = MobileProfile.objects.filter(user=user,active=True,employee__active=True).exists()
    if linked:
        groups["HRM"].insert(0, ("myid","My profile & ID"))
    if user.has_perm("fleet.view_mobileprofile") or linked:
        groups["HRM"].insert(0,("mobileattendance","Mobile attendance"))
    from .branding import MODULES
    disabled={page for flag,pages in MODULES.items() if not getattr(request.brand,flag) for page in pages}
    panels=[]
    for (title,links),slug,caption,icon in zip(groups.items(),
        ("fleet","hrm","inventory","finance"),
        ("Trips, drivers & service","Employees, leave & payroll","Stores, receipts & issues","Transactions & reports"),
        ("M2 17V5h13v12H9 M15 9h4l3 5v3h-1 M15 17h1 M8 17a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0 M21 17a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0",
         "M13 8a4 4 0 1 1-8 0 4 4 0 1 1 8 0 M2 21v-2q0-5 7-5t7 5v2 M16 4q7 4 0 8 M18 15q4 1 4 6",
         "M12 2 2 7v10l10 5 10-5V7L12 2 M2 7l10 5 10-5 M12 12v10 M7 4.5l10 5",
         "M21 9V6H5a2 2 0 0 1 0-4h13v4 M3 4v15q0 2 2 2h16v-6 M22 10h-5a3 3 0 0 0 0 6h5z")):
        visible=[(key,label) for key,label,*models in links
                 if key not in disabled and user.has_perms(["fleet.view_"+model for model in models])]
        if visible and slug not in disabled:
            current=request.path.strip("/").split("/")[0]
            panels.append(dict(short={"inventory":"Inventory","finance":"Finance"}.get(slug,title),slug=slug,title=title,caption=caption,icon=icon,links=visible,
                               active=current in [slug]+[key for key,_ in visible]))
    from .models import Trip
    titles={"":"Overview","branding":"Brand settings","manager":"Approvals","owner":"Owner report",
            "clients":"Clients & plans","history":"Audit log","routes":"Live routes"}
    for panel in panels:
        titles.update(panel["links"])
        titles[panel["slug"]]=panel["short"]
    route=request.path.strip("/").split("/")[0]
    from .documents import upcoming
    count = upcoming().count() if user.has_perm("fleet.view_document") else 0
    return {"renewal_count":count, "page_title":titles.get(route,route.title()),"panels":panels,"sharing":Trip.objects.filter(status="On road",tracker=user).exists()}
