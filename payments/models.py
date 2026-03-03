from django.db import models
from django.contrib.auth import get_user_model
from django.utils import timezone
from orders.models import Order

User = get_user_model()


class Payment(models.Model):
    """
    Asosiy to'lov modeli
    """

    class PaymentStatus(models.TextChoices):
        PENDING = 'pending', '⏳ Kutilmoqda'
        PROCESSING = 'processing', '⚙️ Jarayonda'
        COMPLETED = 'completed', '✅ Muvaffaqiyatli'
        FAILED = 'failed', '❌ Bekor qilingan'
        REFUNDED = 'refunded', '💸 Qaytarilgan'
        CANCELLED = 'cancelled', '🚫 Bekor qilingan'

    class PaymentMethod(models.TextChoices):
        CASH = 'cash', '💵 Naqd pul'
        CARD = 'card', '💳 Plastik karta'
        CLICK = 'click', '🖱️ Click'
        PAYME = 'payme', '💳 Payme'
        UZUM = 'uzum', '🏦 Uzum Bank'
        APELSIN = 'apelsin', '🍊 Apelsin'
        PAYNET = 'paynet', '📱 Paynet'

    # Asosiy ma'lumotlar
    user = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='payments',
        verbose_name="Foydalanuvchi"
    )
    order = models.OneToOneField(
        Order,
        on_delete=models.CASCADE,
        related_name='payment',
        verbose_name="Buyurtma"
    )

    # To'lov ma'lumotlari
    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        verbose_name="To'lov summasi"
    )
    method = models.CharField(
        max_length=20,
        choices=PaymentMethod.choices,
        default=PaymentMethod.CASH,
        verbose_name="To'lov usuli"
    )
    status = models.CharField(
        max_length=20,
        choices=PaymentStatus.choices,
        default=PaymentStatus.PENDING,
        verbose_name="Holati"
    )

    # Tranzaksiya ma'lumotlari
    transaction_id = models.CharField(
        max_length=100,
        unique=True,
        null=True,
        blank=True,
        verbose_name="Tranzaksiya ID"
    )
    provider_transaction_id = models.CharField(
        max_length=100,
        null=True,
        blank=True,
        verbose_name="Provider tranzaksiya ID"
    )

    # To'lov tafsilotlari
    payment_date = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="To'lov vaqti"
    )
    description = models.TextField(
        blank=True,
        verbose_name="Izoh"
    )

    # Qaytarish uchun
    refund_reason = models.TextField(
        blank=True,
        verbose_name="Qaytarish sababi"
    )
    refund_date = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="Qaytarish vaqti"
    )

    # Karta ma'lumotlari (agar karta orqali to'lov bo'lsa)
    card_number = models.CharField(
        max_length=4,
        blank=True,
        help_text="Kartaning oxirgi 4 raqami",
        verbose_name="Karta raqami"
    )
    card_holder = models.CharField(
        max_length=100,
        blank=True,
        verbose_name="Karta egasi"
    )

    # Metadata
    metadata = models.JSONField(
        default=dict,
        blank=True,
        verbose_name="Qo'shimcha ma'lumotlar"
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
        verbose_name = "To'lov"
        verbose_name_plural = "To'lovlar"
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['status']),
            models.Index(fields=['method']),
            models.Index(fields=['transaction_id']),
            models.Index(fields=['-created_at']),
        ]

    def __str__(self):
        return f"To'lov #{self.id} - {self.amount} so'm"

    def save(self, *args, **kwargs):
        """Avtomatik transaction_id yaratish"""
        if not self.transaction_id:
            import uuid
            import datetime
            date_str = datetime.datetime.now().strftime("%Y%m%d")
            self.transaction_id = f"PAY-{date_str}-{uuid.uuid4().hex[:8].upper()}"

        # Foydalanuvchini avtomatik qo'yish
        if not self.user and self.order and self.order.user:
            self.user = self.order.user

        super().save(*args, **kwargs)

    def mark_as_completed(self, provider_id=None):
        """To'lovni muvaffaqiyatli deb belgilash"""
        self.status = self.PaymentStatus.COMPLETED
        self.payment_date = timezone.now()
        if provider_id:
            self.provider_transaction_id = provider_id

        # Buyurtma to'lov statusini yangilash
        self.order.payment_status = 'paid'
        self.order.save()

        self.save()

    def mark_as_failed(self, reason=""):
        """To'lovni bekor qilingan deb belgilash"""
        self.status = self.PaymentStatus.FAILED
        self.description = reason
        self.save()

    def refund(self, reason=""):
        """To'lovni qaytarish"""
        self.status = self.PaymentStatus.REFUNDED
        self.refund_reason = reason
        self.refund_date = timezone.now()

        # Buyurtma to'lov statusini yangilash
        self.order.payment_status = 'refunded'
        self.order.save()

        self.save()


class Transaction(models.Model):
    """
    Tranzaksiya tarixi
    """

    class TransactionType(models.TextChoices):
        PAYMENT = 'payment', '💳 To\'lov'
        REFUND = 'refund', '💸 Qaytarish'
        HOLD = 'hold', '🔒 Bloklash'
        RELEASE = 'release', '🔓 Blokdan chiqarish'

    payment = models.ForeignKey(
        Payment,
        on_delete=models.CASCADE,
        related_name='transactions',
        verbose_name="To'lov"
    )
    transaction_type = models.CharField(
        max_length=20,
        choices=TransactionType.choices,
        verbose_name="Tranzaksiya turi"
    )
    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        verbose_name="Summa"
    )
    status = models.CharField(
        max_length=50,
        verbose_name="Holati"
    )
    response_data = models.JSONField(
        default=dict,
        blank=True,
        verbose_name="Javob ma'lumotlari"
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Yaratilgan vaqt"
    )

    class Meta:
        verbose_name = "Tranzaksiya"
        verbose_name_plural = "Tranzaksiyalar"
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.get_transaction_type_display()} - {self.amount} so'm"


class SavedCard(models.Model):
    """
    Foydalanuvchining saqlangan kartalari
    """

    class CardType(models.TextChoices):
        UZCARD = 'uzcard', '💳 Uzcard'
        HUMO = 'humo', '💳 Humo'
        VISA = 'visa', '💳 Visa'
        MASTERCARD = 'mastercard', '💳 Mastercard'

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='saved_cards',
        verbose_name="Foydalanuvchi"
    )
    card_number = models.CharField(
        max_length=4,
        verbose_name="Karta raqami (oxirgi 4)"
    )
    card_type = models.CharField(
        max_length=20,
        choices=CardType.choices,
        verbose_name="Karta turi"
    )
    card_holder = models.CharField(
        max_length=100,
        verbose_name="Karta egasi"
    )
    expiry_date = models.CharField(
        max_length=5,
        help_text="MM/YY",
        verbose_name="Amal qilish muddati"
    )
    token = models.CharField(
        max_length=255,
        unique=True,
        verbose_name="Token"
    )
    is_default = models.BooleanField(
        default=False,
        verbose_name="Asosiy karta"
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Qo'shilgan vaqt"
    )

    class Meta:
        verbose_name = "Saqlangan karta"
        verbose_name_plural = "Saqlangan kartalar"
        ordering = ['-is_default', '-created_at']

    def __str__(self):
        return f"{self.card_type} - ****{self.card_number}"


class Payout(models.Model):
    """
    Chiqim to'lovlari (admin tomonidan)
    """

    class PayoutStatus(models.TextChoices):
        PENDING = 'pending', 'Kutilmoqda'
        PROCESSING = 'processing', 'Jarayonda'
        COMPLETED = 'completed', 'Bajarildi'
        FAILED = 'failed', 'Bajarilmadi'

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='payouts',
        verbose_name="Foydalanuvchi"
    )
    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        verbose_name="Summa"
    )
    status = models.CharField(
        max_length=20,
        choices=PayoutStatus.choices,
        default=PayoutStatus.PENDING,
        verbose_name="Holati"
    )
    bank_account = models.CharField(
        max_length=50,
        verbose_name="Bank hisob raqami"
    )
    bank_name = models.CharField(
        max_length=100,
        verbose_name="Bank nomi"
    )
    description = models.TextField(
        blank=True,
        verbose_name="Izoh"
    )
    completed_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="Bajarilgan vaqt"
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Yaratilgan vaqt"
    )

    class Meta:
        verbose_name = "Chiqim to'lovi"
        verbose_name_plural = "Chiqim to'lovlari"
        ordering = ['-created_at']

    def __str__(self):
        return f"Payout #{self.id} - {self.amount} so'm"