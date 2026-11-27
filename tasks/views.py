from django.db import transaction
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.filters import OrderingFilter, SearchFilter
from rest_framework.response import Response

from .errors import error_response, serializer_error_response
from .idempotency import execute_idempotently
from .models import Task
from .pagination import TaskPagination
from .api import break_down_task, parse_task_text
from .serializers import TaskSerializer


class TaskViewSet(viewsets.ModelViewSet):
    queryset = Task.objects.select_related("parent").all()
    serializer_class = TaskSerializer
    pagination_class = TaskPagination
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ["completed", "priority", "parent"]
    search_fields = ["title", "description"]
    ordering_fields = ["created_at", "updated_at", "due_date", "priority", "title"]
    ordering = ["-created_at"]

    def create(self, request, *args, **kwargs):
        return execute_idempotently(request, lambda: super(TaskViewSet, self).create(request, *args, **kwargs))

    @action(detail=False, methods=["post"], url_path="from-text")
    def from_text(self, request):
        return execute_idempotently(request, lambda: self._handle_from_text(request))

    def _handle_from_text(self, request):
        text = request.data.get("text") if isinstance(request.data, dict) else None
        if not isinstance(text, str) or not text.strip():
            return error_response(
                "VALIDATION_ERROR",
                "Validation failed",
                [{"field": "text", "issue": "must be a non-empty string"}],
                status.HTTP_400_BAD_REQUEST,
            )
        return self._create_from_text(text)

    def _create_from_text(self, text):
        try:
            parsed = parse_task_text(text)
        except Exception as exc:
            return error_response(
                "PARSER_ERROR",
                "The task text could not be parsed",
                [{"field": "text", "issue": str(exc) or "parser failed"}],
                status.HTTP_502_BAD_GATEWAY,
            )

        serializer = self.get_serializer(data=parsed)
        if not serializer.is_valid():
            return serializer_error_response(
                serializer.errors,
                status.HTTP_502_BAD_GATEWAY,
                "PARSER_OUTPUT_INVALID",
                "Parsed task failed validation",
            )
        serializer.save()
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["get", "post"], url_path="subtasks")
    def subtasks(self, request, pk=None):
        task = self.get_object()
        if request.method == "GET":
            return Response(self.get_serializer(task.subtasks.all(), many=True).data)
        return execute_idempotently(request, lambda: self._create_subtask(request, task))

    def _create_subtask(self, request, task):
        if task.parent_id is not None:
            return error_response(
                "VALIDATION_ERROR",
                "Validation failed",
                [{"field": "parent", "issue": "a subtask cannot have subtasks"}],
                status.HTTP_400_BAD_REQUEST,
            )
        if not isinstance(request.data, dict):
            return error_response("VALIDATION_ERROR", "Validation failed", [{"field": "non_field_errors", "issue": "expected an object"}])
        data = request.data.copy()
        if "parent" in data and str(data["parent"]) != str(task.pk):
            return error_response(
                "VALIDATION_ERROR",
                "Validation failed",
                [{"field": "parent", "issue": "must match the task in the URL"}],
                status.HTTP_400_BAD_REQUEST,
            )
        data["parent"] = task.pk
        serializer = self.get_serializer(data=data)
        if not serializer.is_valid():
            return serializer_error_response(serializer.errors)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="breakdown")
    def breakdown(self, request, pk=None):
        task = self.get_object()
        return execute_idempotently(request, lambda: self._breakdown(task))

    def _breakdown(self, task):
        if task.parent_id is not None:
            return error_response(
                "VALIDATION_ERROR",
                "Validation failed",
                [{"field": "parent", "issue": "a subtask cannot be broken down"}],
                status.HTTP_400_BAD_REQUEST,
            )
        try:
            items = break_down_task(task)
        except Exception as exc:
            return error_response(
                "BREAKDOWN_ERROR",
                "The task could not be broken down",
                [{"field": "task", "issue": str(exc) or "breakdown failed"}],
                status.HTTP_400_BAD_REQUEST,
            )

        serializers = []
        error_details = []
        for index, item in enumerate(items):
            item["parent"] = task.pk
            serializer = self.get_serializer(data=item)
            serializers.append(serializer)
            if not serializer.is_valid():
                for detail in serializer_error_response(serializer.errors).data["error"]["details"]:
                    error_details.append({"field": f"subtasks.{index}.{detail['field']}", "issue": detail["issue"]})
        if error_details:
            return error_response("VALIDATION_ERROR", "Validation failed", error_details, status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            created = [serializer.save() for serializer in serializers]
        return Response(self.get_serializer(created, many=True).data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=["get"], url_path=r"priority/(?P<level>[^/.]+)")
    def priority(self, request, level=None):
        if level not in Task.Priority.values:
            return error_response(
                "VALIDATION_ERROR",
                "Validation failed",
                [{"field": "level", "issue": "must be one of low, medium, high"}],
                status.HTTP_400_BAD_REQUEST,
            )
        queryset = self.filter_queryset(self.get_queryset().filter(priority=level))
        page = self.paginate_queryset(queryset)
        if page is not None:
            return self.get_paginated_response(self.get_serializer(page, many=True).data)
        return Response(self.get_serializer(queryset, many=True).data)
