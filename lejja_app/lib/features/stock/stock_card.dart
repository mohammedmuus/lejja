import 'package:material_ui/material_ui.dart';

import '../../core/api.dart';
import '../../core/books.dart';
import '../../core/format.dart';
import '../../core/glass.dart';
import '../../core/i18n.dart';
import '../../core/session.dart';
import '../../core/theme.dart';
import '../../core/widgets.dart';
import 'product_form.dart';

/// One product: its stock, its prices and every change with the balance after it.
class StockCard extends StatefulWidget {
  const StockCard({super.key, required this.productId});

  final String productId;

  @override
  State<StockCard> createState() => _StockCardState();
}

class _StockCardState extends State<StockCard> {
  List<Map<String, dynamic>> _moves = [];
  bool _more = false;
  int _page = 1;
  String? _error;
  Map<String, dynamic> _fig = const {};
  String _show = 'all';
  final _packs = TextEditingController();
  final _units = TextEditingController();
  final _reason = TextEditingController();
  final _sealed = TextEditingController();
  final _loose = TextEditingController();

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) => _load());
  }

  @override
  void dispose() {
    for (final x in [_packs, _units, _reason, _sealed, _loose]) {
      x.dispose();
    }
    super.dispose();
  }

  Future<void> _load({bool next = false}) async {
    final books = SessionScope.read(context).books!;
    try {
      final data = await books.api.get('/stock/${widget.productId}/', query: {'page': '${next ? _page + 1 : 1}', 'show': _show});
      final rows = (data['moves'] as List? ?? const []).whereType<Map<String, dynamic>>().toList();
      setState(() {
        _page = next ? _page + 1 : 1;
        _moves = next ? [..._moves, ...rows] : rows;
        _more = data['has_more'] == true;
        _fig = (data['figures'] as Map?)?.cast<String, dynamic>() ?? const {};
        _error = null;
      });
    } on ApiError catch (e) {
      if (mounted) setState(() => _error = e.offline ? t('The stock card needs internet. Stock here is from this phone.') : e.message);
    }
  }

  @override
  Widget build(BuildContext context) {
    final books = SessionScope.of(context).books!;
    final p = books.product(widget.productId);
    if (p == null) return SubPage(title: t('Stock card'), children: [Empty(t('No products here.'))]);
    final packed = p['kind'] == 'pack';
    final canAdjust = books.may('adjust') && !books.readOnly;
    return SubPage(
      title: '${p['name']}',
      subtitle: t('Every change, with who made it and the balance after it.'),
      onRefresh: _load,
      actions: [
        if (books.isOwner || books.may('prices'))
          SoftButton(label: t('Change'), onTap: () => Navigator.of(context).push(MaterialPageRoute(builder: (_) => ProductForm(product: p)))),
      ],
      children: [
        _Figures(product: p, fig: _fig),
        const SizedBox(height: 12),
        if (canAdjust) ...[
          Section(
            title: t('Change stock'),
            child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
              Text(t('For a broken bottle or a gift. Use minus to take away.'), style: Theme.of(context).textTheme.bodySmall),
              const SizedBox(height: 10),
              Row(children: [
                if (packed) ...[Expanded(child: Field(label: t('Packs'), controller: _packs, number: true, hint: '-1')), const SizedBox(width: 10)],
                Expanded(child: Field(label: t('Loose units'), controller: _units, decimal: true, hint: '-2')),
              ]),
              Field(label: t('Reason'), controller: _reason),
              MainButton(
                label: t('Save change'),
                onTap: () async {
                  if (_reason.text.trim().length < 3) {
                    say(context, t('Write the reason for the change.'), error: true);
                    return;
                  }
                  await books.record('adjust', {'product': p['id'], 'packs': toInt(_packs.text), 'units': '${toNum(_units.text)}', 'reason': _reason.text.trim()});
                  _packs.clear();
                  _units.clear();
                  _reason.clear();
                  if (context.mounted) say(context, t('Stock changed. The stock card shows it.'));
                  await _load();
                },
              ),
            ]),
          ),
          Section(
            title: t('Count the shelf'),
            child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
              Text(t('Type what you count. Lejja records the difference.'), style: Theme.of(context).textTheme.bodySmall),
              const SizedBox(height: 10),
              Row(children: [
                if (packed) ...[Expanded(child: Field(label: t('Sealed packs'), controller: _sealed, number: true, hint: '${p['sealed']}')), const SizedBox(width: 10)],
                Expanded(child: Field(label: t('Loose units'), controller: _loose, decimal: true, hint: qty(toNum(p['loose'])))),
              ]),
              MainButton(
                label: t('Save count'),
                onTap: () async {
                  await books.record('count', {'product': p['id'], 'sealed': toInt(_sealed.text), 'loose': '${toNum(_loose.text)}'});
                  _sealed.clear();
                  _loose.clear();
                  if (context.mounted) say(context, t('Count saved.'));
                  await _load();
                },
              ),
            ]),
          ),
        ],
        Section(
          title: t('Stock history'),
          child: _error != null
              ? Empty(_error!)
              : _moves.isEmpty
                  ? Empty(t('No changes yet.'))
                  : Column(children: [
                      Align(
                        alignment: Alignment.centerLeft,
                        child: Seg<String>(
                          items: {'all': t('All'), 'sales': t('Sales'), 'in': t('Stock in'), 'adjust': t('Adjustments')},
                          value: _show,
                          onChanged: (v) {
                            setState(() => _show = v);
                            _load();
                          },
                        ),
                      ),
                      const SizedBox(height: 6),
                      for (final m in _moves)
                        Line(
                          strike: m['voided'] == true,
                          title: '${m['change']}',
                          subtitle: '${dayShort(parseTime(m['at']) ?? DateTime.now())} ${timeOf(parseTime(m['at']) ?? DateTime.now())}, ${t(_kind('${m['kind']}'))}'
                              '${'${m['ref']}'.isEmpty ? '' : ', ${m['ref']}'}${'${m['reason']}'.isEmpty ? '' : ', ${t('${m['reason']}')}'}',
                          trailing: Text('${m['balance']}', style: const TextStyle(fontWeight: FontWeight.w600)),
                          onTap: books.isOwner && m['voided'] != true && (m['kind'] == 'adjust' || m['kind'] == 'count')
                              ? () async {
                                  final reason = await askReason(context, '${m['change']}');
                                  if (reason == null) return;
                                  try {
                                    await books.api.post('/stock/moves/${m['id']}/void/', body: {'reason': reason});
                                    await books.sync();
                                    await _load();
                                  } on ApiError catch (e) {
                                    if (context.mounted) say(context, e.message, error: true);
                                  }
                                }
                              : null,
                        ),
                      if (_more) TextButton(onPressed: () => _load(next: true), child: Text(t('Show more'))),
                    ]),
        ),
      ],
    );
  }

  static String _kind(String k) =>
      const {'in': 'Stock in', 'sale': 'Sold', 'return': 'Sale voided', 'open': 'Pack opened', 'adjust': 'Adjustment', 'count': 'Stock count', 'void': 'Void'}[k] ?? k;
}


/// In stock now, the open pack, what it is worth, how fast it sells and the alert level.
class _Figures extends StatelessWidget {
  const _Figures({required this.product, required this.fig});

  final Map<String, dynamic> product;
  final Map<String, dynamic> fig;

  @override
  Widget build(BuildContext context) {
    final p = Pal.of(context);
    final packed = product['kind'] == 'pack';
    final size = toNum(product['pack_size']) == 0 ? 1 : toNum(product['pack_size']);
    final loose = toNum(product['loose']);
    final days = fig['days_left'];
    Widget cell(String label, String value, {bool red = false}) => Expanded(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(label, maxLines: 1, overflow: TextOverflow.ellipsis, style: TextStyle(fontSize: 11, color: p.muted)),
            Text(value, maxLines: 1, overflow: TextOverflow.ellipsis,
                style: TextStyle(fontFamily: 'Jakarta', fontWeight: FontWeight.w700, fontSize: 13.5, color: red ? p.redText : p.strong)),
          ]),
        );
    return Glass(
      blur: true,
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        Text(t('In stock now'), style: Theme.of(context).textTheme.bodySmall),
        Text(Books.stockLabel(product), style: Theme.of(context).textTheme.headlineSmall),
        if (packed) ...[
          const SizedBox(height: 10),
          Row(children: [
            cell(t('Sealed packs'), '${product['sealed'] ?? 0}'),
            const SizedBox(width: 8),
            Expanded(
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text(t('Open pack'), style: TextStyle(fontSize: 11, color: p.muted)),
                Text('${qty(loose)} ${t('of')} ${qty(size)} ${t('left')}', style: TextStyle(fontWeight: FontWeight.w700, fontSize: 13.5, color: p.strong)),
                const SizedBox(height: 4),
                ClipRRect(
                  borderRadius: BorderRadius.circular(3),
                  child: LinearProgressIndicator(value: (loose / size).clamp(0, 1).toDouble(), minHeight: 5, backgroundColor: p.line, color: p.strong),
                ),
              ]),
            ),
          ]),
        ],
        Divider(height: 20, color: p.line),
        Row(children: [
          cell('${t('Total')} ${product['unit_name']}', qty(toNum(fig['units'] ?? 0))),
          cell(t('Value at cost'), money(toNum(fig['value_cost'] ?? 0))),
          cell(t('Sold, last 30 days'), packed ? '${qty(toNum(fig['sold_packs'] ?? 0))} ${product['pack_name']}' : qty(toNum(fig['sold_units'] ?? 0))),
        ]),
        const SizedBox(height: 10),
        Row(children: [
          cell(t('At selling price'), money(toNum(fig['value_sale'] ?? 0))),
          cell(t('Days left'), days == null ? '-' : '${t('About')} $days', red: days is num && days < 7),
          cell(t('Alert below'), qty(toNum(product['alert_level'])), red: Books.isLow(product)),
        ]),
      ]),
    );
  }
}
