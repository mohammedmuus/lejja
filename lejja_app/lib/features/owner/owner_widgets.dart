import 'package:material_ui/material_ui.dart';

import '../../core/format.dart';
import '../../core/i18n.dart';
import '../../core/theme.dart';
import '../../core/widgets.dart';

/// One shop in the owner's list: its figures, a bar against the best shop, and an Open button.
class ShopLine extends StatelessWidget {
  const ShopLine({super.key, required this.shop, required this.top, required this.onOpen});

  final Map<String, dynamic> shop;
  final num top;
  final VoidCallback onOpen;

  @override
  Widget build(BuildContext context) {
    final p = Pal.of(context);
    final text = Theme.of(context).textTheme;
    final sales = (shop['sales'] as num?) ?? 0;
    final net = (shop['net_profit'] as num?) ?? 0;
    final share = top > 0 ? (sales / top).clamp(0.0, 1.0).toDouble() : 0.0;
    return Container(
      padding: const EdgeInsets.symmetric(vertical: 10),
      decoration: BoxDecoration(border: Border(bottom: BorderSide(color: p.line))),
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        Row(children: [
          Expanded(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text('${shop['name']}', maxLines: 1, overflow: TextOverflow.ellipsis,
                  style: TextStyle(fontFamily: 'Jakarta', fontWeight: FontWeight.w700, fontSize: 14, color: p.strong)),
              Text('${shop['area'] ?? ''}${shop['state'] != 'active' ? ', ${t('closed')}' : ''}', style: text.bodySmall, maxLines: 1, overflow: TextOverflow.ellipsis),
            ]),
          ),
          SoftButton(label: t('Open'), onTap: shop['state'] == 'active' ? onOpen : null),
        ]),
        const SizedBox(height: 8),
        Row(children: [
          Expanded(child: _Figure(label: t('Sales'), value: money(sales))),
          Expanded(child: _Figure(label: t('Expenses'), value: money(shop['expenses'] as num?))),
          Expanded(child: _Figure(label: t('Net profit'), value: money(net), color: net < 0 ? p.redText : null)),
        ]),
        const SizedBox(height: 6),
        ClipRRect(
          borderRadius: BorderRadius.circular(4),
          child: LinearProgressIndicator(value: share, minHeight: 6, backgroundColor: p.soft, color: p.green),
        ),
      ]),
    );
  }
}

class _Figure extends StatelessWidget {
  const _Figure({required this.label, required this.value, this.color});

  final String label;
  final String value;
  final Color? color;

  @override
  Widget build(BuildContext context) {
    final p = Pal.of(context);
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      Text(label, style: TextStyle(fontFamily: 'Jakarta', fontSize: 11, color: p.muted)),
      FittedBox(
        fit: BoxFit.scaleDown,
        alignment: Alignment.centerLeft,
        child: Text(value, style: TextStyle(fontFamily: 'Jakarta', fontSize: 13.5, fontWeight: FontWeight.w700, color: color ?? p.strong)),
      ),
    ]);
  }
}

/// Previous and next page, with the page number between.
class Pager extends StatelessWidget {
  const Pager({super.key, required this.page, required this.pages, required this.onPage});

  final int page;
  final int pages;
  final ValueChanged<int> onPage;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(top: 10),
      child: Row(children: [
        IconBox(icon: Icons.chevron_left_rounded, label: t('Previous'), size: 34, onTap: page > 1 ? () => onPage(page - 1) : () {}),
        Expanded(child: Center(child: Text('${t('Page')} $page / $pages', style: Theme.of(context).textTheme.bodySmall))),
        IconBox(icon: Icons.chevron_right_rounded, label: t('Next'), size: 34, onTap: page < pages ? () => onPage(page + 1) : () {}),
      ]),
    );
  }
}

/// Sales after returns, one bar per day (or week), drawn to fit the width.
class TrendBars extends StatelessWidget {
  const TrendBars({super.key, required this.points});

  final List<Map<String, dynamic>> points;

  @override
  Widget build(BuildContext context) {
    final p = Pal.of(context);
    final values = [for (final x in points) ((x['net'] as num?) ?? 0).toDouble()];
    final top = values.fold<double>(0, (a, b) => b > a ? b : a);
    final best = top > 0 ? values.indexOf(top) : -1;
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      SizedBox(
        height: 120,
        child: Row(crossAxisAlignment: CrossAxisAlignment.end, children: [
          for (var i = 0; i < values.length; i++)
            Expanded(
              child: Padding(
                padding: EdgeInsets.symmetric(horizontal: values.length > 40 ? .5 : 1.5),
                child: FractionallySizedBox(
                  heightFactor: top > 0 ? (values[i] / top).clamp(.02, 1.0) : .02,
                  alignment: Alignment.bottomCenter,
                  child: Container(decoration: BoxDecoration(color: i == best ? p.green : p.pill.withValues(alpha: .75), borderRadius: BorderRadius.circular(3))),
                ),
              ),
            ),
        ]),
      ),
      const SizedBox(height: 6),
      Row(children: [
        Text('${points.first['day']}', style: Theme.of(context).textTheme.bodySmall),
        const Spacer(),
        if (best >= 0) Text('${t('Best')}: ${money(top)}', style: Theme.of(context).textTheme.bodySmall),
        const Spacer(),
        Text('${points.last['day']}', style: Theme.of(context).textTheme.bodySmall),
      ]),
    ]);
  }
}

/// Expenses by kind as bars across the width.
class SplitBars extends StatelessWidget {
  const SplitBars({super.key, required this.items});

  final List<Map<String, dynamic>> items;

  @override
  Widget build(BuildContext context) {
    final p = Pal.of(context);
    final top = items.map((e) => (e['amount'] as num?) ?? 0).fold<num>(0, (a, b) => b > a ? b : a);
    return Column(children: [
      for (final e in items)
        Padding(
          padding: const EdgeInsets.only(bottom: 8),
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            Row(children: [
              Expanded(child: Text(t('${e['name']}'), style: Theme.of(context).textTheme.bodySmall, maxLines: 1, overflow: TextOverflow.ellipsis)),
              Text(money(e['amount'] as num?), style: Theme.of(context).textTheme.labelMedium),
            ]),
            const SizedBox(height: 4),
            ClipRRect(
              borderRadius: BorderRadius.circular(4),
              child: LinearProgressIndicator(
                value: top > 0 ? (((e['amount'] as num?) ?? 0) / top).clamp(0.0, 1.0).toDouble() : 0,
                minHeight: 7,
                backgroundColor: p.soft,
                color: p.amber,
              ),
            ),
          ]),
        ),
    ]);
  }
}
