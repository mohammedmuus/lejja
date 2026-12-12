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
            Field(label: '${t('Credit limit')} (TSh)', controller: _limit, number: true, readOnly: widget.customer != null && !books.isOwner),
            Text(t('0 means no limit. Only the owner can change it.'), style: text.bodySmall),
            const SizedBox(height: 10),
            Field(label: t('Pays back within (days)'), controller: _days, number: true),
            if (widget.customer == null) Field(label: '${t('Already owes from before')} (TSh)', controller: _opening, number: true, hint: '0'),
            Toggle(title: t('SMS reminders'), help: t('Lejja can text the amount owed when you ask.'), value: _remind, onChanged: (v) => setState(() => _remind = v)),
          ]),
        ),
        MainButton(
          label: t('Save customer'),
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
