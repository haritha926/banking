from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from rest_framework.views import APIView

from .serializers import LoginSerializer, RegisterSerializer, serialize_user_summary


class LoginRateThrottle(AnonRateThrottle):
    scope = 'auth_login'


class RegisterRateThrottle(AnonRateThrottle):
    scope = 'auth_register'


class RegisterView(APIView):
    """Registers a new Customer or Merchant account and returns an API token."""

    permission_classes = [AllowAny]
    throttle_classes = [RegisterRateThrottle]

    def post(self, request):
        data = request.data.copy()
        if isinstance(data.get('account_type'), str):
            data['account_type'] = data['account_type'].strip().upper()

        serializer = RegisterSerializer(data=data)
        serializer.is_valid(raise_exception=True)

        user = serializer.save()
        token, _ = Token.objects.get_or_create(user=user)

        return Response(
            {
                'message': 'Account created successfully.',
                'token': token.key,
                'user': serialize_user_summary(user),
            },
            status=status.HTTP_201_CREATED,
        )


class LoginView(APIView):
    """Authenticates a Customer, Merchant, or Admin and returns an API token."""

    permission_classes = [AllowAny]
    throttle_classes = [LoginRateThrottle]

    def post(self, request):
        data = request.data.copy()
        if isinstance(data.get('portal'), str):
            data['portal'] = data['portal'].strip().upper()

        serializer = LoginSerializer(data=data)
        serializer.is_valid(raise_exception=True)

        user = serializer.validated_data['user']
        token, _ = Token.objects.get_or_create(user=user)

        return Response(
            {
                'token': token.key,
                'user': serialize_user_summary(user),
            },
            status=status.HTTP_200_OK,
        )


class LogoutView(APIView):
    """Deletes the user's current API token."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        if request.auth is not None:
            request.auth.delete()
        return Response({'message': 'Logged out successfully.'}, status=status.HTTP_200_OK)


class MeView(APIView):
    """Returns the authenticated user's server-verified profile and role."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response({'user': serialize_user_summary(request.user)}, status=status.HTTP_200_OK)
