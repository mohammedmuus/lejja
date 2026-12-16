import 'package:material_ui/material_ui.dart';

import '../../core/api.dart';
import '../../core/format.dart';
import '../../core/i18n.dart';
import '../../core/session.dart';
import '../../core/widgets.dart';
import 'customer_form.dart';

/// Every credit sale, payment and reminder, with the balance after each.
class Statement extends StatefulWidget {
  const Statement({super.key, required this.customerId});

  final String customerId;

  @override
  State<Statement> createState() => _StatementState();
}

class _StatementState extends State<Statement> {
  List<Map<String, dynamic>> _rows = [];
  String? _error;
  final _amount = TextEditingController();
  String _method = 'cash';

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) => _load());
  }

  @override
  void dispose() {
    _amount.dispose();
    super.dispose();
  }

  Future<void> _load() async {
    final books = SessionScope.read(context).books!;
    try {
      final data = await books.api.get('/customers/${widget.customerId}/statement/');
      setState(() {
        _rows = (data['rows'] as List? ?? const []).whereType<Map<String, dynamic>>().toList().reversed.toList();
        _error = null;
      });
    } on ApiError catch (e) {
      if (mounted) setState(() => _error = e.offline ? t('The statement needs internet. The amount owed is from this phone.') : e.message);
    }
  }

  @override
  Widget build(BuildContext context) {
    final books = SessionScope.of(context).books!;
    final c = books.customer(widget.customerId);
    if (c == null) return SubPage(title: t('Statement'), children: [Empty(t('No customers here.'))]);
    final owed = toInt(c['owed']);
    return SubPage(
      title: '${c['name']}',
      subtitle: phoneShown('${c['phone'] ?? ''}'),
      onRefresh: _load,
      actions: [SoftButton(label: t('Change'), onTap: () => Navigator.of(context).push(MaterialPageRoute(builder: (_) => CustomerForm(customer: c))))],
      children: [
        StatGrid(children: [
          Stat(label: t('Owes'), value: 'TSh ${money(owed)}', dark: true, note: owed > 0 ? '${toInt(c['owed_days'])} ${t('days')}' : t('Nothing owed')),
          Stat(label: t('Credit limit'), value: toInt(c['limit']) > 0 ? money(c['limit']) : t('None'), note: '${t('Within')} ${c['days']} ${t('days')}'),
        ]),
        if (owed > 0 && '${c['phone'] ?? ''}'.isNotEmpty)
          Padding(
            padding: const EdgeInsets.only(bottom: 12),
            child: SoftButton(
              label: t('Send reminder'),
              icon: Icons.send_rounded,
              onTap: () async {
                try {
                  final res = await books.api.post('/customers/${c['id']}/remind/');
                  if (context.mounted) say(context, '${res['message'] ?? t('Reminder sent.')}');
                  await _load();
                } on ApiError catch (e) {
                  if (context.mounted) say(context, e.message, error: true);
                }
              },
            ),
          ),
        if (!books.readOnly)
          Section(
            title: t('Record a payment'),
            child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
              Builder(builder: (context) {
                final owed = toInt(books.customers.where((x) => x['id'] == widget.customerId).firstOrNull?['owed']);
                final quick = {if (owed > 0) owed, if (owed > 100000) 100000, if (owed > 50000) 50000}.toList();
                if (quick.isEmpty) return const SizedBox.shrink();
                return Padding(
                  padding: const EdgeInsets.only(bottom: 8),
                  child: Wrap(spacing: 6, runSpacing: 6, children: [
                    for (var i = 0; i < quick.length; i++)
                      Chip2(i == 0 ? '${t('Full')} ${money(quick[i])}' : money(quick[i]), on: toInt(_amount.text) == quick[i], onTap: () => setState(() => _amount.text = '${quick[i]}')),
                  ]),
                );
              }),
              Field(label: '${t('Amount')} (TSh)', controller: _amount, number: true, onChanged: (_) => setState(() {})),
              Align(
                alignment: Alignment.centerLeft,
                child: Seg<String>(items: {'cash': t('Cash'), 'mpesa': 'M-Pesa', 'bank': t('Bank')}, value: _method, onChanged: (v) => setState(() => _method = v)),
              ),
              const SizedBox(height: 12),
              MainButton(
                label: t('Save payment'), red: true,
                icon: Icons.check_rounded,
                onTap: () async {
                  final amount = toInt(_amount.text);
                  if (amount <= 0) {
                    say(context, t('Type the amount paid.'), error: true);
                    return;
                  }
                  await books.record('credit_payment', {'customer': c['id'], 'amount': amount, 'method': _method});
                  _amount.clear();
                  if (context.mounted) say(context, t('Payment saved.'));
                  await _load();
                },
              ),
            ]),
          ),
        Section(
          title: t('Statement'),
          child: _error != null
              ? Empty(_error!)
              : _rows.isEmpty
                  ? Empty(t('Nothing yet.'))
                  : Column(children: [
                      for (final r in _rows)
                        Line(
                          title: '${r['what']}',
                          subtitle: [
                            dayShort(parseTime(r['when']) ?? DateTime.now()),
                            if (toInt(r['bought']) > 0) '+${money(r['bought'])}',
                            if (toInt(r['paid']) > 0) '-${money(r['paid'])}',
                          ].join(', '),
                          trailing: Text(money(r['balance']), style: const TextStyle(fontWeight: FontWeight.w700)),
                        ),
                    ]),
        ),
      ],
    );
  }
}
