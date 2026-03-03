from django.db import models
from django.contrib.auth import get_user_model
from products.models import Product
from django.core.validators import MinValueValidator

User = get_user_model()


class Order(models.Model):
    """
    Buyurtma modeli
    """

    class OrderStatus(models.TextChoices):
        PENDING = 'pending', '⏳ Kutilmoqda'
        PROCESSING = 'processing', '⚙️ Jarayonda'
        SHIPPED = 'shipped', '🚚 Yuborilgan'
        DELIVERED = 'delivered', '✅ Yetkazilgan'
        CANCELLED = 'cancelled', '❌ Bekor qilingan'
        REFUNDED = 'refunded', '💸 Qaytarilgan'

    class PaymentStatus(models.TextChoices):
        UNPAID = 'unpaid', 'To\'lanmagan'
        PAID = 'paid', 'To\'langan'
        PARTIALLY_PAID = 'partially_paid', 'Qisman to\'langan'
        REFUNDED = 'refunded', 'Qaytarilgan'

    # Foydalanuvchi
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='orders',
        verbose_name="Foydalanuvchi"
    )

    # Buyurtma holati
    status = models.CharField(
        max_length=20,
        choices=OrderStatus.choices,
        default=OrderStatus.PENDING,
        verbose_name="Buyurtma holati"
    )

    # To'lov holati
    payment_status = models.CharField(
        max_length=20,
        choices=PaymentStatus.choices,
        default=PaymentStatus.UNPAID,
        verbose_name="To'lov holati"
    )

    # Umumiy summa
    total_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)],
        verbose_name="Umumiy summa"
    )

    # Yetkazib berish ma'lumotlari
    full_name = models.CharField(
        max_length=255,
        verbose_name="Qabul qiluvchi F.I.O."
    )
    phone = models.CharField(
        max_length=20,
        verbose_name="Telefon raqam"
    )
    email = models.EmailField(
        blank=True,
        verbose_name="Email"
    )
    shipping_address = models.TextField(
        verbose_name="Yetkazib berish manzili"
    )
    shipping_city = models.CharField(
        max_length=100,
        verbose_name="Shahar/Tuman"
    )
    shipping_postal_code = models.CharField(
        max_length=20,
        blank=True,
        verbose_name="Pochta indeksi"
    )

    # Qo'shimcha - BU FIELDNI NOMINI O'ZGARTIRAMIZ
    customer_notes = models.TextField(  # 'notes' emas, 'customer_notes'
        blank=True,
        verbose_name="Mijoz izohi"
    )

    # Yetkazib berish vaqti
    delivery_date = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="Yetkazib berish vaqti"
    )

    # Avtomatik maydonlar
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Yaratilgan vaqt"
    )
    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name="Yangilangan vaqt"
    )

    class Meta:
        verbose_name = "Buyurtma"
        verbose_name_plural = "Buyurtmalar"
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['status']),
            models.Index(fields=['payment_status']),
            models.Index(fields=['-created_at']),
        ]

    def __str__(self):
        return f"Buyurtma #{self.id} - {self.full_name}"

    def calculate_total(self):
        """Umumiy summani hisoblash"""
        total = sum(item.subtotal() for item in self.items.all())
        self.total_amount = total
        self.save()
        return total


class OrderItem(models.Model):
    """
    Buyurtma mahsulotlari
    """
    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name='items',  # BU 'items' BO'LIB QOLADI
        verbose_name="Buyurtma"
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name='order_items',
        verbose_name="Mahsulot"
    )
    quantity = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
        verbose_name="Soni"
    )
    price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        verbose_name="Bir dona narxi"
    )

    class Meta:
        verbose_name = "Buyurtma mahsuloti"
        verbose_name_plural = "Buyurtma mahsulotlari"

    def __str__(self):
        return f"{self.product.name} x {self.quantity}"

    def subtotal(self):
        """Mahsulotlar summasi"""
        return self.price * self.quantity


class OrderHistory(models.Model):
    """
    Buyurtma tarixi (status o'zgarishlari)
    """
    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name='history',  # BU 'history' BO'LIB QOLADI
        verbose_name="Buyurtma"
    )
    status = models.CharField(
        max_length=20,
        choices=Order.OrderStatus.choices,
        verbose_name="Holat"
    )
    note = models.TextField(
        blank=True,
        verbose_name="Izoh"
    )
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='order_history',
        verbose_name="O'zgartirgan"
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Vaqt"
    )

    class Meta:
        verbose_name = "Buyurtma tarixi"
        verbose_name_plural = "Buyurtma tarixlari"
        ordering = ['-created_at']


class Shipping(models.Model):
    """
    Yetkazib berish ma'lumotlari
    """

    class ShippingStatus(models.TextChoices):
        PREPARING = 'preparing', 'Tayyorlanmoqda'
        ON_WAY = 'on_way', 'Yo\'lda'
        DELIVERED = 'delivered', 'Yetkazilgan'
        RETURNED = 'returned', 'Qaytarilgan'

    order = models.OneToOneField(
        Order,
        on_delete=models.CASCADE,
        related_name='shipping',  # BU 'shipping' BO'LIB QOLADI
        verbose_name="Buyurtma"
    )

    carrier = models.CharField(
        max_length=100,
        verbose_name="Yetkazib beruvchi"
    )
    tracking_number = models.CharField(
        max_length=100,
        blank=True,
        verbose_name="Tracking raqam"
    )
    status = models.CharField(
        max_length=20,
        choices=ShippingStatus.choices,
        default=ShippingStatus.PREPARING,
        verbose_name="Yetkazib berish holati"
    )

    address_line1 = models.CharField(
        max_length=255,
        verbose_name="Manzil 1"
    )
    address_line2 = models.CharField(
        max_length=255,
        blank=True,
        verbose_name="Manzil 2"
    )
    city = models.CharField(
        max_length=100,
        verbose_name="Shahar"
    )
    district = models.CharField(
        max_length=100,
        blank=True,
        verbose_name="Tuman"
    )
    postal_code = models.CharField(
        max_length=20,
        blank=True,
        verbose_name="Pochta indeksi"
    )
    country = models.CharField(
        max_length=100,
        default="O'zbekiston",
        verbose_name="Davlat"
    )

    estimated_delivery = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="Kutilayotgan vaqt"
    )
    delivered_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="Yetkazilgan vaqt"
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Yaratilgan vaqt"
    )

    class Meta:
        verbose_name = "Yetkazib berish"
        verbose_name_plural = "Yetkazib berishlar"


class OrderNote(models.Model):
    """
    Buyurtmaga qo'shimcha izohlar (admin uchun)
    """

    class NoteType(models.TextChoices):
        PUBLIC = 'public', 'Ommaviy'
        PRIVATE = 'private', 'Shaxsiy'
        SYSTEM = 'system', 'Tizim'

    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name='order_notes',  # MUHIM: 'notes' emas, 'order_notes'
        verbose_name="Buyurtma"
    )
    note_type = models.CharField(
        max_length=10,
        choices=NoteType.choices,
        default=NoteType.PRIVATE,
        verbose_name="Izoh turi"
    )
    text = models.TextField(
        verbose_name="Izoh"
    )
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name="Yaratgan"
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Yaratilgan vaqt"
    )

    class Meta:
        verbose_name = "Buyurtma izohi"
        verbose_name_plural = "Buyurtma izohlari"
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.order.id} - {self.get_note_type_display()}"


def subtotal(self):
    try:
        # Agar price yoki quantity None bo'lsa, 0 qaytar
        if self.price is None or self.quantity is None:
            return 0
        return self.price * self.quantity
    except (TypeError, ValueError, AttributeError):
        return 0