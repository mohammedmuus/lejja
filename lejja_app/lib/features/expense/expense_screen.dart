import 'package:flutter/services.dart';
import 'package:image_picker/image_picker.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api.dart';
import '../../core/books.dart';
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
  int _shown = 20;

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
    final list = books.expenses.take(_shown).toList();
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
              Text(t('Saved, one tap'), style: Theme.of(context).textTheme.labelMedium),
              const SizedBox(height: 6),
              Wrap(spacing: 6, runSpacing: 6, children: [
                for (final s in books.saved)
                  GestureDetector(
                    onLongPress: () => books.record('saved_expense', {'id': s['id'], 'delete': true}),
                    child: Chip2('${s['name']}, ${money(s['amount'])}', onTap: () => setState(() {
                      _category = '${s['category']}';
                      _amount.text = '${s['amount']}';
                      _paid = '${s['paid_from']}';
                      _note.text = '${s['name']}';
                    })),
                  ),
              ]),
              const SizedBox(height: 12),
            ],
            Text(t('Category'), style: Theme.of(context).textTheme.labelMedium),
            const SizedBox(height: 6),
            Wrap(spacing: 6, runSpacing: 6, children: [
              for (final c in books.categories) Chip2(t('${c['name']}'), on: _category == '${c['id']}', onTap: () => setState(() => _category = '${c['id']}')),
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
            Toggle(title: t('Save for one tap next time'), help: t('The note becomes the name.'), value: _keep, onChanged: (v) => setState(() => _keep = v)),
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
          child: list.isEmpty
              ? Empty(t('No expenses yet.'))
              : Column(children: [
                  for (final e in list)
                    Line(
                      strike: e['voided'] == true,
                      lead: Avatar('', icon: Icons.receipt_long_outlined),
                      title: t('${e['category_name']}'),
                      subtitle: '${dayShort(parseTime(e['at']) ?? now)}${'${e['note'] ?? ''}'.isEmpty ? '' : ', ${e['note']}'}',
                      trailing: Text(money(e['amount']), style: TextStyle(fontWeight: FontWeight.w700, color: p.strong)),
                      onTap: books.isOwner && e['voided'] != true && e['pending'] != true
                          ? () async {
                              final reason = await askReason(context, '${t('${e['category_name']}')}, TSh ${money(e['amount'])}');
                              if (reason != null) await books.record('expense_void', {'expense': e['id'], 'reason': reason});
                            }
                          : null,
                    ),
                  if (books.expenses.length > _shown) TextButton(onPressed: () => setState(() => _shown += 20), child: Text(t('Show more'))),
                ]),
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
