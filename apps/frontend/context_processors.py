from django.conf import settings


def analytics(request):
    return {'gtm_container_id': settings.GTM_CONTAINER_ID}
