import 'package:material_ui/material_ui.dart';

import 'words.dart';

/// English or Kiswahili, and light or dark. Screens rebuild when either changes.
class Prefs {
  Prefs._();

  static final ValueNotifier<String> lang = ValueNotifier('sw');
  static final ValueNotifier<ThemeMode> theme = ValueNotifier(ThemeMode.light);

  static bool get sw => lang.value == 'sw';
}

/// The text in the chosen language. Text is written in English in the code.
String t(String english) {
  if (!Prefs.sw) return english;
  return sw[english] ?? english;
}

/// Day and month names inside a date, such as Friday, 11 December.
String tDate(String text) {
  if (!Prefs.sw) return text;
  return text.replaceAllMapped(RegExp(r'[A-Za-z]+'), (m) => swDates[m.group(0)!] ?? m.group(0)!);
}
