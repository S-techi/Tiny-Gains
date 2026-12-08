from django.contrib import admin

from .models import Task, WeeklyPlan


@admin.register(WeeklyPlan)
class WeeklyPlanAdmin(admin.ModelAdmin):
    list_display = ('owner', 'week_start', 'confirmed_at', 'closed_at', 'score')


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = ('title', 'owner', 'planned_date', 'status', 'added_later', 'carry_count')