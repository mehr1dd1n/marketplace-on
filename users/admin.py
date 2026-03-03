from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.utils.translation import gettext_lazy as _
from .models import CustomUser


@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):


    list_display = [
        'id',
        'username',
        'email',
        'phone',
        'address_short',
        'is_active',
        'is_staff',
        'date_joined'
    ]

    list_filter = [
        'is_active',
        'is_staff',
        'is_superuser',
        'groups',
        'date_joined'
    ]

    search_fields = [
        'username',
        'email',
        'phone',
        'first_name',
        'last_name',
        'address'
    ]

    list_per_page = 25

    ordering = ['-date_joined']

    fieldsets = (
        (None, {
            'fields': ('username', 'password')
        }),
        (_('Shaxsiy ma\'lumotlar'), {
            'fields': (
                'first_name',
                'last_name',
                'email',
                'phone',
                'address'
            )
        }),
        (_('Ruxsatlar'), {
            'fields': (
                'is_active',
                'is_staff',
                'is_superuser',
                'groups',
                'user_permissions'
            ),
            'classes': ('wide',)
        }),
        (_('Muhim sanalar'), {
            'fields': (
                'last_login',
                'date_joined'
            )
        }),
    )

    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': (
                'username',
                'email',
                'phone',
                'password1',
                'password2',
                'is_active',
                'is_staff'
            ),
        }),
    )

    readonly_fields = ['last_login', 'date_joined']

    actions = ['activate_users', 'deactivate_users', 'show_address']

    def address_short(self, obj):
        if obj.address:
            return obj.address[:50] + '...' if len(obj.address) > 50 else obj.address
        return '-'

    address_short.short_description = 'Address'

    def activate_users(self, request, queryset):
        count = queryset.update(is_active=True)
        self.message_user(request, f"{count} ta user aktivlashtirildi.")

    activate_users.short_description = "Tanlangan userlarni aktivlashtirish"

    def deactivate_users(self, request, queryset):
        count = queryset.update(is_active=False)
        self.message_user(request, f"{count} ta user bloklandi.")

    deactivate_users.short_description = "Tanlangan userlarni bloklash"

    def show_address(self, request, queryset):
        for user in queryset:
            if user.address:
                self.message_user(request, f"{user.username}: {user.address}", level='INFO')
            else:
                self.message_user(request, f"{user.username}: Address yo'q", level='WARNING')

    show_address.short_description = "Addresslarni ko'rsatish"

    def get_queryset(self, request):
        return super().get_queryset(request).select_related()

    def save_model(self, request, obj, form, change):
        if not change:
            if not obj.username and obj.email:
                obj.username = obj.email.split('@')[0]
        super().save_model(request, obj, form, change)



from django.contrib.auth.models import Group, Permission


class GroupAdmin(admin.ModelAdmin):
    list_display = ['id', 'name', 'user_count']
    search_fields = ['name']

    def user_count(self, obj):
        return obj.user_set.count()

    user_count.short_description = 'Users count'


class PermissionAdmin(admin.ModelAdmin):
    list_display = ['id', 'name', 'content_type', 'codename']
    list_filter = ['content_type']
    search_fields = ['name', 'codename']
    list_per_page = 50

# admin.site.unregister(Group)
# admin.site.register(Group, GroupAdmin)
# admin.site.register(Permission, PermissionAdmin)