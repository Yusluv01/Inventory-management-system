
from django.core.management.base import BaseCommand
from django.contrib.auth.models import Group, Permission


ROLE_PERMISSIONS = {
    "Cashier": [],

    "Inventory Manager": [
        # Products
        ("products", "category", ["view", "add", "change", "delete"]),
        ("products", "product", ["view", "add", "change", "delete"]),
        ("products", "productvariant", ["view", "add", "change", "delete"]),

        # Inventory: view only through Django Admin
        ("inventory", "stocklevel", ["view"]),
        ("inventory", "stockmovement", ["view"]),

        # Suppliers
        ("suppliers", "supplier", ["view", "add", "change", "delete"]),

        # Purchase records: view only through Django Admin
        ("purchases", "purchase", ["view"]),
        ("purchases", "purchaseitem", ["view"]),
    ],
}


class Command(BaseCommand):
    help = "Create and configure the system user roles."

    def handle(self, *args, **options):
        for role_name, permission_rules in ROLE_PERMISSIONS.items():
            group, created = Group.objects.get_or_create(
                name=role_name
            )

            permissions = []

            for app_label, model, actions in permission_rules:
                for action in actions:
                    codename = f"{action}_{model}"

                    permission = Permission.objects.get(
                        content_type__app_label=app_label,
                        content_type__model=model,
                        codename=codename,
                    )

                    permissions.append(permission)

            group.permissions.set(permissions)

            self.stdout.write(
                self.style.SUCCESS(
                    f"Configured role: {role_name}"
                )
            )

        self.stdout.write(
            self.style.SUCCESS("Role setup completed.")
        )
