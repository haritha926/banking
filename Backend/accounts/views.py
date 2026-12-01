from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .serializers import LoginSerializer, serialize_user_summary


class LoginView(APIView):
    """Authenticates a Customer, Merchant, or Admin and returns an API token."""

    permission_classes = [AllowAny]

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
