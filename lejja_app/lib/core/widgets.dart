import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import 'glass.dart';
import 'i18n.dart';
import 'layout.dart';
import 'theme.dart';

/// The Lejja mark: an L in a rounded square with a small red banknote.
class LejjaLogo extends StatelessWidget {
  const LejjaLogo({super.key, this.size = 34, this.inverse = false});

  final double size;
  final bool inverse;

  @override
  Widget build(BuildContext context) {
    final p = Pal.of(context);
    final box = inverse ? p.pillFg : p.strong;
    final mark = inverse ? p.pill : p.pillFg;
    return SizedBox(width: size, height: size, child: CustomPaint(painter: _LogoPainter(box, mark)));
  }
}

class _LogoPainter extends CustomPainter {
  _LogoPainter(this.box, this.mark);

  final Color box, mark;

  @override
  void paint(Canvas canvas, Size size) {
    final k = size.width / 24;
    canvas.drawRRect(RRect.fromRectAndRadius(Offset.zero & size, Radius.circular(7 * k)), Paint()..color = box);
    final stroke = Paint()
      ..color = mark
      ..style = PaintingStyle.stroke
      ..strokeCap = StrokeCap.round
      ..strokeJoin = StrokeJoin.round
      ..strokeWidth = 2.3 * k;
    canvas.drawPath(Path()
      ..moveTo(8 * k, 6.2 * k)
      ..lineTo(8 * k, 16.8 * k)
      ..lineTo(16.6 * k, 16.8 * k), stroke);
    final faint = Paint()
      ..color = mark.withValues(alpha: .5)
      ..style = PaintingStyle.stroke
      ..strokeCap = StrokeCap.round
      ..strokeWidth = 1.6 * k;
    canvas.drawLine(Offset(11.6 * k, 10.4 * k), Offset(15.8 * k, 10.4 * k), faint);
    canvas.drawLine(Offset(11.6 * k, 13.6 * k), Offset(14.8 * k, 13.6 * k), faint);
    canvas.save();
    canvas.translate(17.4 * k, 6.6 * k);
    canvas.rotate(-14 * 3.14159265 / 180);
    canvas.drawRRect(RRect.fromRectAndRadius(Rect.fromCenter(center: Offset.zero, width: 4.8 * k, height: 3 * k), Radius.circular(.7 * k)),
        Paint()..color = Brand.red);
    canvas.restore();
  }

  @override
  bool shouldRepaint(_LogoPainter old) => old.box != box || old.mark != mark;
}

/// The page frame: glows behind, a safe area and a scrolling column that
/// keeps clear of the bottom bar.
class ScrollPage extends StatelessWidget {
  const ScrollPage({super.key, required this.children, this.onRefresh, this.bottom = 120, this.controller});

  final List<Widget> children;
  final Future<void> Function()? onRefresh;
  final double bottom;
  final ScrollController? controller;

  @override
  Widget build(BuildContext context) {
    final list = ListView(
      controller: controller,
      physics: const AlwaysScrollableScrollPhysics(parent: BouncingScrollPhysics()),
      keyboardDismissBehavior: ScrollViewKeyboardDismissBehavior.onDrag,
      padding: Layout.page(context, top: 8, bottom: bottom, max: 980),
      children: children,
    );
    return onRefresh == null ? list : RefreshIndicator(onRefresh: onRefresh!, child: list);
  }
}

/// A page opened on top of the shell, with a back button.
class SubPage extends StatelessWidget {
  const SubPage({super.key, required this.title, required this.children, this.subtitle, this.actions = const [], this.onRefresh});

  final String title;
  final String? subtitle;
  final List<Widget> children;
  final List<Widget> actions;
  final Future<void> Function()? onRefresh;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: Colors.transparent,
      body: Stack(children: [
        const Positioned.fill(child: GlassBackdrop()),
        SafeArea(
          bottom: false,
          child: ScrollPage(onRefresh: onRefresh, bottom: 40, children: [
            Row(children: [
              IconBox(icon: Icons.arrow_back_ios_new_rounded, label: t('Back'), onTap: () => Navigator.of(context).maybePop()),
              const SizedBox(width: 10),
              Expanded(child: Text(title, style: Theme.of(context).textTheme.headlineSmall, maxLines: 2, overflow: TextOverflow.ellipsis)),
              ...actions,
            ]),
            if (subtitle != null) Padding(padding: const EdgeInsets.only(top: 6), child: Text(subtitle!, style: Theme.of(context).textTheme.bodySmall)),
            const SizedBox(height: 14),
            ...children,
          ]),
        ),
      ]),
    );
  }
}

/// A small square button with an icon.
class IconBox extends StatelessWidget {
  const IconBox({super.key, required this.icon, required this.label, required this.onTap, this.size = 38});

  final IconData icon;
  final String label;
  final VoidCallback onTap;
  final double size;

  @override
  Widget build(BuildContext context) {
    final p = Pal.of(context);
    return Semantics(
      button: true,
      label: label,
      child: Tooltip(
        message: label,
        child: Material(
          color: p.soft,
          borderRadius: BorderRadius.circular(12),
          child: InkWell(
            borderRadius: BorderRadius.circular(12),
            onTap: onTap,
            child: SizedBox(width: size, height: size, child: Icon(icon, size: 18, color: p.strong)),
          ),
        ),
      ),
    );
  }
}

/// The main action. [busy] shows a small spinner and stops a second tap.
class MainButton extends StatelessWidget {
  const MainButton({super.key, required this.label, this.onTap, this.icon, this.busy = false, this.red = false, this.expand = true});

  final String label;
  final VoidCallback? onTap;
  final IconData? icon;
  final bool busy;
  final bool red;
  final bool expand;

  @override
  Widget build(BuildContext context) {
    final p = Pal.of(context);
    final bg = red ? Brand.red : p.pill;
    final fg = red ? Colors.white : p.pillFg;
    final enabled = onTap != null && !busy;
    final button = AnimatedOpacity(
      duration: const Duration(milliseconds: 300),
      opacity: enabled ? 1 : .55,
      child: Material(
        color: bg,
        borderRadius: BorderRadius.circular(14),
        elevation: 0,
        child: InkWell(
          borderRadius: BorderRadius.circular(14),
          onTap: enabled
              ? () {
                  HapticFeedback.selectionClick();
                  onTap!();
                }
              : null,
          child: Padding(
            padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 14),
            child: Row(mainAxisSize: expand ? MainAxisSize.max : MainAxisSize.min, mainAxisAlignment: MainAxisAlignment.center, children: [
              if (busy)
                SizedBox(width: 16, height: 16, child: CircularProgressIndicator(strokeWidth: 2, color: fg))
              else if (icon != null)
                Icon(icon, size: 18, color: fg),
              if (busy || icon != null) const SizedBox(width: 8),
              Flexible(child: Text(label, overflow: TextOverflow.ellipsis, style: TextStyle(fontFamily: 'Jakarta', fontWeight: FontWeight.w700, fontSize: 14.5, color: fg))),
            ]),
          ),
        ),
      ),
    );
    return button;
  }
}

/// A quiet button on a soft background.
class SoftButton extends StatelessWidget {
  const SoftButton({super.key, required this.label, required this.onTap, this.icon});

  final String label;
  final VoidCallback? onTap;
  final IconData? icon;

  @override
  Widget build(BuildContext context) {
    final p = Pal.of(context);
    return Material(
      color: p.soft,
      borderRadius: BorderRadius.circular(12),
      child: InkWell(
        borderRadius: BorderRadius.circular(12),
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
          child: Row(mainAxisSize: MainAxisSize.min, children: [
            if (icon != null) ...[Icon(icon, size: 16, color: p.strong), const SizedBox(width: 6)],
            Text(label, style: TextStyle(fontFamily: 'Jakarta', fontWeight: FontWeight.w600, fontSize: 13, color: p.strong)),
          ]),
        ),
      ),
    );
  }
}

/// Two to five choices in one row. Wraps on narrow screens instead of scrolling sideways.
class Seg<T> extends StatelessWidget {
  const Seg({super.key, required this.items, required this.value, required this.onChanged});

  final Map<T, String> items;
  final T value;
  final ValueChanged<T> onChanged;

  @override
  Widget build(BuildContext context) {
    final p = Pal.of(context);
    return Container(
      padding: const EdgeInsets.all(3),
      decoration: BoxDecoration(color: p.soft, borderRadius: BorderRadius.circular(12)),
      child: Wrap(spacing: 2, runSpacing: 2, children: [
        for (final entry in items.entries)
          GestureDetector(
            onTap: () => onChanged(entry.key),
            child: AnimatedContainer(
              duration: const Duration(milliseconds: 380),
              curve: Curves.easeOutCubic,
              padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 7),
              decoration: BoxDecoration(color: entry.key == value ? p.pill : Colors.transparent, borderRadius: BorderRadius.circular(9)),
              child: Text(entry.value,
                  style: TextStyle(fontFamily: 'Jakarta', fontSize: 12.5, fontWeight: FontWeight.w600, color: entry.key == value ? p.pillFg : p.muted)),
            ),
          ),
      ]),
    );
  }
}

/// A small rounded label.
class Chip2 extends StatelessWidget {
  const Chip2(this.text, {super.key, this.tone = Tone.plain, this.onTap, this.on = false});

  final String text;
  final Tone tone;
  final VoidCallback? onTap;
  final bool on;

  @override
  Widget build(BuildContext context) {
    final p = Pal.of(context);
    final (Color bg, Color fg) = switch (on ? Tone.dark : tone) {
      Tone.red => (p.redText.withValues(alpha: .12), p.redText),
      Tone.green => (p.green.withValues(alpha: .13), p.green),
      Tone.amber => (p.amber.withValues(alpha: .14), p.amber),
      Tone.dark => (p.pill, p.pillFg),
      Tone.plain => (p.soft, p.strong),
    };
    return GestureDetector(
      onTap: onTap,
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
        decoration: BoxDecoration(color: bg, borderRadius: BorderRadius.circular(99)),
        child: Text(text, style: TextStyle(fontFamily: 'Jakarta', fontSize: 12, fontWeight: FontWeight.w600, color: fg)),
      ),
    );
  }
}

enum Tone { plain, red, green, amber, dark }

/// A figure card: label, big number and a small line under it.
class Stat extends StatelessWidget {
  const Stat({super.key, required this.label, required this.value, this.note = '', this.dark = false, this.valueColor, this.onTap});

  final String label;
  final String value;
  final String note;
  final bool dark;
  final Color? valueColor;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    final p = Pal.of(context);
    final fg = dark ? p.pillFg : p.strong;
    final sub = dark ? p.pillFg.withValues(alpha: .72) : p.muted;
    return Glass(
      dark: dark,
      radius: 18,
      onTap: onTap,
      padding: const EdgeInsets.fromLTRB(14, 12, 14, 12),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Text(label, maxLines: 1, overflow: TextOverflow.ellipsis, style: TextStyle(fontFamily: 'Jakarta', fontSize: 12, fontWeight: FontWeight.w600, color: sub)),
        const SizedBox(height: 2),
        FittedBox(
          fit: BoxFit.scaleDown,
          alignment: Alignment.centerLeft,
          child: Text(value, style: TextStyle(fontFamily: 'Jakarta', fontSize: 20, fontWeight: FontWeight.w800, letterSpacing: -.4, color: valueColor ?? fg)),
        ),
        if (note.isNotEmpty) Text(note, maxLines: 1, overflow: TextOverflow.ellipsis, style: TextStyle(fontFamily: 'Jakarta', fontSize: 11.5, color: sub)),
      ]),
    );
  }
}

/// Two figure cards side by side, then the next two below.
class StatGrid extends StatelessWidget {
  const StatGrid({super.key, required this.children});

  final List<Widget> children;

  @override
  Widget build(BuildContext context) {
    final wide = MediaQuery.sizeOf(context).width >= 700;
    final per = wide ? 4 : 2;
    final rows = <Widget>[];
    for (var i = 0; i < children.length; i += per) {
      final slice = children.sublist(i, (i + per).clamp(0, children.length));
      rows.add(Padding(
        padding: const EdgeInsets.only(bottom: 10),
        child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
          for (var j = 0; j < per; j++) ...[
            if (j > 0) const SizedBox(width: 10),
            Expanded(child: j < slice.length ? slice[j] : const SizedBox.shrink()),
          ],
        ]),
      ));
    }
    return Column(children: rows);
  }
}

/// A titled glass section.
class Section extends StatelessWidget {
  const Section({super.key, required this.title, required this.child, this.action});

  final String title;
  final Widget child;
  final Widget? action;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: Glass(
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          Row(children: [Expanded(child: Text(title, style: Theme.of(context).textTheme.titleLarge)), ?action]),
          const SizedBox(height: 10),
          child,
        ]),
      ),
    );
  }
}

/// A row in a list: a leading box, title, subtitle and a trailing value.
class Line extends StatelessWidget {
  const Line({super.key, required this.title, this.subtitle, this.trailing, this.lead, this.onTap, this.strike = false});

  final String title;
  final String? subtitle;
  final Widget? trailing;
  final Widget? lead;
  final VoidCallback? onTap;
  final bool strike;

  @override
  Widget build(BuildContext context) {
    final p = Pal.of(context);
    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(12),
      child: Container(
        padding: const EdgeInsets.symmetric(vertical: 10, horizontal: 2),
        decoration: BoxDecoration(border: Border(bottom: BorderSide(color: p.line))),
        child: Row(children: [
          if (lead != null) ...[lead!, const SizedBox(width: 12)],
          Expanded(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(title,
                  style: TextStyle(fontFamily: 'Jakarta', fontWeight: FontWeight.w600, fontSize: 14, color: strike ? p.muted : p.strong,
                      decoration: strike ? TextDecoration.lineThrough : null)),
              if (subtitle != null && subtitle!.isNotEmpty) Text(subtitle!, style: Theme.of(context).textTheme.bodySmall),
            ]),
          ),
          if (trailing != null) ...[const SizedBox(width: 10), trailing!],
        ]),
      ),
    );
  }
}

class Avatar extends StatelessWidget {
  const Avatar(this.text, {super.key, this.icon});

  final String text;
  final IconData? icon;

  @override
  Widget build(BuildContext context) {
    final p = Pal.of(context);
    return Container(
      width: 38,
      height: 38,
      alignment: Alignment.center,
      decoration: BoxDecoration(color: p.soft, borderRadius: BorderRadius.circular(12)),
      child: icon != null
          ? Icon(icon, size: 18, color: p.strong)
          : Text(text, style: TextStyle(fontFamily: 'Jakarta', fontWeight: FontWeight.w700, fontSize: 13, color: p.strong)),
    );
  }
}

String initials(String name) {
  final parts = name.trim().split(RegExp(r'\s+')).where((s) => s.isNotEmpty).take(2);
  final out = parts.map((s) => s[0]).join().toUpperCase();
  return out.isEmpty ? 'L' : out;
}

/// A labelled text box.
class Field extends StatelessWidget {
  const Field({super.key, required this.label, required this.controller, this.hint, this.number = false, this.decimal = false,
      this.error, this.maxLines = 1, this.phone = false, this.contact = false, this.autofocus = false, this.onChanged, this.readOnly = false,
      this.password = false, this.newPassword = false});

  final String label;
  final TextEditingController controller;
  final String? hint;
  final bool number;
  final bool decimal;
  final bool phone;

  /// A phone number or an email: the full keyboard with @ and digits.
  final bool contact;
  final String? error;
  final int maxLines;
  final bool autofocus;
  final bool readOnly;
  final ValueChanged<String>? onChanged;

  /// A hidden password; newPassword tells the phone's password manager to suggest a new one.
  final bool password;
  final bool newPassword;

  @override
  Widget build(BuildContext context) {
    if (password) {
      return Padding(
        padding: const EdgeInsets.only(bottom: 12),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text(label, style: Theme.of(context).textTheme.labelMedium),
          const SizedBox(height: 6),
          _PasswordInput(controller: controller, error: error, fresh: newPassword, autofocus: autofocus),
        ]),
      );
    }
    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Text(label, style: Theme.of(context).textTheme.labelMedium),
        const SizedBox(height: 6),
        TextField(
          controller: controller,
          autofocus: autofocus,
          readOnly: readOnly,
          maxLines: maxLines,
          onChanged: onChanged,
          autocorrect: !contact,
          enableSuggestions: !contact,
          autofillHints: contact ? const [AutofillHints.username] : null,
          keyboardType: contact
              ? TextInputType.emailAddress
              : phone
              ? TextInputType.phone
              : number || decimal
                  ? TextInputType.numberWithOptions(decimal: decimal)
                  : (maxLines > 1 ? TextInputType.multiline : TextInputType.text),
          inputFormatters: number && !decimal ? [FilteringTextInputFormatter.allow(RegExp(r'[0-9,\-]'))] : null,
          decoration: InputDecoration(hintText: hint, errorText: error),
        ),
      ]),
    );
  }
}

class _PasswordInput extends StatefulWidget {
  const _PasswordInput({required this.controller, this.error, this.fresh = false, this.autofocus = false});

  final TextEditingController controller;
  final String? error;
  final bool fresh;
  final bool autofocus;

  @override
  State<_PasswordInput> createState() => _PasswordInputState();
}

class _PasswordInputState extends State<_PasswordInput> {
  bool _shown = false;

  @override
  Widget build(BuildContext context) {
    return TextField(
      controller: widget.controller,
      autofocus: widget.autofocus,
      obscureText: !_shown,
      autocorrect: false,
      enableSuggestions: false,
      keyboardType: TextInputType.visiblePassword,
      autofillHints: [widget.fresh ? AutofillHints.newPassword : AutofillHints.password],
      decoration: InputDecoration(
        errorText: widget.error,
        suffixIcon: IconButton(
          icon: Icon(_shown ? Icons.visibility_off_outlined : Icons.visibility_outlined, size: 19),
          tooltip: _shown ? t('Hide') : t('Show'),
          onPressed: () => setState(() => _shown = !_shown),
        ),
      ),
    );
  }
}

/// A switch with a title and a line of help.
class Toggle extends StatelessWidget {
  const Toggle({super.key, required this.title, required this.value, required this.onChanged, this.help});

  final String title;
  final String? help;
  final bool value;
  final ValueChanged<bool>? onChanged;

  @override
  Widget build(BuildContext context) {
    final p = Pal.of(context);
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 4),
      child: Row(children: [
        Expanded(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(title, style: TextStyle(fontFamily: 'Jakarta', fontWeight: FontWeight.w600, fontSize: 14, color: p.strong)),
            if (help != null) Text(help!, style: Theme.of(context).textTheme.bodySmall),
          ]),
        ),
        Switch.adaptive(value: value, onChanged: onChanged, activeTrackColor: p.pill),
      ]),
    );
  }
}

class Empty extends StatelessWidget {
  const Empty(this.text, {super.key});

  final String text;

  @override
  Widget build(BuildContext context) =>
      Padding(padding: const EdgeInsets.symmetric(vertical: 22), child: Center(child: Text(text, textAlign: TextAlign.center, style: Theme.of(context).textTheme.bodySmall)));
}

/// A short message at the bottom of the screen.
void say(BuildContext context, String message, {bool error = false}) {
  final messenger = ScaffoldMessenger.maybeOf(context);
  if (messenger == null) return;
  messenger.hideCurrentSnackBar();
  messenger.showSnackBar(SnackBar(
    margin: const EdgeInsets.fromLTRB(14, 0, 14, 96),
    content: Row(children: [
      Icon(error ? Icons.error_outline_rounded : Icons.check_circle_rounded, size: 18, color: error ? const Color(0xFFFF8A9B) : const Color(0xFF6FE0A6)),
      const SizedBox(width: 10),
      Expanded(child: Text(message)),
    ]),
  ));
}

/// Asks the owner for the reason before a void. Returns the reason, or null.
Future<String?> askReason(BuildContext context, String what) async {
  final controller = TextEditingController();
  final reason = await showDialog<String>(
    context: context,
    builder: (context) => AlertDialog(
      title: Text(t('Void this record')),
      content: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.start, children: [
        Text('$what. ${t('It stays in the books as voided, with your reason. Only the owner can do this.')}', style: Theme.of(context).textTheme.bodySmall),
        const SizedBox(height: 12),
        Field(label: t('Reason'), controller: controller, autofocus: true),
      ]),
      actions: [
        TextButton(onPressed: () => Navigator.pop(context), child: Text(t('Cancel'))),
        TextButton(
          onPressed: () => Navigator.pop(context, controller.text.trim()),
          child: Text(t('Void'), style: const TextStyle(color: Brand.red, fontWeight: FontWeight.w700)),
        ),
      ],
    ),
  );
  if (reason == null || reason.length < 3) return null;
  return reason;
}

/// EN and SW, and light or dark, in one small group.
class PrefToggles extends StatelessWidget {
  const PrefToggles({super.key, required this.onLang, required this.onTheme});

  final ValueChanged<String> onLang;
  final VoidCallback onTheme;

  @override
  Widget build(BuildContext context) {
    final p = Pal.of(context);
    return Row(mainAxisSize: MainAxisSize.min, children: [
      Seg<String>(items: const {'en': 'EN', 'sw': 'SW'}, value: Prefs.lang.value, onChanged: onLang),
      const SizedBox(width: 6),
      IconBox(icon: p.dark ? Icons.light_mode_outlined : Icons.dark_mode_outlined, label: p.dark ? t('Light') : t('Dark'), onTap: onTheme, size: 34),
    ]);
  }
}


/// A small line of how a figure grew through the day, with a soft fill under it.
class Spark extends StatelessWidget {
  const Spark({super.key, required this.values, this.labels = const [], this.height = 56});

  final List<num> values;
  final List<String> labels;
  final double height;

  @override
  Widget build(BuildContext context) {
    final p = Pal.of(context);
    final picks = labels.isEmpty ? <int>[] : {0, labels.length ~/ 2, labels.length - 1}.toList();
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, mainAxisSize: MainAxisSize.min, children: [
      SizedBox(height: height, child: CustomPaint(painter: _SparkPainter(values, p.strong, p.soft))),
      if (picks.isNotEmpty) ...[
        const SizedBox(height: 4),
        Row(children: [
          for (var i = 0; i < picks.length; i++) ...[
            if (i > 0) const Spacer(),
            Text(labels[picks[i]], style: TextStyle(fontSize: 10, color: p.muted)),
          ],
        ]),
      ],
    ]);
  }
}

class _SparkPainter extends CustomPainter {
  _SparkPainter(this.values, this.line, this.fill);

  final List<num> values;
  final Color line;
  final Color fill;

  @override
  void paint(Canvas canvas, Size size) {
    final v = values.length < 2 ? [0, ...values.isEmpty ? [0] : values] : values;
    final top = v.fold<num>(1, (a, b) => b > a ? b : a);
    Offset at(int i) => Offset(size.width * i / (v.length - 1), 3 + (size.height - 6) * (1 - v[i] / top));
    final path = Path()..moveTo(at(0).dx, at(0).dy);
    for (var i = 1; i < v.length; i++) {
      path.lineTo(at(i).dx, at(i).dy);
    }
    final area = Path.from(path)
      ..lineTo(size.width, size.height)
      ..lineTo(0, size.height)
      ..close();
    canvas.drawPath(area, Paint()..color = fill);
    canvas.drawPath(path, Paint()
      ..color = line
      ..style = PaintingStyle.stroke
      ..strokeWidth = 2
      ..strokeJoin = StrokeJoin.round);
    canvas.drawCircle(at(v.length - 1), 3, Paint()..color = line);
  }

  @override
  bool shouldRepaint(covariant _SparkPainter old) => old.values != values || old.line != line;
}

/// Arrows under a list that is shown a few items at a time.
class PageArrows extends StatelessWidget {
  const PageArrows({super.key, required this.page, required this.pages, required this.onChanged});

  final int page;
  final int pages;
  final ValueChanged<int> onChanged;

  @override
  Widget build(BuildContext context) {
    if (pages < 2) return const SizedBox.shrink();
    return Padding(
      padding: const EdgeInsets.only(top: 8),
      child: Row(mainAxisAlignment: MainAxisAlignment.center, children: [
        IconButton(
          tooltip: t('Back'),
          visualDensity: VisualDensity.compact,
          onPressed: page > 0 ? () => onChanged(page - 1) : null,
          icon: const Icon(Icons.chevron_left_rounded, size: 22),
        ),
        Text('${page + 1} / $pages', style: Theme.of(context).textTheme.bodySmall),
        IconButton(
          tooltip: t('Next'),
          visualDensity: VisualDensity.compact,
          onPressed: page < pages - 1 ? () => onChanged(page + 1) : null,
          icon: const Icon(Icons.chevron_right_rounded, size: 22),
        ),
      ]),
    );
  }
}

/// A short list with its own search box and filter chips, shown [size] at a time so it never grows down the screen.
class PagedList<T> extends StatefulWidget {
  const PagedList({
    super.key,
    required this.items,
    required this.itemBuilder,
    required this.textOf,
    this.size = 4,
    this.tags = const {},
    this.tagOf,
    this.hint,
    this.empty,
  });

  final List<T> items;
  final Widget Function(T item) itemBuilder;
  final String Function(T item) textOf;
  final int size;
  final Map<String, String> tags;
  final String Function(T item)? tagOf;
  final String? hint;
  final String? empty;

  @override
  State<PagedList<T>> createState() => _PagedListState<T>();
}

class _PagedListState<T> extends State<PagedList<T>> {
  final _find = TextEditingController();
  String _tag = '';
  int _page = 0;

  @override
  void dispose() {
    _find.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final q = _find.text.trim().toLowerCase();
    final hits = widget.items.where((i) {
      if (_tag.isNotEmpty && widget.tagOf != null && widget.tagOf!(i) != _tag) return false;
      return q.isEmpty || widget.textOf(i).toLowerCase().contains(q);
    }).toList();
    final pages = (hits.length / widget.size).ceil().clamp(1, 1 << 20);
    final page = _page.clamp(0, pages - 1);
    final shown = hits.skip(page * widget.size).take(widget.size);
    final tools = widget.items.length > widget.size || q.isNotEmpty || _tag.isNotEmpty;
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, mainAxisSize: MainAxisSize.min, children: [
      if (tools) ...[
        TextField(
          controller: _find,
          onChanged: (_) => setState(() => _page = 0),
          decoration: InputDecoration(
            isDense: true,
            hintText: widget.hint ?? t('Search'),
            prefixIcon: const Icon(Icons.search_rounded, size: 18),
          ),
        ),
        if (widget.tags.isNotEmpty) ...[
          const SizedBox(height: 8),
          Wrap(spacing: 6, runSpacing: 6, children: [
            Chip2(t('All'), on: _tag.isEmpty, onTap: () => setState(() {
              _tag = '';
              _page = 0;
            })),
            for (final e in widget.tags.entries)
              Chip2(e.value, on: _tag == e.key, onTap: () => setState(() {
                _tag = e.key;
                _page = 0;
              })),
          ]),
        ],
        const SizedBox(height: 6),
      ],
      if (hits.isEmpty)
        Empty(widget.items.isEmpty ? (widget.empty ?? t('Nothing here yet.')) : t('Nothing matches the search.'))
      else
        for (final i in shown) widget.itemBuilder(i),
      PageArrows(page: page, pages: pages, onChanged: (v) => setState(() => _page = v)),
    ]);
  }
}
