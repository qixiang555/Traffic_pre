from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from .graph import graph_to_json, search_nodes


def ok(data=None) -> Response:
    return Response({'code': 0, 'data': data, 'msg': 'success'})


class GraphView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return ok(graph_to_json())


class SearchView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        keyword = request.query_params.get('q', '')
        return ok(search_nodes(keyword))
