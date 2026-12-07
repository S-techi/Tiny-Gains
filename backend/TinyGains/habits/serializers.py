from rest_framework import serializers

from .models import GrowthArea, Habit, HabitLog, Prompt, PromptPack


def must_be_mine(thing, request):
    """Stops a person from linking to something that belongs to someone else."""
    if thing.owner != request.user:
        raise serializers.ValidationError('That item was not found.')
    return thing


def area_prompts(area):
    """All the questions for a growth area: the built-in ones, then the person's own."""
    prompts = []
    if area.pack_id:
        prompts.extend(area.pack.prompts.all())
    prompts.extend(area.custom_prompts.filter(owner=area.owner))
    return prompts


# ---------- The eight built-in growth areas (read only) ----------

class PromptPackSerializer(serializers.ModelSerializer):
    identitySuggestion = serializers.CharField(source='identity_suggestion')
    prompts = serializers.SerializerMethodField()

    class Meta:
        model = PromptPack
        fields = ['key', 'title', 'identitySuggestion', 'prompts']

    def get_prompts(self, pack):
        return [{'id': p.id, 'text': p.question_text} for p in pack.prompts.all()]


# ---------- A person's growth areas, habits and own questions ----------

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
        return [
            {'id': p.id, 'text': p.question_text, 'builtIn': p.pack_id is not None}
            for p in area_prompts(area)
        ]


class HabitSerializer(serializers.ModelSerializer):
    growthAreaId = serializers.PrimaryKeyRelatedField(source='growth_area', queryset=GrowthArea.objects.all())
    tinyVersion = serializers.CharField(source='two_minute_version', required=False, allow_blank=True)

    class Meta:
        model = Habit
        fields = ['id', 'growthAreaId', 'name', 'tinyVersion', 'cue', 'reward', 'archived']

    def validate_growthAreaId(self, area):
        return must_be_mine(area, self.context['request'])


class PromptSerializer(serializers.ModelSerializer):
    """The person's own custom questions."""
    growthAreaId = serializers.PrimaryKeyRelatedField(source='growth_area', queryset=GrowthArea.objects.all())
    text = serializers.CharField(source='question_text')
    sortOrder = serializers.IntegerField(source='sort_order', required=False, min_value=0)

    class Meta:
        model = Prompt
        fields = ['id', 'growthAreaId', 'text', 'sortOrder']

    def validate_growthAreaId(self, area):
        return must_be_mine(area, self.context['request'])


# ---------- Ticking a habit ----------

class HabitLogSerializer(serializers.ModelSerializer):
    habitId = serializers.PrimaryKeyRelatedField(source='habit', queryset=Habit.objects.all())
    date = serializers.DateField(source='log_date')
    reason = serializers.CharField(source='skip_reason', required=False, allow_blank=True, allow_null=True)

    class Meta:
        model = HabitLog
        fields = ['id', 'habitId', 'date', 'status', 'reason']
        validators = []  # saving the same habit and day again must update, not complain

    def validate_habitId(self, habit):
        return must_be_mine(habit, self.context['request'])


# ---------- What the Today page sends when saving ----------

def text_field():
    return serializers.CharField(max_length=5000, allow_blank=True, required=False, trim_whitespace=False)


class EntryInputSerializer(serializers.Serializer):
    rating = serializers.IntegerField(min_value=1, max_value=5, allow_null=True, required=False)
    mood = serializers.CharField(max_length=30, allow_blank=True, required=False)
    bestPart = text_field()
    worstPart = text_field()
    learned = text_field()
    failedToLearn = text_field()
    doDifferently = text_field()


class AnswerInputSerializer(serializers.Serializer):
    promptId = serializers.IntegerField()
    answer = serializers.CharField(max_length=5000, allow_blank=True, trim_whitespace=False)


class TodayInputSerializer(serializers.Serializer):
    date = serializers.DateField(required=False)
    entry = EntryInputSerializer(required=False)
    answers = AnswerInputSerializer(many=True, required=False)