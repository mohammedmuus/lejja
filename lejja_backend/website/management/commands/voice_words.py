import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

from voice.services import as_data


class Command(BaseCommand):
    help = "Writes the voice words from management into the phone app's built-in copy (lib/core/voice_words.dart) and docs/voice-dictionary.md."

    def handle(self, *args, **options):
        data = as_data()
        root = Path(settings.BASE_DIR).parent
        dart = root / "lejja_app" / "lib" / "core" / "voice_words.dart"
        text = json.dumps(data, ensure_ascii=False, indent=1).replace("$", "\\$")
        dart.write_text(
            "/// Words Lejja listens for in a spoken sale, delivery or expense. Made from\n"
            "/// the Voice words page in management with `python manage.py voice_words`. The app uses\n"
            "/// this copy until it downloads the latest words from the server.\n"
            "/// Only the text from the phone's speech recognition is read; no recording is kept.\n\n"
            f"const Map<String, dynamic> voiceWords = {text};\n", encoding="utf-8")
        doc = root / "docs" / "voice-dictionary.md"
        doc.parent.mkdir(exist_ok=True)
        lines = ["# Lejja voice dictionary", "",
                 "Words Lejja matches in spoken text. Only the text from the phone's speech recognition is read; no voice recording is kept or sent.",
                 "Edit the words on the Voice words page in management. To refresh this file and the app's built-in copy, run `python manage.py voice_words`.", ""]
        def block(title, mapping):
            lines.extend([f"## {title}", "", "| Meaning | Words |", "|---|---|"])
            lines.extend(f"| {k} | {', '.join(v)} |" for k, v in mapping.items())
            lines.append("")
        block("Actions", data["actions"])
        block("Retail or wholesale", data["channels"])
        block("Payment", data["payments"])
        block("Units", data["units"])
        block("Numbers", data["numbers"])
        block("Fractions", data["fractions"])
        block("Expense categories", data["expenses"])
        lines.extend(["## Grades", "", f"Words before a grade: {', '.join(data['grade_words'])}. A number after them names a price grade, for example mchele wa 2800.", ""])
        block("Grade names", data["grade_names"])
        lines.extend([f"Clothing sizes and quality: {', '.join(data['clothing_grades'])}", ""])
        current = None
        for p in data["products"]:
            if p["category"] != current:
                current = p["category"]
                lines.extend(["", f"## {current}", "", "| English | Kiswahili | Also heard as | Units | Graded |", "|---|---|---|---|---|"])
            lines.append(f"| {p['en']} | {p['sw']} | {', '.join(p['say'])} | {', '.join(p['units'])} | {'Yes' if p['graded'] else ''} |")
        doc.write_text("\n".join(lines) + "\n", encoding="utf-8")
        self.stdout.write(f"{len(data['products'])} products written to {dart.name} and {doc.name}")
