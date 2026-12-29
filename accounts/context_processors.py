def user_roles(request):
    user = request.user

    is_cashier = False
    is_inventory_manager = False

    if user.is_authenticated:
        is_cashier = user.groups.filter(
            name="Cashier"
        ).exists()

        is_inventory_manager = user.groups.filter(
            name="Inventory Manager"
        ).exists()

    return {
        "is_cashier": is_cashier,
        "is_inventory_manager": is_inventory_manager,
    }
