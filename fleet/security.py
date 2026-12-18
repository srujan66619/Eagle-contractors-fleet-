from datetime import timedelta
from django.conf import settings
from django.db import transaction
from django.http import HttpResponse
from django.utils.crypto import salted_hmac
from django.utils.timezone import now
from .models import LoginWindow


def limit_login(get_response):
    def handle(request):
        if request.method != "POST" or request.path not in ("/login/", "/admin/login/"):
            return get_response(request)
        # In compose only Caddy is publicly reachable. It sets the client header.
        address = request.META.get("REMOTE_ADDR", "")
        if settings.PROD:
            address = request.headers.get("X-Forwarded-For", address).split(",")[-1].strip()
        key = salted_hmac("login", address, algorithm="sha256").hexdigest()
        with transaction.atomic():
            current = now()
            LoginWindow.objects.filter(expires__lte=current).delete()
            window, _ = LoginWindow.objects.get_or_create(
                address_hash=key, defaults={"expires": current + timedelta(minutes=5)})
            if window.attempts >= 12:
                return HttpResponse("Too many attempts. Try again in five minutes.", status=429,
                                    headers={"Retry-After": "300"})
            window.attempts += 1
            window.save(update_fields=["attempts"])
        response = get_response(request)
        if request.user.is_authenticated and response.status_code == 302:
            LoginWindow.objects.filter(pk=key).delete()
        return response
    return handle


def private_pages(get_response):
    from django.utils.cache import add_never_cache_headers
    def handle(request):
        response = get_response(request)
        if request.user.is_authenticated or request.path.startswith(("/admin/","/login/")):
            add_never_cache_headers(response)
        response.headers["Permissions-Policy"] = "camera=(self), geolocation=(self), microphone=()"
        response.headers.setdefault("Content-Security-Policy", "frame-ancestors 'none'; object-src 'none'; base-uri 'self'; form-action 'self'")
        return response
    return handle
