from django import forms

from shopapp.models import Product


class MultipleImageInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleImageField(forms.ImageField):
    widget = MultipleImageInput

    def clean(self, data, initial=None):
        clean_image = super().clean

        if isinstance(data, (list, tuple)):
            if not data:
                image = clean_image(None, initial)
                return [image] if image else []

            return [
                clean_image(image, initial)
                for image in data
            ]

        image = clean_image(data, initial)
        return [image] if image else []


class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = "name", "price", "description", "discount", "preview"

    images = MultipleImageField()


class CSVImportForm(forms.Form):
    csv_file = forms.FileField()
