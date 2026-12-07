from rest_framework import serializers


class EntryInputSerializer(serializers.Serializer):
    rating = serializers.IntegerField(min_value=1, max_value=5, allow_null=True, required=False)
    mood = serializers.CharField(max_length=30, allow_blank=True, required=False)
    bestPart = serializers.CharField(max_length=5000, allow_blank=True, required=False, trim_whitespace=False)
    worstPart = serializers.CharField(max_length=5000, allow_blank=True, required=False, trim_whitespace=False)
    learned = serializers.CharField(max_length=5000, allow_blank=True, required=False, trim_whitespace=False)
    failedToLearn = serializers.CharField(max_length=5000, allow_blank=True, required=False, trim_whitespace=False)
    doDifferently = serializers.CharField(max_length=5000, allow_blank=True, required=False, trim_whitespace=False)


class AnswerInputSerializer(serializers.Serializer):
    promptId = serializers.IntegerField()
    answer = serializers.CharField(max_length=5000, allow_blank=True, trim_whitespace=False)


class TodayInputSerializer(serializers.Serializer):
    date = serializers.DateField(required=False)
    entry = EntryInputSerializer(required=False)
    answers = AnswerInputSerializer(many=True, required=False)