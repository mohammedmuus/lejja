import 'package:material_ui/material_ui.dart';

import '../../core/format.dart';
import '../../core/i18n.dart';
import '../../core/printer.dart';
import '../../core/session.dart';
import '../../core/widgets.dart';

/// A sale's lines, with a void for the owner.
Future<void> showReceipt(BuildContext context, Map<String, dynamic> sale) {
  final books = SessionScope.read(context).books!;
  final at = parseTime(sale['at']) ?? DateTime.now();
  return showModalBottomSheet<void>(
    useSafeArea: true,
    context: context,
    isScrollControlled: true,
    builder: (sheet) => Padding(
      padding: EdgeInsets.fromLTRB(20, 0, 20, MediaQuery.paddingOf(sheet).bottom + 26),
      child: SingleChildScrollView(child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        Text('${t('Receipt')} ${sale['number'] ?? ''}', style: Theme.of(sheet).textTheme.titleLarge),
        Text('${dayShort(at)} ${timeOf(at)}${sale['voided'] == true ? ', ${t('Voided')}' : ''}', style: Theme.of(sheet).textTheme.bodySmall),
        const SizedBox(height: 10),
        for (final l in (sale['lines'] as List? ?? const []).cast<Map<String, dynamic>>())
          Line(title: '${l['name']}', subtitle: '${qty(toNum(l['qty']))} x ${money(l['price'])}', trailing: Text(money(l['amount']))),
        if (toInt(sale['discount']) > 0) Line(title: t('Discount'), trailing: Text('-${money(sale['discount'])}')),
        Line(title: t('Total'), trailing: Text('TSh ${money(sale['total'])}', style: const TextStyle(fontWeight: FontWeight.w800))),
        const SizedBox(height: 14),
        SoftButton(
          label: t('Print'),
          icon: Icons.print_outlined,
          onTap: () async {
            final ok = await ReceiptPrinter.saved() != null && await ReceiptPrinter.receipt(books.shop, sale);
            if (sheet.mounted) say(sheet, ok ? t('Sent to the printer.') : t('Choose the Bluetooth printer in Settings first.'), error: !ok);
          },
        ),
        const SizedBox(height: 8),
        if (books.isOwner && sale['voided'] != true && !books.readOnly)
          SoftButton(
            label: t('Void'),
            icon: Icons.block_rounded,
            onTap: () async {
              final reason = await askReason(sheet, '${t('Sale')} ${sale['number'] ?? ''}, TSh ${money(sale['total'])}');
              if (reason == null) return;
              await books.record('sale_void', {'sale': sale['id'], 'reason': reason});
              if (sheet.mounted) Navigator.pop(sheet);
            },
          ),
      ])),
    ),
  );
}
