from django.contrib import admin
from .models import Medicine


@admin.register(Medicine)
class MedicineAdmin(admin.ModelAdmin):
    list_display = ('name', 'stock', 'price', 'expiry_date', 'low_stock_threshold', 'is_expired', 'is_near_expiry')
    list_filter = ('expiry_date',)
    search_fields = ('name',)
