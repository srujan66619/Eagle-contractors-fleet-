from django.conf import settings
from django.http import JsonResponse, FileResponse


def manifest(request):
    return JsonResponse({
        "name":f"{request.brand.name} · {request.brand.product}",
        "short_name":request.brand.product[:20],
        "start_url":"/","scope":"/","display":"standalone",
        "background_color":"#ffffff","theme_color":"#102540",
        "icons":[{"src":f"/static/fleet-{size}.png","sizes":f"{size}x{size}","type":"image/png"}
                 for size in (192,512)]
    },content_type="application/manifest+json")


def worker(request):
    return FileResponse((settings.BASE_DIR/"static"/"worker.js").open("rb"),
                        content_type="application/javascript",headers={"Cache-Control":"no-cache"})
