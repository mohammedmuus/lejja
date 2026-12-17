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
    final q = _search.text.trim().toLowerCase();
    var rows = books.customers.where((c) => c['active'] != false).toList();
    final overdue = rows.where((c) => c['overdue'] == true).length;
    if (_show == 'owe') rows = rows.where((c) => toInt(c['owed']) > 0).toList();
    if (_show == 'overdue') rows = rows.where((c) => c['overdue'] == true).toList();
    if (_show == 'paid') rows = rows.where((c) => toInt(c['owed']) <= 0).toList();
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
          Stat(label: t('Customers owe you'), value: 'TSh ${money(books.owedTotal)}', dark: true),
          Stat(
            label: t('Over 30 days'),
            value: money(books.customers.where((c) => toInt(c['owed']) > 0 && toInt(c['owed_days']) > 30).fold<int>(0, (a, c) => a + toInt(c['owed']))),
            valueColor: overdue > 0 ? p.redText : null,
            onTap: () => setState(() {
              _show = 'overdue';
              _page = 0;
            }),
          ),
          Stat(label: t('Customers with a balance'), value: '${books.customers.where((c) => toInt(c['owed']) > 0).length}'),
        ]),
        TextField(
          controller: _search,
          onChanged: (_) => setState(() => _page = 0),
          decoration: InputDecoration(hintText: t('Search by name or phone'), prefixIcon: const Icon(Icons.search_rounded, size: 20)),
        ),
        const SizedBox(height: 10),
        Align(
          alignment: Alignment.centerLeft,
          child: Seg<String>(items: {'all': t('All'), 'overdue': t('Overdue'), 'paid': t('Paid up')}, value: _show, onChanged: (v) => setState(() {
            _show = v;
            _page = 0;
          })),
        ),
        const SizedBox(height: 10),
        Section(
          title: t('Customers'),
          child: rows.isEmpty
              ? Empty(t('No customers here.'))
              : Column(children: [
                  for (final c in rows.skip(_page.clamp(0, ((rows.length - 1) ~/ 10).clamp(0, 1 << 20)) * 10).take(10))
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
                  PageArrows(page: _page.clamp(0, ((rows.length - 1) ~/ 10).clamp(0, 1 << 20)), pages: (rows.length / 10).ceil(), onChanged: (v) => setState(() => _page = v)),
                ]),
        ),
      ],
    );
  }
}
