from rest_framework import serializers


class TrendingHashtagSerializer(serializers.Serializer):
    name = serializers.CharField()
    post_count = serializers.IntegerField()
