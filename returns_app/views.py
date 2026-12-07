
from django.shortcuts import render, redirect
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db.models import Sum

from sales.models import Sale
from .models import SalesReturn, SalesReturnItem
from .services import process_return, process_refund


@login_required
def returns_page(request):

    if not request.user.is_staff:
        return render(request, "403.html", status=403)

    sale = None
    return_record = None
    sale_items = []

    reference = request.GET.get("reference", "").strip()

    if reference:
        sale = (
            Sale.objects
            .filter(reference__iexact=reference, status="COMPLETED")
            .prefetch_related("items__variant__product")
            .first()
        )

        if not sale:
            messages.error(
                request,
                "No completed sale was found with that receipt reference."
            )

    if request.method == "POST":

        action = request.POST.get("action", "process_return")

        # Process an actual refund record.
        if action == "process_refund":

            try:
                return_id = int(request.POST.get("return_id"))

                return_record = process_refund(
                    return_id=return_id,
                    refund_method=request.POST.get("refund_method"),
                    user=request.user,
                )

                sale = return_record.sale
                reference = sale.reference

                messages.success(
                    request,
                    f"Refund for {return_record.reference} was recorded successfully."
                )

                return redirect(
                    f"{request.path}?reference={sale.reference}"
                    f"&return_id={return_record.id}"
                )

            except (ValueError, TypeError, ValidationError,
                    SalesReturn.DoesNotExist) as error:

                messages.error(request, str(error))

                return_id = request.POST.get("return_id")

                if return_id and return_id.isdigit():
                    return_record = (
                        SalesReturn.objects
                        .filter(pk=return_id)
                        .select_related("sale")
                        .prefetch_related(
                            "items__sale_item__variant__product"
                        )
                        .first()
                    )

                    if return_record:
                        sale = return_record.sale
                        reference = sale.reference

        # Process a new customer return.
        else:

            sale_id = request.POST.get("sale_id")
            reason = request.POST.get("reason", "").strip()

            try:
                sale_id = int(sale_id)

                selected_sale = Sale.objects.get(
                    pk=sale_id,
                    status="COMPLETED"
                )

                return_items = []

                for sale_item in selected_sale.items.all():

                    quantity = request.POST.get(
                        f"quantity_{sale_item.id}", ""
                    ).strip()

                    if quantity == "":
                        continue

                    return_items.append({
                        "sale_item_id": sale_item.id,
                        "quantity": int(quantity),
                        "restock": (
                            request.POST.get(
                                f"restock_{sale_item.id}"
                            ) == "on"
                        ),
                    })

                return_record = process_return(
                    sale_id=selected_sale.id,
                    items=return_items,
                    reason=reason,
                    user=request.user,
                )

                messages.success(
                    request,
                    f"Return {return_record.reference} was recorded successfully."
                )

                return redirect(
                    f"{request.path}?reference={selected_sale.reference}"
                    f"&return_id={return_record.id}"
                )

            except (
                ValueError,
                TypeError,
                Sale.DoesNotExist,
                ValidationError
            ) as error:

                messages.error(request, str(error))

                if sale_id and str(sale_id).isdigit():
                    sale = (
                        Sale.objects
                        .filter(pk=sale_id)
                        .prefetch_related("items__variant__product")
                        .first()
                    )

                reference = sale.reference if sale else ""

    # Load return details.
    return_id = request.GET.get("return_id")

    if return_id and return_record is None:
        return_record = (
            SalesReturn.objects
            .filter(pk=return_id)
            .select_related("sale", "refunded_by")
            .prefetch_related(
                "items__sale_item__variant__product"
            )
            .first()
        )

        if return_record and sale is None:
            sale = return_record.sale
            reference = sale.reference

    # Automatically load the latest return for a searched sale.
    if sale and return_record is None:
        return_record = (
            SalesReturn.objects
            .filter(sale=sale)
            .select_related("sale", "refunded_by")
            .prefetch_related(
                "items__sale_item__variant__product"
            )
            .first()
        )

    # Calculate remaining quantities eligible for return.
    if sale:
        for sale_item in sale.items.all():

            previously_returned = (
                SalesReturnItem.objects
                .filter(sale_item=sale_item)
                .aggregate(total=Sum("quantity"))["total"] or 0
            )

            remaining = sale_item.quantity - previously_returned

            sale_items.append({
                "sale_item": sale_item,
                "previously_returned": previously_returned,
                "remaining": remaining,
            })

    context = {
        "sale": sale,
        "sale_items": sale_items,
        "reference": reference,
        "return_record": return_record,
    }

    return render(request, "returns/returns_page.html", context)
