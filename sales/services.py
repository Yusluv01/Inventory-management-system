import uuid

from django.db import transaction
from django.core.exceptions import ValidationError

from products.models import ProductVariant
from inventory.models import StockLevel
from inventory.services import adjust_stock

from .models import Sale, SaleItem


@transaction.atomic
def create_sale(items, payment_method, user=None):

    # Validate payment method
    valid_methods = dict(Sale.PAYMENT_METHODS)

    if payment_method not in valid_methods:
        raise ValidationError("Invalid payment method.")

    # Validate submitted items
    if not items:
        raise ValidationError("A sale must contain at least one item.")

    validated_items = []
    seen_variants = set()

    for item in items:

        variant_id = item.get("variant_id")
        quantity = item.get("quantity")

        if not isinstance(variant_id, int) or isinstance(variant_id, bool):
            raise ValidationError("Invalid product variant.")

        if not isinstance(quantity, int) or isinstance(quantity, bool):
            raise ValidationError("Quantity must be a whole number.")

        if quantity <= 0:
            raise ValidationError("Quantity must be greater than zero.")

        if variant_id in seen_variants:
            raise ValidationError(
                "A product variant cannot appear more than once in a sale."
            )

        seen_variants.add(variant_id)
        validated_items.append({
            "variant_id": variant_id,
            "quantity": quantity,
        })

    # Lock and retrieve the selected variants
    variant_ids = [item["variant_id"] for item in validated_items]

    variants = list(
        ProductVariant.objects
        .select_for_update()
        .select_related("product")
        .filter(id__in=variant_ids)
    )

    variants_by_id = {
        variant.id: variant
        for variant in variants
    }

    if len(variants_by_id) != len(variant_ids):
        raise ValidationError("One or more selected variants do not exist.")

    # Check product and variant availability
    for item in validated_items:

        variant = variants_by_id[item["variant_id"]]

        if not variant.is_active or not variant.product.is_active:
            raise ValidationError(
                f"{variant} is inactive and cannot be sold."
            )

        available_stock = (
            StockLevel.objects
            .filter(variant=variant)
            .values_list("quantity_on_hand", flat=True)
            .first()
        ) or 0

        if item["quantity"] > available_stock:
            raise ValidationError(
                f"Insufficient stock for {variant}. "
                f"Available quantity: {available_stock}."
            )

    # Generate a unique sale reference
    reference = f"SALE-{uuid.uuid4().hex[:12].upper()}"

    # Create the sale
    sale = Sale.objects.create(
        reference=reference,
        payment_method=payment_method,
        created_by=user,
    )

    # Create sale items and deduct stock
    for item in validated_items:

        variant = variants_by_id[item["variant_id"]]
        quantity = item["quantity"]

        SaleItem.objects.create(
        sale=sale,
        variant=variant,
        quantity=quantity,
        unit_price=variant.selling_price,
        cost_price=variant.cost_price
    )

        adjust_stock(
            variant_id=variant.id,
            quantity=-quantity,
            movement_type="SALE",
            reason=f"Stock sold against {sale.reference}",
            user=user,
        )

    return sale
