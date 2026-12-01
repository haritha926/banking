from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path


def home(request):
    return JsonResponse({
        'message': 'Digital Wallet API is running. Open http://localhost:5173 for the React frontend.',
        'status': 'success',
    })


urlpatterns = [
    path('', home),
    path('admin/', admin.site.urls),
    path('api/', home),
    path('api/auth/', include('accounts.urls')),
    path('api/wallet/', include('wallet.urls')),
    path('api/customer/payments/', include('payments.urls')),
    path('api/merchant/', include('accounts.merchant_urls')),
    path('api/operations/', include('settlements.urls')),
]
