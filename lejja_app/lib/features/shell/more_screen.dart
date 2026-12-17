import 'package:material_ui/material_ui.dart';

import '../../core/format.dart';
import '../../core/glass.dart';
import '../../core/i18n.dart';
import '../../core/session.dart';
import '../../core/widgets.dart';
import '../close/close_screen.dart';
import '../credit/statement.dart';
import '../reports/estimates_screen.dart';
import '../reports/reports_screen.dart';
import '../sell/papers_screen.dart';
import '../sell/receipt_sheet.dart';
import '../settings/help_screen.dart';
import '../settings/plan_screen.dart';
import '../settings/settings_screen.dart';
import '../stock/stock_card.dart';

/// The fifth tab: a search over the shop's own records, then every other part of the app in groups,
/// the way phone apps keep their extra pages under More.
class MoreScreen extends StatefulWidget {
  const MoreScreen({super.key});

  @override
  State<MoreScreen> createState() => _MoreScreenState();
}

class _MoreScreenState extends State<MoreScreen> {
  final _search = TextEditingController();

  @override
  void dispose() {
    _search.dispose();
    super.dispose();
  }

  void _open(Widget page) => Navigator.of(context).push(MaterialPageRoute(builder: (_) => page));

  @override
  Widget build(BuildContext context) {
    final session = SessionScope.of(context);
    final books = session.books!;
    final text = Theme.of(context).textTheme;
    final q = _search.text.trim().toLowerCase();
    final profit = books.may('profit');
    final groups = <(String, List<(String, IconData, Widget)>)>[
      (t('Reports'), [
        if (profit) (t('Reports'), Icons.bar_chart_rounded, const _Pushed(child: ReportsScreen())),
        if (books.may('invoices') || books.may('sell')) (t('Receipts and invoices'), Icons.receipt_long_outlined, const _Pushed(child: PapersScreen())),
        if (books.may('estimates') && session.config['estimates'] != false) (t('Estimates'), Icons.trending_up_rounded, const _Pushed(child: EstimatesScreen())),
        if (books.may('close')) (t('Close the day'), Icons.point_of_sale_outlined, const CloseScreen(page: true)),
      ]),
      (t('Configuration'), [
        (t('Settings'), Icons.settings_outlined, const SettingsScreen()),
        (t('Plan'), Icons.workspace_premium_outlined, const PlanScreen()),
        (t('Help'), Icons.help_outline_rounded, const HelpScreen()),
      ]),
    ];
    return ScrollPage(children: [
      Text(t('More'), style: text.headlineMedium),
      const SizedBox(height: 12),
      TextField(
        controller: _search,
        onChanged: (_) => setState(() {}),
        textInputAction: TextInputAction.search,
        decoration: InputDecoration(
          hintText: t('Search products, customers, receipts'),
          prefixIcon: const Icon(Icons.search_rounded, size: 20),
          suffixIcon: q.isEmpty
              ? null
              : IconButton(
                  icon: const Icon(Icons.close_rounded, size: 18),
                  tooltip: t('Clear'),
                  onPressed: () => setState(_search.clear),
                ),
        ),
      ),
      const SizedBox(height: 12),
      if (q.length >= 2) ..._results(context, q, groups) else
        for (final (label, items) in groups)
          if (items.isNotEmpty)
            Section(
              title: label,
              child: Column(children: [
                for (final (name, icon, page) in items) Line(lead: Icon(icon, size: 20), title: name, onTap: () => _open(page), trailing: const Icon(Icons.chevron_right_rounded)),
              ]),
            ),
    ]);
  }

  List<Widget> _results(BuildContext context, String q, List<(String, List<(String, IconData, Widget)>)> groups) {
    final books = SessionScope.of(context).books!;
    final digits = q.replaceAll(RegExp(r'\D'), '');
    final pages = [for (final (_, items) in groups) for (final item in items) if (item.$1.toLowerCase().contains(q)) item];
    final products = books.products
        .where((p) => p['active'] != false && ('${p['name']}'.toLowerCase().contains(q) || '${p['barcode'] ?? ''}' == q || '${p['category'] ?? ''}'.toLowerCase().contains(q)))
        .take(6)
        .toList();
    final customers = books.may('credit')
        ? books.customers
            .where((c) => c['active'] != false && ('${c['name']}'.toLowerCase().contains(q) || (digits.length >= 4 && '${c['phone'] ?? ''}'.contains(digits))))
            .take(5)
            .toList()
        : const <Map<String, dynamic>>[];
    final number = q.startsWith('#') ? q.substring(1) : q;
    final receipts = RegExp(r'^\d+$').hasMatch(number) ? books.sales.where((s) => '${s['number']}' == number).take(3).toList() : const <Map<String, dynamic>>[];
    if (pages.isEmpty && products.isEmpty && customers.isEmpty && receipts.isEmpty) return [Empty(t('Nothing found'))];
    return [
      if (pages.isNotEmpty)
        Section(
          title: t('Pages'),
          child: Column(children: [for (final (name, icon, page) in pages) Line(lead: Icon(icon, size: 20), title: name, onTap: () => _open(page))]),
        ),
      if (products.isNotEmpty)
        Section(
          title: t('Products'),
          child: Column(children: [
            for (final p in products)
              Line(title: '${p['name']}', subtitle: '${p['stock_label'] ?? ''}', onTap: () => _open(StockCard(productId: '${p['id']}'))),
          ]),
        ),
      if (customers.isNotEmpty)
        Section(
          title: t('Customers'),
          child: Column(children: [
            for (final c in customers) Line(title: '${c['name']}', subtitle: '${c['phone'] ?? ''}', onTap: () => _open(Statement(customerId: '${c['id']}'))),
          ]),
        ),
      if (receipts.isNotEmpty)
        Section(
          title: t('Receipts'),
          child: Column(children: [
            for (final s in receipts) Line(title: '#${s['number']}', trailing: Text('TSh ${money(s['total'])}'), onTap: () => showReceipt(context, s)),
          ]),
        ),
    ];
  }
}

/// A tab screen opened on its own page from More, with a way back.
class _Pushed extends StatelessWidget {
  const _Pushed({required this.child});

  final Widget child;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: Colors.transparent,
      body: Stack(children: [
        const Positioned.fill(child: GlassBackdrop()),
        SafeArea(
          bottom: false,
          child: Column(children: [
            Padding(
              padding: const EdgeInsets.fromLTRB(14, 8, 14, 0),
              child: Align(
                alignment: Alignment.centerLeft,
                child: IconBox(icon: Icons.arrow_back_ios_new_rounded, label: t('Back'), onTap: () => Navigator.of(context).maybePop()),
              ),
            ),
            Expanded(child: child),
          ]),
        ),
      ]),
    );
  }
}
