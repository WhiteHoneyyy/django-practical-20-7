from io import BytesIO

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase
from PIL import Image

from shopapp.forms import MultipleImageField


class MultipleImageFieldTestCase(SimpleTestCase):
    def make_image(self, name):
        buffer = BytesIO()
        Image.new("RGB", (10, 10), "red").save(
            buffer, format="PNG"
        )

        return SimpleUploadedFile(
            name,
            buffer.getvalue(),
            content_type="image/png",
        )

    def test_single_image(self):
        field = MultipleImageField()
        result = field.clean(self.make_image("one.png"))
        self.assertEqual(len(result), 1)

    def test_multiple_images(self):
        field = MultipleImageField()
        result = field.clean([
            self.make_image("one.png"),
            self.make_image("two.png"),
        ])
        self.assertEqual(len(result), 2)

    def test_invalid_image_rejected(self):
        field = MultipleImageField()
        invalid = SimpleUploadedFile(
            "invalid.png",
            b"not an image",
            content_type="image/png",
        )

        with self.assertRaises(ValidationError):
            field.clean([
                invalid,
                self.make_image("valid.png"),
            ])

    def test_required_field(self):
        field = MultipleImageField()

        with self.assertRaises(ValidationError):
            field.clean(None)


    def test_empty_image_list(self):
        field = MultipleImageField()
        with self.assertRaises(ValidationError):
            field.clean([])


class ShopIndexTestCase(SimpleTestCase):
    def test_shop_index(self):
        response = self.client.get("/shop/")

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(
            response, "shopapp/shop-index.html"
        )
        self.assertContains(response, "Hello Shop Index!")
        self.assertContains(response, "Lucky product!")
