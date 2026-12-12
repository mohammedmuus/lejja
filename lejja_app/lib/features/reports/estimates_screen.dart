import 'dart:math' as math;

import 'package:material_ui/material_ui.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../core/api.dart';
import '../../core/format.dart';
import '../../core/i18n.dart';
import '../../core/session.dart';
import '../../core/theme.dart';
import '../../core/widgets.dart';

/// Estimates: next month's estimate, trends as line charts and short advice, worked out on the server
/// from the shop's own records when the owner asks. Needs internet.
class EstimatesScreen extends StatefulWidget {
  const EstimatesScreen({super.key});

  @override
  State<EstimatesScreen> createState() => _EstimatesScreenState();
}

class _EstimatesScreenState extends State<EstimatesScreen> {
  static const _labels = {3: '3 months', 6: '6 months', 12: '12 months'};
  int _months = 6;
  Map<String, dynamic>? _data;
  String? _error;
  bool _busy = false;

  Future<void> _run() async {
    final books = SessionScope.read(context).books!;
    setState(() => _busy = true);
    try {
      final data = await books.api.get('/reports/estimates/', query: {'months': '$_months'});
      setState(() {
        _data = data;
        _error = null;
      });
    } on ApiError catch (e) {
      setState(() => _error = e.offline ? t('Estimates need internet.') : e.message);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _download(String format) async {
    final books = SessionScope.read(context).books!;
    try {
      final res = await books.api.post('/reports/ticket/', body: {'kind': 'estimates', 'format': format, 'months': _months});
      await launchUrl(Uri.parse('${res['url']}'), mode: LaunchMode.externalApplication);
    } on ApiError catch (e) {
      if (mounted) say(context, e.message, error: true);
    }
  }

  List<num> _list(Object? v) => (v as List? ?? const []).map((x) => toNum(x)).toList();

  @override
  Widget build(BuildContext context) {
    final p = Pal.of(context);
    final text = Theme.of(context).textTheme;
    final e = _data;
    return ScrollPage(
      onRefresh: e == null ? null : _run,
      children: [
        Text(t('Estimates'), style: text.headlineMedium),
        Text(t('What your own records say about next month, and what to do about it.'), style: text.bodySmall),
        const SizedBox(height: 12),
        Seg<int>(
          items: {for (final m in _labels.keys) m: t(_labels[m]!)},
          value: _months,
          onChanged: (v) => setState(() => _months = v),
        ),
        const SizedBox(height: 10),
        MainButton(label: e == null ? t('Make estimates') : t('Work out again'), icon: Icons.trending_up_rounded, busy: _busy, onTap: _busy ? null : _run),
        const SizedBox(height: 12),
        if (_busy) const _Working(),
        if (_error != null && !_busy) Empty(_error!),
        if (e == null && _error == null && !_busy)
          Section(
            title: t('How it works'),
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              for (final (i, line) in [
                t('Choose how far back to look: 3, 6 or 12 months.'),
                t('Lejja reads your sales, expenses, stock and debts for that time.'),
                t("You get next month's estimate, the trends in line charts and short advice on what to stock and what to change."),
              ].indexed)
                Padding(padding: const EdgeInsets.only(bottom: 6), child: Text('${i + 1}. $line', style: text.bodyMedium)),
              Text(t('Estimates follow your past records. They are a guide, not a promise.'), style: text.bodySmall),
            ]),
          ),
        if (e != null && !_busy) ..._results(context, p, e),
      ],
    );
  }

  List<Widget> _results(BuildContext context, Pal p, Map<String, dynamic> e) {
    final text = Theme.of(context).textTheme;
    final enough = e['enough'] == true;
    final next = (e['next'] as Map<String, dynamic>?) ?? const {};
    final totals = (e['totals'] as Map<String, dynamic>?) ?? const {};
    final series = (e['series'] as Map<String, dynamic>?) ?? const {};
    final ahead = (e['ahead'] as Map<String, dynamic>?) ?? const {};
    final labels = (e['labels'] as List? ?? const []).map((x) => '$x').toList();
    final future = (e['future'] as List? ?? const []).map((x) => '$x').toList();
    final change = (toNum(e['change']) * 100).round();
    final advice = (e['advice'] as List? ?? const []).whereType<Map<String, dynamic>>().toList();
    final products = (e['products'] as List? ?? const []).whereType<Map<String, dynamic>>().toList();
    final lines = (e['lines'] as List? ?? const []).whereType<Map<String, dynamic>>().toList();
    final blue = const Color(0xFF4F6BD8);
    final productColours = [p.strong, Brand.red, p.green, p.amber];
    return [
      StatGrid(children: [
        Stat(
          label: t('Profit next month, estimated'),
          value: enough ? 'TSh ${money(next['net_profit'])}' : '...',
          dark: true,
          note: enough ? '${money(next['low'])} - ${money(next['high'])}' : t('Not enough history yet'),
        ),
        Stat(label: t('Sales next month, estimated'), value: enough ? money(next['net']) : '...', note: '${t('Expenses')} ${money(next['expenses'])}'),
        Stat(
          label: t('Sales trend'),
          value: '${change > 0 ? '+' : ''}$change%',
          note: t('a month'),
          valueColor: change > 0 ? p.green : (change < 0 ? p.redText : null),
        ),
        Stat(label: t('Profit in this period'), value: money(totals['net_profit']), note: '${t('Margin')} ${(toNum(totals['margin']) * 100).round()}%'),
      ]),
      Section(
        title: t('What to do next month'),
        child: Column(children: [
          if (advice.isEmpty) Text(t('Nothing stands out. Keep doing what you are doing.'), style: text.bodyMedium),
          for (final (i, a) in advice.indexed)
            Padding(
              padding: const EdgeInsets.only(bottom: 10),
              child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Container(
                  width: 24,
                  height: 24,
                  alignment: Alignment.center,
                  decoration: BoxDecoration(color: _tone(a['kind'], p), shape: BoxShape.circle),
                  child: Text('${i + 1}', style: const TextStyle(fontFamily: 'Jakarta', fontSize: 12, fontWeight: FontWeight.w800, color: Colors.white)),
                ),
                const SizedBox(width: 12),
                Expanded(child: Text('${a['text']}', style: text.bodyMedium?.copyWith(height: 1.45))),
              ]),
            ),
        ]),
      ),
      Section(
        title: t('Sales and profit'),
        child: _Chart(labels: labels, future: future, lines: [
          _Series(t('Net sales'), p.strong, _list(series['net']), _list(ahead['net'])),
          _Series(t('Gross profit'), p.green, _list(series['gross_profit']), _list(ahead['gross_profit'])),
          _Series(t('Net profit'), blue, _list(series['net_profit']), _list(ahead['net_profit'])),
        ]),
      ),
      Section(
        title: t('Profit and expenses'),
        child: _Chart(labels: labels, future: future, lines: [
          _Series(t('Gross profit'), p.green, _list(series['gross_profit']), _list(ahead['gross_profit'])),
          _Series(t('Expenses'), Brand.red, _list(series['expenses']), _list(ahead['expenses'])),
        ]),
      ),
      if (lines.isNotEmpty)
        Section(
          title: t('Profit from your best products'),
          child: _Chart(labels: labels, future: const [], lines: [
            for (final (i, l) in lines.indexed) _Series('${l['name']}', productColours[i % 4], _list(l['values']), const []),
          ]),
        ),
      if (products.isNotEmpty)
        Section(
          title: t('Products that make you money'),
          child: Column(children: [
            for (final x in products.take(10))
              Line(
                title: '${x['name']}',
                subtitle: '${t('Profit')} ${money(x['profit'])}  |  ${t('Margin')} ${(toNum(x['margin']) * 100).round()}%',
                trailing: _lasts(x, p),
              ),
          ]),
        ),
      Section(
        title: t('Download this analysis'),
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          Text(t('The same estimates, charts and advice, as a branded PDF or an Excel workbook.'), style: text.bodySmall),
          const SizedBox(height: 10),
          Row(children: [
            Expanded(child: SoftButton(label: 'Excel', icon: Icons.download_rounded, onTap: () => _download('xlsx'))),
            const SizedBox(width: 10),
            Expanded(child: SoftButton(label: 'PDF', icon: Icons.download_rounded, onTap: () => _download('pdf'))),
          ]),
        ]),
      ),
      Text(t('Estimates follow your past records. They are a guide, not a promise.'), style: text.bodySmall),
    ];
  }

  Widget _lasts(Map<String, dynamic> x, Pal p) {
    final cover = x['cover'];
    if (cover == null) return Text(t('Not selling'), style: TextStyle(color: p.muted, fontSize: 12));
    final days = toInt(cover);
    if (days <= 0) return Chip2(t('Run out'), tone: Tone.red);
    if (days < 14) return Chip2('$days ${t('days')}', tone: Tone.amber);
    return Text('$days ${t('days')}', style: TextStyle(color: p.muted, fontSize: 12));
  }

  Color _tone(Object? kind, Pal p) => switch ('$kind') {
        'down' || 'loss' || 'restock' => Brand.red,
        'up' || 'rising' || 'top' => p.green,
        _ => p.dark ? const Color(0xFF3A4566) : Brand.navy,
      };
}

class _Series {
  const _Series(this.name, this.colour, this.values, this.ahead);
  final String name;
  final Color colour;
  final List<num> values;
  final List<num> ahead;
}

/// A line chart with a legend. Values ahead are drawn dashed on a shaded part.
class _Chart extends StatelessWidget {
  const _Chart({required this.labels, required this.future, required this.lines});

  final List<String> labels;
  final List<String> future;
  final List<_Series> lines;

  @override
  Widget build(BuildContext context) {
    final p = Pal.of(context);
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      Wrap(spacing: 12, runSpacing: 4, children: [
        for (final l in lines)
          Row(mainAxisSize: MainAxisSize.min, children: [
            Container(width: 14, height: 3, decoration: BoxDecoration(color: l.colour, borderRadius: BorderRadius.circular(2))),
            const SizedBox(width: 5),
            Text(l.name, style: TextStyle(fontFamily: 'Jakarta', fontSize: 11.5, color: p.muted)),
          ]),
        if (future.isNotEmpty)
          Row(mainAxisSize: MainAxisSize.min, children: [
            Text('- - ', style: TextStyle(fontSize: 11.5, color: p.muted)),
            Text(t('Estimate'), style: TextStyle(fontFamily: 'Jakarta', fontSize: 11.5, color: p.muted)),
          ]),
      ]),
      const SizedBox(height: 8),
      AspectRatio(
        aspectRatio: 1.7,
        child: CustomPaint(painter: _ChartPainter(labels, future, lines, p)),
      ),
    ]);
  }
}

class _ChartPainter extends CustomPainter {
  _ChartPainter(this.labels, this.future, this.lines, this.p);

  final List<String> labels;
  final List<String> future;
  final List<_Series> lines;
  final Pal p;

  static const _left = 40.0, _bottom = 20.0, _top = 6.0, _right = 6.0;

  static String short(num v) {
    final a = v.abs();
    final sign = v < 0 ? '-' : '';
    if (a >= 1000000) return '$sign${(a / 1000000).toStringAsFixed(1).replaceAll(RegExp(r'\.0$'), '')}M';
    if (a >= 1000) return '$sign${(a / 1000).round()}K';
    return '$sign${a.round()}';
  }

  static double nice(double v) {
    if (v <= 0) return 1;
    final mag = math.pow(10, (math.log(v) / math.ln10).floor()).toDouble();
    for (final m in const [1, 2, 2.5, 5, 10]) {
      if (m * mag >= v) return m * mag;
    }
    return 10 * mag;
  }

  @override
  void paint(Canvas canvas, Size size) {
    final points = labels.length + future.length;
    if (points < 2) return;
    final every = <num>[0, for (final l in lines) ...l.values, for (final l in lines) ...l.ahead];
    final top = every.reduce(math.max).toDouble(), bottom = every.reduce(math.min).toDouble();
    final step = nice((top - bottom) / 4 == 0 ? 1 : (top - bottom) / 4);
    final low = bottom < 0 ? -(((-bottom) / step).ceil() * step) : 0.0;
    var high = low + step * 4;
    while (high < top) {
      high += step;
    }
    final w = size.width - _left - _right, h = size.height - _top - _bottom;
    double x(num i) => _left + w * i / (points - 1);
    double y(num v) => _top + h * (high - v) / (high - low);
    final grid = Paint()
      ..color = p.line
      ..strokeWidth = 1;
    final labelStyle = TextStyle(fontFamily: 'Jakarta', fontSize: 9.5, color: p.muted);
    for (var v = low; v <= high + 1; v += step) {
      canvas.drawLine(Offset(_left, y(v)), Offset(size.width - _right, y(v)), grid);
      final tp = TextPainter(text: TextSpan(text: short(v), style: labelStyle), textDirection: TextDirection.ltr)..layout();
      tp.paint(canvas, Offset(_left - tp.width - 6, y(v) - tp.height / 2));
    }
    if (future.isNotEmpty) {
      final edge = x(labels.length - 1);
      canvas.drawRect(Rect.fromLTRB(edge, _top, size.width - _right, _top + h), Paint()..color = p.soft);
    }
    final names = [...labels, ...future];
    final gap = math.max(1, (points / 4).round());
    for (var i = 0; i < points; i++) {
      if (i % gap != 0 && i != points - 1) continue;
      if (i != points - 1 && points - 1 - i < gap / 2) continue;
      final tp = TextPainter(
        text: TextSpan(text: names[i], style: labelStyle.copyWith(fontStyle: i >= labels.length ? FontStyle.italic : FontStyle.normal)),
        textDirection: TextDirection.ltr,
      )..layout();
      final dx = i == 0 ? x(i) : (i == points - 1 ? x(i) - tp.width : x(i) - tp.width / 2);
      tp.paint(canvas, Offset(dx, size.height - tp.height));
    }
    for (final l in lines) {
      if (l.values.isEmpty) continue;
      final pen = Paint()
        ..color = l.colour
        ..strokeWidth = 2.2
        ..style = PaintingStyle.stroke
        ..strokeJoin = StrokeJoin.round
        ..strokeCap = StrokeCap.round;
      final path = Path()..moveTo(x(0), y(l.values[0]));
      for (var i = 1; i < l.values.length; i++) {
        path.lineTo(x(i), y(l.values[i]));
      }
      canvas.drawPath(path, pen);
      final n = l.values.length - 1;
      if (l.ahead.isNotEmpty) {
        final pts = [Offset(x(n), y(l.values.last)), for (var i = 0; i < l.ahead.length; i++) Offset(x(n + i + 1), y(l.ahead[i]))];
        for (var i = 0; i < pts.length - 1; i++) {
          _dash(canvas, pts[i], pts[i + 1], pen);
        }
      }
      canvas.drawCircle(Offset(x(n), y(l.values.last)), 3.4, Paint()..color = l.colour);
    }
  }

  void _dash(Canvas canvas, Offset a, Offset b, Paint pen) {
    final length = (b - a).distance;
    if (length == 0) return;
    final dir = (b - a) / length;
    for (var d = 0.0; d < length; d += 10) {
      canvas.drawLine(a + dir * d, a + dir * math.min(d + 5, length), pen);
    }
  }

  @override
  bool shouldRepaint(covariant _ChartPainter old) => old.lines != lines || old.p != p;
}

/// Shown while the server works the estimates out: a chart drawing itself and the step it is on.
class _Working extends StatefulWidget {
  const _Working();

  @override
  State<_Working> createState() => _WorkingState();
}

class _WorkingState extends State<_Working> with SingleTickerProviderStateMixin {
  late final AnimationController _run = AnimationController(vsync: this, duration: const Duration(milliseconds: 2400))..repeat();
  static const _steps = ['Reading your sales', 'Adding up expenses', 'Checking stock and debts', 'Drawing the trend', 'Writing the advice'];

  @override
  void dispose() {
    _run.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final p = Pal.of(context);
    return Section(
      title: t('Working out your estimates'),
      child: AnimatedBuilder(
        animation: _run,
        builder: (context, _) {
          final step = ((_run.lastElapsedDuration?.inMilliseconds ?? 0) ~/ 1100) % _steps.length;
          return Column(children: [
            AspectRatio(aspectRatio: 2.3, child: CustomPaint(painter: _WorkingPainter(_run.value, p))),
            const SizedBox(height: 10),
            AnimatedSwitcher(
              duration: const Duration(milliseconds: 350),
              child: Text(t(_steps[step]), key: ValueKey(step), style: Theme.of(context).textTheme.bodySmall),
            ),
          ]);
        },
      ),
    );
  }
}

class _WorkingPainter extends CustomPainter {
  _WorkingPainter(this.phase, this.p);

  final double phase;
  final Pal p;

  @override
  void paint(Canvas canvas, Size size) {
    final w = size.width, h = size.height;
    final grid = Paint()
      ..color = p.line
      ..strokeWidth = 1;
    for (final f in const [.2, .5, .8]) {
      canvas.drawLine(Offset(0, h * f), Offset(w, h * f), grid);
    }
    // Bars rising and falling one after another.
    for (var i = 0; i < 6; i++) {
      final wave = .35 + .65 * (0.5 + 0.5 * math.sin((phase * 2 * math.pi * 2) - i * .6));
      final barH = h * .55 * wave;
      final x = w * (.06 + i * .13);
      canvas.drawRRect(RRect.fromRectAndRadius(Rect.fromLTWH(x, h * .8 - barH, w * .06, barH), const Radius.circular(4)), Paint()..color = p.soft);
    }
    // The trend line draws itself, then the dashed estimate appears.
    final pts = [const Offset(.03, .68), const Offset(.16, .6), const Offset(.29, .64), const Offset(.42, .48), const Offset(.55, .42), const Offset(.68, .3)];
    final drawn = (phase / .55).clamp(0.0, 1.0);
    final pen = Paint()
      ..color = p.strong
      ..strokeWidth = 3
      ..style = PaintingStyle.stroke
      ..strokeCap = StrokeCap.round
      ..strokeJoin = StrokeJoin.round;
    final path = Path()..moveTo(pts[0].dx * w, pts[0].dy * h);
    for (var i = 1; i < pts.length; i++) {
      path.lineTo(pts[i].dx * w, pts[i].dy * h);
    }
    for (final metric in path.computeMetrics()) {
      canvas.drawPath(metric.extractPath(0, metric.length * drawn), pen);
    }
    if (phase > .6) {
      final fade = ((phase - .6) / .2).clamp(0.0, 1.0);
      final dash = Paint()
        ..color = p.strong.withValues(alpha: .8 * fade)
        ..strokeWidth = 3
        ..strokeCap = StrokeCap.round;
      final a = Offset(pts.last.dx * w, pts.last.dy * h), b = Offset(.97 * w, .16 * h);
      final dir = (b - a) / (b - a).distance;
      for (var d = 0.0; d < (b - a).distance; d += 12) {
        canvas.drawLine(a + dir * d, a + dir * math.min(d + 6, (b - a).distance), dash);
      }
    }
  }

  @override
  bool shouldRepaint(covariant _WorkingPainter old) => old.phase != phase || old.p != p;
}
