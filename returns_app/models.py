
from django.db import models
from django.conf import settings
from django.core.validators import MinValueValidator
from django.db.models import Q


class SalesReturn(models.Model):

    REFUND_STATUS_CHOICES = [
        ("PENDING", "Pending"),
        ("REFUNDED", "Refunded"),
    ]

    REFUND_METHOD_CHOICES = [
        ("CASH", "Cash"),
        ("BANK_TRANSFER", "Bank Transfer"),
    ]

    sale = models.ForeignKey(
        "sales.Sale",
        on_delete=models.PROTECT,
        related_name="returns"
    )

    reference = models.CharField(
        max_length=50,
        unique=True
    )

    reason = models.TextField()

    refund_status = models.CharField(
        max_length=20,
        choices=REFUND_STATUS_CHOICES,
        default="PENDING"
    )

    refund_method = models.CharField(
        max_length=20,
        choices=REFUND_METHOD_CHOICES,
        blank=True
    )

    refunded_at = models.DateTimeField(
        null=True,
        blank=True
    )

    refunded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="processed_refunds"
    )

    processed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.reference

    @property
    def total_refund(self):
        return sum(
            item.quantity * item.sale_item.unit_price
            for item in self.items.select_related("sale_item")
        )


class SalesReturnItem(models.Model):

    sales_return = models.ForeignKey(
        SalesReturn,
        on_delete=models.CASCADE,
        related_name="items"
    )

    sale_item = models.ForeignKey(
        "sales.SaleItem",
        on_delete=models.PROTECT,
        related_name="return_items"
    )

    quantity = models.PositiveIntegerField(
        validators=[MinValueValidator(1)]
    )

    restock = models.BooleanField(
        default=True,
        help_text="Enable if the returned product is fit for resale."
    )

    class Meta:
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["sales_return", "sale_item"],
                name="unique_sale_item_per_return"
            ),
            models.CheckConstraint(
                condition=Q(quantity__gt=0),
                name="return_item_quantity_positive"
            ),
        ]

    def __str__(self):
        return f"{self.sale_item.variant} - {self.quantity} units"

    @property
    def line_total(self):
        return self.quantity * self.sale_item.unit_price
