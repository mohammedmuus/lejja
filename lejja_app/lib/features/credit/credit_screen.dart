import 'package:material_ui/material_ui.dart';

import '../../core/format.dart';
import '../../core/i18n.dart';
import '../../core/session.dart';
import '../../core/theme.dart';
import '../../core/widgets.dart';
import 'customer_form.dart';
import 'statement.dart';

/// Who owes the shop, how much and for how long.
class CreditScreen extends StatefulWidget {
  const CreditScreen({super.key});

  @override
  State<CreditScreen> createState() => _CreditScreenState();
}

class _CreditScreenState extends State<CreditScreen> {
  final _search = TextEditingController();
  String _show = 'owe';
  int _shown = 30;

  @override
  void dispose() {
    _search.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final books = SessionScope.of(context).books!;
    final p = Pal.of(context);
    final q = _search.text.trim().toLowerCase();
    var rows = books.customers.where((c) => c['active'] != false).toList();
    final overdue = rows.where((c) => c['overdue'] == true).length;
    if (_show == 'owe') rows = rows.where((c) => toInt(c['owed']) > 0).toList();
    if (_show == 'overdue') rows = rows.where((c) => c['overdue'] == true).toList();
    if (q.isNotEmpty) rows = rows.where((c) => '${c['name']}'.toLowerCase().contains(q) || '${c['phone']}'.contains(q)).toList();
    rows.sort((a, b) => toInt(b['owed']).compareTo(toInt(a['owed'])));
    return ScrollPage(
      onRefresh: books.sync,
      children: [
        Text(t('Customers and credit'), style: Theme.of(context).textTheme.headlineMedium),
        Text(t('Who owes the shop, how much and for how long.'), style: Theme.of(context).textTheme.bodySmall),
        const SizedBox(height: 12),
        if (books.may('credit'))
          MainButton(
            label: t('Add customer'),
            icon: Icons.person_add_alt_outlined,
            onTap: books.readOnly ? null : () => Navigator.of(context).push(MaterialPageRoute(builder: (_) => const CustomerForm())),
          ),
        const SizedBox(height: 12),
        StatGrid(children: [
          Stat(label: t('Owed to the shop'), value: 'TSh ${money(books.owedTotal)}', dark: true),
          Stat(label: t('Past their days'), value: '$overdue', valueColor: overdue > 0 ? p.redText : null, onTap: () => setState(() => _show = 'overdue')),
        ]),
        TextField(
          controller: _search,
          onChanged: (_) => setState(() {}),
          decoration: InputDecoration(hintText: t('Find customer'), prefixIcon: const Icon(Icons.search_rounded, size: 20)),
        ),
        const SizedBox(height: 10),
        Align(
          alignment: Alignment.centerLeft,
          child: Seg<String>(items: {'owe': t('Owe'), 'overdue': t('Overdue'), 'all': t('All')}, value: _show, onChanged: (v) => setState(() => _show = v)),
        ),
        const SizedBox(height: 10),
        Section(
          title: t('Customers'),
          child: rows.isEmpty
              ? Empty(t('No customers here.'))
              : Column(children: [
                  for (final c in rows.take(_shown))
                    Line(
                      lead: Avatar(initials('${c['name']}')),
                      title: '${c['name']}',
                      subtitle: [
                        if ('${c['area'] ?? ''}'.isNotEmpty) '${c['area']}',
                        if (toInt(c['owed']) > 0) '${toInt(c['owed_days'])} ${t('days')}',
                      ].join(', '),
                      trailing: c['overdue'] == true
                          ? Chip2(money(c['owed']), tone: Tone.red)
                          : Text(money(c['owed']), style: TextStyle(fontWeight: FontWeight.w700, color: p.strong)),
                      onTap: () => Navigator.of(context).push(MaterialPageRoute(builder: (_) => Statement(customerId: '${c['id']}'))),
                    ),
                  if (rows.length > _shown) TextButton(onPressed: () => setState(() => _shown += 30), child: Text(t('Show more'))),
                ]),
        ),
      ],
    );
  }
}
