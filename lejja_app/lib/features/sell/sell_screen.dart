import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/books.dart';
import '../../core/format.dart';
import '../../core/glass.dart';
import '../../core/i18n.dart';
import '../../core/layout.dart';
import '../../core/listen.dart';
import '../../core/printer.dart';
import '../../core/session.dart';
import '../../core/theme.dart';
import '../../core/voice_reader.dart';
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
  int _page = 0;
  bool _started = false;
  final _listen = Listener1();

  @override
  void dispose() {
    _listen.dispose();
    _search.dispose();
    super.dispose();
  }

  /// "chupa tatu za soda", "sugar two kilos": each product heard is added to the sale.
  Future<void> _speak() async {
    final books = SessionScope.read(context).books!;
    await _listen.once(context, (heard) {
      if (!mounted) return;
      final reader = VoiceReader(books.voice, books.products.where((p) => p['active'] != false).toList());
      var found = <Heard>[];
      for (final text in heard) {
        found = reader.read(text);
        if (found.isNotEmpty) break;
      }
      if (found.isEmpty) {
        say(context, t('No product matched what you said. Try again or tap the product.'), error: true);
        return;
      }
      for (final h in found) {
        final p = h.product;
        var count = h.qty;
        // A whole carton said in a retail sale is sold as its single units.
        if (_channel == 'retail' && p['kind'] == 'pack' && h.unit != null && VoiceReader.packUnits.contains(h.unit)) {
          count = count * (toNum(p['pack_size']) == 0 ? 1 : toNum(p['pack_size']));
        }
        _addQty(p, count);
      }
      say(context, found.map((h) => '${qty(h.qty)} ${h.product['name']}').join(', '));
    }, changed: () {
      if (mounted) setState(() {});
    });
    if (mounted) setState(() {});
  }

  void _addQty(Map<String, dynamic> p, num count) {
    final mode = _channel == 'wholesale' && p['kind'] == 'pack' ? 'pack' : 'unit';
    setState(() => (_cart['${p['id']}'] ??= CartLine(p, mode, _price(p))).qty += count);
  }

  /// Sales today added up hour by hour from 6 in the morning, for the small line.
  ({List<num> values, List<String> labels}) _hours(Books books, DateTime now) {
    final totals = <int, num>{};
    for (final s in books.salesOn(now)) {
      if (s['voided'] == true) continue;
      final at = parseTime(s['at'])?.toLocal();
      if (at == null) continue;
      final h = at.hour < 6 ? 6 : at.hour;
      totals[h] = (totals[h] ?? 0) + toNum(s['total']);
    }
    final last = now.hour < 7 ? 7 : now.hour;
    num running = 0;
    final values = <num>[];
    final labels = <String>[];
    for (var h = 6; h <= last; h++) {
      running += totals[h] ?? 0;
      values.add(running);
      labels.add('${h.toString().padLeft(2, '0')}:00');
    }
    return (values: values, labels: labels);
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
    final recent = books.salesOn(today).toList();
    final pages = (products.length / 6).ceil().clamp(1, 1 << 20);
    final page = _page.clamp(0, pages - 1);
    final shown = products.skip(page * 6).take(6).toList();
    final per = Layout.tiles(context);
    return Stack(children: [
      ScrollPage(
        onRefresh: books.sync,
        bottom: _cart.isEmpty ? 120 : 190,
        children: [
          Text(t('Sell'), style: Theme.of(context).textTheme.headlineMedium),
          Text(dayLong(today), style: Theme.of(context).textTheme.bodySmall),
          const SizedBox(height: 12),
          _TodayCard(
            total: f['net'],
            spark: _hours(books, today),
            figures: [
              if (books.may('profit')) (t('Profit'), money(f['profit']), false),
              (t('Cash'), money(f['cash']), false),
              ('M-Pesa', money(f['mpesa']), false),
              ('${money(f['count'])} ${t('sales')}', '${books.products.where((p) => p['active'] != false && Books.isLow(p)).length} ${t('low')}',
                  books.products.any((p) => p['active'] != false && Books.isLow(p))),
            ],
          ),
          const SizedBox(height: 12),
          Row(children: [
            Expanded(
              child: TextField(
                controller: _search,
                onChanged: (_) => setState(() => _page = 0),
                decoration: InputDecoration(hintText: t('Search or say the item'), prefixIcon: const Icon(Icons.search_rounded, size: 20)),
              ),
            ),
            const SizedBox(width: 8),
            IconBox(icon: _listen.listening ? Icons.stop_rounded : Icons.mic_none_rounded, label: t('Speak'), onTap: _speak, size: 46),
            const SizedBox(width: 6),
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
                  _page = 0;
                  _cart.clear();
                }),
              ),
            if (cats.isNotEmpty) Chip2(t('All'), on: _cat.isEmpty, onTap: () => setState(() {
                  _cat = '';
                  _page = 0;
                })),
            for (final c in cats) Chip2(c, on: _cat == c, onTap: () => setState(() {
                  _cat = c;
                  _page = 0;
                })),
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
          ...[
            GridView.builder(
              shrinkWrap: true,
              physics: const NeverScrollableScrollPhysics(),
              itemCount: shown.length,
              gridDelegate: SliverGridDelegateWithFixedCrossAxisCount(crossAxisCount: per, mainAxisSpacing: 10, crossAxisSpacing: 10, mainAxisExtent: 112),
              itemBuilder: (context, i) => _Tile(
                product: shown[i],
                price: _price(shown[i]),
                unit: _channel == 'wholesale' && shown[i]['kind'] == 'pack' ? '${shown[i]['pack_name']}' : '${shown[i]['unit_name']}',
                count: _cart['${shown[i]['id']}']?.qty,
                onTap: books.readOnly ? null : () => _add(shown[i]),
              ),
            ),
            if (products.isEmpty) Empty(t('Nothing matches the search.')),
            PageArrows(page: page, pages: pages, onChanged: (v) => setState(() => _page = v)),
          ],
          const SizedBox(height: 14),
          Section(
            title: t('Latest sales'),
            child: PagedList<Map<String, dynamic>>(
              items: recent,
              empty: t('No sales yet today.'),
              hint: t('Search by number, item or customer'),
              tags: {'cash': t('Cash'), 'mpesa': 'M-Pesa', 'bank': t('Bank'), if (books.may('credit')) 'credit': t('Credit')},
              tagOf: (s) => '${s['method']}',
              textOf: (s) => '${s['number'] ?? ''} ${(s['lines'] as List? ?? const []).map((l) => '${(l as Map)['name']}').join(' ')} ${books.customer('${s['customer']}')?['name'] ?? ''}',
              itemBuilder: (s) => Line(
                strike: s['voided'] == true,
                lead: Avatar('${s['number'] ?? '-'}'),
                title: (s['lines'] as List? ?? const []).map((l) => '${(l as Map)['name']}').take(3).join(', '),
                subtitle: '${timeOf(parseTime(s['at']) ?? today)}, ${t(_method('${s['method']}'))}${s['pending'] == true ? ', ${t('waiting')}' : ''}',
                trailing: Text(money(s['total']), style: const TextStyle(fontWeight: FontWeight.w700)),
                onTap: () => showReceipt(context, s),
              ),
            ),
          ),
        ],
      ),
      if (_listen.listening)
        Positioned(
          left: 14,
          right: 14,
          bottom: MediaQuery.paddingOf(context).bottom + (_cart.isEmpty ? 84 : 150),
          child: ListeningPanel(listener: _listen, hint: t('Say it like: chupa tatu za soda'), onStop: _listen.stop),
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
      useSafeArea: true,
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
    final id = await books.record('sale', {
      'lines': lines,
      'channel': widget.channel,
      'method': _method,
      'customer': _customer,
      'discount': toInt(_discount.text),
    });
    if (books.shop['print_after_sale'] != false) {
      // Prints on the shop's Bluetooth printer when one is chosen on this phone; the sale is saved either way.
      final sale = books.sales.where((s) => s['id'] == id).firstOrNull;
      if (sale != null && await ReceiptPrinter.saved() != null) {
        ReceiptPrinter.receipt(books.shop, sale);
      }
    }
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
      padding: EdgeInsets.fromLTRB(18, 0, 18, MediaQuery.viewInsetsOf(context).bottom + MediaQuery.paddingOf(context).bottom + 20),
      child: SingleChildScrollView(
        child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          Text(t('This sale'), style: Theme.of(context).textTheme.titleLarge),
          const SizedBox(height: 8),
          ConstrainedBox(
            constraints: BoxConstraints(maxHeight: MediaQuery.sizeOf(context).height * .3),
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
          if (books.customers.isNotEmpty) ...[
            const SizedBox(height: 10),
            DropdownButtonFormField<String?>(
              initialValue: _customer,
              isExpanded: true,
              decoration: InputDecoration(labelText: t('Customer')),
              items: [
                DropdownMenuItem<String?>(value: null, child: Text(t('Walk-in customer'))),
                for (final c in books.customers.where((c) => c['active'] != false))
                  DropdownMenuItem(value: '${c['id']}', child: Text('${c['name']}  (${money(c['owed'])})', overflow: TextOverflow.ellipsis)),
              ],
              onChanged: (v) => setState(() => _customer = v),
            ),
          ],
          const SizedBox(height: 14),
          MainButton(label: t('Record sale'), red: true, icon: Icons.check_rounded, busy: _busy, onTap: _subtotal > 0 ? _save : null),
          const SizedBox(height: 8),
          SoftButton(label: t('Make invoice'), icon: Icons.request_quote_outlined, onTap: _subtotal > 0 && !_busy ? _quote : null),
        ]),
      ),
    );
  }
}


class _TodayCard extends StatelessWidget {
  const _TodayCard({required this.total, required this.spark, required this.figures});

  final Object? total;
  final ({List<num> values, List<String> labels}) spark;
  final List<(String, String, bool)> figures;

  @override
  Widget build(BuildContext context) {
    final p = Pal.of(context);
    return Glass(
      blur: true,
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        Text(t('Sales today'), style: Theme.of(context).textTheme.bodySmall),
        Text('TSh ${money(total as num?)}', style: Theme.of(context).textTheme.headlineMedium),
        const SizedBox(height: 8),
        Spark(values: spark.values, labels: spark.labels, height: 46),
        Divider(height: 18, color: p.line),
        Row(children: [
          for (var i = 0; i < figures.length; i++) ...[
            if (i > 0) const SizedBox(width: 8),
            Expanded(
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text(figures[i].$1, maxLines: 1, overflow: TextOverflow.ellipsis, style: TextStyle(fontSize: 11, color: p.muted)),
                Text(figures[i].$2, maxLines: 1, overflow: TextOverflow.ellipsis,
                    style: TextStyle(fontFamily: 'Jakarta', fontWeight: FontWeight.w700, fontSize: 13.5, color: figures[i].$3 ? p.redText : p.strong)),
              ]),
            ),
          ],
        ]),
      ]),
    );
  }
}
