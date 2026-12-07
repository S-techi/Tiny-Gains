from django.contrib import admin

from .models import DailyEntry, GrowthArea, Habit, HabitLog, Prompt, PromptAnswer, PromptPack


class PromptInline(admin.TabularInline):
    model = Prompt
    fields = ('question_text', 'sort_order')
    extra = 0
    fk_name = 'pack'


@admin.register(PromptPack)
class PromptPackAdmin(admin.ModelAdmin):
    list_display = ('title', 'key', 'sort_order')
    inlines = [PromptInline]


@admin.register(GrowthArea)
class GrowthAreaAdmin(admin.ModelAdmin):
    list_display = ('title', 'owner', 'archived')


@admin.register(Habit)
class HabitAdmin(admin.ModelAdmin):
    list_display = ('name', 'owner', 'growth_area', 'archived')


@admin.register(HabitLog)
class HabitLogAdmin(admin.ModelAdmin):
    list_display = ('habit', 'owner', 'log_date', 'status')


@admin.register(DailyEntry)
class DailyEntryAdmin(admin.ModelAdmin):
    list_display = ('owner', 'entry_date', 'rating', 'mood')


admin.site.register(Prompt)
admin.site.register(PromptAnswer)