import 'package:material_ui/material_ui.dart';

import '../../core/api.dart';
import '../../core/format.dart';
import '../../core/i18n.dart';
import '../../core/session.dart';
import '../../core/widgets.dart';
import '../shell/unlock_offer.dart';
import 'help_screen.dart';
import 'plan_screen.dart';

class SettingsScreen extends StatefulWidget {
  const SettingsScreen({super.key});

  @override
  State<SettingsScreen> createState() => _SettingsScreenState();
}

class _SettingsScreenState extends State<SettingsScreen> {
  late final Map<String, TextEditingController> c;
  String _sells = 'both';
  String _paper = '58';
  bool _low = true, _remind = true, _print = true;

  @override
  void initState() {
    super.initState();
    final shop = SessionScope.read(context).books!.shop;
    c = {for (final k in ['name', 'area', 'phone', 'email', 'tin', 'opening_cash', 'receipt_footer']) k: TextEditingController(text: k == 'phone' ? phoneShown('${shop[k] ?? ''}') : '${shop[k] ?? ''}')};
    _sells = '${shop['sells'] ?? 'both'}';
    _paper = '${shop['receipt_paper'] ?? '58'}';
    _low = shop['low_alerts'] != false;
    _remind = shop['day_end_reminder'] != false;
    _print = shop['print_after_sale'] != false;
  }

  @override
  void dispose() {
    for (final x in c.values) {
      x.dispose();
    }
    super.dispose();
  }

  Future<void> _saveShop() async {
    final books = SessionScope.read(context).books!;
    try {
      await books.api.post('/shop/settings/', body: {
        for (final e in c.entries) e.key: e.value.text.trim(),
        'opening_cash': toInt(c['opening_cash']!.text),
        'sells': _sells,
        'receipt_paper': _paper,
        'low_alerts': _low,
        'day_end_reminder': _remind,
        'print_after_sale': _print,
      });
      await books.sync();
      if (mounted) say(context, t('Saved.'));
    } on ApiError catch (e) {
      if (mounted) say(context, e.message, error: true);
    }
  }

  Future<void> _staff([Map<String, dynamic>? m]) async {
    final books = SessionScope.read(context).books!;
    final name = TextEditingController(text: '${m?['name'] ?? ''}');
    final contact = TextEditingController(text: m == null ? '' : '${m['phone'] ?? ''}'.isNotEmpty ? phoneShown('${m['phone']}') : '${m['email'] ?? ''}');
    var role = '${m?['role'] ?? 'cashier'}';
    if (role == 'owner') return;
    final rights = <String>{...((m?['rights'] as List?) ?? const []).map((e) => '$e')};
    await showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      builder: (sheet) => StatefulBuilder(
        builder: (sheet, set) => Padding(
          padding: EdgeInsets.fromLTRB(20, 0, 20, MediaQuery.viewInsetsOf(sheet).bottom + 24),
          child: SingleChildScrollView(
            child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.stretch, children: [
              Text(t('Staff member'), style: Theme.of(sheet).textTheme.titleLarge),
              Text(t('They sign in with their phone number or email and a code. Voiding is for the owner only.'), style: Theme.of(sheet).textTheme.bodySmall),
              const SizedBox(height: 12),
              Field(label: t('Name'), controller: name, readOnly: m != null),
              Field(label: t('Phone number or email'), controller: contact, contact: true, readOnly: m != null),
              Seg<String>(items: {'cashier': t('Cashier'), 'clerk': t('Wholesale clerk'), 'helper': t('Helper')}, value: role, onChanged: (v) => set(() => role = v)),
              const SizedBox(height: 10),
              for (final r in const {'credit': 'Sell on credit', 'profit': 'See profit and reports', 'adjust': 'Adjust stock', 'prices': 'Change prices'}.entries)
                Toggle(title: t(r.value), value: rights.contains(r.key), onChanged: (v) => set(() => v ? rights.add(r.key) : rights.remove(r.key))),
              const SizedBox(height: 12),
              MainButton(
                label: t('Save'),
                onTap: () async {
                  try {
                    await books.api.post('/shop/staff/', body: {
                      if (m != null) 'id': m['id'],
                      'name': name.text.trim(),
                      'contact': contact.text.trim(),
                      'role': role,
                      'rights': rights.toList(),
                    });
                    await books.sync();
                    if (sheet.mounted) Navigator.pop(sheet);
                  } on ApiError catch (e) {
                    if (sheet.mounted) say(sheet, e.message, error: true);
                  }
                },
              ),
              if (m != null)
                TextButton(
                  onPressed: () async {
                    try {
                      await books.api.post('/shop/staff/', body: {'id': m['id'], 'role': role, 'active': false});
                      await books.sync();
                      if (sheet.mounted) Navigator.pop(sheet);
                    } on ApiError catch (e) {
                      if (sheet.mounted) say(sheet, e.message, error: true);
                    }
                  },
                  child: Text(t('Remove')),
                ),
            ]),
          ),
        ),
      ),
    );
    name.dispose();
    contact.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final session = SessionScope.of(context);
    final books = session.books!;
    final owner = books.isOwner;
    return SubPage(
      title: t('Settings'),
      subtitle: '${books.shop['name']}, ${books.shop['number'] ?? ''}',
      children: [
        Row(children: [
          Expanded(child: SoftButton(label: t('Plan and payments'), icon: Icons.event_note_outlined, onTap: () => Navigator.of(context).push(MaterialPageRoute(builder: (_) => const PlanScreen())))),
          const SizedBox(width: 8),
          Expanded(child: SoftButton(label: t('Help'), icon: Icons.help_outline_rounded, onTap: () => Navigator.of(context).push(MaterialPageRoute(builder: (_) => const HelpScreen())))),
        ]),
        const SizedBox(height: 12),
        // Lejja syncs by itself when it opens, after every record and every few minutes.
        // This is the fallback for when someone wants to be sure right now.
        ListenableBuilder(
          listenable: books,
          builder: (context, _) {
            final last = books.lastSync;
            final status = !books.online
                ? t('Offline. Records are kept on this phone.')
                : books.waiting > 0
                    ? '${books.waiting} ${t('records waiting to be sent')}'
                    : t('Everything is saved on the server.');
            return Section(
              title: t('Sync'),
              child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                Text(status, style: Theme.of(context).textTheme.bodyMedium),
                if (last != null)
                  Padding(
                    padding: const EdgeInsets.only(top: 2),
                    child: Text('${t('Last sync')} ${dayShort(last)}, ${two(last.hour)}:${two(last.minute)}', style: Theme.of(context).textTheme.bodySmall),
                  ),
                const SizedBox(height: 10),
                Align(
                  alignment: Alignment.centerLeft,
                  child: MainButton(
                    label: books.syncing ? t('Syncing') : t('Sync now'),
                    icon: Icons.sync_rounded,
                    busy: books.syncing,
                    expand: false,
                    onTap: books.syncing
                        ? null
                        : () async {
                            await books.sync();
                            if (!context.mounted) return;
                            say(context, books.online ? t('Sync done.') : t('No internet. Lejja will send the records when the phone is online.'),
                                error: !books.online);
                          },
                  ),
                ),
              ]),
            );
          },
        ),
        if (owner)
          Section(
            title: t('Shop details'),
            child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
              Field(label: t('Shop name'), controller: c['name']!),
              Field(label: t('Area'), controller: c['area']!),
              Field(label: t('Phone number'), controller: c['phone']!, phone: true),
              Field(label: t('Email'), controller: c['email']!, contact: true),
              Field(label: t('TIN number'), controller: c['tin']!),
              Field(label: t('Day starts with cash of'), controller: c['opening_cash']!, number: true),
              Text(t('You sell'), style: Theme.of(context).textTheme.labelMedium),
              const SizedBox(height: 6),
              Align(alignment: Alignment.centerLeft, child: Seg<String>(items: {'retail': t('Retail'), 'wholesale': t('Wholesale'), 'both': t('Both')}, value: _sells, onChanged: (v) => setState(() => _sells = v))),
              const SizedBox(height: 12),
              Text(t('Paper'), style: Theme.of(context).textTheme.labelMedium),
              const SizedBox(height: 6),
              Align(alignment: Alignment.centerLeft, child: Seg<String>(items: const {'58': '58 mm', '80': '80 mm', 'a4': 'A4'}, value: _paper, onChanged: (v) => setState(() => _paper = v))),
              const SizedBox(height: 12),
              Field(label: t('Words at the bottom'), controller: c['receipt_footer']!),
              Toggle(title: t('Print after every sale'), value: _print, onChanged: (v) => setState(() => _print = v)),
              Toggle(title: t('Low stock alerts'), value: _low, onChanged: (v) => setState(() => _low = v)),
              Toggle(title: t('Remind me to close the day'), value: _remind, onChanged: (v) => setState(() => _remind = v)),
              const SizedBox(height: 8),
              MainButton(label: t('Save'), icon: Icons.check_rounded, onTap: _saveShop),
            ]),
          ),
        if (owner)
          Section(
            title: t('Staff'),
            action: SoftButton(label: t('Add'), icon: Icons.add_rounded, onTap: () => _staff()),
            child: Column(children: [
              for (final m in books.members)
                Line(
                  lead: Avatar(initials('${m['name']}')),
                  title: '${m['name']}',
                  subtitle: '${t(const {'owner': 'Owner', 'cashier': 'Cashier', 'clerk': 'Wholesale clerk', 'helper': 'Helper'}['${m['role']}'] ?? '')}'
                      '${m['active'] == false ? ', ${t('removed')}' : ''}',
                  onTap: m['role'] == 'owner' ? null : () => _staff(m),
                ),
            ]),
          ),
        if (session.shops.length > 1)
          Section(
            title: t('Your shops'),
            child: Column(children: [
              for (final s in session.shops)
                Line(
                  title: '${s['name']}',
                  trailing: s['id'] == books.shop['id'] ? Chip2(t('Open'), tone: Tone.dark) : SoftButton(label: t('Open'), onTap: () => session.switchShop('${s['id']}')),
                ),
            ]),
          ),
        Section(
          title: t('Your account'),
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            Text('${session.name}, ${phoneShown('${session.user['phone'] ?? ''}')}${session.user['email'] ?? ''}', style: Theme.of(context).textTheme.bodySmall),
            const SizedBox(height: 8),
            Toggle(
              title: t('Lock Lejja on this phone'),
              help: session.pinOn ? t('With a 4 digit PIN') : (session.unlockOn ? t('With fingerprint or face') : null),
              value: session.unlockOn,
              onChanged: (v) async {
                if (v) {
                  await offerUnlock(context);
                } else {
                  await session.turnOffUnlock();
                }
              },
            ),
            const SizedBox(height: 8),
            SoftButton(
              label: t('Sign out'),
              icon: Icons.logout_rounded,
              onTap: () async {
                if (books.waiting > 0) {
                  final go = await showDialog<bool>(
                    context: context,
                    builder: (d) => AlertDialog(
                      title: Text(t('Records still waiting')),
                      content: Text(t('Some records have not reached the server yet. Connect to the internet first, or they will be lost.')),
                      actions: [
                        TextButton(onPressed: () => Navigator.pop(d, false), child: Text(t('Cancel'))),
                        TextButton(onPressed: () => Navigator.pop(d, true), child: Text(t('Sign out'))),
                      ],
                    ),
                  );
                  if (go != true) return;
                }
                await session.signOut();
              },
            ),
            const SizedBox(height: 8),
            SoftButton(label: t('Delete my account'), icon: Icons.delete_outline_rounded, onTap: () => _deleteAccount(context, session)),
          ]),
        ),
      ],
    );
  }

  /// Closes the account after the person types DELETE. Signing in again within 30 days keeps it.
  Future<void> _deleteAccount(BuildContext context, Session session) async {
    final word = TextEditingController();
    final go = await showDialog<bool>(
      context: context,
      builder: (d) => AlertDialog(
        title: Text(t('Delete my account')),
        content: SingleChildScrollView(
          child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(t('Every sign in ends, on phones and computers.')),
            const SizedBox(height: 6),
            Text(t('The shops you own close straight away. After 30 days they are erased, with every sale, product, expense and customer in them.')),
            const SizedBox(height: 6),
            Text(t('For 30 days you can change your mind by signing in again.')),
            const SizedBox(height: 12),
            TextField(
              controller: word,
              autocorrect: false,
              textCapitalization: TextCapitalization.characters,
              decoration: InputDecoration(labelText: t('Type DELETE to confirm')),
            ),
          ]),
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(d, false), child: Text(t('Cancel'))),
          TextButton(onPressed: () => Navigator.pop(d, true), child: Text(t('Delete my account'))),
        ],
      ),
    );
    final typed = word.text.trim().toUpperCase();
    word.dispose();
    if (go != true || !context.mounted) return;
    if (typed != 'DELETE' && typed != 'FUTA') {
      say(context, t('Type the word DELETE in capital letters.'), error: true);
      return;
    }
    try {
      await session.books?.sync();
      await session.books!.api.post('/account/delete/', body: {'confirm': typed});
      await session.endLocally(t('Your account is closed. Sign in within 30 days if you change your mind.'));
    } on ApiError catch (e) {
      if (context.mounted) say(context, e.offline ? t('Connect to the internet to delete the account.') : e.message, error: true);
    }
  }
}
