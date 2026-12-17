import 'dart:io';

import 'package:material_ui/material_ui.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../core/books.dart';
import '../../core/config.dart';
import '../../core/glass.dart';
import '../../core/i18n.dart';
import '../../core/session.dart';
import '../../core/theme.dart';
import '../../core/widgets.dart';
import '../credit/credit_screen.dart';
import '../expense/expense_screen.dart';
import '../sell/sell_screen.dart';
import '../settings/settings_screen.dart';
import '../stock/pick_screen.dart';
import '../stock/stock_screen.dart';
import 'more_screen.dart';
import 'unlock_offer.dart';

class _Tab {
  const _Tab(this.label, this.icon, this.screen);

  final String label;
  final IconData icon;
  final Widget screen;
}

/// The signed in app: a top bar with the shop, the screen, and the bottom
/// bar whose bubble and red dot glide to the chosen item. No menu button.
class Shell extends StatefulWidget {
  const Shell({super.key});

  @override
  State<Shell> createState() => _ShellState();
}

class _ShellState extends State<Shell> {
  int _index = 0;

  /// Versions already offered in this run of the app, so the question comes once and not after every sync.
  static final Set<String> _offered = {};

  /// After a sync, when a newer Android app is on offer, asks once whether to get it. Installing over the old app keeps the shop's data.
  void _offerUpdate(Books books) {
    if (!Platform.isAndroid) return;
    final version = '${books.latestApp['version'] ?? ''}';
    final url = '${books.latestApp['url'] ?? ''}';
    if (version.isEmpty || !url.startsWith('https://') || _offered.contains(version) || !Session.newer(version, AppConfig.version)) return;
    _offered.add(version);
    WidgetsBinding.instance.addPostFrameCallback((_) async {
      if (!mounted) return;
      final go = await showDialog<bool>(
        context: context,
        builder: (d) => AlertDialog(
          title: Text(t('A new version of Lejja is ready')),
          content: Text('${t('Version')} $version. ${t('Install it over this one. Your shop stays as it is, nothing needs to be uninstalled.')}'),
          actions: [
            TextButton(onPressed: () => Navigator.pop(d, false), child: Text(t('Later'))),
            TextButton(onPressed: () => Navigator.pop(d, true), child: Text(t('Update'))),
          ],
        ),
      );
      if (go == true) await launchUrl(Uri.parse(url), mode: LaunchMode.externalApplication);
    });
  }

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
      if (session.offerUnlock) offerUnlock(context);
      if (SessionScope.read(context).books?.may('stock') ?? false) offerProductPicker(context);
    });
  }

  @override
  Widget build(BuildContext context) {
    final session = SessionScope.of(context);
    final books = session.books!;
    return ListenableBuilder(
      listenable: books,
      builder: (context, _) {
        if (!books.syncing) _offerUpdate(books);
        // Each tab shows only when the owner gave this person that menu; the server refuses the rest anyway.
        final tabs = [
          if (books.may('sell')) _Tab(t('Sell'), Icons.shopping_bag_outlined, const SellScreen()),
          if (books.may('expenses')) _Tab(t('Expense'), Icons.account_balance_wallet_outlined, const ExpenseScreen()),
          if (books.may('stock')) _Tab(t('Stock'), Icons.inventory_2_outlined, const StockScreen()),
          if (books.may('customers')) _Tab(t('Credit'), Icons.person_add_alt_outlined, const CreditScreen()),
          // Reports, Estimates, Close the day, Settings and search live under More, as phone apps do.
          _Tab(t('More'), Icons.more_horiz_rounded, const MoreScreen()),
        ];
        final index = _index.clamp(0, tabs.length - 1);
        // The back gesture on another tab returns to Sell first; on Sell it leaves the app as usual.
        return PopScope(
          canPop: index == 0,
          onPopInvokedWithResult: (didPop, _) {
            if (!didPop && index != 0) setState(() => _index = 0);
          },
          child: Scaffold(
          backgroundColor: Colors.transparent,
          extendBody: true,
          body: Stack(children: [
            const Positioned.fill(child: GlassBackdrop()),
            SafeArea(
              bottom: false,
              child: Column(children: [
                _TopBar(books: books),
                SizedBox(
                  height: 2,
                  child: AnimatedOpacity(
                    opacity: books.syncing ? 1 : 0,
                    duration: const Duration(milliseconds: 200),
                    child: LinearProgressIndicator(minHeight: 2, backgroundColor: Colors.transparent, color: Pal.of(context).redText),
                  ),
                ),
                if (books.readOnly) _Banner(text: t('Your plan has ended, so the shop is read only. Pay for the plan to keep recording sales.')),
                if (books.refused.isNotEmpty) _Refused(books: books),
                Expanded(child: IndexedStack(index: index, children: [for (final tab in tabs) tab.screen])),
              ]),
            ),
          ]),
          bottomNavigationBar: _BottomBar(
            items: tabs,
            index: index,
            onTap: (i) => setState(() => _index = i),
          ),
        ));
      },
    );
  }
}

class _TopBar extends StatelessWidget {
  const _TopBar({required this.books});

  final Books books;

  @override
  Widget build(BuildContext context) {
    final session = SessionScope.of(context);
    final p = Pal.of(context);
    final status = !books.online
        ? Chip2(t('Offline'), tone: Tone.amber)
        : books.waiting > 0
            ? Chip2('${books.waiting} ${t('waiting')}', tone: Tone.amber, onTap: books.sync)
            : null;
    return Padding(
      padding: const EdgeInsets.fromLTRB(14, 8, 14, 8),
      child: Row(children: [
        const LejjaLogo(size: 34),
        const SizedBox(width: 10),
        Expanded(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text('Lejja', style: TextStyle(fontFamily: 'Jakarta', fontWeight: FontWeight.w800, fontSize: 16, color: p.strong)),
            Text('${books.shop['name'] ?? ''}', maxLines: 1, overflow: TextOverflow.ellipsis, style: Theme.of(context).textTheme.bodySmall),
          ]),
        ),
        ?status,
        if (session.manyShops) ...[
          const SizedBox(width: 6),
          IconBox(icon: Icons.storefront_outlined, label: session.isOwner ? t('All shops') : t('Change shop'), size: 34, onTap: session.showShops),
        ],
        const SizedBox(width: 6),
        PrefToggles(onLang: (l) => session.setLang(l), onTheme: session.toggleTheme),
        const SizedBox(width: 6),
        IconBox(
          icon: Icons.settings_outlined,
          label: t('Settings'),
          size: 34,
          onTap: () => Navigator.of(context).push(MaterialPageRoute(builder: (_) => const SettingsScreen())),
        ),
      ]),
    );
  }
}

class _Banner extends StatelessWidget {
  const _Banner({required this.text});

  final String text;

  @override
  Widget build(BuildContext context) {
    final p = Pal.of(context);
    return Container(
      margin: const EdgeInsets.fromLTRB(14, 0, 14, 8),
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(color: p.redText.withValues(alpha: .1), borderRadius: BorderRadius.circular(14)),
      child: Text(text, style: TextStyle(color: p.redText, fontSize: 12.5, fontWeight: FontWeight.w600)),
    );
  }
}

/// Records the server would not take, such as a void by someone who is not the owner.
class _Refused extends StatelessWidget {
  const _Refused({required this.books});

  final Books books;

  @override
  Widget build(BuildContext context) {
    final first = books.refused.first;
    return Container(
      margin: const EdgeInsets.fromLTRB(14, 0, 14, 8),
      child: Glass(
        padding: const EdgeInsets.fromLTRB(12, 8, 6, 8),
        child: Row(children: [
          const Icon(Icons.error_outline_rounded, color: Brand.red, size: 18),
          const SizedBox(width: 8),
          Expanded(child: Text('${t('Not saved on the server')}: ${first['error']}', style: Theme.of(context).textTheme.bodySmall)),
          TextButton(onPressed: () => books.dismiss('${first['id']}'), child: Text(t('OK'))),
        ]),
      ),
    );
  }
}

class _BottomBar extends StatelessWidget {
  const _BottomBar({required this.items, required this.index, required this.onTap});

  final List<_Tab> items;
  final int index;
  final ValueChanged<int> onTap;

  @override
  Widget build(BuildContext context) {
    final p = Pal.of(context);
    final bottom = MediaQuery.paddingOf(context).bottom;
    return Padding(
      padding: EdgeInsets.fromLTRB(10, 0, 10, bottom + 10),
      child: Center(
        heightFactor: 1,
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 560),
          child: Glass(
            blur: true,
            radius: 22,
            padding: const EdgeInsets.symmetric(horizontal: 4),
            child: SizedBox(
              height: 62,
              child: LayoutBuilder(builder: (context, box) {
                final w = box.maxWidth / items.length;
                final centre = w * index + w / 2;
                const curve = Cubic(.22, 1, .36, 1);
                const time = Duration(milliseconds: 1100);
                return Stack(children: [
                  AnimatedPositioned(
                    duration: time,
                    curve: curve,
                    left: centre - 28,
                    top: 6,
                    child: Container(
                      width: 56,
                      height: 44,
                      decoration: BoxDecoration(
                        color: p.dark ? const Color(0x2EFFFFFF) : const Color(0xE6FFFFFF),
                        borderRadius: BorderRadius.circular(15),
                        boxShadow: const [BoxShadow(color: Color(0x330B1630), blurRadius: 18, offset: Offset(0, 8), spreadRadius: -12)],
                      ),
                    ),
                  ),
                  AnimatedPositioned(
                    duration: time,
                    curve: curve,
                    left: centre - 7,
                    bottom: 5,
                    child: Container(
                      width: 14,
                      height: 4,
                      decoration: BoxDecoration(
                        color: Brand.red,
                        borderRadius: BorderRadius.circular(2),
                        boxShadow: const [BoxShadow(color: Color(0x8CC8102E), blurRadius: 10)],
                      ),
                    ),
                  ),
                  Row(children: [
                    for (var i = 0; i < items.length; i++)
                      Expanded(
                        child: Semantics(
                          selected: i == index,
                          button: true,
                          label: items[i].label,
                          child: GestureDetector(
                            behavior: HitTestBehavior.opaque,
                            onTap: () => onTap(i),
                            child: AnimatedDefaultTextStyle(
                              duration: const Duration(milliseconds: 600),
                              style: TextStyle(fontFamily: 'Jakarta', fontSize: 10.5, fontWeight: FontWeight.w600, color: i == index ? p.strong : p.muted),
                              child: Column(mainAxisAlignment: MainAxisAlignment.center, children: [
                                Icon(items[i].icon, size: 21, color: i == index ? p.strong : p.muted),
                                const SizedBox(height: 2),
                                Text(items[i].label, maxLines: 1, overflow: TextOverflow.ellipsis),
                              ]),
                            ),
                          ),
                        ),
                      ),
                  ]),
                ]);
              }),
            ),
          ),
        ),
      ),
    );
  }
}
