import 'dart:async';

import 'package:material_ui/material_ui.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../core/api.dart';
import '../../core/format.dart';
import '../../core/glass.dart';
import '../../core/i18n.dart';
import '../../core/session.dart';
import '../../core/theme.dart';
import '../../core/widgets.dart';
import '../settings/help_screen.dart';
import 'owner_staff_screen.dart';
import 'owner_widgets.dart';

/// What an owner sees first: every shop at a glance, with search, pages,
/// charts, stock and expenses, and the detailed PDF.
class OwnerHome extends StatefulWidget {
  const OwnerHome({super.key});

  @override
  State<OwnerHome> createState() => _OwnerHomeState();
}

class _OwnerHomeState extends State<OwnerHome> {
  final _search = TextEditingController();
  Map<String, dynamic>? _data;
  String _span = 'month';
  int _page = 1;
  bool _loading = true;
  bool _pdf = false;
  String? _error;
  Timer? _typing;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted) return;
      final session = SessionScope.read(context);
      if (session.flash != null) {
        say(context, session.flash!);
        session.flash = null;
      }
    });
    _load();
  }

  @override
  void dispose() {
    _typing?.cancel();
    _search.dispose();
    super.dispose();
  }

  Future<void> _load() async {
    final session = SessionScope.read(context);
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final data = await session.api.get('/owner/overview/', query: {'span': _span, 'q': _search.text.trim(), 'page': '$_page'});
      if (mounted) setState(() => _data = data);
    } on ApiError catch (e) {
      if (mounted) setState(() => _error = e.message);
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  void _searchChanged(String _) {
    _typing?.cancel();
    _typing = Timer(const Duration(milliseconds: 400), () {
      _page = 1;
      _load();
    });
  }

  Future<void> _report() async {
    final session = SessionScope.read(context);
    setState(() => _pdf = true);
    try {
      final res = await session.api.post('/owner/report/', body: {'span': _span});
      await launchUrl(Uri.parse('${res['url']}'), mode: LaunchMode.externalApplication);
    } on ApiError catch (e) {
      if (mounted) say(context, e.message, error: true);
    } finally {
      if (mounted) setState(() => _pdf = false);
    }
  }

  Future<void> _addShop() async {
    final added = await Navigator.of(context).push<bool>(MaterialPageRoute(builder: (_) => const AddShopScreen()));
    if (added == true) {
      if (!mounted) return;
      await SessionScope.read(context).refreshShops();
      _load();
    }
  }

  void _open(Widget page) => Navigator.of(context).push(MaterialPageRoute(builder: (_) => page)).then((_) => _load());

  @override
  Widget build(BuildContext context) {
    final session = SessionScope.of(context);
    final text = Theme.of(context).textTheme;
    final p = Pal.of(context);
    final data = _data;
    final totals = (data?['totals'] as Map?)?.cast<String, dynamic>() ?? const {};
    final shops = ((data?['shops'] as List?) ?? const []).whereType<Map<String, dynamic>>().toList();
    final paging = (data?['paging'] as Map?)?.cast<String, dynamic>() ?? const {};
    final spans = ((data?['spans'] as List?) ?? const []).whereType<Map<String, dynamic>>().toList();
    final trend = ((data?['trend'] as List?) ?? const []).whereType<Map<String, dynamic>>().toList();
    final expenses = ((data?['expenses'] as List?) ?? const []).whereType<Map<String, dynamic>>().toList();
    final plan = (data?['plan'] as Map?)?.cast<String, dynamic>() ?? const {};
    final pages = (paging['pages'] as int?) ?? 1;
    return Scaffold(
      backgroundColor: Colors.transparent,
      body: Stack(children: [
        const Positioned.fill(child: GlassBackdrop()),
        SafeArea(
          bottom: false,
          child: ScrollPage(onRefresh: _load, bottom: 40, children: [
            Row(children: [
              const LejjaLogo(size: 34),
              const SizedBox(width: 10),
              Expanded(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text(t('All your shops'), style: text.titleLarge, maxLines: 1, overflow: TextOverflow.ellipsis),
                  Text(session.name, style: text.bodySmall, maxLines: 1, overflow: TextOverflow.ellipsis),
                ]),
              ),
              PrefToggles(onLang: (l) => session.setLang(l), onTheme: session.toggleTheme),
              const SizedBox(width: 6),
              IconBox(icon: Icons.logout_rounded, label: t('Sign out'), size: 34, onTap: () => session.signOut()),
            ]),
            const SizedBox(height: 14),
            if (spans.isNotEmpty)
              Align(
                alignment: Alignment.centerLeft,
                child: Seg<String>(
                  items: {for (final s in spans) '${s['key']}': '${s['label']}'},
                  value: _span,
                  onChanged: (v) {
                    _span = v;
                    _page = 1;
                    _load();
                  },
                ),
              ),
            const SizedBox(height: 12),
            if (_error != null) Glass(child: Text(_error!, style: text.bodySmall)),
            if (data == null && _loading) const Padding(padding: EdgeInsets.all(40), child: Center(child: CircularProgressIndicator())),
            if (data != null) ...[
              StatGrid(children: [
                Stat(label: t('Sales'), value: money(totals['sales'] as num?), note: '${totals['count'] ?? 0} ${t('receipts')}', dark: true),
                Stat(label: t('Net profit'), value: money(totals['net_profit'] as num?), note: '${t('Gross profit')} ${money(totals['profit'] as num?)}'),
                Stat(label: t('Expenses'), value: money(totals['expenses'] as num?)),
                Stat(label: t('Stock value'), value: money(totals['stock_value'] as num?), note: '${totals['low'] ?? 0} ${t('running low')}'),
              ]),
              Row(children: [
                Expanded(child: SoftButton(label: t('Download PDF'), icon: Icons.picture_as_pdf_outlined, onTap: _pdf ? null : _report)),
                const SizedBox(width: 8),
                Expanded(child: SoftButton(label: t('Add a shop'), icon: Icons.add_business_outlined, onTap: _addShop)),
              ]),
              const SizedBox(height: 8),
              Row(children: [
                Expanded(
                  child: SoftButton(
                    label: '${t('Staff')} (${data['staff_count'] ?? 0})',
                    icon: Icons.people_outline_rounded,
                    onTap: () => _open(const OwnerStaffScreen()),
                  ),
                ),
                const SizedBox(width: 8),
                Expanded(child: SoftButton(label: t('Help'), icon: Icons.help_outline_rounded, onTap: () => _open(const HelpScreen()))),
              ]),
              const SizedBox(height: 12),
              if (plan.isNotEmpty)
                Padding(
                  padding: const EdgeInsets.only(bottom: 12),
                  child: Glass(
                    padding: const EdgeInsets.fromLTRB(14, 10, 14, 10),
                    child: Row(children: [
                      Icon(Icons.workspace_premium_outlined, size: 18, color: p.strong),
                      const SizedBox(width: 8),
                      Expanded(child: Text('${plan['trial'] == true ? t('Trial') : t('Plan')}: ${plan['days_left'] ?? 0} ${t('days left')}. ${t('Your plan covers your shops up to its limit.')}', style: text.bodySmall)),
                    ]),
                  ),
                ),
              Section(
                title: t('Shops'),
                child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                  TextField(
                    controller: _search,
                    onChanged: _searchChanged,
                    textInputAction: TextInputAction.search,
                    decoration: InputDecoration(hintText: t('Search shops'), prefixIcon: const Icon(Icons.search_rounded, size: 20)),
                  ),
                  const SizedBox(height: 6),
                  if (shops.isEmpty) Empty(t('No shop matches this search.')),
                  for (final s in shops)
                    ShopLine(
                      shop: s,
                      top: shops.map((x) => (x['sales'] as num?) ?? 0).fold<num>(0, (a, b) => b > a ? b : a),
                      onOpen: () => session.switchShop('${s['id']}'),
                    ),
                  if (pages > 1)
                    Pager(
                      page: _page,
                      pages: pages,
                      onPage: (n) {
                        _page = n;
                        _load();
                      },
                    ),
                ]),
              ),
              if (trend.length > 1) Section(title: t('Sales by day'), child: TrendBars(points: trend)),
              if (expenses.isNotEmpty) Section(title: t('Expenses by kind'), child: SplitBars(items: expenses)),
              Section(
                title: t('Stock'),
                child: Column(children: [
                  for (final s in shops)
                    Line(
                      title: '${s['name']}',
                      subtitle: '${s['products'] ?? 0} ${t('products')}${(s['low'] as num? ?? 0) > 0 ? ', ${s['low']} ${t('running low')}: ${(s['low_items'] as List? ?? const []).join(', ')}' : ''}',
                      trailing: Text(money(s['stock_value'] as num?), style: text.labelLarge),
                    ),
                ]),
              ),
              Section(
                title: t('Customers owe'),
                child: Line(title: t('All shops'), trailing: Text(money(totals['owed'] as num?), style: text.labelLarge)),
              ),
            ],
          ]),
        ),
      ]),
    );
  }
}

/// A new shop for the same owner, under the same plan.
class AddShopScreen extends StatefulWidget {
  const AddShopScreen({super.key});

  @override
  State<AddShopScreen> createState() => _AddShopScreenState();
}

class _AddShopScreenState extends State<AddShopScreen> {
  final _name = TextEditingController();
  final _area = TextEditingController();
  String _sells = 'both';
  bool _busy = false;

  @override
  void dispose() {
    _name.dispose();
    _area.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    final session = SessionScope.read(context);
    setState(() => _busy = true);
    try {
      await session.api.post('/shops/', body: {'name': _name.text.trim(), 'area': _area.text.trim(), 'sells': _sells});
      if (mounted) {
        say(context, t('Saved.'));
        Navigator.of(context).pop(true);
      }
    } on ApiError catch (e) {
      if (mounted) say(context, e.message, error: true);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return SubPage(title: t('Add a shop'), subtitle: t('Your plan covers your shops up to its limit.'), children: [
      Glass(
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          Field(label: t('Shop name'), controller: _name),
          Field(label: t('Area'), controller: _area, hint: 'Kariakoo, Dar es Salaam'),
          Text(t('You sell'), style: Theme.of(context).textTheme.labelMedium),
          const SizedBox(height: 6),
          Align(
            alignment: Alignment.centerLeft,
            child: Seg<String>(items: {'retail': t('Retail'), 'wholesale': t('Wholesale'), 'both': t('Both')}, value: _sells, onChanged: (v) => setState(() => _sells = v)),
          ),
          const SizedBox(height: 14),
          MainButton(label: t('Save'), icon: Icons.check_rounded, busy: _busy, onTap: _save),
        ]),
      ),
    ]);
  }
}
