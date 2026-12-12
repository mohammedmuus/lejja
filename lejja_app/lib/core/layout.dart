import 'dart:math' as math;

import 'package:material_ui/material_ui.dart';

/// Screen sizes, so every screen fits small phones, foldables and tablets.
class Layout {
  Layout._();

  static const double readable = 720;

  /// Side padding that keeps content in a readable column on wide screens.
  static EdgeInsets page(BuildContext context, {double top = 16, double bottom = 24, double max = readable}) {
    final width = MediaQuery.sizeOf(context).width;
    final base = width < 360 ? 12.0 : 16.0;
    final side = math.max(base, (width - max) / 2);
    return EdgeInsets.fromLTRB(side, top, side, bottom);
  }

  /// Text size follows the phone setting within limits, tighter on tiny screens.
  static TextScaler clampText(BuildContext context) {
    final media = MediaQuery.of(context);
    final tight = media.size.width < 360 || media.size.height < 420;
    return media.textScaler.clamp(minScaleFactor: .85, maxScaleFactor: tight ? 1.1 : 1.3);
  }

  /// Columns of product tiles for the width.
  static int tiles(BuildContext context) {
    final width = MediaQuery.sizeOf(context).width;
    if (width < 360) return 2;
    if (width < 600) return 2;
    if (width < 900) return 3;
    return 4;
  }
}
