from django.shortcuts import render
from django.utils import timezone
from accounts.decorators import role_required
from django.contrib.auth.decorators import login_required
from django.db.models import Sum, F, DecimalField, ExpressionWrapper
from products.models import Product
from sales.models import Sale
from inventory.models import StockLevel

@login_required
@role_required("Cashier", "Inventory Manager")
def dashboard_home(request):

    # Count active products
    total_products = Product.objects.filter(
        is_active=True
    ).count()

    # Calculate total available stock units
    stock_summary = StockLevel.objects.aggregate(
        total_units=Sum("quantity_on_hand")
    )

    total_stock_units = stock_summary["total_units"] or 0

    # Count items that have reached their reorder level
    low_stock_items = StockLevel.objects.filter(
        quantity_on_hand__lte=F("reorder_level")
    ).count()

        # Calculate today's completed sales
    today = timezone.localdate()

    today_sales = Sale.objects.filter(
        status="COMPLETED",
        created_at__date=today
    ).aggregate(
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

    context = {
        "total_products": total_products,
        "total_stock_units": total_stock_units,
        "low_stock_items": low_stock_items,
        "today_sales": today_sales,
    }

    return render(
        request,
        "dashboard/dashboard.html",
        context
    )
