import 'package:material_ui/material_ui.dart';

import '../../core/format.dart';
import '../../core/i18n.dart';
import '../../core/session.dart';
import '../../core/theme.dart';
import '../../core/widgets.dart';

const _notes = [10000, 5000, 2000, 1000, 500];

/// Count the cash in the drawer. Lejja shows any difference against the books.
class CloseScreen extends StatefulWidget {
  const CloseScreen({super.key, this.page = false});

  /// True when opened on top of the shell rather than as a tab.
  final bool page;

  @override
  State<CloseScreen> createState() => _CloseScreenState();
}

class _CloseScreenState extends State<CloseScreen> {
  final Map<int, TextEditingController> _count = {for (final n in _notes) n: TextEditingController()};
  final _coins = TextEditingController();
  final _mpesa = TextEditingController();
  final _note = TextEditingController();
  bool _busy = false;

  @override
  void dispose() {
    for (final c in [..._count.values, _coins, _mpesa, _note]) {
      c.dispose();
    }
    super.dispose();
  }

  int get _counted => _notes.fold(0, (a, n) => a + n * toInt(_count[n]!.text)) + toInt(_coins.text);

  @override
  Widget build(BuildContext context) {
    final books = SessionScope.of(context).books!;
    final p = Pal.of(context);
    final now = DateTime.now();
    final e = books.expectedCash(now);
    final diff = _counted - e['expected']!;
    final children = <Widget>[
      if (!widget.page) ...[
        Text(t('Close the day'), style: Theme.of(context).textTheme.headlineMedium),
        Text('${dayLong(now)}. ${t('Count the cash in the drawer. Lejja shows any difference.')}', style: Theme.of(context).textTheme.bodySmall),
        const SizedBox(height: 12),
      ],
      StatGrid(children: [
        Stat(label: t('Expected cash'), value: 'TSh ${money(e['expected'])}', dark: true),
        Stat(label: t('Counted cash'), value: money(_counted), note: '${t('Difference')} ${diff > 0 ? '+' : ''}${money(diff)}',
            valueColor: diff == 0 ? p.green : (diff.abs() >= 2000 ? p.redText : null)),
      ]),
      Section(
        title: t('Count the notes'),
        child: Column(children: [
          for (final n in _notes)
            Padding(
              padding: const EdgeInsets.only(bottom: 8),
              child: Row(children: [
                SizedBox(width: 64, child: Text(money(n), style: TextStyle(fontWeight: FontWeight.w700, color: p.strong))),
                IconBox(icon: Icons.remove_rounded, label: '-', size: 32, onTap: () => setState(() {
                  final v = toInt(_count[n]!.text) - 1;
                  _count[n]!.text = v > 0 ? '$v' : '';
                })),
                const SizedBox(width: 6),
                Expanded(
                  child: TextField(
                    controller: _count[n],
                    keyboardType: TextInputType.number,
                    textAlign: TextAlign.center,
                    onChanged: (_) => setState(() {}),
                    decoration: const InputDecoration(hintText: '0', isDense: true),
                  ),
                ),
                const SizedBox(width: 6),
                IconBox(icon: Icons.add_rounded, label: '+', size: 32, onTap: () => setState(() => _count[n]!.text = '${toInt(_count[n]!.text) + 1}')),
                SizedBox(width: 76, child: Text(money(n * toInt(_count[n]!.text)), textAlign: TextAlign.right)),
              ]),
            ),
          Field(label: t('Coins'), controller: _coins, number: true, onChanged: (_) => setState(() {})),
          Field(label: t('M-Pesa statement total'), controller: _mpesa, number: true, hint: money(e['mpesa'])),
          Field(label: t('Note'), controller: _note),
        ]),
      ),
      Section(
        title: t('What the books expect'),
        child: Column(children: [
          Line(title: t('Day starts with cash of'), trailing: Text(money(e['opening']))),
          Line(title: t('Cash sales'), trailing: Text(money(e['cash']))),
          Line(title: t('Debts paid in cash'), trailing: Text(money(e['collected']))),
          Line(title: t('Paid out of drawer'), trailing: Text('-${money(e['paid_out'])}')),
          Line(title: 'M-Pesa', trailing: Text(money(e['mpesa']))),
          Line(title: t('Bank'), trailing: Text(money(e['bank']))),
          Line(title: t('On credit'), trailing: Text(money(e['credit']))),
        ]),
      ),
      MainButton(
        label: t('Close the day'), red: true,
        icon: Icons.check_rounded,
        busy: _busy,
        onTap: books.readOnly
            ? null
            : () async {
                setState(() => _busy = true);
                await books.record('day_close', {
                  'day': isoDay(now),
                  'notes': {for (final n in _notes) '$n': toInt(_count[n]!.text)},
                  'coins': toInt(_coins.text),
                  'mpesa_statement': _mpesa.text.trim().isEmpty ? null : toInt(_mpesa.text),
                  'note': _note.text.trim(),
                });
                if (!mounted || !context.mounted) return;
                setState(() => _busy = false);
                say(context, t('The day is closed.'));
              },
      ),
    ];
    if (widget.page) return SubPage(title: t('Close the day'), subtitle: dayLong(now), children: children);
    return ScrollPage(onRefresh: books.sync, children: children);
  }
}
