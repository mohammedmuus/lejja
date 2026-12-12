import 'dart:math' as math;
import 'dart:ui';

import 'package:material_ui/material_ui.dart';

import 'theme.dart';

/// The soft blue and pink glows behind every screen. They stay still, so the
/// frosted panels above them never redraw while scrolling.
class GlassBackdrop extends StatelessWidget {
  const GlassBackdrop({super.key});

  @override
  Widget build(BuildContext context) {
    final p = Pal.of(context);
    return RepaintBoundary(
      child: LayoutBuilder(builder: (context, box) {
        final w = box.maxWidth, h = box.maxHeight;
        final big = math.max(w, h) * .95;
        return Stack(fit: StackFit.expand, children: [
          ColoredBox(color: p.bg),
          _Glow(color: p.glows[0], size: big, left: w - big * .6, top: -big * .45),
          _Glow(color: p.glows[1], size: big * .8, left: -big * .45, top: h * .38),
          _Glow(color: p.glows[2], size: big * .85, left: w * .2, top: h - big * .35),
        ]);
      }),
    );
  }
}

class _Glow extends StatelessWidget {
  const _Glow({required this.color, required this.size, required this.left, required this.top});

  final Color color;
  final double size, left, top;

  @override
  Widget build(BuildContext context) => Positioned(
        left: left,
        top: top,
        width: size,
        height: size,
        child: DecoratedBox(
          decoration: BoxDecoration(
            shape: BoxShape.circle,
            gradient: RadialGradient(colors: [color, color.withValues(alpha: 0)]),
          ),
        ),
      );
}

/// A frosted panel with a light edge. With [blur] it blurs what is behind
/// it; long lists leave it off so scrolling stays smooth.
class Glass extends StatelessWidget {
  const Glass({super.key, required this.child, this.radius = 22, this.padding = const EdgeInsets.all(16), this.blur = false, this.dark = false, this.onTap});

  final Widget child;
  final double radius;
  final EdgeInsetsGeometry padding;
  final bool blur;

  /// The navy (or white at night) panel used for the main figure.
  final bool dark;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    final p = Pal.of(context);
    final shape = BorderRadius.circular(radius);
    Widget panel = DecoratedBox(
      decoration: BoxDecoration(
        borderRadius: shape,
        color: dark ? p.pill : (blur ? p.glass : p.glassHi),
        border: Border.all(color: dark ? Colors.transparent : (p.dark ? const Color(0x1FFFFFFF) : const Color(0x99FFFFFF))),
        boxShadow: [BoxShadow(color: p.dark ? const Color(0x66000000) : const Color(0x260B1630), blurRadius: 30, offset: const Offset(0, 16), spreadRadius: -18)],
      ),
      child: Padding(padding: padding, child: child),
    );
    if (onTap != null) {
      panel = Material(type: MaterialType.transparency, child: InkWell(borderRadius: shape, onTap: onTap, child: panel));
    }
    if (!blur) return panel;
    return ClipRRect(borderRadius: shape, child: BackdropFilter(filter: ImageFilter.blur(sigmaX: 24, sigmaY: 24), child: panel));
  }
}
