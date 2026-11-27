import re

from rest_framework import serializers

from .models import Task


class StrictBooleanField(serializers.BooleanField):
    def to_internal_value(self, data):
        if not isinstance(data, bool):
            raise serializers.ValidationError("must be a boolean", code="invalid")
        return data


class StrictDateField(serializers.DateField):
    def to_internal_value(self, data):
        if not isinstance(data, str) or re.fullmatch(r"\d{4}-\d{2}-\d{2}", data) is None:
            raise serializers.ValidationError("must use YYYY-MM-DD format", code="invalid")
        try:
            return super().to_internal_value(data)
        except serializers.ValidationError:
            raise serializers.ValidationError("must be a real YYYY-MM-DD date", code="invalid")


class TaskSerializer(serializers.ModelSerializer):
    title = serializers.CharField(
        max_length=255,
        error_messages={"blank": "must not be empty", "required": "must not be empty"},
    )
    description = serializers.CharField(
        error_messages={"blank": "must not be empty", "required": "must not be empty"},
    )
    completed = StrictBooleanField(required=False, default=False)
    due_date = StrictDateField(required=False, allow_null=True)
    parent = serializers.PrimaryKeyRelatedField(queryset=Task.objects.all(), allow_null=True, required=False)
    recurrence = serializers.CharField(max_length=32, allow_blank=True, allow_null=True, required=False)

    class Meta:
        model = Task
        fields = [
            "id", "title", "description", "completed", "due_date", "priority", "parent",
            "recurrence", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate(self, attrs):
        title = attrs.get("title", getattr(self.instance, "title", ""))
        description = attrs.get("description", getattr(self.instance, "description", ""))
        if not title or not title.strip():
            raise serializers.ValidationError({"title": "must not be empty"})
        if not description or not description.strip():
            raise serializers.ValidationError({"description": "must not be empty"})

        parent = attrs.get("parent", getattr(self.instance, "parent", None))
        if parent is not None:
            if self.instance is not None and parent.pk == self.instance.pk:
                raise serializers.ValidationError({"parent": "a task cannot be its own parent"})
            if parent.parent_id is not None:
                raise serializers.ValidationError({"parent": "subtasks cannot have subtasks"})
        if self.instance is not None and self.instance.subtasks.exists() and parent is not None:
            raise serializers.ValidationError({"parent": "a task with subtasks cannot become a subtask"})
        return attrs
