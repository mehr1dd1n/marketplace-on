from rest_framework import viewsets, status, filters, generics
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, IsAdminUser, AllowAny
from django_filters.rest_framework import DjangoFilterBackend
from django.db.models import Sum, Count, Q
from django.utils import timezone
from .models import Payment, Transaction, SavedCard, Payout
from .serializers import (
    PaymentSerializer, PaymentCreateSerializer, PaymentStatusUpdateSerializer,
    TransactionSerializer, SavedCardSerializer, PayoutSerializer,
    PaymentStatsSerializer
)


class PaymentViewSet(viewsets.ModelViewSet):
    """To'lovlar API"""
    queryset = Payment.objects.all()
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['status', 'method', 'user']
    search_fields = ['transaction_id', 'order__id', 'user__username']
    ordering_fields = ['created_at', 'amount', 'payment_date']

    def get_serializer_class(self):
        if self.action == 'create':
            return PaymentCreateSerializer
        elif self.action in ['update', 'partial_update']:
            return PaymentStatusUpdateSerializer
        return PaymentSerializer

    def get_permissions(self):
        """Ruxsatlar"""
        if self.action in ['create']:
            permission_classes = [IsAuthenticated]  # Faqat tizimga kirganlar
        elif self.action in ['list', 'retrieve']:
            permission_classes = [IsAuthenticated]
        else:
            permission_classes = [IsAdminUser]  # Faqat admin
        return [permission() for permission in permission_classes]

    def get_queryset(self):
        """Foydalanuvchi faqat o'z to'lovlarini ko'rishi"""
        user = self.request.user
        if user.is_authenticated:
            if user.is_staff or user.is_superuser:
                return Payment.objects.all().select_related('user', 'order')
            return Payment.objects.filter(user=user).select_related('user', 'order')
        return Payment.objects.none()

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['request'] = self.request
        return context

    @action(detail=True, methods=['post'])
    def confirm(self, request, pk=None):
        """To'lovni tasdiqlash"""
        payment = self.get_object()

        if payment.status != 'pending':
            return Response(
                {'error': 'Faqat kutilayotgan to\'lovlarni tasdiqlash mumkin'},
                status=status.HTTP_400_BAD_REQUEST
            )

        payment.mark_as_completed()

        return Response({
            'message': 'To\'lov tasdiqlandi',
            'payment': PaymentSerializer(payment, context={'request': request}).data
        })

    @action(detail=True, methods=['post'])
    def cancel(self, request, pk=None):
        """To'lovni bekor qilish"""
        payment = self.get_object()

        if payment.status not in ['pending', 'processing']:
            return Response(
                {'error': 'Bu to\'lovni bekor qilish mumkin emas'},
                status=status.HTTP_400_BAD_REQUEST
            )

        payment.mark_as_failed("Foydalanuvchi tomonidan bekor qilindi")

        return Response({'message': 'To\'lov bekor qilindi'})

    @action(detail=True, methods=['post'], permission_classes=[IsAdminUser])
    def refund(self, request, pk=None):
        """To'lovni qaytarish (Admin)"""
        payment = self.get_object()

        if payment.status != 'completed':
            return Response(
                {'error': 'Faqat muvaffaqiyatli to\'lovlarni qaytarish mumkin'},
                status=status.HTTP_400_BAD_REQUEST
            )

        reason = request.data.get('reason', '')
        payment.refund(reason)

        return Response({
            'message': 'To\'lov qaytarildi',
            'refund_date': payment.refund_date
        })

    @action(detail=False, methods=['get'])
    def my_payments(self, request):
        """Foydalanuvchining o'z to'lovlari"""
        payments = Payment.objects.filter(user=request.user)
        page = self.paginate_queryset(payments)

        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = self.get_serializer(payments, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=['get'], permission_classes=[IsAdminUser])
    def stats(self, request):
        """To'lovlar statistikasi"""
        today = timezone.now().date()

        # Umumiy statistika
        total = Payment.objects.aggregate(
            count=Count('id'),
            amount=Sum('amount')
        )

        completed = Payment.objects.filter(status='completed').aggregate(
            count=Count('id'),
            amount=Sum('amount')
        )

        pending = Payment.objects.filter(status='pending').aggregate(
            count=Count('id'),
            amount=Sum('amount')
        )

        today_stats = Payment.objects.filter(
            created_at__date=today
        ).aggregate(
            count=Count('id'),
            amount=Sum('amount')
        )

        # Method bo'yicha
        by_method = {}
        for method, _ in Payment.PaymentMethod.choices:
            method_stats = Payment.objects.filter(
                method=method,
                status='completed'
            ).aggregate(
                count=Count('id'),
                amount=Sum('amount')
            )
            if method_stats['count']:
                by_method[method] = {
                    'count': method_stats['count'],
                    'amount': method_stats['amount'] or 0
                }

        stats = {
            'total_payments': total['count'] or 0,
            'total_amount': total['amount'] or 0,
            'completed_payments': completed['count'] or 0,
            'completed_amount': completed['amount'] or 0,
            'pending_payments': pending['count'] or 0,
            'pending_amount': pending['amount'] or 0,
            'failed_payments': Payment.objects.filter(status='failed').count(),
            'refunded_payments': Payment.objects.filter(status='refunded').count(),
            'today_payments': today_stats['count'] or 0,
            'today_amount': today_stats['amount'] or 0,
            'by_method': by_method
        }

        serializer = PaymentStatsSerializer(stats)
        return Response(serializer.data)


class TransactionViewSet(viewsets.ReadOnlyModelViewSet):
    """Tranzaksiyalar API"""
    queryset = Transaction.objects.all()
    serializer_class = TransactionSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = ['transaction_type', 'payment']
    ordering_fields = ['created_at', 'amount']

    def get_queryset(self):
        user = self.request.user
        if user.is_staff or user.is_superuser:
            return Transaction.objects.all().select_related('payment')
        return Transaction.objects.filter(payment__user=user).select_related('payment')


class SavedCardViewSet(viewsets.ModelViewSet):
    """Saqlangan kartalar API"""
    serializer_class = SavedCardSerializer
    permission_classes = [IsAuthenticated]

    # MUHIM: queryset qo'shildi
    def get_queryset(self):
        """Foydalanuvchining o'z kartalari"""
        return SavedCard.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

    @action(detail=True, methods=['post'])
    def set_default(self, request, pk=None):
        """Kartani asosiy qilib belgilash"""
        card = self.get_object()

        # Boshqa kartalarni default=False qilish
        SavedCard.objects.filter(user=request.user).update(is_default=False)

        # Bu kartani default=True qilish
        card.is_default = True
        card.save()

        return Response({'message': 'Asosiy karta belgilandi'})


class PayoutViewSet(viewsets.ModelViewSet):
    """Chiqim to'lovlari API"""
    queryset = Payout.objects.all()
    serializer_class = PayoutSerializer
    permission_classes = [IsAdminUser]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['status', 'user']
    search_fields = ['user__username', 'bank_account']

    @action(detail=True, methods=['post'])
    def complete(self, request, pk=None):
        """Chiqim to'lovini bajarish"""
        payout = self.get_object()

        if payout.status != 'pending':
            return Response(
                {'error': 'Faqat kutilayotgan to\'lovlarni bajarish mumkin'},
                status=status.HTTP_400_BAD_REQUEST
            )

        payout.status = 'completed'
        payout.completed_at = timezone.now()
        payout.save()

        return Response({'message': 'To\'lov bajarildi'})