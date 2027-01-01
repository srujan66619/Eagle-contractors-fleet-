from django.apps import AppConfig


class FleetConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'fleet'

    def ready(self):
        from django.db.models.signals import post_migrate
        post_migrate.connect(create_roles, sender=self, dispatch_uid="fleet.default_roles")


def create_roles(sender, using, **kwargs):
    from django.contrib.auth.management import create_permissions
    from django.contrib.auth.models import Group, Permission
    create_permissions(sender, using=using, verbosity=0)
    def edit(*models):
        return [f"{action}_{model}" for model in models for action in ("view","add","change")]

    roles = {
        "Eagle Owner": ["owner_report","quick_trip"] + ["view_"+model for model in (
            "trip","vehicle","driver","document","maintenance","expense","invoice",
            "posting","receipt","attendance","ticket","overhead","rate")],
        "Eagle Bookkeeper": edit("overhead"),
        "Eagle Dispatch": edit("trip","vehicle","driver","document","maintenance","ticket")
            + ["view_rate","view_expense","add_expense"],
        "Eagle Accounts": edit("invoice","rate") + [
            "view_expense","add_expense","view_receipt","add_receipt","view_trip",
            "view_posting","add_posting","view_vehicle"],
        "Eagle Supervisor": ["approve_trip","review_expense","view_expense","view_posting",
            "reverse_posting","view_receipt","view_trip","view_vehicle","view_driver",
            "view_invoice","view_checkin","view_attendance","view_maintenance"] + edit("ticket"),
        "Eagle Attendance": edit("attendance","checkin") + ["view_site","view_driver"],
    }
    roles["Eagle HRM"] = edit("department","employee","timesheet","leave","payroll")
    roles["Eagle Stores"] = edit("warehouse","supplier","item") + ["view_vehicle","view_movement","add_movement"]
    roles["Eagle Finance"] = roles["Eagle Accounts"] + ["view_transaction","add_transaction","change_transaction"]
    roles["Eagle Suite Reports"] = ["view_"+name for name in
        ("department","employee","timesheet","leave","payroll","warehouse","supplier","item","movement","transaction")]
    roles["Eagle HR Setup"] = edit("salaryplan","leavepolicy","holiday","attendancepolicy")
    roles["Eagle Leave Requests"] = ["view_leavecredit","add_leavecredit","view_employee","view_leave"]
    roles["Eagle Leave Approvals"] = ["view_leavecredit","change_leavecredit","view_employee","view_leave"]
    roles["Eagle Masters"] = edit("party","account","partytype","routestop")
    for role in ("Eagle Owner", "Eagle Dispatch"):
        roles[role] += ["view_partytype", "view_routestop"]
    roles["Eagle Services"] = edit("additionalservice")
    roles["Eagle Organization"] = edit("organizationentry")
    roles["Eagle Payment Setup"] = edit("paymentaccount")
    roles["Eagle Mobile HR"] = edit("mobileprofile","mobileshift") + ["view_site","view_employee","review_shift_photos"]
    roles["Eagle Geofences"] = edit("site")
    roles["Eagle Employee Locations"] = ["view_employeeposition","view_site"]
    roles["Eagle Tracking"] = ["view_trackpoint","view_trip"]
    for name,codes in roles.items():
        from django.conf import settings
        if (settings.BASE_DIR / "client.json").is_file():
            name=name.replace("Eagle ","Fleet ")
        group,created=Group.objects.using(using).get_or_create(name=name)
        if created:
            group.permissions.set(Permission.objects.using(using).filter(
                content_type__app_label="fleet",codename__in=codes))
