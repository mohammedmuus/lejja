import 'package:material_ui/material_ui.dart';

import '../../core/books.dart';
import '../../core/format.dart';
import '../../core/i18n.dart';
import '../../core/session.dart';
import '../../core/theme.dart';
import '../../core/widgets.dart';
import 'product_form.dart';
import 'stock_card.dart';
import 'stock_in.dart';

class StockScreen extends StatefulWidget {
  const StockScreen({super.key});

  @override
  State<StockScreen> createState() => _StockScreenState();
}

class _StockScreenState extends State<StockScreen> {
  final _search = TextEditingController();
  String _show = 'all';
  int _page = 0;

  @override
  void dispose() {
    _search.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final books = SessionScope.of(context).books!;
    final p = Pal.of(context);
    final active = books.products.where((x) => x['active'] != false).toList();
    num value = 0;
    for (final x in active) {
      final size = x['kind'] == 'pack' ? toNum(x['pack_size']) : 1;
      final units = toInt(x['sealed']) * size + toNum(x['loose']);
      if (units > 0) value += units * toNum(x['avg_cost']);
    }
    final low = active.where(Books.isLow).toList();
    final q = _search.text.trim().toLowerCase();
    var rows = _show == 'low' ? low : (_show == 'hidden' ? books.products.where((x) => x['active'] == false).toList() : active);
    if (q.isNotEmpty) rows = rows.where((x) => '${x['name']}'.toLowerCase().contains(q) || '${x['barcode']}' == q).toList();
    rows.sort((a, b) => '${a['name']}'.compareTo('${b['name']}'));
    final canEdit = books.isOwner || books.may('prices') || books.may('adjust');
    return ScrollPage(
      onRefresh: books.sync,
      children: [
        Text(t('Stock'), style: Theme.of(context).textTheme.headlineMedium),
        Text(t('Sealed packs and loose units are counted apart, so the shelf and the books agree.'), style: Theme.of(context).textTheme.bodySmall),
        const SizedBox(height: 12),
        Row(children: [
          Expanded(
            child: MainButton(
              label: t('Stock in'),
              icon: Icons.add_rounded,
              onTap: books.readOnly ? null : () => Navigator.of(context).push(MaterialPageRoute(builder: (_) => const StockIn())),
            ),
          ),
          if (canEdit) ...[
            const SizedBox(width: 8),
            SoftButton(label: t('Add product'), icon: Icons.inventory_2_outlined, onTap: () => Navigator.of(context).push(MaterialPageRoute(builder: (_) => const ProductForm()))),
          ],
        ]),
        const SizedBox(height: 12),
        StatGrid(children: [
          Stat(label: t('Stock at cost'), value: 'TSh ${money(value)}', dark: true),
          Stat(label: t('Running low'), value: '${low.length}', valueColor: low.isEmpty ? null : p.redText, onTap: () => setState(() {
            _show = 'low';
            _page = 0;
          })),
        ]),
        TextField(
          controller: _search,
          onChanged: (_) => setState(() => _page = 0),
          decoration: InputDecoration(hintText: t('Find product'), prefixIcon: const Icon(Icons.search_rounded, size: 20)),
        ),
        const SizedBox(height: 10),
        Align(
          alignment: Alignment.centerLeft,
          child: Seg<String>(items: {'all': t('All'), 'low': t('Low'), 'hidden': t('Hidden')}, value: _show, onChanged: (v) => setState(() {
            _show = v;
            _page = 0;
          })),
        ),
        const SizedBox(height: 10),
        Section(
          title: t('Products'),
          child: rows.isEmpty
              ? Empty(t('No products here.'))
              : Column(children: [
                  for (final x in rows.skip(_page.clamp(0, ((rows.length - 1) ~/ 10).clamp(0, 1 << 20)) * 10).take(10))
                    Line(
                      title: '${x['name']}',
                      subtitle: x['kind'] == 'pack' ? '${x['pack_name']} ${t('of')} ${qty(toNum(x['pack_size']))} ${x['unit_name']}' : '${x['unit_name']}',
                      trailing: Books.isLow(x) ? Chip2(Books.stockLabel(x), tone: Tone.red) : Text(Books.stockLabel(x), style: TextStyle(color: p.strong, fontWeight: FontWeight.w600)),
                      onTap: () => Navigator.of(context).push(MaterialPageRoute(builder: (_) => StockCard(productId: '${x['id']}'))),
                    ),
                  PageArrows(page: _page.clamp(0, ((rows.length - 1) ~/ 10).clamp(0, 1 << 20)), pages: (rows.length / 10).ceil(), onChanged: (v) => setState(() => _page = v)),
                ]),
        ),
      ],
    );
  }
}
