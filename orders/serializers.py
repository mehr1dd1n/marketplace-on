from rest_framework import serializers
from django.db import transaction
from .models import Order, OrderItem, OrderHistory, Shipping, OrderNote
from products.models import Product
from products.serializers import ProductSerializer


class OrderItemSerializer(serializers.ModelSerializer):
    """Buyurtma mahsuloti serializatori"""
    product_details = ProductSerializer(source='product', read_only=True)
    subtotal = serializers.SerializerMethodField()

    class Meta:
        model = OrderItem
        fields = [
            'id', 'product', 'product_details',
            'quantity', 'price', 'subtotal'
        ]
        read_only_fields = ['id']

    def get_subtotal(self, obj):
        return obj.subtotal()

    def validate_quantity(self, value):
        if value < 1:
            raise serializers.ValidationError("Soni 1 dan kam bo'lishi mumkin emas")
        return value


class OrderItemCreateSerializer(serializers.ModelSerializer):
    """Buyurtma mahsuloti yaratish uchun"""

    class Meta:
        model = OrderItem
        fields = ['product', 'quantity', 'price']


class ShippingSerializer(serializers.ModelSerializer):
    """Yetkazib berish serializatori"""

    class Meta:
        model = Shipping
        fields = [
            'id', 'carrier', 'tracking_number', 'status',
            'address_line1', 'address_line2', 'city', 'district',
            'postal_code', 'country', 'estimated_delivery',
            'delivered_at', 'created_at'
        ]
        read_only_fields = ['id', 'created_at', 'delivered_at']


class OrderHistorySerializer(serializers.ModelSerializer):
    """Buyurtma tarixi serializatori"""
    created_by_name = serializers.CharField(source='created_by.username', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = OrderHistory
        fields = ['id', 'status', 'status_display', 'note', 'created_by_name', 'created_at']
        read_only_fields = ['id', 'created_at']


class OrderNoteSerializer(serializers.ModelSerializer):
    """Buyurtma izohi serializatori"""
    created_by_name = serializers.CharField(source='created_by.username', read_only=True)
    note_type_display = serializers.CharField(source='get_note_type_display', read_only=True)

    class Meta:
        model = OrderNote
        fields = ['id', 'note_type', 'note_type_display', 'text', 'created_by_name', 'created_at']
        read_only_fields = ['id', 'created_at']


class OrderListSerializer(serializers.ModelSerializer):
    """Buyurtmalar ro'yxati uchun"""
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    payment_status_display = serializers.CharField(source='get_payment_status_display', read_only=True)
    items_count = serializers.IntegerField(source='items.count', read_only=True)

    class Meta:
        model = Order
        fields = [
            'id', 'full_name', 'phone', 'total_amount',
            'status', 'status_display', 'payment_status',
            'payment_status_display', 'items_count', 'created_at'
        ]
        read_only_fields = ['id', 'created_at']


class OrderDetailSerializer(serializers.ModelSerializer):
    """Buyurtma detali uchun"""
    items = OrderItemSerializer(many=True, read_only=True)
    shipping = ShippingSerializer(read_only=True)
    history = OrderHistorySerializer(many=True, read_only=True)
    notes = OrderNoteSerializer(many=True, read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    payment_status_display = serializers.CharField(source='get_payment_status_display', read_only=True)

    class Meta:
        model = Order
        fields = [
            'id', 'user', 'full_name', 'phone', 'email',
            'shipping_address', 'shipping_city', 'shipping_postal_code',
            'customer_notes', 'total_amount',
            'status', 'status_display', 'payment_status', 'payment_status_display',
            'items', 'shipping', 'history', 'notes',
            'delivery_date', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'user', 'created_at', 'updated_at']


class OrderCreateSerializer(serializers.ModelSerializer):
    """Buyurtma yaratish uchun"""
    items = OrderItemCreateSerializer(many=True)
    shipping = ShippingSerializer(required=False)

    class Meta:
        model = Order
        fields = [
            'full_name', 'phone', 'email',
            'shipping_address', 'shipping_city', 'shipping_postal_code',
            'customer_notes', 'items', 'shipping'
        ]

    def validate_items(self, value):
        if not value:
            raise serializers.ValidationError("Kamida 1 ta mahsulot bo'lishi kerak")

        # Mahsulotlar mavjudligini tekshirish
        product_ids = []
        for item in value:
            product_id = item['product'].id if hasattr(item['product'], 'id') else item['product']
            product_ids.append(product_id)

        products = Product.objects.filter(id__in=product_ids, is_active=True)
        products_dict = {p.id: p for p in products}

        for item in value:
            product_id = item['product'].id if hasattr(item['product'], 'id') else item['product']
            product = products_dict.get(product_id)

            if not product:
                raise serializers.ValidationError(f"Mahsulot topilmadi (ID: {product_id})")

            if product.stock < item['quantity']:
                raise serializers.ValidationError(
                    f"{product.name} mahsulotidan omborda yetarli emas. Mavjud: {product.stock}"
                )

        return value

    @transaction.atomic
    def create(self, validated_data):
        items_data = validated_data.pop('items')
        shipping_data = validated_data.pop('shipping', None)

        # Foydalanuvchini olish
        request = self.context.get('request')
        validated_data['user'] = request.user if request and request.user.is_authenticated else None

        # Buyurtma yaratish
        order = Order.objects.create(**validated_data)

        # Mahsulotlarni qo'shish va stock ni kamaytirish
        total = 0
        for item_data in items_data:
            product_id = item_data['product'].id if hasattr(item_data['product'], 'id') else item_data['product']
            product = Product.objects.get(id=product_id)
            quantity = item_data['quantity']
            price = product.price  # Mahsulot narxini olish

            OrderItem.objects.create(
                order=order,
                product=product,
                quantity=quantity,
                price=price
            )

            # Stock ni kamaytirish
            product.stock -= quantity
            product.save()

            total += price * quantity

        # Umumiy summani yangilash
        order.total_amount = total
        order.save()

        # Yetkazib berish ma'lumotlarini qo'shish
        if shipping_data:
            Shipping.objects.create(order=order, **shipping_data)

        # Tarixga qo'shish
        OrderHistory.objects.create(
            order=order,
            status=order.status,
            note="Buyurtma yaratildi",
            created_by=request.user if request else None
        )

        return order


class OrderStatusUpdateSerializer(serializers.ModelSerializer):
    """Buyurtma holatini yangilash uchun"""
    note = serializers.CharField(write_only=True, required=False)

    class Meta:
        model = Order
        fields = ['status', 'note']

    @transaction.atomic
    def update(self, instance, validated_data):
        old_status = instance.status
        new_status = validated_data.get('status', old_status)
        note = validated_data.get('note', '')

        if old_status != new_status:
            instance.status = new_status
            instance.save()

            # Tarixga qo'shish
            request = self.context.get('request')
            OrderHistory.objects.create(
                order=instance,
                status=new_status,
                note=note or f"Status o'zgartirildi: {instance.get_status_display()}",
                created_by=request.user if request else None
            )

        return instance


class OrderPaymentUpdateSerializer(serializers.ModelSerializer):
    """To'lov holatini yangilash uchun"""

    class Meta:
        model = Order
        fields = ['payment_status']