import 'package:cupertino_ui/cupertino_ui.dart' show CupertinoPageTransitionsBuilder;
import 'package:material_ui/material_ui.dart';

/// Lejja's colours: navy and red on a warm off-white, or deep navy at night.
class Brand {
  Brand._();

  static const navy = Color(0xFF0B1630);
  static const navy2 = Color(0xFF12224A);
  static const red = Color(0xFFC8102E);
  static const redSoft = Color(0xFFE0304A);
  static const paper = Color(0xFFF4F2EE);
  static const night = Color(0xFF060B18);
  static const green = Color(0xFF16794A);
  static const amber = Color(0xFF9A5B00);
}

/// The colours a screen draws with, for light or dark.
class Pal {
  const Pal._({
    required this.dark,
    required this.bg,
    required this.ink,
    required this.muted,
    required this.strong,
    required this.pill,
    required this.pillFg,
    required this.soft,
    required this.line,
    required this.glass,
    required this.glassHi,
    required this.input,
    required this.redText,
    required this.green,
    required this.amber,
    required this.glows,
  });

  final bool dark;
  final Color bg, ink, muted, strong, pill, pillFg, soft, line, glass, glassHi, input, redText, green, amber;
  final List<Color> glows;

  static const light = Pal._(
    dark: false,
    bg: Brand.paper,
    ink: Color(0xFF141A26),
    muted: Color(0xFF646B7A),
    strong: Brand.navy,
    pill: Brand.navy,
    pillFg: Colors.white,
    soft: Color(0x0F0B1630),
    line: Color(0x140B1630),
    glass: Color(0xA6FFFFFF),
    glassHi: Color(0xE0FFFFFF),
    input: Color(0xC0FFFFFF),
    redText: Color(0xFFA50D25),
    green: Brand.green,
    amber: Brand.amber,
    glows: [Color(0x998EA4D6), Color(0x80F2A7B5), Color(0xA6AFC0E8)],
  );

  static const night = Pal._(
    dark: true,
    bg: Brand.night,
    ink: Color(0xFFF4F6FB),
    muted: Color(0x9EFFFFFF),
    strong: Colors.white,
    pill: Colors.white,
    pillFg: Brand.navy,
    soft: Color(0x14FFFFFF),
    line: Color(0x17FFFFFF),
    glass: Color(0x1AFFFFFF),
    glassHi: Color(0x2BFFFFFF),
    input: Color(0x14FFFFFF),
    redText: Color(0xFFFF7A8C),
    green: Color(0xFF5FD39A),
    amber: Color(0xFFF2B45A),
    glows: [Color(0x8C2B4C9B), Color(0x6B9E1230), Color(0x733A4597)],
  );

  static Pal of(BuildContext context) => Theme.of(context).brightness == Brightness.dark ? night : light;
}

class AppTheme {
  AppTheme._();

  static ThemeData light() => _build(Pal.light, Brightness.light);

  static ThemeData dark() => _build(Pal.night, Brightness.dark);

  static ThemeData _build(Pal p, Brightness brightness) {
    final scheme = ColorScheme.fromSeed(
      seedColor: Brand.navy,
      brightness: brightness,
      primary: p.pill,
      onPrimary: p.pillFg,
      secondary: Brand.red,
      surface: p.bg,
      onSurface: p.ink,
      error: p.redText,
    );
    final border = OutlineInputBorder(borderRadius: BorderRadius.circular(12), borderSide: BorderSide(color: p.line));
    TextStyle s(double size, FontWeight w, Color c, {double height = 1.4, double spacing = 0}) =>
        TextStyle(fontFamily: 'Jakarta', fontSize: size, fontWeight: w, color: c, height: height, letterSpacing: spacing);
    return ThemeData(
      useMaterial3: true,
      brightness: brightness,
      colorScheme: scheme,
      scaffoldBackgroundColor: p.bg,
      fontFamily: 'Jakarta',
      visualDensity: VisualDensity.compact,
      textTheme: TextTheme(
        headlineMedium: s(22, FontWeight.w800, p.strong, height: 1.2, spacing: -.5),
        headlineSmall: s(19, FontWeight.w800, p.strong, height: 1.2, spacing: -.3),
        titleLarge: s(18, FontWeight.w700, p.strong, spacing: -.3),
        titleMedium: s(15, FontWeight.w700, p.strong),
        titleSmall: s(13.5, FontWeight.w600, p.strong),
        bodyLarge: s(15, FontWeight.w400, p.ink),
        bodyMedium: s(14, FontWeight.w400, p.ink),
        bodySmall: s(12, FontWeight.w400, p.muted),
        labelLarge: s(14, FontWeight.w600, p.strong),
        labelMedium: s(12.5, FontWeight.w600, p.muted),
      ),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: p.input,
        isDense: true,
        contentPadding: const EdgeInsets.symmetric(horizontal: 14, vertical: 13),
        border: border,
        enabledBorder: border,
        focusedBorder: border.copyWith(borderSide: BorderSide(color: p.strong, width: 1.6)),
        errorBorder: border.copyWith(borderSide: BorderSide(color: p.redText)),
        labelStyle: s(13, FontWeight.w600, p.muted),
        hintStyle: s(14, FontWeight.w400, p.muted),
      ),
      snackBarTheme: SnackBarThemeData(
        behavior: SnackBarBehavior.floating,
        backgroundColor: p.dark ? const Color(0xF0162038) : const Color(0xF20B1630),
        contentTextStyle: s(13.5, FontWeight.w600, Colors.white),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
      ),
      dialogTheme: DialogThemeData(
        backgroundColor: p.dark ? const Color(0xFF111A33) : Colors.white,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(22)),
      ),
      bottomSheetTheme: BottomSheetThemeData(
        backgroundColor: p.dark ? const Color(0xFF0E1630) : const Color(0xFFF8F7F4),
        shape: const RoundedRectangleBorder(borderRadius: BorderRadius.vertical(top: Radius.circular(26))),
        showDragHandle: true,
        // On tablets and wide phones the sheet stays a readable width instead of stretching edge to edge.
        constraints: const BoxConstraints(maxWidth: 640),
      ),
      pageTransitionsTheme: const PageTransitionsTheme(builders: {
        TargetPlatform.android: CupertinoPageTransitionsBuilder(),
        TargetPlatform.iOS: CupertinoPageTransitionsBuilder(),
      }),
    );
  }
}
