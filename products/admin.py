from django.contrib import admin
from django.utils.html import format_html
from django.urls import reverse
from django.db.models import Count
from .models import Category, Product, ProductImage


class ProductImageInline(admin.TabularInline):

    model = ProductImage
    extra = 1
    max_num = 10
    fields = ['image', 'is_primary', 'image_preview', 'created_at']
    readonly_fields = ['image_preview', 'created_at']

    def image_preview(self, obj):
        if obj and obj.image:
            return format_html(
                '<img src="{}" width="80" height="80" style="object-fit: cover; border-radius: 5px;" />',
                obj.image.url
            )
        return "Rasm tanlanmagan"

    image_preview.short_description = "Ko'rinishi"


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):

    list_display = [
        'id',
        'name',
        'slug',
        'product_count',
        'parent',
        'is_active',
        'created_at'
    ]
    list_display_links = ['id', 'name']

    list_filter = [
        'is_active',
        'parent',
        'created_at'
    ]

    search_fields = [
        'name',
        'slug',
        'description'
    ]

    prepopulated_fields = {'slug': ('name',)}

    list_per_page = 25

    fieldsets = (
        ('Asosiy ma\'lumotlar', {
            'fields': ('name', 'slug', 'description')
        }),
        ('Rasm', {
            'fields': ('image', 'image_preview'),
            'classes': ('wide',)
        }),
        ('Ierarxiya', {
            'fields': ('parent',),
            'classes': ('wide',),
            'description': 'Agar bo\'lim bo\'lsa, parent kategoriyani tanlang'
        }),
        ('Holati', {
            'fields': ('is_active',),
            'classes': ('wide',)
        }),
    )

    readonly_fields = ['image_preview', 'created_at']

    def image_preview(self, obj):
        if obj and obj.image:
            return format_html(
                '<img src="{}" width="100" height="100" style="object-fit: cover; border-radius: 10px;" />',
                obj.image.url
            )
        return "Rasm yo'q"

    image_preview.short_description = "Joriy rasm"

    def product_count(self, obj):
        count = obj.products.count()
        url = reverse('admin:products_product_changelist') + f'?category__id__exact={obj.id}'
        return format_html(
            '<a href="{}" style="font-weight: bold; color: {};">{} ta</a>',
            url,
            '#28a745' if count > 0 else '#6c757d',
            count
        )

    product_count.short_description = "Mahsulotlar"

    actions = ['activate_categories', 'deactivate_categories']

    def activate_categories(self, request, queryset):
        updated = queryset.update(is_active=True)
        self.message_user(request, f"{updated} ta kategoriya faollashtirildi.")

    activate_categories.short_description = "Tanlanganlarni faollashtirish"

    def deactivate_categories(self, request, queryset):
        updated = queryset.update(is_active=False)
        self.message_user(request, f"{updated} ta kategoriya faolsizlashtirildi.")

    deactivate_categories.short_description = "Tanlanganlarni faolsizlashtirish"

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(
            products_count=Count('products')
        )


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):

    list_display = [
        'id',
        'image_thumb',
        'name',
        'category',
        'price',
        'stock',
        'brand',
        'is_active',
        'created_at_short'
    ]
    list_display_links = ['id', 'name']

    list_filter = [
        'category',
        'brand',
        'is_active',
        'created_at'
    ]

    search_fields = [
        'name',
        'description',
        'brand',
        'sku'
    ]

    ordering = ['-created_at']

    list_per_page = 20

    fieldsets = (
        ('Asosiy ma\'lumotlar', {
            'fields': ('name', 'description', 'category', 'brand')
        }),
        ('Narx va ombor', {
            'fields': ('price', 'stock', 'sku'),
            'classes': ('wide',)
        }),
        ('Texnik xususiyatlar', {
            'fields': ('specifications',),
            'classes': ('wide',),
            'description': 'JSON formatida qo\'shimcha xususiyatlar'
        }),
        ('Holati', {
            'fields': ('is_active',),
            'classes': ('wide',)
        }),
    )

    readonly_fields = ['created_at', 'updated_at']

    inlines = [ProductImageInline]

    def image_thumb(self, obj):
        primary = obj.images.filter(is_primary=True).first()
        if not primary:
            primary = obj.images.first()

        if primary and primary.image:
            return format_html(
                '<img src="{}" width="50" height="50" style="object-fit: cover; border-radius: 5px;" />',
                primary.image.url
            )
        return "📷"

    image_thumb.short_description = "Rasm"

    def created_at_short(self, obj):
        return obj.created_at.strftime("%d.%m.%Y")

    created_at_short.short_description = "Qo'shilgan"

    actions = [
        'activate_products',
        'deactivate_products',
        'duplicate_products',
        'update_stock_zero'
    ]

    def activate_products(self, request, queryset):
        updated = queryset.update(is_active=True)
        self.message_user(request, f"✅ {updated} ta mahsulot faollashtirildi.")

    activate_products.short_description = "Faollashtirish"

    def deactivate_products(self, request, queryset):
        updated = queryset.update(is_active=False)
        self.message_user(request, f"❌ {updated} ta mahsulot faolsizlashtirildi.")

    deactivate_products.short_description = "Faolsizlashtirish"

    def duplicate_products(self, request, queryset):
        for product in queryset:
            product.pk = None
            product.name = f"{product.name} (nusxa)"
            product.sku = f"{product.sku}_COPY" if product.sku else None
            product.save()
        self.message_user(request, f"📋 {queryset.count()} ta mahsulot nusxalandi.")

    duplicate_products.short_description = "Nusxalash"

    def update_stock_zero(self, request, queryset):
        updated = queryset.update(stock=0)
        self.message_user(request, f"📦 {updated} ta mahsulot stocki 0 qilindi.")

    update_stock_zero.short_description = "Stockni 0 qilish"

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related('images')


@admin.register(ProductImage)
class ProductImageAdmin(admin.ModelAdmin):

    list_display = [
        'id',
        'product',
        'image_preview',
        'is_primary',
        'created_at'
    ]

    list_filter = [
        'is_primary',
        'created_at'
    ]

    search_fields = [
        'product__name'
    ]

    list_per_page = 50

    fieldsets = (
        (None, {
            'fields': ('product', 'image', 'is_primary')
        }),
        ('Rasm', {
            'fields': ('image_preview',),
            'classes': ('wide',)
        }),
    )

    readonly_fields = ['image_preview', 'created_at']

    def image_preview(self, obj):
        if obj and obj.image:
            return format_html(
                '<img src="{}" width="150" height="150" style="object-fit: cover; border-radius: 10px;" />',
                obj.image.url
            )
        return "Rasm yo'q"

    image_preview.short_description = "Ko'rinishi"

    actions = ['set_as_primary']

    def set_as_primary(self, request, queryset):
        if queryset.count() != 1:
            self.message_user(
                request,
                "⚠️ Faqat bitta rasmni primary qilish mumkin!",
                level='WARNING'
            )
            return

        image = queryset.first()
        image.product.images.update(is_primary=False)
        image.is_primary = True
        image.save()

        self.message_user(
            request,
            f"✅ {image.product.name} uchun primary rasm o'rnatildi."
        )

    set_as_primary.short_description = "Primary rasm qilish"

    def get_queryset(self, request):
        return super().get_queryset(request).select_related('product')


admin.site.site_header = "Online Shop Admin Paneli"
admin.site.site_title = "Shop Admin"
admin.site.index_title = "Boshqaruv paneli"