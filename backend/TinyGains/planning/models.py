from django.conf import settings
from django.db import models


class WeeklyPlan(models.Model):
    """One person's plan for one week, Monday to Sunday."""
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='weekly_plans')
    week_start = models.DateField()                              # always a Monday
    confirmed_at = models.DateTimeField(null=True, blank=True)   # set when the plan is confirmed
    closed_at = models.DateTimeField(null=True, blank=True)      # set at the Sunday review
    score = models.PositiveSmallIntegerField(null=True, blank=True)  # saved when the week is closed
    review_easiest = models.TextField(blank=True)
    review_hardest = models.TextField(blank=True)
    review_adjustment = models.TextField(blank=True)

    class Meta:
        ordering = ['-week_start']
        constraints = [
            models.UniqueConstraint(fields=['owner', 'week_start'], name='one_plan_per_user_per_week'),
        ]

    def __str__(self):
        return f'{self.owner} - week of {self.week_start}'


class Task(models.Model):
    """One thing planned for one day, with an optional time."""
    PLANNED = 'planned'    # not finished yet
    DONE = 'done'
    NOT_DONE = 'notDone'   # it was not finished and has moved on
    DROPPED = 'dropped'    # let go on purpose
    STATUS_CHOICES = [
        (PLANNED, 'Planned'),
        (DONE, 'Done'),
        (NOT_DONE, 'Not done'),
        (DROPPED, 'Let go'),
    ]

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='tasks')
    plan = models.ForeignKey(WeeklyPlan, on_delete=models.CASCADE, related_name='tasks')
    planned_date = models.DateField()
    planned_time = models.TimeField(null=True, blank=True)  # optional, like 08:30
    title = models.CharField(max_length=200)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=PLANNED)
    added_later = models.BooleanField(default=False)   # added for a day that had already started
    carried_from = models.ForeignKey(
        'self', null=True, blank=True, on_delete=models.SET_NULL, related_name='carried_to',
    )
    carry_count = models.PositiveSmallIntegerField(default=0)  # how many times it has moved on
    is_win = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['planned_date', 'id']

    def __str__(self):
        return self.title