from django.conf import settings
from django.db import models

GROUPS = [
    ("action", "Actions"),
    ("channel", "Retail or wholesale"),
    ("payment", "Payment"),
    ("unit", "Units"),
    ("number", "Numbers"),
    ("fraction", "Fractions"),
    ("expense", "Expense categories"),
    ("grade_word", "Words before a grade"),
    ("grade_name", "Grade names"),
    ("clothing_grade", "Clothing sizes and quality"),
]


def split_words(text):
    """One word or phrase per comma or line, in lower case, without repeats."""
    seen, out = set(), []
    for part in str(text or "").replace("\n", ",").split(","):
        word = " ".join(part.strip().lower().split())
        if word and word not in seen:
            seen.add(word)
            out.append(word)
    return out


class VoiceProduct(models.Model):
    """A product name people say, in English and Kiswahili, with the other ways they say it."""

    category = models.CharField(max_length=60)
    en = models.CharField(max_length=80, verbose_name="English")
    sw = models.CharField(max_length=80, verbose_name="Kiswahili")
    say = models.TextField(blank=True, verbose_name="Also heard as", help_text="Separate with commas")
    units = models.CharField(max_length=160, blank=True, help_text="Separate with commas, for example kg, bag")
    graded = models.BooleanField(default=False, help_text="Sold in qualities named by price or place, such as mchele wa 2800")
    active = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        ordering = ["category", "en"]
        constraints = [models.UniqueConstraint(fields=["en"], name="one_voice_product_per_name")]

    def __str__(self):
        return f"{self.en} / {self.sw}"

    @property
    def say_list(self):
        return split_words(self.say)

    @property
    def unit_list(self):
        return split_words(self.units)


class VoiceWord(models.Model):
    """The words for one meaning in a group, for example the payment words that mean M-Pesa."""

    group = models.CharField(max_length=20, choices=GROUPS)
    key = models.CharField(max_length=60, verbose_name="Meaning")
    words = models.TextField(help_text="Separate with commas")
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        ordering = ["group", "key"]
        constraints = [models.UniqueConstraint(fields=["group", "key"], name="one_voice_word_per_meaning")]

    def __str__(self):
        return f"{self.get_group_display()}: {self.key}"

    @property
    def word_list(self):
        return split_words(self.words)
