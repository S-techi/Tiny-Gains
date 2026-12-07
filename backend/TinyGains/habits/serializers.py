from rest_framework import serializers

from .dates import user_today
from .models import GrowthArea, Habit, HabitLog, Prompt, PromptPack


class OwnedPrimaryKeyRelatedField(serializers.PrimaryKeyRelatedField):
    """Only lets a user point at records they own.
    This stops someone attaching their habit to another person's growth area."""

    def get_queryset(self):
        queryset = super().get_queryset()
        request = self.context.get('request')
        if request is None or not request.user.is_authenticated:
            return queryset.none()
        return queryset.filter(owner=request.user)


class PackPromptSerializer(serializers.ModelSerializer):
    text = serializers.CharField(source='question_text', read_only=True)

    class Meta:
        model = Prompt
        fields = ['id', 'text']


class PromptPackSerializer(serializers.ModelSerializer):
    identitySuggestion = serializers.CharField(source='identity_suggestion', read_only=True)
    prompts = PackPromptSerializer(many=True, read_only=True)

    class Meta:
        model = PromptPack
        fields = ['key', 'title', 'identitySuggestion', 'prompts']


class GrowthAreaSerializer(serializers.ModelSerializer):
    identityStatement = serializers.CharField(source='identity_statement', required=False, allow_blank=True)
    packKey = serializers.SlugRelatedField(
        source='pack', slug_field='key', queryset=PromptPack.objects.all(),
        required=False, allow_null=True,
    )
    prompts = serializers.SerializerMethodField()

    class Meta:
        model = GrowthArea
        fields = ['id', 'title', 'identityStatement', 'packKey', 'archived', 'prompts']

    def get_prompts(self, area):
        items = []
        if area.pack_id:
            for prompt in area.pack.prompts.all():
                items.append({'id': prompt.id, 'text': prompt.question_text, 'builtIn': True})
        for prompt in area.custom_prompts.all():
            items.append({'id': prompt.id, 'text': prompt.question_text, 'builtIn': False})
        return items


class HabitSerializer(serializers.ModelSerializer):
    growthAreaId = OwnedPrimaryKeyRelatedField(source='growth_area', queryset=GrowthArea.objects.all())
    tinyVersion = serializers.CharField(source='two_minute_version', required=False, allow_blank=True)

    class Meta:
        model = Habit
        fields = ['id', 'growthAreaId', 'name', 'tinyVersion', 'cue', 'reward', 'archived']


class PromptSerializer(serializers.ModelSerializer):
    """The user's own custom questions."""
    growthAreaId = OwnedPrimaryKeyRelatedField(source='growth_area', queryset=GrowthArea.objects.all())
    text = serializers.CharField(source='question_text')
    sortOrder = serializers.IntegerField(source='sort_order', required=False, min_value=0)

    class Meta:
        model = Prompt
        fields = ['id', 'growthAreaId', 'text', 'sortOrder']


class HabitLogSerializer(serializers.ModelSerializer):
    habitId = OwnedPrimaryKeyRelatedField(source='habit', queryset=Habit.objects.all())
    date = serializers.DateField(source='log_date')
    reason = serializers.CharField(source='skip_reason', required=False, allow_blank=True, allow_null=True)

    class Meta:
        model = HabitLog
        fields = ['id', 'habitId', 'date', 'status', 'reason']
        validators = []  # we handle "one log per habit per day" ourselves

    def validate_date(self, value):
        today = user_today(self.context['request'].user)
        if value > today:
            raise serializers.ValidationError('That day has not happened yet.')
        if (today - value).days > 7:
            raise serializers.ValidationError('You can fill in up to 7 days back.')
        return value