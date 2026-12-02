from rest_framework.permissions import BasePermission


class HasRolePermission(BasePermission):
    """Base permission that verifies the authenticated user's profile role."""

    required_role = None

    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated:
            return False
        profile = getattr(user, 'profile', None)
        if profile is None:
            return False
        return profile.role == self.required_role


class IsCustomer(HasRolePermission):
    required_role = 'CUSTOMER'


class IsMerchant(HasRolePermission):
    required_role = 'MERCHANT'


class IsAdminRole(HasRolePermission):
    required_role = 'ADMIN'

    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated:
            return False
        profile = getattr(user, 'profile', None)
        if profile is not None:
            return profile.role == self.required_role
        return bool(user.is_staff or user.is_superuser)
