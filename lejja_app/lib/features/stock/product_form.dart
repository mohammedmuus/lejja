import 'package:material_ui/material_ui.dart';

import '../../core/books.dart';
import '../../core/format.dart';
import '../../core/i18n.dart';
import '../../core/session.dart';
import '../../core/widgets.dart';
import '../sell/scan.dart';

/// Add or change a product: how it is bought, how it is sold, prices and the stock there now.
class ProductForm extends StatefulWidget {
  const ProductForm({super.key, this.product});

  final Map<String, dynamic>? product;

  @override
  State<ProductForm> createState() => _ProductFormState();
}

class _ProductFormState extends State<ProductForm> {
  late final Map<String, TextEditingController> c;
  String _kind = 'piece';
  bool _retail = true, _wholesale = true, _active = true;

  @override
  void initState() {
    super.initState();
    final p = widget.product ?? const {};
    String v(String k, [String d = '']) => p[k] == null ? d : '${p[k]}';
    c = {
      'name': TextEditingController(text: v('name')),
      'category': TextEditingController(text: v('category')),
      'unit_name': TextEditingController(text: v('unit_name', t('piece'))),
      'pack_name': TextEditingController(text: v('pack_name')),
      'pack_size': TextEditingController(text: p.isEmpty ? '1' : qty(toNum(p['pack_size']))),
      'buy_price': TextEditingController(text: v('buy_price')),
      'retail_price': TextEditingController(text: v('retail_price')),
      'wholesale_price': TextEditingController(text: v('wholesale_price')),
      'barcode': TextEditingController(text: v('barcode')),
      'alert_level': TextEditingController(text: p.isEmpty ? '0' : qty(toNum(p['alert_level']))),
      'sealed': TextEditingController(),
      'loose': TextEditingController(),
    };
    _kind = v('kind', 'piece');
    _retail = p['sells_retail'] != false;
    _wholesale = p['sells_wholesale'] != false;
    _active = p['active'] != false;
  }

  @override
  void dispose() {
    for (final x in c.values) {
      x.dispose();
    }
    super.dispose();
  }

  String _profit(num price, num cost) => price <= 0 ? '-' : '${money(price - cost)} (${((price - cost) / price * 100).round()}%)';

  Future<void> _save(Books books) async {
    if (c['name']!.text.trim().isEmpty) {
      say(context, t('Type the product name.'), error: true);
      return;
    }
    final id = widget.product?['id'] ?? newId();
    final data = <String, dynamic>{
      'id': id,
      'kind': _kind,
      'sells_retail': _retail,
      'sells_wholesale': _wholesale,
      'active': _active,
      for (final k in ['name', 'category', 'unit_name', 'pack_name', 'barcode']) k: c[k]!.text.trim(),
      for (final k in ['buy_price', 'retail_price', 'wholesale_price']) k: toInt(c[k]!.text),
      'pack_size': _kind == 'pack' ? '${toNum(c['pack_size']!.text)}' : '1',
      'alert_level': '${toNum(c['alert_level']!.text)}',
      if (widget.product == null) ...{'sealed': toInt(c['sealed']!.text), 'loose': '${toNum(c['loose']!.text)}'},
    };
    await books.record('product', data);
    if (!mounted) return;
    say(context, t('Product saved.'));
    Navigator.pop(context);
  }

  @override
  Widget build(BuildContext context) {
    final books = SessionScope.of(context).books!;
    final size = _kind == 'pack' ? (toNum(c['pack_size']!.text) == 0 ? 1 : toNum(c['pack_size']!.text)) : 1;
    final buy = toNum(c['buy_price']!.text);
    final text = Theme.of(context).textTheme;
    void redraw(String _) => setState(() {});
    return SubPage(
      title: widget.product == null ? t('Add product') : '${widget.product!['name']}',
      subtitle: t('How you buy it, how you sell it, and the prices.'),
      children: [
        Section(
          title: t('Product'),
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            Field(label: t('Name'), controller: c['name']!),
            Field(label: t('Category'), controller: c['category']!, hint: t('Food')),
            Text(t('How do you buy and sell it?'), style: text.labelMedium),
            const SizedBox(height: 6),
            Align(
              alignment: Alignment.centerLeft,
              child: Seg<String>(
                items: {'piece': t('Single item'), 'pack': t('In packs'), 'weight': t('By weight or volume')},
                value: _kind,
                onChanged: (v) => setState(() => _kind = v),
              ),
            ),
            const SizedBox(height: 12),
            Field(label: t('Smallest unit'), controller: c['unit_name']!, hint: t('bottle, piece, kg')),
            if (_kind == 'pack') ...[
              Field(label: t('Pack name'), controller: c['pack_name']!, hint: t('carton, crate, bag')),
              Field(label: t('Units in a pack'), controller: c['pack_size']!, decimal: true, onChanged: redraw),
              Text(t('1 carton = 24 bottles. Selling a bottle opens a carton and the rest are tracked as loose.'), style: text.bodySmall),
              const SizedBox(height: 12),
            ],
          ]),
        ),
        Section(
          title: t('Prices in TSh'),
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            Field(label: _kind == 'pack' ? '${t('Buying price')} (${t('per pack')})' : t('Buying price'), controller: c['buy_price']!, number: true, onChanged: redraw),
            Field(label: t('Retail price per unit'), controller: c['retail_price']!, number: true, onChanged: redraw),
            Text('${t('Retail profit')}: ${_profit(toNum(c['retail_price']!.text), buy / size)}', style: text.bodySmall),
            const SizedBox(height: 10),
            Field(label: _kind == 'pack' ? '${t('Wholesale price')} (${t('per pack')})' : t('Wholesale price'), controller: c['wholesale_price']!, number: true, onChanged: redraw),
            Text('${t('Wholesale profit')}: ${_profit(toNum(c['wholesale_price']!.text), buy)}', style: text.bodySmall),
          ]),
        ),
        Section(
          title: t('Selling'),
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            Toggle(title: t('Sold retail'), help: t('By the unit to walk-in customers'), value: _retail, onChanged: (v) => setState(() => _retail = v)),
            Toggle(title: t('Sold wholesale'), help: t('By the pack to other shops'), value: _wholesale, onChanged: (v) => setState(() => _wholesale = v)),
            if (widget.product != null)
              Toggle(title: t('Shown on the sell screen'), help: t('Hide products you no longer sell. Their history stays.'), value: _active, onChanged: (v) => setState(() => _active = v)),
            const SizedBox(height: 8),
            Row(crossAxisAlignment: CrossAxisAlignment.end, children: [
              Expanded(child: Field(label: t('Barcode'), controller: c['barcode']!)),
              const SizedBox(width: 8),
              Padding(
                padding: const EdgeInsets.only(bottom: 12),
                child: IconBox(
                  icon: Icons.qr_code_scanner_rounded,
                  label: t('Scan barcode'),
                  size: 46,
                  onTap: () async {
                    final code = await scanBarcode(context);
                    if (code != null) setState(() => c['barcode']!.text = code);
                  },
                ),
              ),
            ]),
            Field(label: t('Alert below'), controller: c['alert_level']!, decimal: true),
            if (widget.product == null) ...[
              Text(t('Stock you have now'), style: text.labelMedium),
              const SizedBox(height: 6),
              Row(children: [
                if (_kind == 'pack') ...[Expanded(child: Field(label: t('Sealed packs'), controller: c['sealed']!, number: true)), const SizedBox(width: 10)],
                Expanded(child: Field(label: t('Loose units'), controller: c['loose']!, decimal: true)),
              ]),
            ],
          ]),
        ),
        MainButton(label: t('Save product'), icon: Icons.check_rounded, onTap: books.readOnly ? null : () => _save(books)),
      ],
    );
  }
}
