from rest_framework.response import Response
from rest_framework.views import APIView

from .progress import build_progress


class ProgressView(APIView):
    """Everything the Progress page shows, for the logged-in person only."""

    def get(self, request):
        return Response(build_progress(request.user))