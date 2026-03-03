from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register('payments', views.PaymentViewSet, basename='payment')
router.register('transactions', views.TransactionViewSet, basename='transaction')
router.register('cards', views.SavedCardViewSet, basename='card')
router.register('payouts', views.PayoutViewSet, basename='payout')

urlpatterns = [
    path('', include(router.urls)),

    path('payments/<int:pk>/confirm/',
         views.PaymentViewSet.as_view({'post': 'confirm'}),
         name='payment-confirm'),
    path('payments/<int:pk>/cancel/',
         views.PaymentViewSet.as_view({'post': 'cancel'}),
         name='payment-cancel'),
    path('payments/<int:pk>/refund/',
         views.PaymentViewSet.as_view({'post': 'refund'}),
         name='payment-refund'),
    path('payments/my-payments/',
         views.PaymentViewSet.as_view({'get': 'my_payments'}),
         name='my-payments'),
    path('payments/stats/',
         views.PaymentViewSet.as_view({'get': 'stats'}),
         name='payment-stats'),
]