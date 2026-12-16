import 'package:material_ui/material_ui.dart';

import '../../core/i18n.dart';
import '../../core/session.dart';
import '../../core/widgets.dart';
import '../auth/gate_screens.dart';

/// After the first sign in: lock the app with a fingerprint, face or 4 digit PIN.
Future<void> offerUnlock(BuildContext context) async {
  final session = SessionScope.read(context);
  final hasBio = await session.biometrics.available();
  if (!context.mounted) return;
  await showModalBottomSheet<void>(
    useSafeArea: true,
    context: context,
    isScrollControlled: true,
    builder: (context) => Padding(
      padding: EdgeInsets.fromLTRB(20, 0, 20, MediaQuery.paddingOf(context).bottom + 28),
      child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        Text(t('Lock Lejja on this phone'), style: Theme.of(context).textTheme.titleLarge),
        const SizedBox(height: 6),
        Text(t('Anyone who picks up the phone would need your fingerprint, face or PIN to open the shop.'), style: Theme.of(context).textTheme.bodySmall),
        const SizedBox(height: 16),
        if (hasBio) ...[
          MainButton(
            label: t('Use fingerprint or face'),
            icon: Icons.fingerprint_rounded,
            onTap: () async {
              Navigator.pop(context);
              await session.answerUnlockOffer(true);
            },
          ),
          const SizedBox(height: 8),
        ],
        SoftButton(
          label: t('Set a 4 digit PIN'),
          icon: Icons.pin_outlined,
          onTap: () async {
            Navigator.pop(context);
            final pin = await choosePin(context);
            if (pin != null) await session.setPin(pin);
          },
        ),
        TextButton(
          onPressed: () {
            Navigator.pop(context);
            session.declineUnlockOffer();
          },
          child: Text(t('Not now')),
        ),
      ]),
    ),
  );
}

/// Asks for a new PIN twice. Returns it when both match.
Future<String?> choosePin(BuildContext context) async {
  if (!context.mounted) return null;
  return showModalBottomSheet<String>(context: context, isScrollControlled: true, useSafeArea: true, builder: (_) => const _ChoosePin());
}

class _ChoosePin extends StatefulWidget {
  const _ChoosePin();

  @override
  State<_ChoosePin> createState() => _ChoosePinState();
}

class _ChoosePinState extends State<_ChoosePin> {
  String _first = '';
  String _pin = '';
  String? _error;

  void _key(String k) {
    setState(() {
      _error = null;
      if (k == 'del') {
        if (_pin.isNotEmpty) _pin = _pin.substring(0, _pin.length - 1);
        return;
      }
      if (_pin.length < 4) _pin += k;
    });
    if (_pin.length < 4) return;
    if (_first.isEmpty) {
      setState(() {
        _first = _pin;
        _pin = '';
      });
    } else if (_first == _pin) {
      Navigator.pop(context, _pin);
    } else {
      setState(() {
        _first = '';
        _pin = '';
        _error = t('The PINs are not the same. Start again.');
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.fromLTRB(20, 0, 20, 24),
      child: Column(mainAxisSize: MainAxisSize.min, children: [
        Text(_first.isEmpty ? t('Choose a 4 digit PIN') : t('Type the PIN again'), style: Theme.of(context).textTheme.titleLarge),
        const SizedBox(height: 8),
        Text('${'*' * _pin.length}${'-' * (4 - _pin.length)}', style: const TextStyle(fontSize: 26, letterSpacing: 10, fontWeight: FontWeight.w800)),
        if (_error != null) Padding(padding: const EdgeInsets.only(top: 6), child: Text(_error!, style: const TextStyle(color: Colors.red))),
        const SizedBox(height: 10),
        PinPad(onKey: _key),
      ]),
    );
  }
}
