from django.contrib.auth.models import User
from rest_framework import serializers

from accounts.models import Merchant, UserProfile


class LoginSerializer(serializers.Serializer):
    """Validates login input across Customer, Merchant, and Admin portals."""

    identifier = serializers.CharField(required=False, allow_blank=False)
    username = serializers.CharField(required=False, allow_blank=False)
    password = serializers.CharField(write_only=True, allow_blank=False)
    portal = serializers.ChoiceField(
        choices=['CUSTOMER', 'MERCHANT', 'ADMIN'],
        required=False,
    )

    def validate(self, attrs):
        raw_identifier = (attrs.get('identifier') or attrs.get('username') or '').strip()
        if not raw_identifier:
            raise serializers.ValidationError({'identifier': 'Mobile number, Merchant ID, or username is required.'})

        password = attrs.get('password')
        portal = attrs.get('portal')

        user = self._find_user(raw_identifier, portal)
        if user is None or not user.is_active or not user.check_password(password):
            raise serializers.ValidationError({'detail': 'Invalid credentials.'})

        profile = getattr(user, 'profile', None)
        if profile is None:
            raise serializers.ValidationError({'detail': 'User account is missing a role profile.'})

        if portal and profile.role != portal:
            raise serializers.ValidationError({'detail': f'This account does not have {portal.title()} portal access.'})

        attrs['user'] = user
        return attrs

    def _find_user(self, identifier, portal):
        if portal == 'CUSTOMER':
            profile = UserProfile.objects.select_related('user').filter(phone=identifier, role='CUSTOMER').first()
            if profile:
                return profile.user
            return User.objects.select_related('profile').filter(username=identifier, profile__role='CUSTOMER').first()

        if portal == 'MERCHANT':
            merchant = Merchant.objects.select_related('user__profile').filter(merchant_id=identifier).first()
            if merchant:
                return merchant.user
            return User.objects.select_related('profile').filter(username=identifier, profile__role='MERCHANT').first()

        if portal == 'ADMIN':
            return User.objects.select_related('profile').filter(username=identifier, profile__role='ADMIN').first()

        # Fallback if portal is omitted
        user = User.objects.select_related('profile').filter(username=identifier).first()
        if user:
            return user
        profile = UserProfile.objects.select_related('user').filter(phone=identifier).first()
        if profile:
            return profile.user
        merchant = Merchant.objects.select_related('user').filter(merchant_id=identifier).first()
        return merchant.user if merchant else None


def serialize_user_summary(user):
    """Builds a safe JSON representation of the logged-in user."""
    profile = getattr(user, 'profile', None)
    merchant = getattr(user, 'merchant_account', None)
    return {
        'id': user.id,
        'username': user.username,
        'full_name': f"{user.first_name} {user.last_name}".strip() or user.username,
        'role': profile.role if profile else None,
        'phone': profile.phone if profile else None,
        'merchant_id': merchant.merchant_id if merchant else None,
        'business_name': merchant.business_name if merchant else None,
    }
