from decimal import Decimal

from django.db.models import Sum
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsAdminRole

from .models import LedgerEntry
from .serializers import LedgerEntrySerializer


class AdminLedgerListView(APIView):
    """Lists all double-entry ledger records and debit/credit totals for Admin."""

    permission_classes = [IsAdminRole]

    def get(self, request):
        entries = LedgerEntry.objects.select_related('payment', 'recharge').order_by('-created_at', '-id')

        total_debits = (
            entries.filter(entry_type=LedgerEntry.ENTRY_DEBIT).aggregate(total=Sum('amount'))['total']
            or Decimal('0.00')
        )
        total_credits = (
            entries.filter(entry_type=LedgerEntry.ENTRY_CREDIT).aggregate(total=Sum('amount'))['total']
            or Decimal('0.00')
        )

        return Response(
            {
                'entries': LedgerEntrySerializer(entries, many=True).data,
                'summary': {
                    'total_debits': f'{total_debits:.2f}',
                    'total_credits': f'{total_credits:.2f}',
                    'difference': f'{(total_debits - total_credits):.2f}',
                    'is_balanced': total_debits == total_credits,
                    'entry_count': entries.count(),
                },
            },
            status=status.HTTP_200_OK,
        )
