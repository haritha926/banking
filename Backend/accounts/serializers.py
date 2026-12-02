import re
from decimal import Decimal

from django.contrib.auth.models import User
from django.db import transaction
from rest_framework import serializers

from accounts.models import Merchant, UserProfile
from wallet.models import Wallet


def normalize_phone_number(raw_phone, *, strict=True):
    """Normalizes spaces/dashes/parentheses and optionally validates mobile number format."""
    cleaned = re.sub(r'[\s\-\(\)]+', '', (raw_phone or '').strip())
    if not cleaned:
        if strict:
            raise serializers.ValidationError({'phone': 'Mobile number is required for customer signup.'})
        return ''
    if strict and not re.match(r'^\+?[0-9]{7,15}$', cleaned):
        raise serializers.ValidationError({
            'phone': 'Enter a valid mobile number (7 to 15 digits, optional leading +).'
        })
    return cleaned


class RegisterSerializer(serializers.Serializer):
    """Validates and creates new Customer or Merchant accounts in PostgreSQL."""

    account_type = serializers.ChoiceField(choices=['CUSTOMER', 'MERCHANT'])
    password = serializers.CharField(write_only=True, min_length=4, max_length=128)
    full_name = serializers.CharField(required=False, allow_blank=True, max_length=150)
    phone = serializers.CharField(required=False, allow_blank=True, max_length=20)
    business_name = serializers.CharField(required=False, allow_blank=True, max_length=150)
    merchant_id = serializers.CharField(required=False, allow_blank=True, max_length=50)

    def validate(self, attrs):
        account_type = attrs['account_type']

        if account_type == 'CUSTOMER':
            full_name = (attrs.get('full_name') or '').strip()
            phone = normalize_phone_number(attrs.get('phone'), strict=True)

            if not full_name:
                raise serializers.ValidationError({'full_name': 'Full name is required for customer signup.'})
            if UserProfile.objects.filter(phone=phone).exists() or User.objects.filter(username=phone).exists():
                raise serializers.ValidationError({'phone': 'An account with this mobile number already exists.'})

            attrs['full_name'] = full_name
            attrs['phone'] = phone
            return attrs

        # MERCHANT
        business_name = (attrs.get('business_name') or '').strip()
        merchant_id = (attrs.get('merchant_id') or '').strip()

        if not business_name:
            raise serializers.ValidationError({'business_name': 'Business name is required for merchant signup.'})
        if not merchant_id:
            raise serializers.ValidationError({'merchant_id': 'Merchant ID is required for merchant signup.'})
        if not re.match(r'^[a-zA-Z0-9_-]{3,40}$', merchant_id):
            raise serializers.ValidationError({
                'merchant_id': 'Merchant ID must be 3-40 characters (letters, numbers, hyphens, or underscores).'
            })
        if Merchant.objects.filter(merchant_id__iexact=merchant_id).exists() or User.objects.filter(username__iexact=merchant_id).exists():
            raise serializers.ValidationError({'merchant_id': 'This Merchant ID is already registered.'})

        attrs['business_name'] = business_name
        attrs['merchant_id'] = merchant_id
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        account_type = validated_data['account_type']
        password = validated_data['password']

        if account_type == 'CUSTOMER':
            parts = validated_data['full_name'].split(None, 1)
            first_name = parts[0][:30]
            last_name = parts[1][:150] if len(parts) > 1 else ''
            phone = validated_data['phone']

            user = User.objects.create_user(
                username=phone,
                password=password,
                first_name=first_name,
                last_name=last_name,
            )
            UserProfile.objects.create(
                user=user,
                role='CUSTOMER',
                phone=phone,
            )
            Wallet.objects.create(
                user=user,
                balance=Decimal('500.00'),
                currency='LRD',
            )
            return user

        business_name = validated_data['business_name']
        merchant_id = validated_data['merchant_id']

        user = User.objects.create_user(
            username=merchant_id,
            password=password,
            first_name=business_name[:30],
        )
        UserProfile.objects.create(
            user=user,
            role='MERCHANT',
            phone=None,
        )
        Merchant.objects.create(
            user=user,
            merchant_id=merchant_id,
            business_name=business_name,
            payable_balance=Decimal('0.00'),
        )
        return user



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
        raw_identifier = (
            attrs.get('identifier') or attrs.get('username') or ''
        ).strip()

        if not raw_identifier:
            raise serializers.ValidationError({
                'identifier': 'Mobile number, Merchant ID, or username is required.'
            })

        password = attrs.get('password')
        portal = attrs.get('portal')

        user = self._find_user(raw_identifier, portal)

        if user is None or not user.is_active or not user.check_password(password):
            raise serializers.ValidationError({
                'detail': 'Invalid credentials.'
            })

        profile = getattr(user, 'profile', None)

        if portal == 'ADMIN':
            if not (user.is_staff or user.is_superuser):
                raise serializers.ValidationError({
                    'detail': 'This account does not have Admin portal access.'
                })
            if profile is not None and profile.role != 'ADMIN':
                raise serializers.ValidationError({
                    'detail': 'This account does not have Admin portal access.'
                })
        else:
            if profile is None:
                raise serializers.ValidationError({
                    'detail': 'User account is missing a role profile.'
                })

            if portal and profile.role != portal:
                raise serializers.ValidationError({
                    'detail': f'This account does not have {portal.title()} portal access.'
                })

            if portal == 'MERCHANT' and not Merchant.objects.filter(user=user).exists():
                raise serializers.ValidationError({
                    'detail': 'Merchant profile is not configured for this user.'
                })

        attrs['user'] = user
        return attrs

    def _find_user(self, identifier, portal):
        if portal == 'CUSTOMER':
            normalized = normalize_phone_number(identifier, strict=False)

            profile = UserProfile.objects.select_related('user').filter(
                phone=normalized,
                role='CUSTOMER'
            ).first()

            if profile:
                return profile.user

            return User.objects.select_related('profile').filter(
                username=normalized,
                profile__role='CUSTOMER'
            ).first()

        if portal == 'MERCHANT':
            merchant = Merchant.objects.select_related(
                'user__profile'
            ).filter(merchant_id=identifier).first()

            if merchant is None:
                merchant = Merchant.objects.select_related(
                    'user__profile'
                ).filter(merchant_id__iexact=identifier).first()

            if merchant:
                return merchant.user

            return (
                User.objects.select_related('profile')
                .filter(username=identifier, profile__role='MERCHANT')
                .first()
                or User.objects.select_related('profile')
                .filter(username__iexact=identifier, profile__role='MERCHANT')
                .first()
            )

        if portal == 'ADMIN':
            return User.objects.filter(username=identifier).first()

        user = User.objects.select_related('profile').filter(
            username=identifier
        ).first()

        if user:
            return user

        profile = UserProfile.objects.select_related('user').filter(
            phone=identifier
        ).first()

        if profile:
            return profile.user

        merchant = (
            Merchant.objects.select_related('user').filter(merchant_id=identifier).first()
            or Merchant.objects.select_related('user').filter(merchant_id__iexact=identifier).first()
        )

        return merchant.user if merchant else None



def serialize_user_summary(user):
    """Builds a safe JSON representation of the logged-in user."""
    profile = getattr(user, 'profile', None)
    merchant = getattr(user, 'merchant_account', None)
    if profile is not None:
        role = profile.role
    elif user.is_staff or user.is_superuser:
        role = 'ADMIN'
    else:
        role = None

    return {
        'id': user.id,
        'username': user.username,
        'full_name': f"{user.first_name} {user.last_name}".strip() or user.username,
        'role': role,
        'phone': profile.phone if profile else None,
        'merchant_id': merchant.merchant_id if merchant else None,
        'business_name': merchant.business_name if merchant else None,
    }
