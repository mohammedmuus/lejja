import 'package:material_ui/material_ui.dart';

import '../../core/books.dart';
import '../../core/format.dart';
import '../../core/i18n.dart';
import '../../core/session.dart';
import '../../core/widgets.dart';

/// A customer who may buy now and pay later.
class CustomerForm extends StatefulWidget {
  const CustomerForm({super.key, this.customer});

  final Map<String, dynamic>? customer;

  @override
  State<CustomerForm> createState() => _CustomerFormState();
}

class _CustomerFormState extends State<CustomerForm> {
  late final TextEditingController _name, _phone, _area, _limit, _days, _opening;
  String _kind = 'kiosk';
  String _prices = 'retail';
  bool _remind = true;

  @override
  void initState() {
    super.initState();
    final c = widget.customer ?? const {};
    _name = TextEditingController(text: '${c['name'] ?? ''}');
    _phone = TextEditingController(text: phoneShown('${c['phone'] ?? ''}'));
    _area = TextEditingController(text: '${c['area'] ?? ''}');
    _limit = TextEditingController(text: c.isEmpty ? '' : '${c['limit']}');
    _days = TextEditingController(text: '${c['days'] ?? 14}');
    _opening = TextEditingController();
    _kind = '${c['kind'] ?? 'kiosk'}';
    _prices = '${c['price_list'] ?? 'retail'}';
    _remind = c['reminders'] != false;
  }

  @override
  void dispose() {
    for (final x in [_name, _phone, _area, _limit, _days, _opening]) {
      x.dispose();
    }
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final books = SessionScope.of(context).books!;
    final text = Theme.of(context).textTheme;
    return SubPage(
      title: widget.customer == null ? t('Add customer') : '${widget.customer!['name']}',
      subtitle: t('A customer who may buy now and pay later.'),
      children: [
        Section(
          title: t('Customer'),
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            Field(label: t('Name'), controller: _name),
            Field(label: t('Phone number'), controller: _phone, phone: true, hint: '0712 345 678'),
            Field(label: t('Area'), controller: _area),
            Text(t('Type'), style: text.labelMedium),
            const SizedBox(height: 6),
            Align(
              alignment: Alignment.centerLeft,
              child: Seg<String>(
                items: {'kiosk': t('Kiosk or shop'), 'hotel': t('Hotel'), 'rest': t('Restaurant'), 'person': t('Person')},
                value: _kind,
                onChanged: (v) => setState(() => _kind = v),
              ),
            ),
            const SizedBox(height: 12),
            Text(t('Prices'), style: text.labelMedium),
            const SizedBox(height: 6),
            Align(
              alignment: Alignment.centerLeft,
              child: Seg<String>(items: {'retail': t('Retail prices'), 'wholesale': t('Wholesale prices')}, value: _prices, onChanged: (v) => setState(() => _prices = v)),
            ),
            const SizedBox(height: 12),
            Field(label: '${t('Credit limit')} (TSh)', controller: _limit, number: true, readOnly: widget.customer != null && !books.isOwner, onChanged: (_) => setState(() {})),
            if (widget.customer == null || books.isOwner)
              Padding(
                padding: const EdgeInsets.only(bottom: 6),
                child: Wrap(spacing: 6, runSpacing: 6, children: [
                  for (final v in const [100000, 250000, 500000, 1000000])
                    Chip2(money(v), on: toInt(_limit.text) == v, onTap: () => setState(() => _limit.text = '$v')),
                ]),
              ),
            Text(t('0 means no limit. Only the owner can change it.'), style: text.bodySmall),
            const SizedBox(height: 10),
            Text(t('Pays back within'), style: text.labelMedium),
            const SizedBox(height: 6),
            Align(
              alignment: Alignment.centerLeft,
              child: Seg<String>(
                items: {'7': '7 ${t('days')}', '14': '14 ${t('days')}', '30': '30 ${t('days')}'},
                value: const ['7', '14', '30'].contains(_days.text.trim()) ? _days.text.trim() : '14',
                onChanged: (v) => setState(() => _days.text = v),
              ),
            ),
            const SizedBox(height: 12),
            if (widget.customer == null) Field(label: '${t('Already owes from before')} (TSh)', controller: _opening, number: true, hint: '0'),
            Toggle(title: t('SMS reminder'), help: t('Sent 2 days before payment is due, and on the day.'), value: _remind, onChanged: (v) => setState(() => _remind = v)),
          ]),
        ),
        MainButton(
          label: t('Save customer'), red: true,
          icon: Icons.check_rounded,
          onTap: books.readOnly
              ? null
              : () async {
                  if (_name.text.trim().isEmpty) {
                    say(context, t("Type the customer's name."), error: true);
                    return;
                  }
                  await books.record('customer', {
                    'id': widget.customer?['id'] ?? newId(),
                    'name': _name.text.trim(),
                    'phone': _phone.text.trim(),
                    'area': _area.text.trim(),
                    'kind': _kind,
                    'price_list': _prices,
                    'limit': toInt(_limit.text),
                    'days': toInt(_days.text) == 0 ? 14 : toInt(_days.text),
                    'reminders': _remind,
                    if (widget.customer == null) 'opening_balance': toInt(_opening.text),
                  });
                  if (!context.mounted) return;
                  say(context, t('Customer saved.'));
                  Navigator.pop(context);
                },
        ),
      ],
    );
  }
}
