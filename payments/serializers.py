from rest_framework import serializers
from django.db import transaction
from .models import Payment, Transaction, SavedCard, Payout
from orders.models import Order
from orders.serializers import OrderListSerializer


class PaymentSerializer(serializers.ModelSerializer):
    """To'lov serializatori"""
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    method_display = serializers.CharField(source='get_method_display', read_only=True)
    user_name = serializers.CharField(source='user.username', read_only=True)
    order_info = OrderListSerializer(source='order', read_only=True)

    class Meta:
        model = Payment
        fields = [
            'id', 'user', 'user_name', 'order', 'order_info',
            'amount', 'method', 'method_display', 'status', 'status_display',
            'transaction_id', 'provider_transaction_id',
            'payment_date', 'description',
            'card_number', 'card_holder',
            'refund_reason', 'refund_date',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'transaction_id', 'created_at', 'updated_at']


class PaymentCreateSerializer(serializers.ModelSerializer):
    """To'lov yaratish uchun"""

    class Meta:
        model = Payment
        fields = [
            'order', 'amount', 'method',
            'card_number', 'card_holder'
        ]

    def validate_order(self, value):
        """Buyurtma to'lanmaganligini tekshirish"""
        if hasattr(value, 'payment'):
            raise serializers.ValidationError("Bu buyurtma uchun to'lov allaqachon mavjud")

        if value.payment_status == 'paid':
            raise serializers.ValidationError("Bu buyurtma allaqachon to'langan")

        return value

    def validate_amount(self, value):
        """Summa musbat ekanligini tekshirish"""
        if value <= 0:
            raise serializers.ValidationError("Summa 0 dan katta bo'lishi kerak")
        return value

    @transaction.atomic
    def create(self, validated_data):
        # Foydalanuvchini olish
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            validated_data['user'] = request.user

        # To'lov yaratish
        payment = Payment.objects.create(**validated_data)

        # Tranzaksiya yaratish
        Transaction.objects.create(
            payment=payment,
            transaction_type='payment',
            amount=payment.amount,
            status='created',
            response_data={'message': 'To\'lov yaratildi'}
        )

        return payment


class PaymentStatusUpdateSerializer(serializers.ModelSerializer):
    """To'lov statusini yangilash uchun"""

    class Meta:
        model = Payment
        fields = ['status', 'provider_transaction_id']

    @transaction.atomic
    def update(self, instance, validated_data):
        old_status = instance.status
        new_status = validated_data.get('status', old_status)

        if old_status != new_status:
            if new_status == 'completed':
                instance.mark_as_completed(
                    validated_data.get('provider_transaction_id')
                )
            elif new_status == 'failed':
                instance.mark_as_failed()
            elif new_status == 'refunded':
                instance.refund()
            else:
                instance.status = new_status
                instance.save()

            # Tranzaksiyaga yozish
            Transaction.objects.create(
                payment=instance,
                transaction_type='payment',
                amount=instance.amount,
                status=new_status,
                response_data={'old_status': old_status, 'new_status': new_status}
            )

        return instance


class TransactionSerializer(serializers.ModelSerializer):
    """Tranzaksiya serializatori"""
    transaction_type_display = serializers.CharField(
        source='get_transaction_type_display',
        read_only=True
    )

    class Meta:
        model = Transaction
        fields = [
            'id', 'payment', 'transaction_type', 'transaction_type_display',
            'amount', 'status', 'response_data', 'created_at'
        ]
        read_only_fields = ['id', 'created_at']


class SavedCardSerializer(serializers.ModelSerializer):
    """Saqlangan karta serializatori"""
    card_type_display = serializers.CharField(source='get_card_type_display', read_only=True)

    class Meta:
        model = SavedCard
        fields = [
            'id', 'card_number', 'card_type', 'card_type_display',
            'card_holder', 'expiry_date', 'is_default', 'created_at'
        ]
        read_only_fields = ['id', 'created_at', 'token']

    def create(self, validated_data):
        request = self.context.get('request')
        validated_data['user'] = request.user
        validated_data['token'] = f"TOKEN-{request.user.id}-{validated_data['card_number']}"
        return super().create(validated_data)


class PayoutSerializer(serializers.ModelSerializer):
    """Chiqim to'lovi serializatori"""
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    user_name = serializers.CharField(source='user.username', read_only=True)

    class Meta:
        model = Payout
        fields = [
            'id', 'user', 'user_name', 'amount', 'status', 'status_display',
            'bank_account', 'bank_name', 'description',
            'completed_at', 'created_at'
        ]
        read_only_fields = ['id', 'completed_at', 'created_at']


class PaymentStatsSerializer(serializers.Serializer):
    total_payments = serializers.IntegerField()
    total_amount = serializers.DecimalField(max_digits=12, decimal_places=2)
    completed_payments = serializers.IntegerField()
    completed_amount = serializers.DecimalField(max_digits=12, decimal_places=2)
    pending_payments = serializers.IntegerField()
    pending_amount = serializers.DecimalField(max_digits=12, decimal_places=2)
    failed_payments = serializers.IntegerField()
    refunded_payments = serializers.IntegerField()
    today_payments = serializers.IntegerField()
    today_amount = serializers.DecimalField(max_digits=12, decimal_places=2)
    by_method = serializers.DictField()