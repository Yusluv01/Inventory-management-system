from django.contrib import admin
from .models import SalesReturn, SalesReturnItem


class SalesReturnItemInline(admin.TabularInline):
    model = SalesReturnItem
    extra = 0
    can_delete = False

    readonly_fields = (
        "sale_item",
        "quantity",
        "restock",
    )

    def has_add_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

@admin.register(SalesReturn)
class SalesReturnAdmin(admin.ModelAdmin):

    list_display = (
        "reference",
        "sale",
        "total_refund",
        "refund_status",
        "refund_method",
        "created_at",
        "processed_by",
        "refunded_by",
    )

    search_fields = (
        "reference",
        "sale__reference",
    )

    list_filter = (
        "refund_status",
        "refund_method",
        "created_at",
    )

    readonly_fields = (
        "sale",
        "reference",
        "reason",
        "processed_by",
        "created_at",
        "refund_status",
        "refund_method",
        "refunded_at",
        "refunded_by",
        "total_refund",
    )

    inlines = [SalesReturnItemInline]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
