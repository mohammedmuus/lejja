import 'dart:async';

import 'package:material_ui/material_ui.dart';

import '../../core/api.dart';
import '../../core/format.dart';
import '../../core/i18n.dart';
import '../../core/session.dart';
import '../../core/widgets.dart';
import 'quotations_screen.dart';
import 'receipt_sheet.dart';

/// Every receipt and every invoice, found at any time by number, item, customer or phone.
class PapersScreen extends StatefulWidget {
  const PapersScreen({super.key});

  @override
  State<PapersScreen> createState() => _PapersScreenState();
}

class _PapersScreenState extends State<PapersScreen> {
  String _tab = '';

  @override
  Widget build(BuildContext context) {
    final books = SessionScope.of(context).books!;
    final text = Theme.of(context).textTheme;
    final receipts = books.may('sell');
    final invoices = books.may('invoices');
    final tab = _tab.isNotEmpty ? _tab : (receipts ? 'receipts' : 'invoices');
    return ScrollPage(children: [
      Text(t('Receipts and invoices'), style: text.headlineMedium),
      Text(t('Find any receipt or invoice, print it or download the PDF.'), style: text.bodySmall),
      const SizedBox(height: 12),
      if (receipts && invoices) ...[
        Align(
          alignment: Alignment.centerLeft,
          child: Seg<String>(items: {'receipts': t('Receipts'), 'invoices': t('Invoices')}, value: tab, onChanged: (v) => setState(() => _tab = v)),
        ),
        const SizedBox(height: 12),
      ],
      if (tab == 'receipts') const _Receipts() else const QuotationsBody(),
    ]);
  }
}

class _Receipts extends StatefulWidget {
  const _Receipts();

  @override
  State<_Receipts> createState() => _ReceiptsState();
}

class _ReceiptsState extends State<_Receipts> {
  final _find = TextEditingController();
  String _method = '';
  int _page = 1;
  int _pages = 1;
  bool _busy = true;
  bool _offline = false;
  List<Map<String, dynamic>> _rows = [];
  Timer? _wait;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) => _load());
  }

  @override
  void dispose() {
    _wait?.cancel();
    _find.dispose();
    super.dispose();
  }

  Future<void> _load() async {
    final books = SessionScope.read(context).books!;
    setState(() => _busy = true);
    try {
      final res = await books.api.get('/sales/', query: {
        'page': '$_page',
        if (_find.text.trim().isNotEmpty) 'q': _find.text.trim(),
        if (_method.isNotEmpty) 'method': _method,
      });
      if (!mounted) return;
      setState(() {
        _rows = ((res['sales'] as List?) ?? const []).cast<Map<String, dynamic>>();
        _pages = toInt(res['pages']).clamp(1, 1 << 20);
        _offline = false;
        _busy = false;
      });
    } on ApiError catch (e) {
      if (!mounted) return;
      // Without internet, the sales kept on this phone are searched instead.
      final q = _find.text.trim().toLowerCase();
      final local = books.sales.where((s) {
        if (_method.isNotEmpty && s['method'] != _method) return false;
        final words = '${s['number'] ?? ''} ${(s['lines'] as List? ?? const []).map((l) => '${(l as Map)['name']}').join(' ')} ${books.customer('${s['customer']}')?['name'] ?? ''}';
        return q.isEmpty || words.toLowerCase().contains(q);
      }).toList();
      setState(() {
        _offline = e.offline;
        _pages = (local.length / 20).ceil().clamp(1, 1 << 20);
        _page = _page.clamp(1, _pages);
        _rows = local.skip((_page - 1) * 20).take(20).toList();
        _busy = false;
      });
      if (!e.offline && mounted) say(context, e.message, error: true);
    }
  }

  void _search() {
    _wait?.cancel();
    _wait = Timer(const Duration(milliseconds: 400), () {
      _page = 1;
      _load();
    });
  }

  @override
  Widget build(BuildContext context) {
    final books = SessionScope.of(context).books!;
    final text = Theme.of(context).textTheme;
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      TextField(
        controller: _find,
        onChanged: (_) => _search(),
        decoration: InputDecoration(hintText: t('Search by number, item or customer'), prefixIcon: const Icon(Icons.search_rounded, size: 20)),
      ),
      const SizedBox(height: 10),
      Wrap(spacing: 6, runSpacing: 6, children: [
        for (final m in {'': t('All'), 'cash': t('Cash'), 'mpesa': 'M-Pesa', 'bank': t('Bank'), 'credit': t('Credit')}.entries)
          Chip2(m.value, on: _method == m.key, onTap: () {
            setState(() => _method = m.key);
            _page = 1;
            _load();
          }),
      ]),
      if (_offline) Padding(padding: const EdgeInsets.only(top: 8), child: Text(t('No internet. Showing the sales kept on this phone.'), style: text.bodySmall)),
      const SizedBox(height: 10),
      if (_busy && _rows.isEmpty)
        const Padding(padding: EdgeInsets.symmetric(vertical: 30), child: Center(child: CircularProgressIndicator(strokeWidth: 2)))
      else if (_rows.isEmpty)
        Empty(t('No receipts for this choice.'))
      else
        AnimatedOpacity(
          opacity: _busy ? .45 : 1,
          duration: const Duration(milliseconds: 150),
          child: Column(children: [
            for (final s in _rows)
              Line(
                strike: s['voided'] == true,
                lead: Avatar('${s['number'] ?? '-'}'),
                title: '${s['customer_name'] ?? books.customer('${s['customer']}')?['name'] ?? ''}'.isEmpty
                    ? (s['lines'] as List? ?? const []).map((l) => '${(l as Map)['name']}').take(3).join(', ')
                    : '${s['customer_name'] ?? books.customer('${s['customer']}')?['name']}',
                subtitle: '${dayShort(parseTime(s['at']) ?? DateTime.now())} ${timeOf(parseTime(s['at']) ?? DateTime.now())}',
                trailing: Text('TSh ${money(s['total'])}', style: const TextStyle(fontWeight: FontWeight.w700)),
                onTap: () => showReceipt(context, s),
              ),
          ]),
        ),
      PageArrows(page: _page - 1, pages: _pages, onChanged: (v) {
        _page = v + 1;
        _load();
      }),
    ]);
  }
}
