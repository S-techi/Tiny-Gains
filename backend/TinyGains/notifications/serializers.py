from rest_framework import serializers

TIME_FORMAT = '%H:%M'


class ReminderPreferenceSerializer(serializers.Serializer):
    """The choices a person can change. Names match the React app (camelCase)."""
    emailEnabled = serializers.BooleanField(source='email_enabled', required=False)
    pushEnabled = serializers.BooleanField(source='push_enabled', required=False)
    dailyEnabled = serializers.BooleanField(source='daily_enabled', required=False)
    dailyTime = serializers.TimeField(source='daily_time', format=TIME_FORMAT, input_formats=[TIME_FORMAT, '%H:%M:%S'], required=False)
    sundayEnabled = serializers.BooleanField(source='sunday_enabled', required=False)
    sundayTime = serializers.TimeField(source='sunday_time', format=TIME_FORMAT, input_formats=[TIME_FORMAT, '%H:%M:%S'], required=False)

    def validate(self, attrs):
        # Push can only be switched on once a device has agreed to show notifications.
        if attrs.get('push_enabled') and not self.context['user'].push_subscriptions.exists():
            raise serializers.ValidationError(
                {'pushEnabled': ['Allow notifications on this device first, then try again.']}
            )
        return attrs

    def update(self, instance, validated_data):
        for field, value in validated_data.items():
            setattr(instance, field, value)
        instance.save()
        return instance


class PushSubscriptionSerializer(serializers.Serializer):
    endpoint = serializers.URLField(max_length=2000)
    keys = serializers.DictField(child=serializers.CharField(max_length=255))

    def validate_keys(self, value):
        if not value.get('p256dh') or not value.get('auth'):
            raise serializers.ValidationError('That device did not send the keys we need.')
        return value

    def validate_endpoint(self, value):
        if not value.lower().startswith('https://'):
            raise serializers.ValidationError('Push addresses must use https.')
        return value


class EndpointSerializer(serializers.Serializer):
    endpoint = serializers.URLField(max_length=2000)


class TestSerializer(serializers.Serializer):
    channel = serializers.ChoiceField(choices=['email', 'push'])