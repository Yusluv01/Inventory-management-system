from django.shortcuts import render, redirect
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404
from products.models import ProductVariant
from inventory.models import StockLevel
from django.db.models import Q, Sum, ExpressionWrapper, F, DecimalField
from django.utils.dateparse import parse_date
from django.core.paginator import Paginator
from accounts.decorators import role_required


from .models import Sale
from .services import create_sale


@login_required
@role_required("Cashier")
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
@role_required("Cashier")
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

@login_required
@role_required("Cashier")
def sales_history(request):

    if not request.user.is_staff:
        messages.error(
            request,
            "You do not have permission to view sales history."
        )
        return redirect("dashboard:home")

    sales = (
        Sale.objects
        .select_related("created_by")
        .prefetch_related("items")
        .order_by("-created_at")
    )

    # Search by sale reference or staff username
    search_query = request.GET.get("search", "").strip()

    if search_query:
        sales = sales.filter(
            Q(reference__icontains=search_query) |
            Q(created_by__username__icontains=search_query)
        )

    # Filter by payment method
    payment_method = request.GET.get("payment_method", "")

    if payment_method in dict(Sale.PAYMENT_METHODS):
        sales = sales.filter(
            payment_method=payment_method
        )

    # Filter by transaction date
    selected_date = request.GET.get("date", "")
    parsed_date = parse_date(selected_date)

    if parsed_date:
        sales = sales.filter(
            created_at__date=parsed_date
        )

    # Paginate sales records (20 per page)
    paginator = Paginator(sales, 20)

    page_number = request.GET.get("page")

    page_obj = paginator.get_page(page_number)

    context = {
        "sales": page_obj,
        "page_obj": page_obj,
        "search_query": search_query,
        "payment_method": payment_method,
        "selected_date": selected_date,
        "payment_methods": Sale.PAYMENT_METHODS,
    }

    return render(
        request,
        "sales/sales_history.html",
        context
    )


@login_required
def profit_report(request):

    if not request.user.is_staff:
        return render(request, "403.html", status=403)

    start_date = parse_date(request.GET.get("start_date", ""))
    end_date = parse_date(request.GET.get("end_date", ""))

    completed_sales = Sale.objects.filter(status="COMPLETED")

    if start_date:
        completed_sales = completed_sales.filter(
            created_at__date__gte=start_date
        )

    if end_date:
        completed_sales = completed_sales.filter(
            created_at__date__lte=end_date
        )

    totals = completed_sales.aggregate(
        revenue=Sum(
            ExpressionWrapper(
                F("items__quantity") * F("items__unit_price"),
                output_field=DecimalField(
                    max_digits=12,
                    decimal_places=2
                )
            )
        ),
        cost=Sum(
            ExpressionWrapper(
                F("items__quantity") * F("items__cost_price"),
                output_field=DecimalField(
                    max_digits=12,
                    decimal_places=2
                )
            )
        ),
    )

    total_revenue = totals["revenue"] or 0
    total_cost = totals["cost"] or 0

    gross_profit = total_revenue - total_cost

    profit_margin = (
        (gross_profit / total_revenue) * 100
        if total_revenue else 0
    )

    context = {
        "total_revenue": total_revenue,
        "total_cost": total_cost,
        "gross_profit": gross_profit,
        "profit_margin": profit_margin,
        "start_date": start_date,
        "end_date": end_date,
    }

    return render(
        request,
        "reports/profit_report.html",
        context
    )
