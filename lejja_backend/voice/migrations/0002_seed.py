from django.db import migrations


def fill(apps, schema_editor):
    from lejja import voice_words as source

    VoiceProduct = apps.get_model("voice", "VoiceProduct")
    VoiceWord = apps.get_model("voice", "VoiceWord")
    if not VoiceProduct.objects.exists():
        VoiceProduct.objects.bulk_create([VoiceProduct(category=c, en=en, sw=sw, say=", ".join(say), units=", ".join(units), graded=graded)
                                          for c, en, sw, say, units, graded in source.PRODUCTS])
    if not VoiceWord.objects.exists():
        rows = []
        for group, mapping in (("action", source.ACTIONS), ("channel", source.CHANNELS), ("payment", source.PAYMENTS), ("unit", source.UNITS),
                               ("number", source.NUMBERS), ("fraction", source.FRACTIONS), ("expense", source.EXPENSES),
                               ("grade_name", source.GRADE_NAMES)):
            rows += [VoiceWord(group=group, key=key, words=", ".join(words)) for key, words in mapping.items()]
        rows.append(VoiceWord(group="grade_word", key="All", words=", ".join(source.GRADE_WORDS)))
        rows.append(VoiceWord(group="clothing_grade", key="All", words=", ".join(source.CLOTHING_GRADES)))
        VoiceWord.objects.bulk_create(rows)


class Migration(migrations.Migration):
    dependencies = [("voice", "0001_initial")]
    operations = [migrations.RunPython(fill, migrations.RunPython.noop)]
