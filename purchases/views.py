from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.shortcuts import render, redirect, get_object_or_404
from django.db.models import Sum
from django.db import transaction
from django.core.exceptions import ValidationError
from .services import place_purchase_order, receive_purchase_items
from .forms import PurchaseForm, PurchaseItemFormSet, ReceivePurchaseForm

from .models import Purchase


@login_required
def purchase_list(request):
    if not request.user.is_staff:
        messages.error(request, "You do not have permission to access purchases.")
        return redirect("admin:login")

    purchases = (
        Purchase.objects
        .select_related("supplier", "created_by")
        .prefetch_related("items")
        .all()
    )

    total_purchases = purchases.count()
    pending_purchases = purchases.filter(
        status__in=["DRAFT", "ORDERED", "PARTIAL"]
    ).count()
    completed_purchases = purchases.filter(
        status="RECEIVED"
    ).count()

    context = {
        "purchases": purchases,
        "total_purchases": total_purchases,
        "pending_purchases": pending_purchases,
        "completed_purchases": completed_purchases,
    }

    return render(request, "purchases/purchase_list.html", context)


@login_required
def create_purchase(request):
    if not request.user.is_staff:
        messages.error(request, "You do not have permission to create purchases.")
        return redirect("admin:login")

    if request.method == "POST":
        form = PurchaseForm(request.POST)
        formset = PurchaseItemFormSet(
            request.POST,
            instance=Purchase()
        )

        if form.is_valid() and formset.is_valid():

            # Ensure at least one purchase item is provided.
            has_items = any(
                item_form.cleaned_data
                and not item_form.cleaned_data.get("DELETE", False)
                and item_form.cleaned_data.get("variant")
                for item_form in formset.forms
            )

            if not has_items:
                messages.error(
                    request,
                    "Please add at least one product to the purchase."
                )
            else:
                with transaction.atomic():
                    purchase = form.save(commit=False)
                    purchase.created_by = request.user
                    purchase.save()

                    formset.instance = purchase
                    formset.save()

                messages.success(
                    request,
                    f"Purchase {purchase.reference} created successfully."
                )
                return redirect("purchases:purchase_list")

    else:
        form = PurchaseForm()
        formset = PurchaseItemFormSet(instance=Purchase())

    context = {
        "form": form,
        "formset": formset,
    }

    return render(
        request,
        "purchases/create_purchase.html",
        context
    )

@login_required
def purchase_detail(request, purchase_id):
    if not request.user.is_staff:
        messages.error(
            request,
            "You do not have permission to view purchases."
        )
        return redirect("admin:login")

    purchase = get_object_or_404(
        Purchase.objects
        .select_related("supplier", "created_by")
        .prefetch_related("items__variant__product"),
        pk=purchase_id
    )

    items = purchase.items.all()
    receive_form = None

    if request.method == "POST":
        action = request.POST.get("action")

        if action == "place_order":
            try:
                place_purchase_order(purchase.id)

                messages.success(
                    request,
                    f"Purchase {purchase.reference} has been placed successfully."
                )

            except ValidationError as error:
                messages.error(request, error.messages[0])

            return redirect(
                "purchases:purchase_detail",
                purchase_id=purchase.id
            )

        elif action == "receive_stock": 
            if purchase.status not in ["ORDERED", "PARTIAL"]:
                messages.error(
                    request,
                    "Only ordered or partially received purchases can receive stock."
                )
                return redirect(
                    "purchases:purchase_detail",
                    purchase_id=purchase.id
                )

            receive_form = ReceivePurchaseForm(
                request.POST,
                items=items
            )

            if receive_form.is_valid():
                try:
                    receive_purchase_items(
                        purchase.id,
                        receive_form.cleaned_data["received_items"],
                        user=request.user
                    )

                    messages.success(
                        request,
                        f"Stock for purchase {purchase.reference} has been received successfully."
                    )

                    return redirect(
                        "purchases:purchase_detail",
                        purchase_id=purchase.id
                    )

                except ValidationError as error:
                    messages.error(request, error.messages[0])

    if purchase.status in ["ORDERED", "PARTIAL"]:
        if receive_form is None:
            receive_form = ReceivePurchaseForm(items=items)

    context = {
        "purchase": purchase,
        "items": items,
        "total_cost": purchase.total_cost,
        "receive_form": receive_form,
    }

    return render(
        request,
        "purchases/purchase_detail.html",
        context
    )