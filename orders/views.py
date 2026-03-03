from rest_framework import viewsets, status, filters, generics
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, IsAdminUser, AllowAny
from django_filters.rest_framework import DjangoFilterBackend
from django.db.models import Q, Sum, Count
from django.utils import timezone
from .models import Order, OrderItem, OrderHistory, Shipping, OrderNote
from .serializers import (
    OrderListSerializer, OrderDetailSerializer, OrderCreateSerializer,
    OrderStatusUpdateSerializer, OrderPaymentUpdateSerializer,
    ShippingSerializer, OrderHistorySerializer, OrderNoteSerializer
)


class OrderViewSet(viewsets.ModelViewSet):
    """Buyurtmalar API"""
    queryset = Order.objects.all()
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['status', 'payment_status', 'user']
    search_fields = ['id', 'full_name', 'phone', 'email', 'shipping_address']
    ordering_fields = ['created_at', 'total_amount', 'delivery_date']

    def get_serializer_class(self):
        if self.action == 'list':
            return OrderListSerializer
        elif self.action == 'create':
            return OrderCreateSerializer
        elif self.action in ['update', 'partial_update']:
            return OrderDetailSerializer
        return OrderDetailSerializer

    def get_permissions(self):
        """Ruxsatlar"""
        if self.action in ['create']:
            permission_classes = [AllowAny]  # Har kim buyurtma berishi mumkin
        elif self.action in ['update', 'partial_update', 'destroy']:
            permission_classes = [IsAdminUser]  # Faqat admin o'zgartira oladi
        else:
            permission_classes = [IsAuthenticated]  # Ko'rish uchun login kerak
        return [permission() for permission in permission_classes]

    def get_queryset(self):
        """Foydalanuvchi faqat o'z buyurtmalarini ko'rishi"""
        user = self.request.user
        if user.is_authenticated:
            if user.is_staff or user.is_superuser:
                return Order.objects.all().prefetch_related(
                    'items', 'items__product', 'shipping', 'history'
                )
            return Order.objects.filter(user=user).prefetch_related(
                'items', 'items__product', 'shipping', 'history'
            )
        return Order.objects.none()

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['request'] = self.request
        return context

    @action(detail=True, methods=['post'], permission_classes=[IsAdminUser])
    def update_status(self, request, pk=None):
        """Buyurtma holatini yangilash"""
        order = self.get_object()
        serializer = OrderStatusUpdateSerializer(
            order,
            data=request.data,
            partial=True,
            context={'request': request}
        )

        if serializer.is_valid():
            order = serializer.save()
            return Response({
                'status': 'success',
                'new_status': order.get_status_display()
            })
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=['post'], permission_classes=[IsAdminUser])
    def update_payment(self, request, pk=None):
        """To'lov holatini yangilash"""
        order = self.get_object()
        serializer = OrderPaymentUpdateSerializer(
            order,
            data=request.data,
            partial=True
        )

        if serializer.is_valid():
            order = serializer.save()
            return Response({
                'status': 'success',
                'new_payment_status': order.get_payment_status_display()
            })
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=['post'], permission_classes=[IsAdminUser])
    def add_note(self, request, pk=None):
        """Buyurtmaga izoh qo'shish"""
        order = self.get_object()
        note = OrderNote.objects.create(
            order=order,
            note_type=request.data.get('note_type', 'private'),
            text=request.data.get('text', ''),
            created_by=request.user
        )
        serializer = OrderNoteSerializer(note, context={'request': request})
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['post'])
    def cancel(self, request, pk=None):
        """Buyurtmani bekor qilish (foydalanuvchi uchun)"""
        order = self.get_object()

        # Faqat kutilayotgan buyurtmalarni bekor qilish mumkin
        if order.status != 'pending':
            return Response(
                {'error': 'Faqat kutilayotgan buyurtmalarni bekor qilish mumkin'},
                status=status.HTTP_400_BAD_REQUEST
            )

        order.status = 'cancelled'
        order.save()

        # Tarixga qo'shish
        OrderHistory.objects.create(
            order=order,
            status='cancelled',
            note="Foydalanuvchi tomonidan bekor qilindi",
            created_by=request.user
        )

        # Mahsulot stock larini qaytarish
        for item in order.items.all():
            product = item.product
            product.stock += item.quantity
            product.save()

        return Response({'message': 'Buyurtma bekor qilindi'})

    @action(detail=False, methods=['get'])
    def my_orders(self, request):
        """Foydalanuvchining o'z buyurtmalari"""
        orders = Order.objects.filter(user=request.user)
        page = self.paginate_queryset(orders)

        if page is not None:
            serializer = OrderListSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = OrderListSerializer(orders, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=['get'], permission_classes=[IsAdminUser])
    def stats(self, request):
        """Buyurtmalar statistikasi"""
        today = timezone.now().date()

        stats = {
            'total_orders': Order.objects.count(),
            'pending_orders': Order.objects.filter(status='pending').count(),
            'processing_orders': Order.objects.filter(status='processing').count(),
            'delivered_orders': Order.objects.filter(status='delivered').count(),
            'cancelled_orders': Order.objects.filter(status='cancelled').count(),
            'today_orders': Order.objects.filter(created_at__date=today).count(),
            'total_revenue': Order.objects.filter(
                payment_status='paid'
            ).aggregate(Sum('total_amount'))['total_amount__sum'] or 0,
            'today_revenue': Order.objects.filter(
                payment_status='paid',
                created_at__date=today
            ).aggregate(Sum('total_amount'))['total_amount__sum'] or 0,
        }

        return Response(stats)


class ShippingViewSet(viewsets.ModelViewSet):
    """Yetkazib berish API"""
    queryset = Shipping.objects.all()
    serializer_class = ShippingSerializer
    permission_classes = [IsAdminUser]

    @action(detail=True, methods=['post'])
    def mark_delivered(self, request, pk=None):
        """Yetkazilgan deb belgilash"""
        shipping = self.get_object()
        shipping.mark_as_delivered()
        return Response({'message': 'Yetkazilgan deb belgilandi'})


class OrderHistoryViewSet(viewsets.ReadOnlyModelViewSet):
    """Buyurtma tarixi API"""
    queryset = OrderHistory.objects.all()
    serializer_class = OrderHistorySerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        if user.is_staff or user.is_superuser:
            return OrderHistory.objects.all()
        return OrderHistory.objects.filter(order__user=user)


class OrderNoteViewSet(viewsets.ModelViewSet):
    """Buyurtma izohlari API"""
    queryset = OrderNote.objects.all()
    serializer_class = OrderNoteSerializer
    permission_classes = [IsAdminUser]

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)