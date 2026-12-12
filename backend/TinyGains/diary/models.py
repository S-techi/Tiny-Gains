from django.conf import settings
from django.db import models


class MonthReview(models.Model):
    """The three optional questions at the end of a monthly diary."""
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='month_reviews')
    month = models.CharField(max_length=7)  # format: yyyy-mm
    proudest_moment = models.TextField(blank=True)
    biggest_lesson = models.TextField(blank=True)
    next_focus = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-month']
        constraints = [
            models.UniqueConstraint(fields=['owner', 'month'], name='one_review_per_user_per_month'),
        ]

    def __str__(self):
        return f'{self.owner} - {self.month}'