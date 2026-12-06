from django.shortcuts import render, redirect
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404
from products.models import ProductVariant
from inventory.models import StockLevel

from .models import Sale
from .services import create_sale


@login_required
def pos_checkout(request):

    if not request.user.is_staff:
        messages.error(request, "You do not have permission to access the POS.")
        return redirect("dashboard:home")

    variants = (
        StockLevel.objects
        .select_related("variant", "variant__product")
        .filter(
            variant__is_active=True,
            variant__product__is_active=True,
        )
        .order_by("variant__product__name")
    )

    if request.method == "POST":

        variant_ids = request.POST.getlist("variant_id")
        quantities = request.POST.getlist("quantity")

        items = []

        try:
            if len(variant_ids) != len(quantities):
                raise ValidationError("Invalid checkout information.")

            for variant_id, quantity in zip(variant_ids, quantities):

                if not variant_id and not quantity:
                    continue

                if not variant_id or not quantity:
                    raise ValidationError(
                        "Select a product and enter its quantity."
                    )

                try:
                    item = {
                        "variant_id": int(variant_id),
                        "quantity": int(quantity),
                    }
                except ValueError:
                    raise ValidationError(
                        "Invalid product or quantity."
                    )

                items.append(item)

            sale = create_sale(
                items=items,
                payment_method=request.POST.get("payment_method"),
                user=request.user,
            )

            messages.success(
                request,
                f"Sale {sale.reference} completed successfully."
            )

            return redirect(
                "sales:checkout_success",
                sale_id=sale.id
            )

        except ValidationError as error:
            messages.error(request, error.messages[0])

    context = {
        "variants": variants,
        "payment_methods": Sale.PAYMENT_METHODS,
    }

    return render(request, "sales/pos_checkout.html", context)

@login_required
def checkout_success(request, sale_id):

    if not request.user.is_staff:
        messages.error(
            request,
            "You do not have permission to view this sale."
        )
        return redirect("dashboard:home")

    sale = get_object_or_404(
        Sale.objects.prefetch_related(
            "items__variant__product"
        ),
        pk=sale_id
    )

    return render(
        request,
        "sales/checkout_success.html",
        {"sale": sale}
    )