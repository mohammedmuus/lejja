import 'package:material_ui/material_ui.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../core/api.dart';
import '../../core/books.dart';
import '../../core/format.dart';
import '../../core/i18n.dart';
import '../../core/session.dart';
import '../../core/widgets.dart';
import 'receipt_sheet.dart';

/// Quotations: prices written for customers who have not paid yet. Listed newest first,
/// thirty at a time, and filtered by open, sold or cancelled.
class QuotationsScreen extends StatefulWidget {
  const QuotationsScreen({super.key});

  @override
  State<QuotationsScreen> createState() => _QuotationsScreenState();
}

class _QuotationsScreenState extends State<QuotationsScreen> {
  String _state = 'open';
  int _shown = 30;

  @override
  Widget build(BuildContext context) {
    final books = SessionScope.of(context).books!;
    final text = Theme.of(context).textTheme;
    final all = books.quotes.where((q) => _state == 'all' || q['state'] == _state).toList();
    final list = all.take(_shown).toList();
    return ScrollPage(children: [
      Text(t('Invoices'), style: text.headlineMedium),
      Text(t('Prices written for customers who have not paid yet. Open one to download it or record the sale.'), style: text.bodySmall),
      const SizedBox(height: 12),
      Seg<String>(
        items: {'open': t('Open'), 'sold': t('Sold'), 'cancelled': t('Cancelled'), 'all': t('All')},
        value: _state,
        onChanged: (v) => setState(() {
          _state = v;
          _shown = 30;
        }),
      ),
      const SizedBox(height: 12),
      if (list.isEmpty)
        Padding(padding: const EdgeInsets.symmetric(vertical: 30), child: Center(child: Text(t('No invoices here.'), style: text.bodySmall)))
      else
        for (final q in list)
          Line(
            title: '${q['number'] == null ? '' : '${q['number']}  '}${'${q['name'] ?? ''}'.isEmpty ? t('Customer') : q['name']}',
            subtitle: '${dayShort(parseTime(q['at']) ?? DateTime.now())} ${timeOf(parseTime(q['at']) ?? DateTime.now())}',
            strike: q['state'] == 'cancelled',
            trailing: Column(crossAxisAlignment: CrossAxisAlignment.end, children: [
              Text('TSh ${money(q['total'])}', style: const TextStyle(fontWeight: FontWeight.w700)),
              const SizedBox(height: 3),
              QuoteState(state: '${q['state']}'),
            ]),
            onTap: () => openQuotation(context, '${q['id']}'),
          ),
      if (all.length > list.length) ...[
        const SizedBox(height: 10),
        SoftButton(label: t('Show more'), icon: Icons.expand_more_rounded, onTap: () => setState(() => _shown += 30)),
      ],
    ]);
  }
}

class QuoteState extends StatelessWidget {
  const QuoteState({super.key, required this.state});

  final String state;

  @override
  Widget build(BuildContext context) {
    return switch (state) {
      'sold' => Chip2(t('Sold'), tone: Tone.green),
      'cancelled' => Chip2(t('Cancelled'), tone: Tone.red),
      _ => Chip2(t('Open'), tone: Tone.amber),
    };
  }
}

/// Opens one quotation in a sheet: its lines, the PDF, WhatsApp, and recording the sale when the customer pays.
Future<void> openQuotation(BuildContext context, String id) {
  return showModalBottomSheet<void>(
    useSafeArea: true,
    context: context,
    isScrollControlled: true,
    builder: (_) => _QuotationSheet(id: id),
  );
}

class _QuotationSheet extends StatefulWidget {
  const _QuotationSheet({required this.id});

  final String id;

  @override
  State<_QuotationSheet> createState() => _QuotationSheetState();
}

class _QuotationSheetState extends State<_QuotationSheet> {
  String _method = 'cash';
  String? _customer;
  bool _busy = false;

  Future<void> _pdf(Books books) async {
    try {
      final res = await books.api.post('/reports/ticket/', body: {'kind': 'quote', 'id': widget.id});
      await launchUrl(Uri.parse('${res['url']}'), mode: LaunchMode.externalApplication);
    } on ApiError catch (e) {
      if (mounted) say(context, e.offline ? t('The PDF needs internet. You can still send it on WhatsApp.') : e.message, error: true);
    }
  }

  Future<void> _whatsapp(Books books, Map<String, dynamic> q) async {
    final lines = (q['lines'] as List? ?? const []).cast<Map<String, dynamic>>();
    final buffer = StringBuffer()
      ..writeln('${books.shop['name'] ?? 'Lejja'}')
      ..writeln('${t('Invoice')} ${q['number'] ?? ''}')
      ..writeln();
    for (final l in lines) {
      buffer.writeln('${l['name']}: ${qty(toNum(l['qty']))} x ${money(l['price'])} = ${money(l['amount'])}');
    }
    if (toInt(q['discount']) > 0) buffer.writeln('${t('Discount')}: -${money(q['discount'])}');
    buffer
      ..writeln('${t('Total')}: TSh ${money(q['total'])}')
      ..writeln()
      ..write(t('Not paid yet'));
    var phone = '${q['phone'] ?? ''}'.replaceAll(RegExp(r'\D'), '');
    if (phone.startsWith('0') && phone.length == 10) phone = '255${phone.substring(1)}';
    final uri = Uri.parse('https://wa.me/$phone?text=${Uri.encodeComponent(buffer.toString())}');
    await launchUrl(uri, mode: LaunchMode.externalApplication);
  }

  Future<void> _sell(Books books, Map<String, dynamic> q) async {
    if (_method == 'credit' && _customer == null) {
      say(context, t('Pick the customer for a sale on credit.'), error: true);
      return;
    }
    setState(() => _busy = true);
    final saleId = await books.record('quote_sell', {'quote': widget.id, 'method': _method, 'customer': _method == 'credit' ? _customer : null});
    if (!mounted) return;
    Navigator.pop(context);
    say(context, t('Sale recorded. Stock and profit updated.'));
    final sale = books.sales.where((s) => s['id'] == saleId).firstOrNull;
    if (sale != null && context.mounted) await showReceipt(context, sale);
  }

  Future<void> _cancel(Books books) async {
    final go = await showDialog<bool>(
      context: context,
      builder: (d) => AlertDialog(
        title: Text(t('Cancel invoice')),
        content: Text(t('If the customer will not buy, cancel it. It stays in the list.')),
        actions: [
          TextButton(onPressed: () => Navigator.pop(d, false), child: Text(t('Back'))),
          TextButton(onPressed: () => Navigator.pop(d, true), child: Text(t('Cancel invoice'))),
        ],
      ),
    );
    if (go != true) return;
    await books.record('quote_cancel', {'quote': widget.id});
    if (mounted) Navigator.pop(context);
  }

  @override
  Widget build(BuildContext context) {
    final books = SessionScope.of(context).books!;
    final text = Theme.of(context).textTheme;
    final q = books.quotes.where((x) => x['id'] == widget.id).firstOrNull;
    if (q == null) return const SizedBox(height: 120);
    final at = parseTime(q['at']) ?? DateTime.now();
    final open = q['state'] == 'open';
    return Padding(
      padding: EdgeInsets.fromLTRB(20, 0, 20, MediaQuery.viewInsetsOf(context).bottom + MediaQuery.paddingOf(context).bottom + 24),
      child: ConstrainedBox(
        constraints: BoxConstraints(maxHeight: MediaQuery.sizeOf(context).height * .85),
        child: SingleChildScrollView(
          child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            Row(children: [
              Expanded(child: Text('${t('Invoice')} ${q['number'] ?? ''}', style: text.titleLarge)),
              QuoteState(state: '${q['state']}'),
            ]),
            Text('${dayShort(at)} ${timeOf(at)}', style: text.bodySmall),
            if ('${q['name'] ?? ''}'.isNotEmpty || '${q['phone'] ?? ''}'.isNotEmpty) ...[
              const SizedBox(height: 6),
              Text([q['name'], q['phone']].where((x) => '${x ?? ''}'.isNotEmpty).join(', '), style: text.titleSmall),
            ],
            const SizedBox(height: 8),
            for (final l in (q['lines'] as List? ?? const []).cast<Map<String, dynamic>>())
              Line(title: '${l['name']}', subtitle: '${qty(toNum(l['qty']))} x ${money(l['price'])}', trailing: Text(money(l['amount']))),
            if (toInt(q['discount']) > 0) Line(title: t('Discount'), trailing: Text('-${money(q['discount'])}')),
            Line(title: t('Total'), trailing: Text('TSh ${money(q['total'])}', style: const TextStyle(fontWeight: FontWeight.w800))),
            const SizedBox(height: 12),
            Row(children: [
              Expanded(child: SoftButton(label: t('Download PDF'), icon: Icons.picture_as_pdf_outlined, onTap: () => _pdf(books))),
              const SizedBox(width: 8),
              Expanded(child: SoftButton(label: 'WhatsApp', icon: Icons.chat_outlined, onTap: () => _whatsapp(books, q))),
            ]),
            if (open && !books.readOnly) ...[
              const SizedBox(height: 16),
              Text(t('The customer paid'), style: text.titleMedium),
              const SizedBox(height: 8),
              Seg<String>(
                items: {'cash': t('Cash'), 'mpesa': 'M-Pesa', 'bank': t('Bank'), if (books.may('credit')) 'credit': t('Credit')},
                value: _method,
                onChanged: (v) => setState(() => _method = v),
              ),
              if (_method == 'credit') ...[
                const SizedBox(height: 10),
                DropdownButtonFormField<String>(
                  initialValue: _customer,
                  isExpanded: true,
                  decoration: InputDecoration(labelText: t('Customer')),
                  items: [
                    for (final c in books.customers.where((c) => c['active'] != false))
                      DropdownMenuItem(value: '${c['id']}', child: Text('${c['name']}', overflow: TextOverflow.ellipsis)),
                  ],
                  onChanged: (v) => setState(() => _customer = v),
                ),
              ],
              const SizedBox(height: 12),
              MainButton(label: t('Record sale'), red: true, icon: Icons.check_rounded, busy: _busy, onTap: () => _sell(books, q)),
              const SizedBox(height: 8),
              TextButton(onPressed: () => _cancel(books), child: Text(t('Cancel invoice'))),
            ],
          ]),
        ),
      ),
    );
  }
}
