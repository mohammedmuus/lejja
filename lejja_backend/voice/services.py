from django.db.models import Max

from .models import VoiceProduct, VoiceWord

LISTS = {"grade_word", "clothing_grade"}


def version():
    """Changes whenever a word changes, so the app only downloads the list again when needed."""
    a = VoiceProduct.objects.aggregate(m=Max("updated_at"), n=Max("id"))
    b = VoiceWord.objects.aggregate(m=Max("updated_at"), n=Max("id"))
    stamps = [str(x) for x in (a["m"], a["n"], b["m"], b["n"], VoiceProduct.objects.count(), VoiceWord.objects.count())]
    return "-".join(stamps)


def as_data():
    """The same shape as lejja/voice_words.py, read from the database."""
    data = {"actions": {}, "channels": {}, "payments": {}, "units": {}, "numbers": {}, "fractions": {}, "expenses": {}, "grade_names": {},
            "grade_words": [], "clothing_grades": [], "joiners": ["na", "and"]}
    names = {"action": "actions", "channel": "channels", "payment": "payments", "unit": "units", "number": "numbers", "fraction": "fractions",
             "expense": "expenses", "grade_name": "grade_names"}
    for w in VoiceWord.objects.all():
        if w.group in LISTS:
            data["grade_words" if w.group == "grade_word" else "clothing_grades"].extend(w.word_list)
        else:
            data[names[w.group]][w.key] = w.word_list
    data["products"] = [{"category": p.category, "en": p.en, "sw": p.sw, "say": p.say_list, "units": p.unit_list, "graded": p.graded}
                        for p in VoiceProduct.objects.filter(active=True)]
    return data

