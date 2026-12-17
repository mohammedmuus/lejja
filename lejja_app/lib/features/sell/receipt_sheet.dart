import 'package:material_ui/material_ui.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../core/api.dart';
import '../../core/books.dart';

import '../../core/format.dart';
import '../../core/i18n.dart';
import '../../core/printer.dart';
import '../../core/session.dart';
import '../../core/theme.dart';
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
        _PrintButton(books: books, sale: sale),
        const SizedBox(height: 8),
        _PdfButton(books: books, sale: sale),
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

/// Prints on the Bluetooth printer chosen in Lejja's settings. The answer shows inside the sheet, where it can be seen.
class _PrintButton extends StatefulWidget {
  const _PrintButton({required this.books, required this.sale});

  final Books books;
  final Map<String, dynamic> sale;

  @override
  State<_PrintButton> createState() => _PrintButtonState();
}

class _PrintButtonState extends State<_PrintButton> {
  bool _busy = false;
  String _said = '';
  bool _bad = false;

  Future<void> _print() async {
    if (await ReceiptPrinter.saved() == null) {
      if (!mounted) return;
      await showDialog<void>(
        context: context,
        builder: (d) => AlertDialog(
          title: Text(t('No printer chosen yet')),
          content: Text(t("First pair the printer in your phone's Bluetooth settings. Then in Lejja open More, Settings and tap Bluetooth printer to choose it. You can download the PDF instead.")),
          actions: [TextButton(onPressed: () => Navigator.pop(d), child: Text(t('OK')))],
        ),
      );
      return;
    }
    setState(() {
      _busy = true;
      _said = t('Printing');
      _bad = false;
    });
    final ok = await ReceiptPrinter.receipt(widget.books.shop, widget.sale);
    if (!mounted) return;
    setState(() {
      _busy = false;
      _bad = !ok;
      _said = ok ? t('Sent to the printer.') : t('The printer did not answer. Check that it is on and near the phone.');
    });
  }

  @override
  Widget build(BuildContext context) {
    final p = Pal.of(context);
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, mainAxisSize: MainAxisSize.min, children: [
      SoftButton(label: _busy ? t('Printing') : t('Print'), icon: Icons.print_outlined, onTap: _busy ? null : _print),
      if (_said.isNotEmpty && !_busy)
        Padding(
          padding: const EdgeInsets.only(top: 6),
          child: Text(_said, textAlign: TextAlign.center, style: TextStyle(fontSize: 12.5, color: _bad ? p.redText : p.strong)),
        ),
    ]);
  }
}

/// Opens the receipt as a PDF, the same way as an invoice, for a shop with no Bluetooth printer.
class _PdfButton extends StatefulWidget {
  const _PdfButton({required this.books, required this.sale});

  final Books books;
  final Map<String, dynamic> sale;

  @override
  State<_PdfButton> createState() => _PdfButtonState();
}

class _PdfButtonState extends State<_PdfButton> {
  bool _busy = false;
  String _err = '';

  Future<void> _open() async {
    setState(() {
      _busy = true;
      _err = '';
    });
    try {
      // A sale made a moment ago may still be on its way to the server, so send it first.
      if (widget.sale['pending'] == true || widget.books.waiting > 0) await widget.books.sync();
      final res = await widget.books.api.post('/reports/ticket/', body: {'kind': 'receipt', 'id': widget.sale['id']});
      await launchUrl(Uri.parse('${res['url']}?dl=1'), mode: LaunchMode.externalApplication);
    } on ApiError catch (e) {
      if (mounted) {
        setState(() => _err = e.offline ? t('The PDF needs internet. Try again when you are online.') : (e.status == 404 ? t('This sale is still sending. Try again in a moment.') : e.message));
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, mainAxisSize: MainAxisSize.min, children: [
      SoftButton(label: _busy ? t('Preparing the PDF') : t('Download PDF'), icon: Icons.picture_as_pdf_outlined, onTap: _busy ? null : _open),
      if (_err.isNotEmpty)
        Padding(
          padding: const EdgeInsets.only(top: 6),
          child: Text(_err, textAlign: TextAlign.center, style: TextStyle(fontSize: 12.5, color: Pal.of(context).redText)),
        ),
    ]);
  }
}
