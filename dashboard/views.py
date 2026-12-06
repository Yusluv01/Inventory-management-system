from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.db.models import Sum, F

from products.models import Product
from inventory.models import StockLevel


@login_required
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

    context = {
        "total_products": total_products,
        "total_stock_units": total_stock_units,
        "low_stock_items": low_stock_items,
    }

    return render(
        request,
        "dashboard/dashboard.html",
        context
    )
