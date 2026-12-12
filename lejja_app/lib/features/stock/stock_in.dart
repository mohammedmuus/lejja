import 'package:material_ui/material_ui.dart';

import '../../core/format.dart';
import '../../core/i18n.dart';
import '../../core/session.dart';
import '../../core/widgets.dart';

class _Row {
  String? product;
  final packs = TextEditingController();
  final units = TextEditingController();
  final cost = TextEditingController();

  void dispose() {
    packs.dispose();
    units.dispose();
    cost.dispose();
  }
}

/// What came in from a supplier. Cartons and bags stay sealed until a sale opens them.
class StockIn extends StatefulWidget {
  const StockIn({super.key});

  @override
  State<StockIn> createState() => _StockInState();
}

class _StockInState extends State<StockIn> {
  final List<_Row> _rows = [_Row()];
  final _supplier = TextEditingController();
  final _note = TextEditingController();
  String _paid = 'cash';
  bool _busy = false;

  @override
  void dispose() {
    for (final r in _rows) {
      r.dispose();
    }
    _supplier.dispose();
    _note.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final books = SessionScope.of(context).books!;
    final products = books.products.where((p) => p['active'] != false).toList()..sort((a, b) => '${a['name']}'.compareTo('${b['name']}'));
    num total = 0;
    for (final r in _rows) {
      final p = r.product == null ? null : books.product(r.product!);
      if (p == null) continue;
      final size = p['kind'] == 'pack' ? toNum(p['pack_size']) : 1;
      total += toNum(r.cost.text) * (toNum(r.packs.text) + toNum(r.units.text) / (size == 0 ? 1 : size));
    }
    return SubPage(
      title: t('Stock in'),
      subtitle: t('Write what came in. Cartons and bags stay sealed until a sale opens them.'),
      children: [
        if (products.isEmpty) Empty(t('Add products first, then take stock in.')),
        for (var i = 0; i < _rows.length; i++) _line(context, i, products),
        Align(alignment: Alignment.centerLeft, child: SoftButton(label: t('Add a line'), icon: Icons.add_rounded, onTap: () => setState(() => _rows.add(_Row())))),
        const SizedBox(height: 12),
        Section(
          title: t('Supplier'),
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            Field(label: t('Supplier'), controller: _supplier),
            Text(t('Paid by'), style: Theme.of(context).textTheme.labelMedium),
            const SizedBox(height: 6),
            Align(
              alignment: Alignment.centerLeft,
              child: Seg<String>(
                items: {'cash': t('Cash'), 'mpesa': 'M-Pesa', 'bank': t('Bank'), 'owe': t('Owe the supplier')},
                value: _paid,
                onChanged: (v) => setState(() => _paid = v),
              ),
            ),
            const SizedBox(height: 12),
            Field(label: t('Note'), controller: _note),
            Row(children: [Text(t('Total'), style: Theme.of(context).textTheme.titleMedium), const Spacer(), Text('TSh ${money(total)}', style: Theme.of(context).textTheme.titleLarge)]),
          ]),
        ),
        MainButton(
          label: t('Save stock in'),
          icon: Icons.check_rounded,
          busy: _busy,
          onTap: books.readOnly
              ? null
              : () async {
                  final lines = [
                    for (final r in _rows)
                      if (r.product != null)
                        books.product(r.product!)?['kind'] == 'pack'
                            ? {'product': r.product, 'packs': toInt(r.packs.text), 'units': '${toNum(r.units.text)}', 'cost_pack': toInt(r.cost.text)}
                            : {'product': r.product, 'packs': 0, 'units': '${toNum(r.packs.text)}', 'cost_pack': toInt(r.cost.text)},
                  ];
                  if (lines.isEmpty) {
                    say(context, t('Add at least one product.'), error: true);
                    return;
                  }
                  setState(() => _busy = true);
                  await books.record('delivery', {'lines': lines, 'supplier': _supplier.text.trim(), 'paid_by': _paid, 'note': _note.text.trim()});
                  if (!context.mounted) return;
                  say(context, t('Stock received.'));
                  Navigator.pop(context);
                },
        ),
      ],
    );
  }

  Widget _line(BuildContext context, int i, List<Map<String, dynamic>> products) {
    final books = SessionScope.read(context).books!;
    final r = _rows[i];
    final p = r.product == null ? null : books.product(r.product!);
    final packed = p?['kind'] == 'pack';
    return Section(
      title: '${t('Product')} ${i + 1}',
      action: _rows.length > 1 ? IconBox(icon: Icons.close_rounded, label: t('Remove'), size: 32, onTap: () => setState(() => _rows.removeAt(i).dispose())) : null,
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        DropdownButtonFormField<String>(
          initialValue: r.product,
          isExpanded: true,
          decoration: InputDecoration(labelText: t('Choose')),
          items: [for (final x in products) DropdownMenuItem(value: '${x['id']}', child: Text('${x['name']}', overflow: TextOverflow.ellipsis))],
          onChanged: (v) => setState(() {
            r.product = v;
            final x = v == null ? null : books.product(v);
            if (x != null) r.cost.text = '${x['buy_price']}';
          }),
        ),
        const SizedBox(height: 12),
        Row(children: [
          if (packed) ...[Expanded(child: Field(label: '${t('Packs')} (${p?['pack_name']})', controller: r.packs, number: true, onChanged: (_) => setState(() {}))), const SizedBox(width: 10)],
          Expanded(child: Field(label: '${t('Loose units')} (${p?['unit_name'] ?? ''})', controller: packed ? r.units : r.packs, decimal: true, onChanged: (_) => setState(() {}))),
        ]),
        Field(label: packed ? t('Price per pack') : t('Buying price'), controller: r.cost, number: true, onChanged: (_) => setState(() {})),
      ]),
    );
  }
}
