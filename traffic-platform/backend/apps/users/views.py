from rest_framework import status
from rest_framework.views import APIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken
from django.contrib.auth import authenticate
from .serializers import RegisterSerializer, UserProfileSerializer, ChangePasswordSerializer


def ok(data=None, msg: str = 'success') -> Response:
    return Response({'code': 0, 'data': data, 'msg': msg})


def err(msg: str, status_code=status.HTTP_400_BAD_REQUEST) -> Response:
    return Response({'code': 1, 'data': None, 'msg': msg}, status=status_code)


class RegisterView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        s = RegisterSerializer(data=request.data)
        if not s.is_valid():
            return err(str(s.errors))
        user = s.save()
        refresh = RefreshToken.for_user(user)
        return ok({'access': str(refresh.access_token), 'refresh': str(refresh)})


class LoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        username = request.data.get('username')
        password = request.data.get('password')
        user = authenticate(username=username, password=password)
        if not user:
            return err('用户名或密码错误', status.HTTP_401_UNAUTHORIZED)
        refresh = RefreshToken.for_user(user)
        return ok({'access': str(refresh.access_token), 'refresh': str(refresh)})


class ProfileView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return ok(UserProfileSerializer(request.user).data)

    def put(self, request):
        s = UserProfileSerializer(request.user, data=request.data, partial=True)
        if not s.is_valid():
            return err(str(s.errors))
        s.save()
        return ok(s.data)


class ChangePasswordView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        s = ChangePasswordSerializer(data=request.data)
        if not s.is_valid():
            return err(str(s.errors))
        if not request.user.check_password(s.validated_data['old_password']):
            return err('原密码错误')
        request.user.set_password(s.validated_data['new_password'])
        request.user.save()
        return ok(msg='密码修改成功')
