import 'package:material_ui/material_ui.dart';

import '../../core/api.dart';
import '../../core/format.dart';
import '../../core/i18n.dart';
import '../../core/session.dart';
import '../../core/widgets.dart';

/// The shop's plan and paying for it with mobile money through AzamPay.
class PlanScreen extends StatefulWidget {
  const PlanScreen({super.key});

  @override
  State<PlanScreen> createState() => _PlanScreenState();
}

class _PlanScreenState extends State<PlanScreen> {
  Map<String, dynamic> _plan = const {};
  List<Map<String, dynamic>> _payments = [];
  final _phone = TextEditingController();
  String _method = 'mpesa';
  int _months = 1;
  int _shops = 0;
  String _tier = '';
  bool _busy = false;

  @override
  void initState() {
    super.initState();
    _phone.text = phoneShown('${SessionScope.read(context).user['phone'] ?? ''}');
    WidgetsBinding.instance.addPostFrameCallback((_) => _load());
  }

  @override
  void dispose() {
    _phone.dispose();
    super.dispose();
  }

  Future<void> _load() async {
    final books = SessionScope.read(context).books!;
    _plan = books.plan;
    try {
      final data = await books.api.get('/plan/');
      setState(() {
        _plan = (data['plan'] as Map<String, dynamic>?) ?? _plan;
        _shops = toInt(data['shop_count']);
        _payments = (data['payments'] as List? ?? const []).whereType<Map<String, dynamic>>().toList();
      });
    } on ApiError catch (_) {
      setState(() {});
    }
  }

  @override
  Widget build(BuildContext context) {
    final books = SessionScope.of(context).books!;
    final status = '${_plan['status'] ?? ''}';
    final label = const {'trial': 'Trial', 'paid': 'Paid', 'overdue': 'Overdue', 'readonly': 'Overdue'}[status] ?? '';
    final tiers = ((_plan['tiers'] as List?) ?? const []).whereType<Map<String, dynamic>>().toList();
    final fits = tiers.where((x) => x['shops'] == null || _shops <= toInt(x['shops'])).toList();
    final current = '${_plan['tier'] ?? 'bronze'}';
    final pick = _tier.isNotEmpty ? _tier : (fits.any((x) => x['key'] == current) ? current : (fits.isEmpty ? current : '${fits.first['key']}'));
    final chosen = tiers.where((x) => x['key'] == pick).firstOrNull;
    final price = chosen == null ? toInt(_plan['price']) : toInt(chosen['price']);
    String shopsOf(Map<String, dynamic> x) => x['shops'] == null ? t('any number of shops') : '${t('up to')} ${x['shops']} ${t('shops')}';
    return SubPage(
      title: t('Plan and payments'),
      subtitle: t('Pick the plan for the number of shops you run. Every plan has everything.'),
      onRefresh: _load,
      children: [
        StatGrid(children: [
          Stat(label: t('Lejja plan'), value: t(label), dark: true, note: '${t('Until')} ${'${_plan['ends_on'] ?? ''}'}'),
          Stat(label: t('${_plan['tier_name'] ?? 'Bronze'}'), value: 'TSh ${money(_plan['price'])}', note: '${_plan['days_left'] ?? ''} ${t('days left')}'),
        ]),
        if (tiers.isNotEmpty)
          Section(
            title: t('Plans'),
            child: Column(children: [
              for (final x in tiers)
                Line(
                  lead: Avatar('', icon: x['key'] == current ? Icons.check_circle_rounded : Icons.storefront_outlined),
                  title: t('${x['name']}'),
                  subtitle: '${shopsOf(x)}${x['key'] == current ? ', ${t('Your plan')}' : ''}',
                  trailing: Text('TSh ${money(x['price'])}', style: const TextStyle(fontWeight: FontWeight.w700)),
                ),
              if (_shops > 0) Padding(padding: const EdgeInsets.only(top: 6), child: Text('${t('you have')} $_shops ${t('shops')}', style: Theme.of(context).textTheme.bodySmall)),
            ]),
          ),
        if (books.isOwner)
          Section(
            title: t('Pay with mobile money'),
            child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
              Text(t('You get a prompt on your phone. Enter your PIN and the plan moves on by itself.'), style: Theme.of(context).textTheme.bodySmall),
              const SizedBox(height: 10),
              if (fits.length > 1) ...[
                Text(t('Plan'), style: Theme.of(context).textTheme.labelMedium),
                const SizedBox(height: 6),
                Seg<String>(items: {for (final x in fits) '${x['key']}': t('${x['name']}')}, value: pick, onChanged: (v) => setState(() => _tier = v)),
                const SizedBox(height: 12),
              ],
              Seg<String>(items: const {'mpesa': 'M-Pesa', 'tigo': 'Tigo Pesa', 'airtel': 'Airtel Money', 'halopesa': 'HaloPesa'}, value: _method, onChanged: (v) => setState(() => _method = v)),
              const SizedBox(height: 12),
              Field(label: t('Phone number'), controller: _phone, phone: true),
              Text(t('Months'), style: Theme.of(context).textTheme.labelMedium),
              const SizedBox(height: 6),
              Seg<int>(items: const {1: '1', 3: '3', 6: '6', 12: '12'}, value: _months, onChanged: (v) => setState(() => _months = v)),
              const SizedBox(height: 12),
              MainButton(
                label: '${t('Pay now')}, TSh ${money(price * _months)}',
                icon: Icons.payments_outlined,
                busy: _busy,
                onTap: () async {
                  setState(() => _busy = true);
                  try {
                    final res = await books.api.post('/plan/pay/', body: {'phone': _phone.text.trim(), 'method': _method, 'months': _months, 'tier': pick});
                    if (context.mounted) say(context, '${res['message'] ?? t('Check your phone and enter your PIN to pay.')}');
                  } on ApiError catch (e) {
                    if (context.mounted) say(context, e.message, error: true);
                  } finally {
                    if (mounted) setState(() => _busy = false);
                  }
                },
              ),
            ]),
          ),
        Section(
          title: t('Payments'),
          child: _payments.isEmpty
              ? Empty(t('No payments yet.'))
              : Column(children: [
                  for (final p in _payments)
                    Line(
                      title: '${p['method']}, ${p['months']}',
                      subtitle: dayShort(parseTime(p['at']) ?? DateTime.now()),
                      trailing: Chip2(money(p['amount']), tone: p['state'] == 'paid' ? Tone.green : (p['state'] == 'pending' ? Tone.amber : Tone.red)),
                    ),
                ]),
        ),
      ],
    );
  }
}
