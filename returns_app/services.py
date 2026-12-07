import uuid

from django.db import transaction
from django.core.exceptions import ValidationError
from django.db.models import Sum
from django.utils import timezone

from sales.models import Sale, SaleItem
from .models import SalesReturn, SalesReturnItem
from inventory.services import adjust_stock


@transaction.atomic
def process_return(sale_id, items, reason, user=None):

    if not reason or not reason.strip():
        raise ValidationError("Please provide a reason for the return.")

    if not items:
        raise ValidationError("Select at least one item to return.")

    # Lock the original sale to prevent simultaneous return processing.
    try:
        sale = Sale.objects.select_for_update().get(pk=sale_id)
    except Sale.DoesNotExist:
        raise ValidationError("The original sale does not exist.")

    if sale.status != "COMPLETED":
        raise ValidationError("Only completed sales can be returned.")

    validated_items = []
    seen_sale_items = set()

    for item in items:

        sale_item_id = item.get("sale_item_id")
        quantity = item.get("quantity")
        restock = item.get("restock", True)

        if not isinstance(sale_item_id, int) or isinstance(sale_item_id, bool):
            raise ValidationError("Invalid sale item.")

        if not isinstance(quantity, int) or isinstance(quantity, bool):
            raise ValidationError("Return quantity must be a whole number.")

        if quantity <= 0:
            raise ValidationError("Return quantity must be greater than zero.")

        if not isinstance(restock, bool):
            raise ValidationError("Invalid restock selection.")

        if sale_item_id in seen_sale_items:
            raise ValidationError("An item cannot appear more than once in a return.")

        seen_sale_items.add(sale_item_id)

        validated_items.append({
            "sale_item_id": sale_item_id,
            "quantity": quantity,
            "restock": restock,
        })

    sale_item_ids = [
        item["sale_item_id"] for item in validated_items
    ]

    sale_items = list(
        SaleItem.objects.select_for_update()
        .filter(sale=sale, id__in=sale_item_ids)
        .select_related("variant", "variant__product")
    )

    sale_items_by_id = {
        item.id: item for item in sale_items
    }

    if len(sale_items_by_id) != len(sale_item_ids):
        raise ValidationError(
            "One or more selected items do not belong to this sale."
        )

    # Check previous returns before accepting another return.
    for item in validated_items:

        sale_item = sale_items_by_id[item["sale_item_id"]]

        previously_returned = (
            SalesReturnItem.objects
            .filter(sale_item=sale_item)
            .aggregate(total=Sum("quantity"))["total"] or 0
        )

        remaining_quantity = sale_item.quantity - previously_returned

        if item["quantity"] > remaining_quantity:
            raise ValidationError(
                f"Cannot return {item['quantity']} units of "
                f"{sale_item.variant}. Only {remaining_quantity} "
                f"unit(s) remain eligible for return."
            )

    return_record = SalesReturn.objects.create(
        sale=sale,
        reference=f"RET-{uuid.uuid4().hex[:12].upper()}",
        reason=reason.strip(),
        processed_by=user,
    )

    for item in validated_items:

        sale_item = sale_items_by_id[item["sale_item_id"]]
        quantity = item["quantity"]

        SalesReturnItem.objects.create(
            sales_return=return_record,
            sale_item=sale_item,
            quantity=quantity,
            restock=item["restock"],
        )

        # Restore inventory only when the returned product is fit for resale.
        if item["restock"]:
            adjust_stock(
                variant_id=sale_item.variant_id,
                quantity=quantity,
                movement_type="RETURN",
                reason=f"Customer return against {return_record.reference}",
                user=user,
            )

    return return_record


@transaction.atomic
def process_refund(return_id, refund_method, user=None):

    valid_methods = ["CASH", "BANK_TRANSFER"]

    if refund_method not in valid_methods:
        raise ValidationError("Select a valid refund method.")

    try:
        return_record = (
            SalesReturn.objects
            .select_for_update()
            .get(pk=return_id)
        )
    except SalesReturn.DoesNotExist:
        raise ValidationError("Return record does not exist.")

    if return_record.refund_status == "REFUNDED":
        raise ValidationError("This return has already been refunded.")

    if not return_record.items.exists():
        raise ValidationError("This return has no items.")

    return_record.refund_status = "REFUNDED"
    return_record.refund_method = refund_method
    return_record.refunded_at = timezone.now()
    return_record.refunded_by = user

    return_record.save(update_fields=[
        "refund_status",
        "refund_method",
        "refunded_at",
        "refunded_by",
    ])

    return return_record

