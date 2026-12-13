import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/books.dart';
import '../../core/format.dart';
import '../../core/glass.dart';
import '../../core/i18n.dart';
import '../../core/layout.dart';
import '../../core/session.dart';
import '../../core/theme.dart';
import '../../core/widgets.dart';
import '../stock/product_form.dart';
import 'quotations_screen.dart';
import 'receipt_sheet.dart';
import 'scan.dart';

class CartLine {
  CartLine(this.product, this.mode, this.price);

  final Map<String, dynamic> product;
  final String mode;
  int price;
  num qty = 0;

  int get amount => (qty * price).round();
  String get unit => mode == 'pack' ? '${product['pack_name']}' : '${product['unit_name']}';
}

class SellScreen extends StatefulWidget {
  const SellScreen({super.key});

  @override
  State<SellScreen> createState() => _SellScreenState();
}

class _SellScreenState extends State<SellScreen> {
  final _search = TextEditingController();
  final Map<String, CartLine> _cart = {};
  String _channel = 'retail';
  String _cat = '';
  bool _started = false;

  @override
  void dispose() {
    _search.dispose();
    super.dispose();
  }

  int _price(Map<String, dynamic> p) => toInt(_channel == 'wholesale' ? p['wholesale_price'] : p['retail_price']);

  void _add(Map<String, dynamic> p) {
    HapticFeedback.selectionClick();
    final mode = _channel == 'wholesale' && p['kind'] == 'pack' ? 'pack' : 'unit';
    setState(() => (_cart['${p['id']}'] ??= CartLine(p, mode, _price(p))).qty += 1);
  }

  int get _total => _cart.values.fold(0, (a, l) => a + l.amount);

  Future<void> _scan() async {
    final code = await scanBarcode(context);
    if (code == null || !mounted) return;
    final books = SessionScope.read(context).books!;
    final match = books.products.where((p) => '${p['barcode']}' == code).firstOrNull;
    if (match != null) {
      _add(match);
    } else {
      setState(() => _search.text = code);
      say(context, t('No product has this barcode.'), error: true);
    }
  }

  @override
  Widget build(BuildContext context) {
    final books = SessionScope.of(context).books!;
    if (!_started) {
      _started = true;
      if (books.sells == 'wholesale') _channel = 'wholesale';
    }
    final today = DateTime.now();
    final f = books.dayFigures(today);
    final q = _search.text.trim().toLowerCase();
    final products = books.products.where((p) {
      if (p['active'] == false) return false;
      if (_channel == 'wholesale' ? p['sells_wholesale'] == false : p['sells_retail'] == false) return false;
      if (_cat.isNotEmpty && p['category'] != _cat) return false;
      return q.isEmpty || '${p['name']}'.toLowerCase().contains(q) || '${p['barcode']}' == q;
    }).toList();
    final cats = books.products.map((p) => '${p['category'] ?? ''}').where((c) => c.isNotEmpty).toSet().toList()..sort();
    final recent = books.salesOn(today).take(15).toList();
    final per = Layout.tiles(context);
    return Stack(children: [
      ScrollPage(
        onRefresh: books.sync,
        bottom: _cart.isEmpty ? 120 : 190,
        children: [
          Text(t('Sell'), style: Theme.of(context).textTheme.headlineMedium),
          Text(dayLong(today), style: Theme.of(context).textTheme.bodySmall),
          const SizedBox(height: 12),
          StatGrid(children: [
            Stat(label: t('Sales today'), value: 'TSh ${money(f['net'])}', note: '${money(f['count'])} ${t('sales')}', dark: true),
            Stat(label: t('Cash'), value: money(f['cash']), note: 'M-Pesa ${money(f['mpesa'])}'),
            Stat(label: t('On credit'), value: money(f['credit']), note: '${t('Bank')} ${money(f['bank'])}'),
            if (books.may('profit')) Stat(label: t('Profit'), value: money(f['profit'])),
          ]),
          Row(children: [
            Expanded(
              child: TextField(
                controller: _search,
                onChanged: (_) => setState(() {}),
                decoration: InputDecoration(hintText: t('Search or scan the item'), prefixIcon: const Icon(Icons.search_rounded, size: 20)),
              ),
            ),
            const SizedBox(width: 8),
            IconBox(icon: Icons.qr_code_scanner_rounded, label: t('Scan barcode'), onTap: _scan, size: 46),
          ]),
          const SizedBox(height: 10),
          Wrap(spacing: 6, runSpacing: 6, crossAxisAlignment: WrapCrossAlignment.center, children: [
            if (books.sells == 'both')
              Seg<String>(
                items: {'retail': t('Retail'), 'wholesale': t('Wholesale')},
                value: _channel,
                onChanged: (v) => setState(() {
                  _channel = v;
                  _cart.clear();
                }),
              ),
            if (cats.isNotEmpty) Chip2(t('All'), on: _cat.isEmpty, onTap: () => setState(() => _cat = '')),
            for (final c in cats) Chip2(c, on: _cat == c, onTap: () => setState(() => _cat = c)),
          ]),
          const SizedBox(height: 12),
          if (books.products.isEmpty)
            Glass(
              child: Column(children: [
                Empty(t('No products yet.')),
                MainButton(
                  label: t('Add your first product'),
                  icon: Icons.add_rounded,
                  onTap: () => Navigator.of(context).push(MaterialPageRoute(builder: (_) => const ProductForm())),
                ),
              ]),
            )
          else
            GridView.builder(
              shrinkWrap: true,
              physics: const NeverScrollableScrollPhysics(),
              itemCount: products.length,
              gridDelegate: SliverGridDelegateWithFixedCrossAxisCount(crossAxisCount: per, mainAxisSpacing: 10, crossAxisSpacing: 10, mainAxisExtent: 112),
              itemBuilder: (context, i) => _Tile(
                product: products[i],
                price: _price(products[i]),
                unit: _channel == 'wholesale' && products[i]['kind'] == 'pack' ? '${products[i]['pack_name']}' : '${products[i]['unit_name']}',
                count: _cart['${products[i]['id']}']?.qty,
                onTap: books.readOnly ? null : () => _add(products[i]),
              ),
            ),
          const SizedBox(height: 14),
          Section(
            title: t('Latest sales'),
            child: recent.isEmpty
                ? Empty(t('No sales yet today.'))
                : Column(children: [
                    for (final s in recent)
                      Line(
                        strike: s['voided'] == true,
                        lead: Avatar('${s['number'] ?? '-'}'),
                        title: (s['lines'] as List? ?? const []).map((l) => '${(l as Map)['name']}').take(3).join(', '),
                        subtitle: '${timeOf(parseTime(s['at']) ?? today)}, ${t(_method('${s['method']}'))}${s['pending'] == true ? ', ${t('waiting')}' : ''}',
                        trailing: Text(money(s['total']), style: const TextStyle(fontWeight: FontWeight.w700)),
                        onTap: () => showReceipt(context, s),
                      ),
                  ]),
          ),
        ],
      ),
      if (_cart.isNotEmpty)
        Positioned(
          left: 14,
          right: 14,
          bottom: MediaQuery.paddingOf(context).bottom + 84,
          child: Glass(
            blur: true,
            radius: 18,
            padding: const EdgeInsets.fromLTRB(16, 8, 8, 8),
            child: Row(children: [
              Expanded(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, mainAxisSize: MainAxisSize.min, children: [
                  Text('${_cart.length} ${t('items')}', style: Theme.of(context).textTheme.bodySmall),
                  Text('TSh ${money(_total)}', style: Theme.of(context).textTheme.titleLarge),
                ]),
              ),
              TextButton(onPressed: () => setState(_cart.clear), child: Text(t('Clear'))),
              MainButton(label: t('This sale'), icon: Icons.check_rounded, expand: false, onTap: () => _checkout(books)),
            ]),
          ),
        ),
    ]);
  }

  static String _method(String m) => const {'cash': 'Cash', 'mpesa': 'M-Pesa', 'bank': 'Bank', 'credit': 'On credit'}[m] ?? m;

  Future<void> _checkout(Books books) async {
    final saved = await showModalBottomSheet<String>(
      context: context,
      isScrollControlled: true,
      builder: (_) => _CartSheet(books: books, cart: _cart, channel: _channel),
    );
    if (saved == 'sale' && mounted) {
      setState(_cart.clear);
      say(context, t('Sale recorded. Stock and profit updated.'));
    } else if (saved != null && saved.startsWith('quote:') && mounted) {
      setState(_cart.clear);
      await openQuotation(context, saved.substring(6));
    } else if (mounted) {
      setState(() => _cart.removeWhere((_, l) => l.qty <= 0));
    }
  }
}

class _Tile extends StatelessWidget {
  const _Tile({required this.product, required this.price, required this.unit, required this.count, required this.onTap});

  final Map<String, dynamic> product;
  final int price;
  final String unit;
  final num? count;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    final p = Pal.of(context);
    final low = Books.isLow(product);
    return Stack(children: [
      Positioned.fill(
        child: Glass(
          radius: 18,
          padding: const EdgeInsets.all(12),
          onTap: onTap,
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text('${product['name']}', maxLines: 2, overflow: TextOverflow.ellipsis,
                style: TextStyle(fontFamily: 'Jakarta', fontWeight: FontWeight.w700, fontSize: 13.5, height: 1.2, color: p.strong)),
            Text(unit, style: Theme.of(context).textTheme.bodySmall),
            Text(Books.stockLabel(product), maxLines: 1, overflow: TextOverflow.ellipsis,
                style: TextStyle(fontSize: 11, fontWeight: low ? FontWeight.w600 : FontWeight.w400, color: low ? p.redText : p.muted)),
            const Spacer(),
            Text(money(price), style: TextStyle(fontFamily: 'Jakarta', fontWeight: FontWeight.w800, fontSize: 15, color: p.strong)),
          ]),
        ),
      ),
      if (count != null && count! > 0)
        Positioned(
          top: 8,
          right: 8,
          child: Container(
            padding: const EdgeInsets.symmetric(horizontal: 7, vertical: 2),
            decoration: BoxDecoration(color: Brand.red, borderRadius: BorderRadius.circular(11)),
            child: Text(qty(count), style: const TextStyle(color: Colors.white, fontSize: 11.5, fontWeight: FontWeight.w700)),
          ),
        ),
    ]);
  }
}

class _CartSheet extends StatefulWidget {
  const _CartSheet({required this.books, required this.cart, required this.channel});

  final Books books;
  final Map<String, CartLine> cart;
  final String channel;

  @override
  State<_CartSheet> createState() => _CartSheetState();
}

class _CartSheetState extends State<_CartSheet> {
  final _discount = TextEditingController();
  String _method = 'cash';
  String? _customer;
  bool _busy = false;

  @override
  void dispose() {
    _discount.dispose();
    super.dispose();
  }

  int get _subtotal => widget.cart.values.fold(0, (a, l) => a + l.amount);

  Future<void> _save() async {
    final books = widget.books;
    if (_method == 'credit' && _customer == null) {
      say(context, t('Pick the customer for a sale on credit.'), error: true);
      return;
    }
    final lines = widget.cart.values.where((l) => l.qty > 0).map((l) => {'product': l.product['id'], 'mode': l.mode, 'qty': '${l.qty}', 'price': l.price}).toList();
    if (lines.isEmpty) return;
    setState(() => _busy = true);
    await books.record('sale', {
      'lines': lines,
      'channel': widget.channel,
      'method': _method,
      'customer': _method == 'credit' ? _customer : null,
      'discount': toInt(_discount.text),
    });
    if (mounted) Navigator.pop(context, 'sale');
  }

  /// Prices for a customer who pays later: no stock moves until the sale is recorded.
  Future<void> _quote() async {
    final lines = widget.cart.values.where((l) => l.qty > 0).map((l) => {'product': l.product['id'], 'mode': l.mode, 'qty': '${l.qty}', 'price': l.price}).toList();
    if (lines.isEmpty) return;
    final name = TextEditingController();
    final phone = TextEditingController();
    final go = await showDialog<bool>(
      context: context,
      builder: (d) => AlertDialog(
        title: Text(t('Make invoice')),
        content: SingleChildScrollView(
          child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            Text(t('An invoice does not take stock. When the customer pays, open it and record the sale.'), style: Theme.of(d).textTheme.bodySmall),
            const SizedBox(height: 12),
            Field(label: t('Customer name'), controller: name, autofocus: true),
            Field(label: t('Phone number'), controller: phone, phone: true),
          ]),
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(d, false), child: Text(t('Cancel'))),
          TextButton(onPressed: () => Navigator.pop(d, true), child: Text(t('Make invoice'))),
        ],
      ),
    );
    final who = name.text.trim(), number = phone.text.trim();
    name.dispose();
    phone.dispose();
    if (go != true || !mounted) return;
    final id = await widget.books.record('quote', {
      'lines': lines,
      'channel': widget.channel,
      'name': who,
      'phone': number,
      'discount': toInt(_discount.text),
    });
    if (mounted) Navigator.pop(context, 'quote:$id');
  }

  @override
  Widget build(BuildContext context) {
    final books = widget.books;
    final p = Pal.of(context);
    final discount = toInt(_discount.text).clamp(0, _subtotal);
    return Padding(
      padding: EdgeInsets.fromLTRB(18, 0, 18, MediaQuery.viewInsetsOf(context).bottom + 20),
      child: SingleChildScrollView(
        child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          Text(t('This sale'), style: Theme.of(context).textTheme.titleLarge),
          const SizedBox(height: 8),
          ConstrainedBox(
            constraints: BoxConstraints(maxHeight: MediaQuery.sizeOf(context).height * .35),
            child: ListView(shrinkWrap: true, children: [
              for (final l in widget.cart.values)
                Line(
                  title: '${l.product['name']}',
                  subtitle: '${money(l.price)} / ${l.unit}',
                  trailing: Row(mainAxisSize: MainAxisSize.min, children: [
                    IconBox(icon: Icons.remove_rounded, label: t('Remove one'), size: 32, onTap: () => setState(() => l.qty = (l.qty - 1).clamp(0, 1e9))),
                    SizedBox(width: 44, child: Center(child: Text(qty(l.qty), style: TextStyle(fontWeight: FontWeight.w700, color: p.strong)))),
                    IconBox(icon: Icons.add_rounded, label: t('Add one'), size: 32, onTap: () => setState(() => l.qty += 1)),
                    SizedBox(width: 70, child: Text(money(l.amount), textAlign: TextAlign.right, style: const TextStyle(fontWeight: FontWeight.w700))),
                  ]),
                ),
            ]),
          ),
          const SizedBox(height: 10),
          Field(label: t('Discount'), controller: _discount, number: true, hint: '0', onChanged: (_) => setState(() {})),
          Row(children: [
            Text(t('Total'), style: Theme.of(context).textTheme.titleMedium),
            const Spacer(),
            Text('TSh ${money(_subtotal - discount)}', style: Theme.of(context).textTheme.headlineSmall),
          ]),
          const SizedBox(height: 10),
          Seg<String>(
            items: {'cash': t('Cash'), 'mpesa': 'M-Pesa', 'bank': t('Bank'), if (books.may('credit')) 'credit': t('Credit')},
            value: _method,
            onChanged: (v) => setState(() => _method = v),
          ),
          if (_method == 'credit') ...[
            const SizedBox(height: 10),
            DropdownButtonFormField<String>(
              initialValue: _customer,
              isExpanded: true,
              decoration: InputDecoration(labelText: t('Customer')),
              items: [
                for (final c in books.customers.where((c) => c['active'] != false))
                  DropdownMenuItem(value: '${c['id']}', child: Text('${c['name']}  (${money(c['owed'])})', overflow: TextOverflow.ellipsis)),
              ],
              onChanged: (v) => setState(() => _customer = v),
            ),
          ],
          const SizedBox(height: 14),
          MainButton(label: t('Record sale'), icon: Icons.check_rounded, busy: _busy, onTap: _subtotal > 0 ? _save : null),
          const SizedBox(height: 8),
          SoftButton(label: t('Make invoice'), icon: Icons.request_quote_outlined, onTap: _subtotal > 0 && !_busy ? _quote : null),
        ]),
      ),
    );
  }
}
