"""Формы заказа, отзыва и обратной связи."""

from django import forms

from .models import BuyerAddress, ContactRequest, Product, Review


class OrderForm(forms.Form):
    name = forms.CharField(label="Имя", max_length=80, required=False)
    phone = forms.CharField(label="Телефон", max_length=30)
    address = forms.CharField(label="Адрес доставки или самовывоз", max_length=250)
    comment = forms.CharField(label="Комментарий", required=False, widget=forms.Textarea(attrs={"rows": 3}))

    def __init__(self, *args, guest=False, **kwargs):
        super().__init__(*args, **kwargs)
        if guest:
            self.fields["name"].required = True
        else:
            self.fields.pop("name")


class ContactForm(forms.ModelForm):
    class Meta:
        model = ContactRequest
        fields = ["name", "email", "phone", "text", "attachment"]
        labels = {
            "name": "Имя",
            "email": "Почта",
            "phone": "Телефон",
            "text": "Сообщение",
            "attachment": "Файл, если нужно",
        }


class ReviewForm(forms.ModelForm):
    class Meta:
        model = Review
        fields = ["author_name", "text", "rating"]


class AddressForm(forms.ModelForm):
    class Meta:
        model = BuyerAddress
        fields = ["title", "line"]


class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = ["category", "name", "slug", "brand", "volume", "price", "old_price", "description", "in_stock"]
