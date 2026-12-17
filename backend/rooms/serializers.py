from rest_framework import serializers


class CreateRoomSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=60)


class AddTrackSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=120)
    url = serializers.URLField(max_length=500)
    added_by = serializers.CharField(max_length=40)


class SeekSerializer(serializers.Serializer):
    seconds = serializers.FloatField(min_value=0)
