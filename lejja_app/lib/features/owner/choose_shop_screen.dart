import 'package:material_ui/material_ui.dart';

import '../../core/glass.dart';
import '../../core/i18n.dart';
import '../../core/session.dart';
import '../../core/widgets.dart';

/// Staff of more than one shop pick the shop to work in. Only shops they
/// belong to are listed; the server checks again when the shop opens.
class ChooseShopScreen extends StatefulWidget {
  const ChooseShopScreen({super.key});

  @override
  State<ChooseShopScreen> createState() => _ChooseShopScreenState();
}

class _ChooseShopScreenState extends State<ChooseShopScreen> {
  final _search = TextEditingController();

  @override
  void dispose() {
    _search.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final session = SessionScope.of(context);
    final text = Theme.of(context).textTheme;
    final q = _search.text.trim().toLowerCase();
    final shops = [
      for (final s in session.shops)
        if (q.isEmpty || '${s['name']} ${s['area'] ?? ''}'.toLowerCase().contains(q)) s,
    ];
    return Scaffold(
      backgroundColor: Colors.transparent,
      body: Stack(children: [
        const Positioned.fill(child: GlassBackdrop()),
        SafeArea(
          bottom: false,
          child: ScrollPage(bottom: 40, children: [
            Row(children: [
              const LejjaLogo(size: 34),
              const SizedBox(width: 10),
              Expanded(child: Text(t('Choose a shop'), style: text.titleLarge)),
              PrefToggles(onLang: (l) => session.setLang(l), onTheme: session.toggleTheme),
              const SizedBox(width: 6),
              IconBox(icon: Icons.logout_rounded, label: t('Sign out'), size: 34, onTap: () => session.signOut()),
            ]),
            const SizedBox(height: 6),
            Text(t('You work in more than one shop. Pick the one you are in now.'), style: text.bodySmall),
            const SizedBox(height: 14),
            if (session.shops.length > 6) ...[
              TextField(
                controller: _search,
                onChanged: (_) => setState(() {}),
                decoration: InputDecoration(hintText: t('Search shops'), prefixIcon: const Icon(Icons.search_rounded, size: 20)),
              ),
              const SizedBox(height: 10),
            ],
            Glass(
              child: Column(children: [
                if (shops.isEmpty) Empty(t('No shop matches this search.')),
                for (final s in shops)
                  Line(
                    lead: Avatar(initials('${s['name']}')),
                    title: '${s['name']}',
                    subtitle: '${s['area'] ?? ''}',
                    trailing: SoftButton(label: t('Open'), onTap: () => session.switchShop('${s['id']}')),
                    onTap: () => session.switchShop('${s['id']}'),
                  ),
              ]),
            ),
          ]),
        ),
      ]),
    );
  }
}
