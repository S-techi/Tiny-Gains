from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class PromptPack(models.Model):
    """One of the built-in growth areas (Observation, Reading...) with its questions."""
    key = models.SlugField(unique=True)
    title = models.CharField(max_length=100)
    identity_suggestion = models.CharField(max_length=200, blank=True)
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ['sort_order', 'id']

    def __str__(self):
        return self.title


class GrowthArea(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='growth_areas')
    pack = models.ForeignKey(PromptPack, null=True, blank=True, on_delete=models.SET_NULL, related_name='growth_areas')
    title = models.CharField(max_length=100)
    identity_statement = models.CharField(max_length=200, blank=True)
    archived = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at', 'id']

    def __str__(self):
        return f'{self.title} ({self.owner})'


class Habit(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='habits')
    growth_area = models.ForeignKey(GrowthArea, on_delete=models.CASCADE, related_name='habits')
    name = models.CharField(max_length=200)
    two_minute_version = models.CharField(max_length=200, blank=True)
    cue = models.CharField(max_length=200, blank=True)
    reward = models.CharField(max_length=200, blank=True)
    archived = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at', 'id']

    def __str__(self):
        return self.name


class HabitLog(models.Model):
    DONE = 'done'
    PARTLY = 'partly'
    SKIPPED = 'skipped'
    STATUS_CHOICES = [
        (DONE, 'Done'),
        (PARTLY, 'Partly'),
        (SKIPPED, 'Skipped'),
    ]

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='habit_logs')
    habit = models.ForeignKey(Habit, on_delete=models.CASCADE, related_name='logs')
    log_date = models.DateField()
    status = models.CharField(max_length=10, choices=STATUS_CHOICES)
    skip_reason = models.CharField(max_length=100, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-log_date', 'id']
        constraints = [
            models.UniqueConstraint(fields=['habit', 'log_date'], name='one_log_per_habit_per_day'),
        ]
        indexes = [
            models.Index(fields=['owner', 'log_date']),
        ]

    def __str__(self):
        return f'{self.habit} on {self.log_date}: {self.status}'


class DailyEntry(models.Model):
    """The evening reflection. One per user per day."""
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='daily_entries')
    entry_date = models.DateField()
    rating = models.PositiveSmallIntegerField(
        null=True, blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(5)],
    )
    mood = models.CharField(max_length=30, blank=True)
    best_part = models.TextField(blank=True)
    worst_part = models.TextField(blank=True)
    learned = models.TextField(blank=True)
    failed_to_learn = models.TextField(blank=True)
    do_differently = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-entry_date']
        verbose_name_plural = 'daily entries'
        constraints = [
            models.UniqueConstraint(fields=['owner', 'entry_date'], name='one_entry_per_user_per_day'),
        ]

    def __str__(self):
        return f'{self.owner} on {self.entry_date}'


class Prompt(models.Model):
    """A reflection question.
    Built-in questions belong to a pack. Custom questions belong to one user's growth area."""
    pack = models.ForeignKey(PromptPack, null=True, blank=True, on_delete=models.CASCADE, related_name='prompts')
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.CASCADE, related_name='custom_prompts',
    )
    growth_area = models.ForeignKey(
        GrowthArea, null=True, blank=True,
        on_delete=models.CASCADE, related_name='custom_prompts',
    )
    question_text = models.CharField(max_length=300)
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ['sort_order', 'id']

    def __str__(self):
        return self.question_text


class PromptAnswer(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='prompt_answers')
    daily_entry = models.ForeignKey(DailyEntry, on_delete=models.CASCADE, related_name='answers')
    prompt = models.ForeignKey(Prompt, null=True, blank=True, on_delete=models.SET_NULL, related_name='answers')
    # A copy of the question, so the diary still reads well if a custom question is later removed
    question_text = models.CharField(max_length=300, blank=True)
    answer_text = models.TextField(blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['daily_entry', 'prompt'], name='one_answer_per_prompt_per_entry'),
        ]

    def __str__(self):
        return f'Answer by {self.owner} on {self.daily_entry.entry_date}'