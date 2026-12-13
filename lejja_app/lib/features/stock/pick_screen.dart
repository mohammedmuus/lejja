import 'package:material_ui/material_ui.dart';

import '../../core/api.dart';
import '../../core/books.dart';
import '../../core/i18n.dart';
import '../../core/session.dart';
import '../../core/theme.dart';
import '../../core/widgets.dart';

/// Shows the first-screen product picker once, for the owner of a shop with no products yet.
Future<void> offerProductPicker(BuildContext context) async {
  final books = SessionScope.read(context).books;
  if (books == null || !books.isOwner || books.readOnly) return;
  if (await books.db.meta('picked') == '1') return;
  // Wait for the first sync so a shop that already has products on the server is not asked.
  for (var i = 0; i < 30 && (books.syncing || books.lastSync == null); i++) {
    await Future<void>.delayed(const Duration(milliseconds: 500));
  }
  if (books.lastSync == null || books.products.isNotEmpty || !context.mounted) return;
  await books.db.setMeta('picked', '1');
  if (!context.mounted) return;
  await Navigator.of(context).push(MaterialPageRoute(builder: (_) => const PickScreen(), fullscreenDialog: true));
}

class PickScreen extends StatefulWidget {
  const PickScreen({super.key});

  @override
  State<PickScreen> createState() => _PickScreenState();
}

class _PickScreenState extends State<PickScreen> {
  List<Map<String, dynamic>> _groups = [];
  final Set<String> _picked = {};
  bool _busy = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) => _load());
  }

  Future<void> _load() async {
    final books = SessionScope.read(context).books!;
    try {
      final res = await books.api.get('/starter/');
      setState(() => _groups = (res['groups'] as List? ?? const []).whereType<Map<String, dynamic>>().toList());
    } on ApiError catch (e) {
      setState(() => _error = e.offline ? t('No internet') : e.message);
    }
  }

  Future<void> _add(Books books) async {
    setState(() => _busy = true);
    try {
      final res = await books.api.post('/starter/', body: {'items': _picked.toList()});
      await books.sync();
      if (!mounted) return;
      Navigator.pop(context);
      say(context, '${res['added']} ${t('products added. Set their prices and stock in Stock.')}');
    } on ApiError catch (e) {
      if (mounted) say(context, e.message, error: true);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final books = SessionScope.of(context).books!;
    final text = Theme.of(context).textTheme;
    final p = Pal.of(context);
    return Scaffold(
      backgroundColor: p.bg,
      body: SafeArea(
        child: Column(children: [
          Expanded(
            child: ListView(padding: const EdgeInsets.fromLTRB(20, 16, 20, 20), children: [
              Text(t('What do you sell most?'), style: text.headlineMedium),
              const SizedBox(height: 4),
              Text(t('Tap the products your shop sells. They are added without prices; you set prices and stock after.'), style: text.bodySmall),
              const SizedBox(height: 16),
              if (_error != null) Text(_error!, style: text.bodySmall),
              if (_groups.isEmpty && _error == null) const Center(child: Padding(padding: EdgeInsets.all(30), child: CircularProgressIndicator(strokeWidth: 2))),
              for (final g in _groups) ...[
                Text('${g['name']}', style: text.titleSmall),
                const SizedBox(height: 8),
                Wrap(spacing: 6, runSpacing: 6, children: [
                  for (final i in (g['items'] as List? ?? const []).whereType<Map<String, dynamic>>())
                    Chip2(
                      '${i['name']}',
                      on: _picked.contains('${i['key']}'),
                      onTap: () => setState(() => _picked.contains('${i['key']}') ? _picked.remove('${i['key']}') : _picked.add('${i['key']}')),
                    ),
                ]),
                const SizedBox(height: 16),
              ],
              Text(t('Have a list in Excel?'), style: text.titleSmall),
              const SizedBox(height: 4),
              Text(t('On a computer, sign in to Lejja and upload it from the first screen or from Stock. Download our template first so the columns match.'), style: text.bodySmall),
            ]),
          ),
          Padding(
            padding: const EdgeInsets.fromLTRB(20, 8, 20, 16),
            child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
              MainButton(label: t('Add these products'), icon: Icons.check_rounded, busy: _busy, onTap: _picked.isEmpty ? null : () => _add(books)),
              const SizedBox(height: 6),
              TextButton(onPressed: () => Navigator.pop(context), child: Text(t('Skip for now'))),
            ]),
          ),
        ]),
      ),
    );
  }
}
