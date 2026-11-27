from django.urls import include, path, re_path
from rest_framework.routers import DefaultRouter
from rest_framework.decorators import api_view

from tasks.errors import error_response
from tasks.views import TaskViewSet


router = DefaultRouter()
router.register("tasks", TaskViewSet, basename="task")


@api_view(["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"])
def api_not_found(request, *args, **kwargs):
    return error_response("NOT_FOUND", "Resource not found", [], 404)


urlpatterns = [
    path("api/", include(router.urls)),
    re_path(r"^api/.*$", api_not_found),
]
