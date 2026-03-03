from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register('orders', views.OrderViewSet, basename='order')
router.register('shipping', views.ShippingViewSet)
router.register('history', views.OrderHistoryViewSet)
router.register('notes', views.OrderNoteViewSet)

urlpatterns = [
    path('', include(router.urls)),
    path('orders/<int:pk>/cancel/',views.OrderViewSet.as_view({'post': 'cancel'}), name='order-cancel'),
    path('orders/<int:pk>/update-status/',views.OrderViewSet.as_view({'post': 'update_status'}),name='order-update-status'),
    path('orders/<int:pk>/update-payment/',views.OrderViewSet.as_view({'post': 'update_payment'}),name='order-update-payment'),
    path('orders/<int:pk>/add-note/',views.OrderViewSet.as_view({'post': 'add_note'}),name='order-add-note'),
    path('orders/my-orders/',views.OrderViewSet.as_view({'get': 'my_orders'}),name='my-orders'),
    path('orders/stats/',views.OrderViewSet.as_view({'get': 'stats'}),name='order-stats'),
]