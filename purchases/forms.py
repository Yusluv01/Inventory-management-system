from django import forms
from django.forms import inlineformset_factory

from .models import Purchase, PurchaseItem


class PurchaseForm(forms.ModelForm):
    class Meta:
        model = Purchase
        fields = [
            "supplier",
            "reference",
            "expected_date",
            "notes",
        ]

        widgets = {
            "expected_date": forms.DateInput(
                attrs={"type": "date"}
            ),
            "notes": forms.Textarea(
                attrs={"rows": 3}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["supplier"].queryset = (
            self.fields["supplier"].queryset.filter(
                is_active=True
            )
        )


class PurchaseItemForm(forms.ModelForm):
    class Meta:
        model = PurchaseItem
        fields = [
            "variant",
            "quantity_ordered",
            "unit_cost",
        ]


PurchaseItemFormSet = inlineformset_factory(
    Purchase,
    PurchaseItem,
    form=PurchaseItemForm,
    extra=1,
    can_delete=True
)


class ReceivePurchaseForm(forms.Form):

    def __init__(self, *args, items, **kwargs):
        super().__init__(*args, **kwargs)

        for item in items:
            outstanding = item.outstanding_quantity

            if outstanding > 0:
                self.fields[f"item_{item.id}"] = forms.IntegerField(
                    label=str(item.variant),
                    required=False,
                    min_value=0,
                    max_value=outstanding,
                    initial=0,
                    widget=forms.NumberInput(attrs={
                        "min": 0,
                        "max": outstanding,
                        "placeholder": "Quantity received",
                    })
                )

    def clean(self):
        cleaned_data = super().clean()

        received_items = {
            int(field_name.replace("item_", "")): quantity
            for field_name, quantity in cleaned_data.items()
            if field_name.startswith("item_") and quantity and quantity > 0
        }

        if not received_items:
            raise forms.ValidationError(
                "Enter at least one quantity received."
            )

        cleaned_data["received_items"] = received_items

        return cleaned_data
