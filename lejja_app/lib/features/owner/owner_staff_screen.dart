import 'dart:async';

import 'package:material_ui/material_ui.dart';

import '../../core/api.dart';
import '../../core/format.dart';
import '../../core/glass.dart';
import '../../core/i18n.dart';
import '../../core/session.dart';
import '../../core/widgets.dart';
import 'owner_widgets.dart';

/// The owner's staff across every shop: add by phone or email, pick their
/// shops, role, menus and actions, send the temporary password again, remove.
class OwnerStaffScreen extends StatefulWidget {
  const OwnerStaffScreen({super.key});

  @override
  State<OwnerStaffScreen> createState() => _OwnerStaffScreenState();
}

class _OwnerStaffScreenState extends State<OwnerStaffScreen> {
  final _search = TextEditingController();
  Map<String, dynamic>? _data;
  int _page = 1;
  String? _error;
  Timer? _typing;

  @override
  void initState() {
    super.initState();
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
    try {
      final data = await session.api.get('/owner/staff/', query: {'q': _search.text.trim(), 'page': '$_page'});
      if (mounted) setState(() => _data = data);
    } on ApiError catch (e) {
      if (mounted) setState(() => _error = e.message);
    }
  }

  Future<void> _edit([Map<String, dynamic>? person]) async {
    final data = _data;
    if (data == null) return;
    final saved = await Navigator.of(context).push<bool>(MaterialPageRoute(builder: (_) => StaffFormScreen(person: person, choices: data)));
    if (saved == true) _load();
  }

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final staff = ((_data?['staff'] as List?) ?? const []).whereType<Map<String, dynamic>>().toList();
    final paging = (_data?['paging'] as Map?)?.cast<String, dynamic>() ?? const {};
    final roles = {for (final r in ((_data?['roles'] as List?) ?? const []).whereType<Map>()) '${r['key']}': '${r['label']}'};
    return SubPage(
      title: t('Staff'),
      subtitle: t('People working in your shops. Each one sees only the shops and menus you give them.'),
      onRefresh: _load,
      actions: [IconBox(icon: Icons.person_add_alt_outlined, label: t('Add staff'), onTap: () => _edit())],
      children: [
        TextField(
          controller: _search,
          onChanged: (_) {
            _typing?.cancel();
            _typing = Timer(const Duration(milliseconds: 400), () {
              _page = 1;
              _load();
            });
          },
          decoration: InputDecoration(hintText: t('Search staff'), prefixIcon: const Icon(Icons.search_rounded, size: 20)),
        ),
        const SizedBox(height: 12),
        if (_error != null) Text(_error!, style: text.bodySmall),
        if (_data == null && _error == null) const Padding(padding: EdgeInsets.all(30), child: Center(child: CircularProgressIndicator())),
        if (_data != null)
          Glass(
            child: Column(children: [
              if (staff.isEmpty) Empty(t('No staff yet. Add the people who work in your shops.')),
              for (final s in staff)
                Line(
                  lead: Avatar(initials('${s['name']}')),
                  title: '${s['name']}',
                  subtitle: '${roles['${s['role']}'] ?? ''}, ${(s['shop_names'] as List? ?? const []).join(', ')}'
                      '${s['ready'] == true ? '' : ', ${t('has not signed in yet')}'}',
                  trailing: const Icon(Icons.chevron_right_rounded, size: 20),
                  onTap: () => _edit(s),
                ),
              if (((paging['pages'] as int?) ?? 1) > 1)
                Pager(
                  page: _page,
                  pages: paging['pages'] as int,
                  onPage: (n) {
                    _page = n;
                    _load();
                  },
                ),
            ]),
          ),
      ],
    );
  }
}

/// Adding or changing one staff member.
class StaffFormScreen extends StatefulWidget {
  const StaffFormScreen({super.key, this.person, required this.choices});

  final Map<String, dynamic>? person;
  final Map<String, dynamic> choices;

  @override
  State<StaffFormScreen> createState() => _StaffFormScreenState();
}

class _StaffFormScreenState extends State<StaffFormScreen> {
  late final _name = TextEditingController(text: '${widget.person?['name'] ?? ''}');
  late final _contact = TextEditingController(text: _contactOf(widget.person));
  late String _role = '${widget.person?['role'] ?? 'cashier'}';
  late final Set<String> _shops = {...((widget.person?['shops'] as List?) ?? const []).map((e) => '$e')};
  late final Set<String> _rights = {...((widget.person?['rights'] as List?) ?? _defaults('cashier')).map((e) => '$e')};
  bool _busy = false;

  static String _contactOf(Map<String, dynamic>? p) {
    if (p == null) return '';
    final phone = '${p['phone'] ?? ''}';
    return phone.isNotEmpty ? phoneShown(phone) : '${p['email'] ?? ''}';
  }

  List<dynamic> _defaults(String role) => ((widget.choices['defaults'] as Map?)?[role] as List?) ?? const [];

  @override
  void initState() {
    super.initState();
    final shops = (widget.choices['shops'] as List?) ?? const [];
    if (widget.person == null && shops.length == 1) _shops.add('${(shops.first as Map)['id']}');
  }

  @override
  void dispose() {
    _name.dispose();
    _contact.dispose();
    super.dispose();
  }

  Future<void> _post(String path, Map<String, dynamic> body) async {
    final session = SessionScope.read(context);
    setState(() => _busy = true);
    try {
      final res = await session.api.post(path, body: body);
      if (!mounted) return;
      say(context, '${res['message'] ?? t('Saved.')}');
      Navigator.of(context).pop(true);
    } on ApiError catch (e) {
      if (mounted) say(context, e.message, error: true);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _remove() async {
    final yes = await showDialog<bool>(
      context: context,
      builder: (d) => AlertDialog(
        title: Text(t('Remove from your shops?')),
        content: Text('${widget.person!['name']} ${t('will not be able to sign in to your shops any more.')}'),
        actions: [
          TextButton(onPressed: () => Navigator.pop(d, false), child: Text(t('Cancel'))),
          TextButton(onPressed: () => Navigator.pop(d, true), child: Text(t('Remove'))),
        ],
      ),
    );
    if (yes == true) await _post('/owner/staff/${widget.person!['id']}/remove/', {});
  }

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final person = widget.person;
    final shops = ((widget.choices['shops'] as List?) ?? const []).whereType<Map>().toList();
    final roles = ((widget.choices['roles'] as List?) ?? const []).whereType<Map>().toList();
    final menus = ((widget.choices['menus'] as List?) ?? const []).whereType<Map>().toList();
    final actions = ((widget.choices['actions'] as List?) ?? const []).whereType<Map>().toList();
    return SubPage(
      title: person == null ? t('Add staff') : '${person['name']}',
      subtitle: person == null ? t('We send them a temporary password and the sign in link by email or SMS. When they sign in with it, they choose their own password.') : null,
      children: [
        Section(
          title: t('Details'),
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            Field(label: t('Name'), controller: _name),
            Field(label: t('Phone number or email'), controller: _contact, contact: true, readOnly: person != null, hint: '0712 345 678'),
            Text(t('Role'), style: text.labelMedium),
            const SizedBox(height: 6),
            Align(
              alignment: Alignment.centerLeft,
              child: Seg<String>(
                items: {for (final r in roles) '${r['key']}': '${r['label']}'},
                value: _role,
                onChanged: (v) => setState(() {
                  _role = v;
                  _rights
                    ..clear()
                    ..addAll(_defaults(v).map((e) => '$e'));
                }),
              ),
            ),
          ]),
        ),
        Section(
          title: t('Shops'),
          child: Column(children: [
            for (final s in shops)
              CheckboxListTile(
                contentPadding: EdgeInsets.zero,
                dense: true,
                value: _shops.contains('${s['id']}'),
                title: Text('${s['name']}'),
                subtitle: '${s['area'] ?? ''}'.isEmpty ? null : Text('${s['area']}'),
                onChanged: (v) => setState(() => v == true ? _shops.add('${s['id']}') : _shops.remove('${s['id']}')),
              ),
          ]),
        ),
        Section(
          title: t('Menus they can open'),
          child: Column(children: [
            for (final m in menus)
              Toggle(title: '${m['label']}', value: _rights.contains('${m['key']}'), onChanged: (v) => setState(() => v ? _rights.add('${m['key']}') : _rights.remove('${m['key']}'))),
          ]),
        ),
        Section(
          title: t('What else they can do'),
          child: Column(children: [
            for (final a in actions)
              Toggle(title: '${a['label']}', value: _rights.contains('${a['key']}'), onChanged: (v) => setState(() => v ? _rights.add('${a['key']}') : _rights.remove('${a['key']}'))),
            Padding(padding: const EdgeInsets.only(top: 6), child: Text(t('Voiding is for the owner only.'), style: text.bodySmall)),
          ]),
        ),
        MainButton(
          label: t('Save'),
          icon: Icons.check_rounded,
          busy: _busy,
          onTap: () => _post('/owner/staff/', {
            if (person != null) 'id': person['id'],
            'name': _name.text.trim(),
            'contact': _contact.text.trim(),
            'role': _role,
            'shops': _shops.toList(),
            'rights': _rights.toList(),
          }),
        ),
        if (person != null) ...[
          const SizedBox(height: 8),
          if (person['ready'] != true)
            SoftButton(label: t('Send temporary password again'), icon: Icons.mark_email_unread_outlined, onTap: _busy ? null : () => _post('/owner/staff/${person['id']}/invite/', {})),
          const SizedBox(height: 4),
          TextButton(onPressed: _busy ? null : _remove, child: Text(t('Remove from your shops'))),
        ],
      ],
    );
  }
}
