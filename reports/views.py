from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.db.models import (
    Sum,
    F,
    DecimalField,
    ExpressionWrapper,
    Count,
)
from django.db.models.functions import TruncDate
from django.utils import timezone
from django.utils.dateparse import parse_date

from sales.models import Sale
from purchases.models import Purchase


@login_required
def sales_report(request):
    if not request.user.is_superuser:
        return render(request, "403.html", status=403)

    today = timezone.localdate()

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

    total_revenue = completed_sales.aggregate(
        total=Sum(
            ExpressionWrapper(
                F("items__quantity") * F("items__unit_price"),
                output_field=DecimalField(
                    max_digits=12,
                    decimal_places=2
                )
            )
        )
    )["total"] or 0

    total_transactions = completed_sales.count()

    daily_sales = completed_sales.annotate(
        sale_date=TruncDate("created_at")
    ).values("sale_date").annotate(
        revenue=Sum(
            ExpressionWrapper(
                F("items__quantity") * F("items__unit_price"),
                output_field=DecimalField(
                    max_digits=12,
                    decimal_places=2
                )
            )
        ),
        transactions=Count("id", distinct=True)
    ).order_by("-sale_date")

    cash_sales = completed_sales.filter(
        payment_method="CASH"
    ).count()

    bank_transfer_sales = completed_sales.filter(
        payment_method="BANK_TRANSFER"
    ).count()

    context = {
        "total_revenue": total_revenue,
        "total_transactions": total_transactions,
        "daily_sales": daily_sales,
        "cash_sales": cash_sales,
        "bank_transfer_sales": bank_transfer_sales,
        "today": today,
        "start_date": start_date,
        "end_date": end_date,
    }

    return render(request, "reports/sales_report.html", context)


@login_required
def purchase_report(request):
    if not request.user.is_superuser:
        return render(request, "403.html", status=403)

    start_date = parse_date(request.GET.get("start_date", ""))
    end_date = parse_date(request.GET.get("end_date", ""))

    purchases = Purchase.objects.all()

    if start_date:
        purchases = purchases.filter(
            created_at__date__gte=start_date
        )

    if end_date:
        purchases = purchases.filter(
            created_at__date__lte=end_date
        )

    received_purchases = purchases.filter(
        items__quantity_received__gt=0
    )

    total_received_value = received_purchases.aggregate(
        total=Sum(
            ExpressionWrapper(
                F("items__quantity_received") * F("items__unit_cost"),
                output_field=DecimalField(
                    max_digits=12,
                    decimal_places=2
                )
            )
        )
    )["total"] or 0

    total_orders = purchases.count()

    fully_received = purchases.filter(
        status="RECEIVED"
    ).count()

    partially_received = purchases.filter(
        status="PARTIAL"
    ).count()

    pending_orders = purchases.filter(
        status__in=["DRAFT", "ORDERED"]
    ).count()

    daily_purchases = received_purchases.annotate(
        purchase_date=TruncDate("created_at")
    ).values("purchase_date").annotate(
        received_value=Sum(
            ExpressionWrapper(
                F("items__quantity_received") * F("items__unit_cost"),
                output_field=DecimalField(
                    max_digits=12,
                    decimal_places=2
                )
            )
        ),
        orders=Count("id", distinct=True)
    ).order_by("-purchase_date")

    context = {
        "total_received_value": total_received_value,
        "total_orders": total_orders,
        "fully_received": fully_received,
        "partially_received": partially_received,
        "pending_orders": pending_orders,
        "daily_purchases": daily_purchases,
        "start_date": start_date,
        "end_date": end_date,
    }

    return render(request, "reports/purchase_report.html", context)


@login_required
def profit_report(request):
    if not request.user.is_superuser:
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
