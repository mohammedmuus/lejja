import 'dart:io';

import 'package:image_picker/image_picker.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api.dart';
import '../../core/books.dart';
import '../../core/format.dart';
import '../../core/glass.dart';
import '../../core/i18n.dart';
import '../../core/session.dart';
import '../../core/theme.dart';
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

  XFile? _photo;

  Future<void> _pickPhoto() async {
    final picked = await ImagePicker().pickImage(source: ImageSource.camera, maxWidth: 1200, imageQuality: 80);
    if (picked != null && mounted) setState(() => _photo = picked);
  }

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
    final photo = _photo;
    if (photo != null) {
      try {
        await books.sync();
        await books.api.multipart('/products/$id/photo/', const {}, [Upload('photo', photo.path)]);
      } on ApiError catch (_) {
        if (mounted) say(context, t('The photo needs internet. Add it again when online.'), error: true);
      }
    }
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
          title: t('How it will look when selling'),
          child: Row(children: [
            Expanded(child: _Preview(name: c['name']!.text, note: '${t('Retail')}, ${c['unit_name']!.text}', price: toNum(c['retail_price']!.text))),
            const SizedBox(width: 10),
            Expanded(
              child: _Preview(
                name: c['name']!.text,
                note: '${t('Wholesale')}, ${_kind == 'pack' ? c['pack_name']!.text : c['unit_name']!.text}',
                price: toNum(c['wholesale_price']!.text),
              ),
            ),
          ]),
        ),
        Section(
          title: t('Product'),
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            Row(children: [
              Glass(
                radius: 14,
                padding: EdgeInsets.zero,
                onTap: _pickPhoto,
                child: SizedBox(
                  width: 64,
                  height: 64,
                  child: _photo != null
                      ? ClipRRect(borderRadius: BorderRadius.circular(14), child: Image.file(File(_photo!.path), fit: BoxFit.cover))
                      : Icon(Icons.add_a_photo_outlined, size: 22, color: Pal.of(context).muted),
                ),
              ),
              const SizedBox(width: 12),
              Expanded(child: Text(widget.product?['photo'] == true && _photo == null ? t('Tap to change the photo.') : t('Product photo'), style: text.bodySmall)),
            ]),
            const SizedBox(height: 12),
            Field(label: t('Name'), controller: c['name']!, onChanged: redraw),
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
            Field(label: t('Smallest unit'), controller: c['unit_name']!, hint: t('bottle, piece, kg'), onChanged: redraw),
            if (_kind == 'pack') ...[
              Field(label: t('Pack name'), controller: c['pack_name']!, hint: t('carton, crate, bag'), onChanged: redraw),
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
        MainButton(label: t('Save product'), red: true, icon: Icons.check_rounded, onTap: books.readOnly ? null : () => _save(books)),
      ],
    );
  }
}


class _Preview extends StatelessWidget {
  const _Preview({required this.name, required this.note, required this.price});

  final String name;
  final String note;
  final num price;

  @override
  Widget build(BuildContext context) {
    final p = Pal.of(context);
    return Glass(
      radius: 18,
      padding: const EdgeInsets.all(12),
      child: SizedBox(
        height: 74,
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text(name.trim().isEmpty ? t('Product') : name.trim(), maxLines: 2, overflow: TextOverflow.ellipsis,
              style: TextStyle(fontFamily: 'Jakarta', fontWeight: FontWeight.w700, fontSize: 13, color: p.strong)),
          Text(note, maxLines: 1, overflow: TextOverflow.ellipsis, style: TextStyle(fontSize: 11, color: p.muted)),
          const Spacer(),
          Text(money(price), style: TextStyle(fontFamily: 'Jakarta', fontWeight: FontWeight.w800, fontSize: 15, color: p.strong)),
        ]),
      ),
    );
  }
}
