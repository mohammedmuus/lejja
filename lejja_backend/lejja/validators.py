from django.core.exceptions import ValidationError
from django.utils.deconstruct import deconstructible


@deconstructible
class MaxFileSize:
    def __init__(self, megabytes=5):
        self.megabytes = megabytes

    def __call__(self, file):
        if file and file.size > self.megabytes * 1024 * 1024:
            raise ValidationError(f"Choose a file smaller than {self.megabytes} MB.")

    def __eq__(self, other):
        return isinstance(other, MaxFileSize) and other.megabytes == self.megabytes


max_5mb = MaxFileSize(5)


def validate_image(file, megabytes=5):
    """A real JPEG, PNG or WEBP photo, small enough to keep. Pillow opens it, so a renamed file is refused."""
    from PIL import Image, UnidentifiedImageError

    if file is None:
        raise ValidationError("Choose a photo.")
    if file.size > megabytes * 1024 * 1024:
        raise ValidationError(f"Choose a photo smaller than {megabytes} MB.")
    try:
        file.seek(0)
        with Image.open(file) as image:
            kind = image.format
            image.verify()
    except (UnidentifiedImageError, OSError, ValueError) as error:
        raise ValidationError("This file is not a photo. Choose a JPG, PNG or WEBP photo.") from error
    finally:
        file.seek(0)
    if kind not in ("JPEG", "PNG", "WEBP"):
        raise ValidationError("Choose a JPG, PNG or WEBP photo.")
