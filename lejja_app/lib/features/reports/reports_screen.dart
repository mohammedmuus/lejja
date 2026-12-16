import 'package:material_ui/material_ui.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../core/api.dart';
import '../../core/format.dart';
import '../../core/i18n.dart';
import '../../core/session.dart';
import '../../core/theme.dart';
import '../../core/widgets.dart';
import '../close/close_screen.dart';

class ReportsScreen extends StatefulWidget {
  const ReportsScreen({super.key});

  @override
  State<ReportsScreen> createState() => _ReportsScreenState();
}

class _ReportsScreenState extends State<ReportsScreen> {
  // Same rules as the server: the whole shop looks back up to 12 months, retail and wholesale up to a month.
  static const _spans = {
    'all': ['week', 'month', '3m', '6m', 'year'],
    'retail': ['day', 'week', 'month'],
    'wholesale': ['day', 'week', 'month'],
  };
  static const _labels = {'day': 'Day', 'week': 'Week', 'month': 'Month', '3m': '3 months', '6m': '6 months', 'year': '12 months'};
  String _span = 'month';
  String _channel = 'all';
  Map<String, dynamic>? _data;
  String? _error;
  bool _loading = false;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) => _load());
  }

  (DateTime, DateTime) _range() {
    final now = DateTime.now();
    final today = DateTime(now.year, now.month, now.day);
    final start = switch (_span) {
      'day' => today,
      'month' => DateTime(now.year, now.month, 1),
      '3m' => today.subtract(const Duration(days: 90)),
      '6m' => today.subtract(const Duration(days: 182)),
      'year' => today.subtract(const Duration(days: 365)),
      _ => today.subtract(const Duration(days: 6)),
    };
    return (start, today);
  }

  Future<void> _load() async {
    final books = SessionScope.read(context).books!;
    final (start, end) = _range();
    setState(() => _loading = true);
    try {
      final data = await books.api.get('/reports/summary/', query: {'from': isoDay(start), 'to': isoDay(end), 'channel': _channel});
      setState(() {
        _data = data;
        _error = null;
      });
    } on ApiError catch (e) {
      setState(() => _error = e.offline ? t('Reports need internet. Today on this phone is shown below.') : e.message);
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _download(String kind, String format) async {
    final books = SessionScope.read(context).books!;
    final (start, end) = _range();
    try {
      final res = await books.api.post('/reports/ticket/', body: {'kind': kind, 'format': format, 'from': isoDay(start), 'to': isoDay(end)});
      await launchUrl(Uri.parse('${res['url']}'), mode: LaunchMode.externalApplication);
    } on ApiError catch (e) {
      if (mounted) say(context, e.message, error: true);
    }
  }

  @override
  Widget build(BuildContext context) {
    final books = SessionScope.of(context).books!;
    final p = Pal.of(context);
    final s = (_data?['summary'] as Map<String, dynamic>?) ?? const {};
    final top = (_data?['top'] as List? ?? const []).whereType<Map<String, dynamic>>().toList();
    final owing = (_data?['owing'] as List? ?? const []).whereType<Map<String, dynamic>>().toList();
    final points = (_data?['points'] as List? ?? const []).map((e) => '$e').toList();
    final trend = (_data?['trend'] as List? ?? const []).whereType<Map<String, dynamic>>().toList();
    final stock = (_data?['stock'] as List? ?? const []).whereType<Map<String, dynamic>>().toList();
    final cmp = (_data?['compare'] as Map?)?.cast<String, dynamic>() ?? const {};
    final local = books.dayFigures(DateTime.now());
    final all = _channel == 'all';
    final (start, end) = _range();
    return ScrollPage(
      onRefresh: _load,
      children: [
        Row(children: [
          Expanded(child: Text(t('Reports'), style: Theme.of(context).textTheme.headlineMedium)),
          SoftButton(label: t('Close the day'), icon: Icons.point_of_sale_outlined, onTap: () => Navigator.of(context).push(MaterialPageRoute(builder: (_) => const CloseScreen(page: true)))),
        ]),
        Text('${dayShort(start)} ${t('to')} ${dayShort(end)}', style: Theme.of(context).textTheme.bodySmall),
        const SizedBox(height: 10),
        Seg<String>(
          items: {for (final k in _spans[_channel]!) k: t(_labels[k]!)},
          value: _span,
          onChanged: (v) {
            setState(() => _span = v);
            _load();
          },
        ),
        const SizedBox(height: 8),
        Seg<String>(
          items: {'all': t('All'), 'retail': t('Retail'), 'wholesale': t('Wholesale')},
          value: _channel,
          onChanged: (v) {
            setState(() {
              _channel = v;
              if (!_spans[v]!.contains(_span)) _span = v == 'all' ? 'month' : 'week';
            });
            _load();
          },
        ),
        const SizedBox(height: 12),
        if (_loading && _data == null) const Center(child: Padding(padding: EdgeInsets.all(20), child: CircularProgressIndicator(strokeWidth: 2))),
        if (_error != null) ...[
          Empty(_error!),
          StatGrid(children: [
            Stat(label: t('Sales today'), value: 'TSh ${money(local['net'])}', dark: true),
            Stat(label: t('Profit'), value: money(local['profit'])),
          ]),
        ],
        if (_data != null) ...[
          StatGrid(children: [
            Stat(label: all ? t('Net profit') : t('Gross profit'), value: 'TSh ${money(all ? s['net_profit'] : s['gross_profit'])}', dark: true,
                note: '${t('Margin')} ${(toNum(s['margin']) * 100).toStringAsFixed(1)}%'),
            Stat(label: t('Net sales'), value: money(s['net']), note: '${s['count']} ${t('sales')}'),
            Stat(label: t('Expenses'), value: money(s['expenses'])),
            Stat(label: t('Debts paid back'), value: money(s['collected'])),
          ]),
          if (points.isNotEmpty)
            Section(
              title: t('Key points'),
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                for (var i = 0; i < points.length; i++)
                  Padding(
                    padding: const EdgeInsets.only(bottom: 8),
                    child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                      SizedBox(width: 20, child: Text('${i + 1}.', style: TextStyle(fontWeight: FontWeight.w700, color: p.strong))),
                      Expanded(child: Text(points[i], style: TextStyle(fontSize: 13, height: 1.4, color: p.strong))),
                    ]),
                  ),
              ]),
            ),
          if (trend.length > 1)
            Section(
              title: t('Last six months'),
              child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                Spark(values: [for (final x in trend) toNum(x['net'])], labels: [for (final x in trend) '${x['label']}'], height: 70),
                const SizedBox(height: 8),
                Row(children: [
                  for (final key in const ['net', 'net_profit'])
                    if (cmp[key] is Map)
                      Expanded(
                        child: Text(
                          '${key == 'net' ? t('Net sales') : t('Net profit')}: ${(cmp[key] as Map)['pct'] == null ? '-' : '${toNum((cmp[key] as Map)['pct']) > 0 ? '+' : ''}${(cmp[key] as Map)['pct']}%'}',
                          style: TextStyle(fontSize: 12, color: toNum((cmp[key] as Map)['diff']) < 0 ? p.redText : p.muted),
                        ),
                      ),
                ]),
              ]),
            ),
          if (stock.isNotEmpty)
            Section(
              title: t('Stock position'),
              child: Column(children: [
                for (final r in stock.take(8))
                  Line(
                    title: '${r['name']}',
                    subtitle: '${r['stock']}, ${t('Days left')}: ${r['days_left'] ?? '-'}',
                    trailing: Text(t('${r['action']}'),
                        style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: r['action'] == 'Reorder now' ? p.redText : p.muted)),
                  ),
              ]),
            ),
          Section(
            title: t('Profit and loss'),
            child: Column(children: [
              Line(title: t('Sales'), trailing: Text(money(s['gross']))),
              Line(title: t('Discounts'), trailing: Text(toInt(s['discount']) > 0 ? '-${money(s['discount'])}' : '0')),
              Line(title: t('Net sales'), trailing: Text(money(s['net']), style: const TextStyle(fontWeight: FontWeight.w700))),
              Line(title: t('Cost of goods sold'), trailing: Text('-${money(s['cost'])}')),
              Line(title: t('Gross profit'), trailing: Text(money(s['gross_profit']), style: const TextStyle(fontWeight: FontWeight.w700))),
              if (all) ...[
                for (final e in (s['expense_categories'] as List? ?? const []).whereType<Map<String, dynamic>>())
                  Line(title: t('${e['category__name']}'), trailing: Text('-${money(e['s'])}', style: TextStyle(color: p.muted))),
                Line(title: t('Net profit'), trailing: Text(money(s['net_profit']), style: TextStyle(fontWeight: FontWeight.w800, color: p.strong))),
              ],
            ]),
          ),
          Section(
            title: t('How customers paid'),
            child: Column(children: [
              Line(title: t('Cash'), trailing: Text(money(s['cash']))),
              Line(title: 'M-Pesa', trailing: Text(money(s['mpesa']))),
              Line(title: t('Bank'), trailing: Text(money(s['bank']))),
              Line(title: t('On credit'), trailing: Text(money(s['credit']))),
            ]),
          ),
          if (top.isNotEmpty)
            Section(
              title: t('Best selling products'),
              child: Column(children: [
                for (final x in top)
                  Line(title: '${x['name']}', subtitle: '${qty(toNum(x['qty']))} ${x['unit']}', trailing: Text(money(x['amount']), style: const TextStyle(fontWeight: FontWeight.w700))),
              ]),
            ),
          if (owing.isNotEmpty)
            Section(
              title: t('Customers who owe'),
              child: Column(children: [
                for (final c in owing.take(8))
                  Line(title: '${c['name']}', subtitle: '${c['days']} ${t('days')}', trailing: Chip2(money(c['owed']), tone: c['overdue'] == true ? Tone.red : Tone.amber)),
              ]),
            ),
          Section(
            title: t('Download reports'),
            child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
              Text(t('Branded PDF to print or share, or Excel with filters and totals.'), style: Theme.of(context).textTheme.bodySmall),
              const SizedBox(height: 10),
              for (final kind in const ['summary', 'retail', 'wholesale', 'combined'])
                Line(
                  title: t(const {'summary': 'Summary', 'retail': 'Retail', 'wholesale': 'Wholesale', 'combined': 'Combined'}[kind]!),
                  trailing: Row(mainAxisSize: MainAxisSize.min, children: [
                    SoftButton(label: 'PDF', onTap: () => _download(kind, 'pdf')),
                    const SizedBox(width: 6),
                    SoftButton(label: 'Excel', onTap: () => _download(kind, 'xlsx')),
                  ]),
                ),
            ]),
          ),
        ],
      ],
    );
  }
}
