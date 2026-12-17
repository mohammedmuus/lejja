import 'package:flutter/services.dart';
import 'package:image_picker/image_picker.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api.dart';
import '../../core/books.dart';
import '../../core/config.dart';
import '../../core/format.dart';
import '../../core/glass.dart';
import '../../core/i18n.dart';
import '../../core/session.dart';
import '../../core/theme.dart';
import '../../core/widgets.dart';

class ExpenseScreen extends StatefulWidget {
  const ExpenseScreen({super.key});

  @override
  State<ExpenseScreen> createState() => _ExpenseScreenState();
}

class _ExpenseScreenState extends State<ExpenseScreen> {
  final _amount = TextEditingController();
  final _note = TextEditingController();
  String? _category;
  String _paid = 'cash';
  bool _keep = false;
  bool _busy = false;
  XFile? _photo;

  @override
  void dispose() {
    _amount.dispose();
    _note.dispose();
    super.dispose();
  }

  Future<void> _save(Books books) async {
    final amount = toInt(_amount.text);
    if (_category == null || amount <= 0) {
      say(context, t('Type the name, category and amount.'), error: true);
      return;
    }
    setState(() => _busy = true);
    final id = await books.record('expense', {'category': int.tryParse(_category!) ?? _category, 'amount': amount, 'paid_from': _paid, 'note': _note.text.trim()});
    if (_keep && _note.text.trim().isNotEmpty) {
      await books.record('saved_expense', {'name': _note.text.trim(), 'category': int.tryParse(_category!) ?? _category, 'amount': amount, 'paid_from': _paid});
    }
    final photo = _photo;
    if (photo != null) {
      try {
        await books.sync();
        await books.api.multipart('/expenses/$id/receipt/', const {}, [Upload('photo', photo.path)]);
      } on ApiError catch (_) {
        if (mounted) say(context, t('The receipt photo needs internet. Add it again when online.'), error: true);
      }
    }
    if (!mounted) return;
    setState(() {
      _busy = false;
      _amount.clear();
      _note.clear();
      _photo = null;
      _keep = false;
    });
    say(context, t('Expense saved to the books.'));
  }

  /// A repeat expense: record it as it is, fill the form to change it first, or remove it.
  Future<void> _repeat(Books books, Map<String, dynamic> s) async {
    final cat = books.categories.where((c) => '${c['id']}' == '${s['category']}').firstOrNull;
    final pick = await showModalBottomSheet<String>(
      context: context,
      useSafeArea: true,
      builder: (sheet) => Padding(
        padding: EdgeInsets.fromLTRB(20, 0, 20, MediaQuery.paddingOf(sheet).bottom + 20),
        child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          Text('${s['name']}', style: Theme.of(sheet).textTheme.titleLarge),
          Text('${t('${cat?['name'] ?? ''}')}, ${t(_paidName('${s['paid_from']}'))}', style: Theme.of(sheet).textTheme.bodySmall),
          const SizedBox(height: 8),
          Text('TSh ${money(s['amount'])}', style: Theme.of(sheet).textTheme.headlineSmall),
          const SizedBox(height: 14),
          if (!books.readOnly) MainButton(label: t('Record it now'), red: true, icon: Icons.check_rounded, onTap: () => Navigator.pop(sheet, 'now')),
          const SizedBox(height: 8),
          if (!books.readOnly) SoftButton(label: t('Change the amount first'), icon: Icons.edit_outlined, onTap: () => Navigator.pop(sheet, 'edit')),
          const SizedBox(height: 8),
          if (!books.readOnly) SoftButton(label: t('Remove from repeat expenses'), icon: Icons.close_rounded, onTap: () => Navigator.pop(sheet, 'remove')),
        ]),
      ),
    );
    if (!mounted || pick == null) return;
    if (pick == 'now') {
      await books.record('expense', {'category': s['category'], 'amount': toInt(s['amount']), 'paid_from': s['paid_from'], 'note': '${s['name']}'});
      if (mounted) say(context, t('Expense saved to the books.'));
    } else if (pick == 'edit') {
      setState(() {
        _category = '${s['category']}';
        _amount.text = '${s['amount']}';
        _paid = '${s['paid_from']}';
        _note.text = '${s['name']}';
      });
    } else if (pick == 'remove') {
      await books.record('saved_expense', {'id': s['id'], 'delete': true});
    }
  }

  static String _paidName(String v) => const {'cash': 'Cash', 'mpesa': 'M-Pesa', 'bank': 'Bank'}[v] ?? v;

  /// A new category is made on the server, so the expense can use it at once on every device.
  Future<void> _newCategory(Books books) async {
    final name = TextEditingController();
    final go = await showDialog<bool>(
      context: context,
      builder: (d) => AlertDialog(
        title: Text(t('New category')),
        content: TextField(controller: name, autofocus: true, maxLength: 60, decoration: InputDecoration(hintText: t('For example Transport'))),
        actions: [
          TextButton(onPressed: () => Navigator.pop(d, false), child: Text(t('Cancel'))),
          TextButton(onPressed: () => Navigator.pop(d, true), child: Text(t('Add'))),
        ],
      ),
    );
    final text = name.text.trim();
    name.dispose();
    if (go != true || text.isEmpty || !mounted) return;
    try {
      final res = await books.api.post('/sync/push/', body: {'ops': [{'id': newId(), 'kind': 'category', 'data': {'name': text}}]});
      final r = ((res['results'] as List?) ?? const []).cast<Map<String, dynamic>>().firstOrNull;
      if (r != null && r['ok'] != true) throw ApiError('${r['error'] ?? t('Could not save. Try again.')}');
      await books.sync();
      final made = books.categories.where((c) => '${c['name']}'.toLowerCase() == text.toLowerCase()).firstOrNull;
      if (mounted) {
        setState(() => _category = made == null ? _category : '${made['id']}');
        say(context, t('Category added.'));
      }
    } on ApiError catch (e) {
      if (mounted) say(context, e.offline ? t('Adding a category needs internet.') : e.message, error: true);
    }
  }

  /// The expense and its receipt photo, with a void for the owner.
  Future<void> _open(Books books, Map<String, dynamic> e) async {
    await showModalBottomSheet<void>(
      context: context,
      useSafeArea: true,
      isScrollControlled: true,
      builder: (sheet) => Padding(
        padding: EdgeInsets.fromLTRB(20, 0, 20, MediaQuery.paddingOf(sheet).bottom + 20),
        child: SingleChildScrollView(
          child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            Text(t('${e['category_name']}'), style: Theme.of(sheet).textTheme.titleLarge),
            Text('${dayShort(parseTime(e['at']) ?? DateTime.now())} ${timeOf(parseTime(e['at']) ?? DateTime.now())}, ${t(_paidName('${e['paid_from']}'))}${e['voided'] == true ? ', ${t('Voided')}' : ''}',
                style: Theme.of(sheet).textTheme.bodySmall),
            const SizedBox(height: 8),
            Text('TSh ${money(e['amount'])}', style: Theme.of(sheet).textTheme.headlineSmall),
            if ('${e['note'] ?? ''}'.isNotEmpty) Padding(padding: const EdgeInsets.only(top: 6), child: Text('${e['note']}')),
            const SizedBox(height: 14),
            if (e['has_receipt'] == true) _ReceiptPhoto(books: books, id: '${e['id']}') else Text(t('No receipt photo.'), style: Theme.of(sheet).textTheme.bodySmall),
            const SizedBox(height: 12),
            if (books.isOwner && e['voided'] != true && e['pending'] != true && !books.readOnly)
              SoftButton(
                label: t('Void'),
                icon: Icons.block_rounded,
                onTap: () async {
                  final reason = await askReason(sheet, '${t('${e['category_name']}')}, TSh ${money(e['amount'])}');
                  if (reason == null) return;
                  await books.record('expense_void', {'expense': e['id'], 'reason': reason});
                  if (sheet.mounted) Navigator.pop(sheet);
                },
              ),
          ]),
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final books = SessionScope.of(context).books!;
    final p = Pal.of(context);
    _category ??= books.categories.isNotEmpty ? '${books.categories.first['id']}' : null;
    final now = DateTime.now();
    final today = books.expenses.where((e) => e['voided'] != true && _same(parseTime(e['at']), now)).fold<num>(0, (a, e) => a + toNum(e['amount']));
    final month = books.expenses.where((e) {
      final d = parseTime(e['at']);
      return e['voided'] != true && d != null && d.year == now.year && d.month == now.month;
    }).fold<num>(0, (a, e) => a + toNum(e['amount']));
    return ScrollPage(
      onRefresh: books.sync,
      children: [
        Text(t('Expenses'), style: Theme.of(context).textTheme.headlineMedium),
        Text(t('Every shilling spent goes straight into profit and loss.'), style: Theme.of(context).textTheme.bodySmall),
        const SizedBox(height: 12),
        StatGrid(children: [
          Stat(label: t('Today'), value: 'TSh ${money(today)}', dark: true),
          Stat(label: t('This month'), value: money(month)),
        ]),
        Section(
          title: t('Add expense'),
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            if (books.saved.isNotEmpty) ...[
              Text(t('Repeat expenses'), style: Theme.of(context).textTheme.labelMedium),
              Text(t('Tap one to record it again.'), style: Theme.of(context).textTheme.bodySmall),
              const SizedBox(height: 8),
              LayoutBuilder(builder: (context, box) {
                final w = box.maxWidth >= 520 ? (box.maxWidth - 16) / 3 : (box.maxWidth - 8) / 2;
                return Wrap(spacing: 8, runSpacing: 8, children: [
                  for (final s in books.saved)
                    SizedBox(width: w, child: _RepeatCard(item: s, category: t('${books.categories.where((c) => '${c['id']}' == '${s['category']}').firstOrNull?['name'] ?? ''}'), onTap: () => _repeat(books, s))),
                ]);
              }),
              const SizedBox(height: 14),
            ],
            Text(t('Category'), style: Theme.of(context).textTheme.labelMedium),
            const SizedBox(height: 6),
            Wrap(spacing: 6, runSpacing: 6, children: [
              for (final c in books.categories) Chip2(t('${c['name']}'), on: _category == '${c['id']}', onTap: () => setState(() => _category = '${c['id']}')),
              if (books.isOwner && !books.readOnly) Chip2('+ ${t('New category')}', tone: Tone.green, onTap: () => _newCategory(books)),
            ]),
            const SizedBox(height: 12),
            _AmountPad(controller: _amount, onChanged: () => setState(() {})),
            Text(t('Paid from'), style: Theme.of(context).textTheme.labelMedium),
            const SizedBox(height: 6),
            Align(
              alignment: Alignment.centerLeft,
              child: Seg<String>(items: {'cash': t('Cash'), 'mpesa': 'M-Pesa', 'bank': t('Bank')}, value: _paid, onChanged: (v) => setState(() => _paid = v)),
            ),
            const SizedBox(height: 12),
            Field(label: t('Note'), controller: _note, hint: t('Note, for example boda to Kariakoo')),
            Toggle(title: t('Save as a repeat expense'), help: t('It shows at the top of this page. The note becomes the name.'), value: _keep, onChanged: (v) => setState(() => _keep = v)),
            Row(children: [
              SoftButton(
                label: _photo == null ? t('Receipt') : t('Photo added'),
                icon: _photo == null ? Icons.photo_camera_outlined : Icons.check_rounded,
                onTap: () async {
                  final pic = await ImagePicker().pickImage(source: ImageSource.camera, maxWidth: 1600, imageQuality: 75);
                  if (pic != null) setState(() => _photo = pic);
                },
              ),
              const SizedBox(width: 10),
              Expanded(child: MainButton(label: t('Save expense'), red: true, icon: Icons.check_rounded, busy: _busy, onTap: books.readOnly ? null : () => _save(books))),
            ]),
          ]),
        ),
        Section(
          title: t('Recorded expenses'),
          child: PagedList<Map<String, dynamic>>(
            items: books.expenses,
            empty: t('No expenses yet.'),
            hint: t('Search by category or note'),
            tags: {'cash': t('Cash'), 'mpesa': 'M-Pesa', 'bank': t('Bank')},
            tagOf: (e) => '${e['paid_from']}',
            textOf: (e) => '${t('${e['category_name']}')} ${e['category_name']} ${e['note'] ?? ''} ${e['amount']}',
            itemBuilder: (e) => Line(
              strike: e['voided'] == true,
              lead: Avatar('', icon: e['receipt'] == true ? Icons.photo_outlined : Icons.receipt_long_outlined),
              title: t('${e['category_name']}'),
              subtitle: '${dayShort(parseTime(e['at']) ?? now)}${'${e['note'] ?? ''}'.isEmpty ? '' : ', ${e['note']}'}',
              trailing: Text(money(e['amount']), style: TextStyle(fontWeight: FontWeight.w700, color: p.strong)),
              onTap: () => _open(books, e),
            ),
          ),
        ),
      ],
    );
  }

  static bool _same(DateTime? a, DateTime b) => a != null && a.year == b.year && a.month == b.month && a.day == b.day;
}


/// The amount shown large, typed with a number pad as on a till: 1 to 9, 000, 0 and Del.
class _AmountPad extends StatelessWidget {
  const _AmountPad({required this.controller, required this.onChanged});

  final TextEditingController controller;
  final VoidCallback onChanged;

  void _press(String key) {
    var v = controller.text;
    if (key == 'del') {
      v = v.isEmpty ? v : v.substring(0, v.length - 1);
    } else if (v.length < 10 && !(v.isEmpty && key.startsWith('0'))) {
      v += key;
    }
    controller.text = v;
    onChanged();
  }

  @override
  Widget build(BuildContext context) {
    final p = Pal.of(context);
    const keys = ['1', '2', '3', '4', '5', '6', '7', '8', '9', '000', '0', 'del'];
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      Glass(
        padding: const EdgeInsets.fromLTRB(16, 12, 16, 12),
        child: Row(children: [
          Text(t('Amount'), style: Theme.of(context).textTheme.bodySmall),
          const Spacer(),
          Text('TSh ${money(toInt(controller.text))}', style: TextStyle(fontFamily: 'Jakarta', fontSize: 24, fontWeight: FontWeight.w800, color: p.strong)),
        ]),
      ),
      const SizedBox(height: 8),
      GridView.count(
        crossAxisCount: 3,
        shrinkWrap: true,
        physics: const NeverScrollableScrollPhysics(),
        mainAxisSpacing: 6,
        crossAxisSpacing: 6,
        childAspectRatio: 2.6,
        children: [
          for (final k in keys)
            Glass(
              radius: 14,
              padding: EdgeInsets.zero,
              onTap: () {
                HapticFeedback.selectionClick();
                _press(k);
              },
              child: Center(
                child: k == 'del'
                    ? Icon(Icons.backspace_outlined, size: 18, color: p.strong)
                    : Text(k, style: TextStyle(fontFamily: 'Jakarta', fontSize: 17, fontWeight: FontWeight.w600, color: p.strong)),
              ),
            ),
        ],
      ),
      const SizedBox(height: 12),
    ]);
  }
}


/// One repeat expense: its name and amount, tapped to record it again.
class _RepeatCard extends StatelessWidget {
  const _RepeatCard({required this.item, required this.category, required this.onTap});

  final Map<String, dynamic> item;
  final String category;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final p = Pal.of(context);
    return Material(
      color: p.soft,
      borderRadius: BorderRadius.circular(14),
      child: InkWell(
        borderRadius: BorderRadius.circular(14),
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.fromLTRB(12, 10, 10, 10),
          child: Row(children: [
            Expanded(
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text('${item['name']}', maxLines: 1, overflow: TextOverflow.ellipsis, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 13)),
                Text(category, maxLines: 1, overflow: TextOverflow.ellipsis, style: Theme.of(context).textTheme.bodySmall),
                const SizedBox(height: 2),
                Text('TSh ${money(item['amount'])}', style: TextStyle(fontWeight: FontWeight.w800, fontSize: 13, color: p.strong)),
              ]),
            ),
            Icon(Icons.replay_rounded, size: 18, color: p.redText),
          ]),
        ),
      ),
    );
  }
}

/// The receipt photo, loaded from the server only when the expense is opened.
class _ReceiptPhoto extends StatefulWidget {
  const _ReceiptPhoto({required this.books, required this.id});

  final Books books;
  final String id;

  @override
  State<_ReceiptPhoto> createState() => _ReceiptPhotoState();
}

class _ReceiptPhotoState extends State<_ReceiptPhoto> {
  late final Future<Uint8List> _bytes = widget.books.api.download('${AppConfig.api}/expenses/${widget.id}/receipt/');

  @override
  Widget build(BuildContext context) {
    return FutureBuilder<Uint8List>(
      future: _bytes,
      builder: (context, snap) {
        if (snap.hasError) {
          final e = snap.error;
          return Text(e is ApiError && e.offline ? t('The receipt photo needs internet.') : t('The file could not be opened.'), style: Theme.of(context).textTheme.bodySmall);
        }
        if (!snap.hasData) return const SizedBox(height: 160, child: Center(child: CircularProgressIndicator(strokeWidth: 2)));
        return ClipRRect(
          borderRadius: BorderRadius.circular(14),
          child: InteractiveViewer(maxScale: 4, child: Image.memory(snap.data!, fit: BoxFit.contain)),
        );
      },
    );
  }
}
