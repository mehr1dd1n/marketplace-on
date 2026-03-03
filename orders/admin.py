from django.contrib import admin
from django.utils.html import format_html
from django.urls import reverse
from .models import Order, OrderItem, OrderHistory, Shipping, OrderNote



class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 1
    fields = ['product', 'quantity', 'price', 'subtotal_display']
    readonly_fields = ['subtotal_display']

    def subtotal_display(self, obj):
        if not obj or not obj.pk:
            return "0 so'm"

        try:
            subtotal = obj.subtotal()
            return f"{subtotal} so'm"
        except:
            return "0 so'm"

    subtotal_display.short_description = "Summa"

class OrderHistoryInline(admin.TabularInline):
    model = OrderHistory
    extra = 0
    readonly_fields = ['status', 'note', 'created_by', 'created_at']
    fields = ['status', 'note', 'created_by', 'created_at']
    can_delete = False


class OrderNoteInline(admin.TabularInline):
    model = OrderNote  # model nomi o'zgarmadi
    extra = 1
    fields = ['note_type', 'text', 'created_by']

    def save_model(self, request, obj, form, change):
        if not obj.created_by:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)


class ShippingInline(admin.StackedInline):
    model = Shipping
    extra = 0
    fields = [
        'carrier', 'tracking_number', 'status',
        'address_line1', 'address_line2', 'city', 'district',
        'postal_code', 'country', 'estimated_delivery', 'delivered_at'
    ]


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = [
        'id', 'user_link', 'full_name', 'phone',
        'total_amount_display', 'status_badge',
        'payment_status_badge', 'created_at_short'
    ]

    list_filter = ['status', 'payment_status', 'created_at', 'shipping_city']

    search_fields = [
        'id', 'user__username', 'user__email',
        'full_name', 'phone', 'shipping_address'
    ]

    readonly_fields = ['total_amount', 'created_at', 'updated_at', 'order_summary']

    fieldsets = (
        ('Asosiy ma\'lumotlar', {
            'fields': ('user', 'status', 'payment_status', 'total_amount')
        }),
        ('Qabul qiluvchi', {
            'fields': ('full_name', 'phone', 'email')
        }),
        ('Yetkazib berish', {
            'fields': ('shipping_address', 'shipping_city', 'shipping_postal_code', 'delivery_date')
        }),
        ('Qo\'shimcha', {
            'fields': ('customer_notes', 'created_at', 'updated_at')  # 'notes' -> 'customer_notes'
        }),
        ('Buyurtma tarkibi', {
            'fields': ('order_summary',),
            'classes': ('wide',)
        }),
    )

    inlines = [
        OrderItemInline,
        ShippingInline,
        OrderNoteInline,  # BU ISHLAYDI
        OrderHistoryInline
    ]

    list_per_page = 25

    def user_link(self, obj):
        if obj.user:
            url = reverse('admin:users_customuser_change', args=[obj.user.id])
            return format_html('<a href="{}">{}</a>', url, obj.user.username)
        return '-'

    user_link.short_description = "Foydalanuvchi"

    def total_amount_display(self, obj):
        return format_html(
            '<span style="font-weight: bold; color: #28a745;">{} so\'m</span>',
            obj.total_amount
        )

    total_amount_display.short_description = "Summa"

    def status_badge(self, obj):
        colors = {
            'pending': '#ffc107',
            'processing': '#17a2b8',
            'shipped': '#007bff',
            'delivered': '#28a745',
            'cancelled': '#dc3545',
            'refunded': '#6c757d',
        }
        return format_html(
            '<span style="background-color: {}; color: white; padding: 3px 10px; border-radius: 20px;">{}</span>',
            colors.get(obj.status, '#000'),
            obj.get_status_display()
        )

    status_badge.short_description = "Holati"

    def payment_status_badge(self, obj):
        colors = {
            'unpaid': '#dc3545',
            'paid': '#28a745',
            'partially_paid': '#ffc107',
            'refunded': '#6c757d',
        }
        return format_html(
            '<span style="background-color: {}; color: white; padding: 3px 10px; border-radius: 20px;">{}</span>',
            colors.get(obj.payment_status, '#000'),
            obj.get_payment_status_display()
        )

    payment_status_badge.short_description = "To'lov holati"

    def created_at_short(self, obj):
        return obj.created_at.strftime("%d.%m.%Y %H:%M")

    created_at_short.short_description = "Yaratilgan"

    def order_summary(self, obj):
        items = obj.items.all()
        if not items:
            return "Mahsulot yo'q"

        html = "<table style='width: 100%; border-collapse: collapse;'>"
        html += "<tr><th style='border:1px solid #ddd; padding:8px;'>Mahsulot</th><th style='border:1px solid #ddd; padding:8px;'>Soni</th><th style='border:1px solid #ddd; padding:8px;'>Narxi</th><th style='border:1px solid #ddd; padding:8px;'>Summa</th></tr>"

        for item in items:
            html += f"<tr>"
            html += f"<td style='border:1px solid #ddd; padding:8px;'>{item.product.name}</td>"
            html += f"<td style='border:1px solid #ddd; padding:8px;'>{item.quantity}</td>"
            html += f"<td style='border:1px solid #ddd; padding:8px;'>{item.price} so'm</td>"
            html += f"<td style='border:1px solid #ddd; padding:8px;'>{item.subtotal()} so'm</td>"
            html += f"</tr>"

        html += "</table>"
        return format_html(html)

    order_summary.short_description = "Tarkib"

    actions = [
        'mark_as_processing', 'mark_as_shipped',
        'mark_as_delivered', 'mark_as_cancelled'
    ]

    def mark_as_processing(self, request, queryset):
        count = queryset.update(status='processing')
        self.message_user(request, f"{count} ta buyurtma jarayonga qo'yildi.")

    mark_as_processing.short_description = "Jarayonga qo'yish"

    def mark_as_shipped(self, request, queryset):
        count = queryset.update(status='shipped')
        self.message_user(request, f"{count} ta buyurtma yuborildi.")

    mark_as_shipped.short_description = "Yuborilgan deb belgilash"

    def mark_as_delivered(self, request, queryset):
        count = queryset.update(status='delivered')
        self.message_user(request, f"{count} ta buyurtma yetkazildi.")

    mark_as_delivered.short_description = "Yetkazilgan deb belgilash"

    def mark_as_cancelled(self, request, queryset):
        count = queryset.update(status='cancelled')
        self.message_user(request, f"{count} ta buyurtma bekor qilindi.")

    mark_as_cancelled.short_description = "Bekor qilish"