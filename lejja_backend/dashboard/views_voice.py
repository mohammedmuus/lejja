from django import forms
from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from audit.utils import log
from lejja.i18n import tr
from voice.models import GROUPS, VoiceProduct, VoiceWord, split_words

from .access import area, paginate, super_only


class ProductForm(forms.ModelForm):
    class Meta:
        model = VoiceProduct
        fields = ["en", "sw", "category", "say", "units", "graded", "active"]
        widgets = {"say": forms.Textarea(attrs={"rows": 3}), "category": forms.TextInput(attrs={"list": "cats"})}

    def clean_say(self):
        return ", ".join(split_words(self.cleaned_data["say"]))

    def clean_units(self):
        return ", ".join(split_words(self.cleaned_data["units"]))


class WordForm(forms.ModelForm):
    class Meta:
        model = VoiceWord
        fields = ["group", "key", "words"]
        widgets = {"words": forms.Textarea(attrs={"rows": 3})}

    def clean_words(self):
        words = split_words(self.cleaned_data["words"])
        if not words:
            raise forms.ValidationError("Type at least one word.")
        return ", ".join(words)


@area("voice")
def voice(request):
    tab = "words" if request.GET.get("tab") == "words" else "products"
    q = request.GET.get("q", "").strip()[:80]
    if tab == "words":
        qs = VoiceWord.objects.all()
        if request.GET.get("group") in dict(GROUPS):
            qs = qs.filter(group=request.GET["group"])
        if q:
            qs = qs.filter(Q(key__icontains=q) | Q(words__icontains=q))
    else:
        qs = VoiceProduct.objects.all()
        if request.GET.get("category"):
            qs = qs.filter(category=request.GET["category"])
        if q:
            qs = qs.filter(Q(en__icontains=q) | Q(sw__icontains=q) | Q(say__icontains=q))
    categories = VoiceProduct.objects.order_by("category").values_list("category", flat=True).distinct()
    return render(request, "manage/voice.html", {"page": paginate(request, qs, 30), "tab": tab, "q": q, "groups": GROUPS, "categories": categories,
                                                 "products": VoiceProduct.objects.count(), "words": VoiceWord.objects.count()})


@area("voice")
def voice_product(request, pk=None):
    item = get_object_or_404(VoiceProduct, pk=pk) if pk else None
    form = ProductForm(request.POST or None, instance=item, initial=None if item else {"active": True})
    if request.method == "POST" and form.is_valid():
        saved = form.save(commit=False)
        saved.updated_by = request.user
        saved.save()
        log(request, "changed" if item else "created", f"Voice product: {saved.en}", ", ".join(form.changed_data) or "Saved")
        messages.success(request, tr("Saved.", request.lang))
        return redirect("dashboard:voice")
    categories = VoiceProduct.objects.order_by("category").values_list("category", flat=True).distinct()
    return render(request, "manage/voice_form.html", {"form": form, "item": item, "kind": "product", "categories": categories})


@area("voice")
def voice_word(request, pk=None):
    item = get_object_or_404(VoiceWord, pk=pk) if pk else None
    form = WordForm(request.POST or None, instance=item, initial=None if item else {"group": request.GET.get("group", "action")})
    if request.method == "POST" and form.is_valid():
        saved = form.save(commit=False)
        saved.updated_by = request.user
        saved.save()
        log(request, "changed" if item else "created", f"Voice words: {saved}", ", ".join(form.changed_data) or "Saved")
        messages.success(request, tr("Saved.", request.lang))
        return redirect(reverse("dashboard:voice") + "?tab=words")
    return render(request, "manage/voice_form.html", {"form": form, "item": item, "kind": "word"})


@require_POST
@super_only
def voice_delete(request, kind, pk):
    model = VoiceProduct if kind == "product" else VoiceWord
    item = get_object_or_404(model, pk=pk)
    log(request, "deleted", f"Voice {'product' if kind == 'product' else 'words'}: {item}", "Removed")
    item.delete()
    messages.success(request, tr("Removed.", request.lang))
    return redirect(reverse("dashboard:voice") + ("" if kind == "product" else "?tab=words"))
