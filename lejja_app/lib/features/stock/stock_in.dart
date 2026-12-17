import 'package:material_ui/material_ui.dart';

import '../../core/books.dart';
import '../../core/format.dart';
import '../../core/glass.dart';
import '../../core/i18n.dart';
import '../../core/listen.dart';
import '../../core/session.dart';
import '../../core/theme.dart';
import '../../core/voice_reader.dart';
import '../../core/widgets.dart';
import '../sell/scan.dart';
import 'product_form.dart';

class _Line {
  _Line(this.cost);

  num packs = 0;
  num units = 0;
  int cost;
}

/// Deliveries go in the way products are sold: tap the product to add a carton,
/// bag or crate, scan it, or say it ("katoni ishirini za maji"). Then check the
/// lines, choose how the supplier was paid and save.
class StockIn extends StatefulWidget {
  const StockIn({super.key});

  @override
  State<StockIn> createState() => _StockInState();
}

class _StockInState extends State<StockIn> {
  final Map<String, _Line> _lines = {};
  final List<String> _order = [];
  final _supplier = TextEditingController();
  final _note = TextEditingController();
  final _search = TextEditingController();
  final _listen = Listener1();
  String _heard = '';
  String _mode = 'pack';
  String _cat = '';
  int _page = 0;
  String _paid = 'cash';
  bool _busy = false;
  bool _searching = false;

  @override
  void dispose() {
    _listen.dispose();
    _supplier.dispose();
    _note.dispose();
    _search.dispose();
    super.dispose();
  }

  Books get _books => SessionScope.read(context).books!;

  static bool _packed(Map<String, dynamic> p) => p['kind'] == 'pack';
  static num _size(Map<String, dynamic> p) => _packed(p) ? (toNum(p['pack_size']) == 0 ? 1 : toNum(p['pack_size'])) : 1;

  num _amount(String id) {
    final p = _books.product(id);
    final l = _lines[id];
    if (p == null || l == null) return 0;
    return (l.cost * (l.packs + l.units / _size(p))).round();
  }

  num get _total => _order.fold<num>(0, (a, id) => a + _amount(id));

  void _add(Map<String, dynamic> p, {num packs = 0, num units = 0, int cost = 0}) {
    final id = '${p['id']}';
    final l = _lines.putIfAbsent(id, () {
      _order.add(id);
      return _Line(toInt(p['buy_price']));
    });
    if (!_packed(p)) {
      units += packs;
      packs = 0;
    }
    l.packs = (l.packs + packs).clamp(0, 1000000);
    l.units = (l.units + units).clamp(0, 1000000);
    if (cost > 0) l.cost = cost;
    if (l.packs == 0 && l.units == 0) {
      _lines.remove(id);
      _order.remove(id);
    }
    setState(() {});
  }

  void _tap(Map<String, dynamic> p, int sign) {
    if (_mode == 'pack' && _packed(p)) {
      _add(p, packs: sign);
    } else {
      _add(p, units: sign);
    }
  }

  Future<void> _scan() async {
    final code = await scanBarcode(context);
    if (code == null || !mounted) return;
    final p = _books.products.where((x) => '${x['barcode'] ?? ''}' == code.trim()).firstOrNull;
    if (p == null) {
      say(context, t('No product has this barcode.'), error: true);
      return;
    }
    _tap(p, 1);
    say(context, '${p['name']}');
  }

  /// Tap once to speak, tap again (or pause) to stop: "katoni ishirini za maji".
  Future<void> _speak() async {
    await _listen.once(context, (heard) {
      if (!mounted) return;
      final reader = VoiceReader(_books.voice, _books.products.where((p) => p['active'] != false).toList());
      var found = <Heard>[];
      for (final text in heard) {
        found = reader.read(text);
        if (found.isNotEmpty) break;
      }
      final names = <String>[];
      for (final h in found) {
        final p = h.product;
        final asPack = _packed(p) && (h.unit != null ? VoiceReader.packUnits.contains(h.unit) : _mode == 'pack');
        _add(p, packs: asPack ? h.qty : 0, units: asPack ? 0 : h.qty, cost: h.cost);
        names.add('${qty(h.qty)} ${asPack ? p['pack_name'] : p['unit_name']} ${p['name']}');
      }
      setState(() => _heard = '${t('Heard')}: ${heard.first}');
      if (names.isEmpty) {
        say(context, t('No product matched what you said. Try again or tap the product.'), error: true);
      } else {
        say(context, names.join(', '));
      }
    }, changed: () {
      if (mounted) setState(() {});
    });
  }

  Future<void> _save() async {
    final books = _books;
    final lines = [
      for (final id in _order)
        if (_lines[id] != null) {'product': id, 'packs': _lines[id]!.packs.round(), 'units': '${_lines[id]!.units}', 'cost_pack': _lines[id]!.cost},
    ];
    if (lines.isEmpty) {
      say(context, t('Add at least one product.'), error: true);
      return;
    }
    setState(() => _busy = true);
    await books.record('delivery', {'lines': lines, 'supplier': _supplier.text.trim(), 'paid_by': _paid, 'note': _note.text.trim()});
    if (!mounted) return;
    say(context, t('Stock received.'));
    Navigator.pop(context);
  }

  Future<void> _supplierSheet() async {
    await showModalBottomSheet<void>(
      useSafeArea: true,
      context: context,
      isScrollControlled: true,
      builder: (c) => Padding(
        padding: EdgeInsets.fromLTRB(18, 18, 18, MediaQuery.viewInsetsOf(c).bottom + MediaQuery.paddingOf(c).bottom + 18),
        child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          Field(label: t('Supplier'), controller: _supplier, hint: t('Who brought it'), autofocus: true),
          MainButton(label: t('Done'), onTap: () => Navigator.pop(c)),
        ]),
      ),
    );
    if (mounted) setState(() {});
  }

  Future<void> _review() async {
    await showModalBottomSheet<void>(
      useSafeArea: true,
      context: context,
      isScrollControlled: true,
      builder: (_) => StatefulBuilder(builder: (c, refresh) => _deliverySheet(c, () {
            refresh(() {});
            setState(() {});
          })),
    );
    if (mounted) setState(() {});
  }

  Widget _deliverySheet(BuildContext c, VoidCallback changed) {
    final text = Theme.of(c).textTheme;
    final books = _books;
    return DraggableScrollableSheet(
      expand: false,
      initialChildSize: .8,
      maxChildSize: .95,
      builder: (c, scroll) => ListView(controller: scroll, padding: const EdgeInsets.fromLTRB(18, 14, 18, 24), children: [
        Row(children: [
          Expanded(child: Text(t('This delivery'), style: text.titleLarge)),
          Text('${_order.length} ${t('products')}', style: text.bodySmall),
        ]),
        const SizedBox(height: 10),
        for (final id in List.of(_order))
          if (books.product(id) != null) _lineEditor(c, id, books.product(id)!, changed),
        const SizedBox(height: 6),
        Text(t('Buying prices come from the last delivery. Tap a line to change it.'), style: text.bodySmall),
        const SizedBox(height: 12),
        Text(t('Paid by'), style: text.labelMedium),
        const SizedBox(height: 6),
        Seg<String>(
          items: {'cash': t('Cash'), 'mpesa': 'M-Pesa', 'bank': t('Bank'), 'owe': t('Owe the supplier')},
          value: _paid,
          onChanged: (v) {
            _paid = v;
            changed();
          },
        ),
        const SizedBox(height: 12),
        Field(label: t('Note'), controller: _note),
        Row(children: [Text(t('Total'), style: text.titleMedium), const Spacer(), Text('TSh ${money(_total)}', style: text.titleLarge)]),
        const SizedBox(height: 12),
        MainButton(
          label: t('Save stock in'),
          icon: Icons.check_rounded,
          busy: _busy,
          red: true,
          onTap: books.readOnly || _order.isEmpty
              ? null
              : () {
                  Navigator.pop(c);
                  _save();
                },
        ),
      ]),
    );
  }

  Widget _lineEditor(BuildContext c, String id, Map<String, dynamic> p, VoidCallback changed) {
    final l = _lines[id]!;
    final packed = _packed(p);
    return ExpansionTile(
      tilePadding: EdgeInsets.zero,
      childrenPadding: const EdgeInsets.only(bottom: 10),
      title: Text('${p['name']}', style: const TextStyle(fontWeight: FontWeight.w700)),
      subtitle: Text('${[if (l.packs > 0) '${qty(l.packs)} ${p['pack_name']}', if (l.units > 0) '${qty(l.units)} ${p['unit_name']}'].join(' + ')} ${t('at')} ${money(l.cost)}'),
      trailing: Text(money(_amount(id)), style: const TextStyle(fontWeight: FontWeight.w700)),
      children: [
        Row(children: [
          if (packed) ...[
            Expanded(
              child: _numBox(t('Packs'), l.packs, (v) {
                l.packs = v;
                changed();
              }),
            ),
            const SizedBox(width: 8),
          ],
          Expanded(
            child: _numBox(t('Loose units'), l.units, (v) {
              l.units = v;
              changed();
            }),
          ),
          const SizedBox(width: 8),
          Expanded(
            child: _numBox(packed ? t('Price per pack') : t('Buying price'), l.cost, (v) {
              l.cost = v.round();
              changed();
            }),
          ),
        ]),
        Align(
          alignment: Alignment.centerRight,
          child: TextButton(
            onPressed: () {
              _lines.remove(id);
              _order.remove(id);
              changed();
            },
            child: Text(t('Remove')),
          ),
        ),
      ],
    );
  }

  Widget _numBox(String label, num value, ValueChanged<num> onChanged) {
    return TextFormField(
      initialValue: value == 0 ? '' : qty(value),
      keyboardType: const TextInputType.numberWithOptions(decimal: true),
      decoration: InputDecoration(labelText: label, isDense: true),
      onChanged: (v) => onChanged(toNum(v.replaceAll(',', ''))),
    );
  }

  @override
  Widget build(BuildContext context) {
    final books = SessionScope.of(context).books!;
    final p = Pal.of(context);
    final text = Theme.of(context).textTheme;
    final all = books.products.where((x) => x['active'] != false).toList()
      ..sort((a, b) {
        final s = toNum(b['sold_count']).compareTo(toNum(a['sold_count']));
        return s != 0 ? s : '${a['name']}'.compareTo('${b['name']}');
      });
    final cats = {for (final x in all) if ('${x['category'] ?? ''}'.isNotEmpty) '${x['category']}'}.toList()..sort();
    final q = _search.text.trim().toLowerCase();
    final shown = [
      for (final x in all)
        if ((q.isEmpty || '${x['name']}'.toLowerCase().contains(q) || '${x['barcode'] ?? ''}' == q) && (_cat.isEmpty || x['category'] == _cat)) x,
    ];
    final pages = (shown.length / 6).ceil().clamp(1, 1 << 20);
    final page = _page.clamp(0, pages - 1);
    final onPage = shown.skip(page * 6).take(6).toList();
    final width = MediaQuery.sizeOf(context).width;
    final per = width >= 900 ? 5 : (width >= 600 ? 4 : 3);
    final packs = _order.fold<num>(0, (a, id) => a + (_lines[id]?.packs ?? 0));
    return Scaffold(
      backgroundColor: Colors.transparent,
      body: Stack(children: [
        const Positioned.fill(child: GlassBackdrop()),
        SafeArea(
          bottom: false,
          child: ScrollPage(bottom: 130, children: [
            Row(children: [
              IconBox(icon: Icons.arrow_back_ios_new_rounded, label: t('Back'), onTap: () => Navigator.of(context).maybePop()),
              const SizedBox(width: 10),
              Expanded(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text(t('Stock in'), style: text.headlineSmall),
                  Text(t('Receiving goods today'), style: text.bodySmall),
                ]),
              ),
              IconBox(
                icon: Icons.add_rounded,
                label: t('New product'),
                onTap: () => Navigator.of(context).push(MaterialPageRoute(builder: (_) => const ProductForm())).then((_) => setState(() {})),
              ),
            ]),
            const SizedBox(height: 12),
            Glass(
              onTap: _supplierSheet,
              padding: const EdgeInsets.fromLTRB(14, 10, 10, 10),
              child: Row(children: [
                Expanded(
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Text(t('Supplier'), style: text.bodySmall),
                    Text(_supplier.text.trim().isEmpty ? t('Who brought it') : _supplier.text.trim(),
                        maxLines: 1, overflow: TextOverflow.ellipsis, style: TextStyle(fontWeight: FontWeight.w700, color: p.strong)),
                  ]),
                ),
                Icon(Icons.chevron_right_rounded, color: p.muted),
              ]),
            ),
            const SizedBox(height: 10),
            Row(children: [
              Expanded(child: _tool(Icons.qr_code_scanner_rounded, t('Scan'), _scan)),
              const SizedBox(width: 8),
              Expanded(child: _tool(_listen.listening ? Icons.stop_rounded : Icons.mic_none_rounded, _listen.listening ? t('Tap to stop') : t('Tap to speak'), _speak, red: true, on: _listen.listening)),
              const SizedBox(width: 8),
              Expanded(child: _tool(Icons.search_rounded, t('Search'), () => setState(() => _searching = !_searching))),
            ]),
            if (_searching) ...[
              const SizedBox(height: 10),
              TextField(
                controller: _search,
                autofocus: true,
                onChanged: (_) => setState(() => _page = 0),
                onSubmitted: (v) {
                  final hit = all.where((x) => '${x['barcode'] ?? ''}' == v.trim()).firstOrNull ?? (shown.length == 1 ? shown.first : null);
                  if (hit != null) {
                    _tap(hit, 1);
                    _search.clear();
                    setState(() {});
                  }
                },
                decoration: InputDecoration(hintText: t('Search by name or barcode'), prefixIcon: const Icon(Icons.search_rounded, size: 20)),
              ),
            ],
            if (_heard.isNotEmpty) Padding(padding: const EdgeInsets.only(top: 8), child: Text(_heard, style: text.bodySmall)),
            const SizedBox(height: 10),
            Seg<String>(
              items: {'pack': t('Cartons, bags, crates'), 'unit': t('Single units')},
              value: _mode,
              onChanged: (v) => setState(() => _mode = v),
            ),
            if (cats.isNotEmpty) ...[
              const SizedBox(height: 10),
              Wrap(spacing: 6, runSpacing: 6, children: [
                Chip2(t('All'), on: _cat.isEmpty, onTap: () => setState(() {
                  _cat = '';
                  _page = 0;
                })),
                for (final c in cats) Chip2(c, on: _cat == c, onTap: () => setState(() {
                  _cat = c;
                  _page = 0;
                })),
              ]),
            ],
            const SizedBox(height: 12),
            if (all.isEmpty)
              Glass(
                child: Column(children: [
                  Empty(t('Add products first, then take stock in.')),
                  MainButton(
                    label: t('Add product'),
                    icon: Icons.add_rounded,
                    onTap: () => Navigator.of(context).push(MaterialPageRoute(builder: (_) => const ProductForm())).then((_) => setState(() {})),
                  ),
                ]),
              )
            else
              GridView.builder(
                shrinkWrap: true,
                physics: const NeverScrollableScrollPhysics(),
                itemCount: onPage.length,
                gridDelegate: SliverGridDelegateWithFixedCrossAxisCount(crossAxisCount: per, mainAxisSpacing: 10, crossAxisSpacing: 10, mainAxisExtent: 122),
                itemBuilder: (context, i) => _InTile(
                  product: onPage[i],
                  line: _lines['${onPage[i]['id']}'],
                  onTap: books.readOnly ? null : () => _tap(onPage[i], 1),
                  onMinus: books.readOnly ? null : () => _tap(onPage[i], -1),
                ),
              ),
            if (all.isNotEmpty) PageArrows(page: page, pages: pages, onChanged: (v) => setState(() => _page = v)),
            if (all.isNotEmpty) Padding(padding: const EdgeInsets.only(top: 10), child: Text('${shown.length} / ${all.length}', style: text.bodySmall)),
          ]),
        ),
        if (_listen.listening)
          Positioned(
            left: 14,
            right: 14,
            bottom: MediaQuery.paddingOf(context).bottom + (_order.isEmpty ? 14 : 86),
            child: ListeningPanel(listener: _listen, hint: t('Say it like: katoni ishirini za maji'), onStop: _listen.stop),
          ),
        if (_order.isNotEmpty)
          Positioned(
            left: 14,
            right: 14,
            bottom: MediaQuery.paddingOf(context).bottom + 14,
            child: Glass(
              blur: true,
              radius: 18,
              onTap: _review,
              padding: const EdgeInsets.fromLTRB(16, 8, 8, 8),
              child: Row(children: [
                Expanded(
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, mainAxisSize: MainAxisSize.min, children: [
                    Text('${_order.length} ${t('products')}${packs > 0 ? ', ${qty(packs)} ${t('Packs').toLowerCase()}' : ''}', style: text.bodySmall),
                    Text('TSh ${money(_total)}', style: text.titleLarge),
                  ]),
                ),
                MainButton(label: t('Save stock in'), expand: false, red: true, busy: _busy, onTap: books.readOnly ? null : _review),
              ]),
            ),
          ),
      ]),
    );
  }

  Widget _tool(IconData icon, String label, VoidCallback onTap, {bool red = false, bool on = false}) {
    final p = Pal.of(context);
    final color = on ? Colors.white : (red ? p.redText : p.strong);
    return Glass(
      onTap: onTap,
      radius: 16,
      dark: on,
      padding: const EdgeInsets.symmetric(vertical: 10),
      child: Column(mainAxisSize: MainAxisSize.min, children: [
        Icon(icon, size: 20, color: color),
        const SizedBox(height: 4),
        Text(label, style: TextStyle(fontFamily: 'Jakarta', fontWeight: FontWeight.w600, fontSize: 12.5, color: color)),
      ]),
    );
  }
}

class _InTile extends StatelessWidget {
  const _InTile({required this.product, required this.line, required this.onTap, required this.onMinus});

  final Map<String, dynamic> product;
  final _Line? line;
  final VoidCallback? onTap;
  final VoidCallback? onMinus;

  @override
  Widget build(BuildContext context) {
    final p = Pal.of(context);
    final low = Books.isLow(product);
    final packed = product['kind'] == 'pack';
    final added = line == null ? 0 : (packed && line!.packs > 0 ? line!.packs : line!.units);
    return Stack(children: [
      Positioned.fill(
        child: Glass(
          radius: 18,
          padding: const EdgeInsets.all(11),
          onTap: onTap,
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Padding(
              padding: EdgeInsets.only(right: added > 0 ? 26 : 0),
              child: Text('${product['name']}', maxLines: 2, overflow: TextOverflow.ellipsis,
                  style: TextStyle(fontFamily: 'Jakarta', fontWeight: FontWeight.w700, fontSize: 13, height: 1.2, color: p.strong)),
            ),
            const SizedBox(height: 3),
            Text('${low ? '${t('Low')}: ' : ''}${Books.stockLabel(product)}', maxLines: 2, overflow: TextOverflow.ellipsis,
                style: TextStyle(fontSize: 11, height: 1.25, fontWeight: low ? FontWeight.w600 : FontWeight.w400, color: low ? p.redText : p.muted)),
            const Spacer(),
            Padding(
              padding: EdgeInsets.only(right: added > 0 ? 28 : 0),
              child: Text(
                packed ? '${t('Per')} ${product['pack_name']} ${t('of')} ${qty(toNum(product['pack_size']))}' : '${t('Per')} ${product['unit_name']}',
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: TextStyle(fontSize: 11, color: p.muted),
              ),
            ),
          ]),
        ),
      ),
      if (added > 0) ...[
        Positioned(
          top: 8,
          right: 8,
          child: Container(
            padding: const EdgeInsets.symmetric(horizontal: 7, vertical: 2),
            decoration: BoxDecoration(color: Brand.navy, borderRadius: BorderRadius.circular(11)),
            child: Text('+${qty(added)}', style: const TextStyle(color: Colors.white, fontSize: 11.5, fontWeight: FontWeight.w700)),
          ),
        ),
        Positioned(
          right: 6,
          bottom: 6,
          child: Material(
            color: p.soft,
            borderRadius: BorderRadius.circular(9),
            child: InkWell(
              borderRadius: BorderRadius.circular(9),
              onTap: onMinus,
              child: SizedBox(width: 28, height: 28, child: Icon(Icons.remove_rounded, size: 16, color: p.strong)),
            ),
          ),
        ),
      ],
    ]);
  }
}
