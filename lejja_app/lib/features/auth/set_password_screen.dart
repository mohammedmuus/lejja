import 'dart:async';

import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api.dart';
import '../../core/glass.dart';
import '../../core/i18n.dart';
import '../../core/session.dart';
import '../../core/theme.dart';
import '../../core/widgets.dart';

/// Choosing a password, in steps: send a temporary password (first time or
/// forgotten), type it in, then choose your own. Opened with temp already
/// checked (a new shop, or an invitation typed at sign in), it starts at the last step.
class SetPasswordScreen extends StatefulWidget {
  const SetPasswordScreen({super.key, required this.target, this.temp = '', this.sendNow = false, this.purpose = 'reset'});

  final String target;

  /// A temporary password the server has already checked.
  final String temp;

  /// Send a temporary password straight away, because the person has no password yet.
  final bool sendNow;

  /// signup opens the shop with the chosen password; reset sets it on the account.
  final String purpose;

  @override
  State<SetPasswordScreen> createState() => _SetPasswordScreenState();
}

enum _Step { contact, temp, password }

class _SetPasswordScreenState extends State<SetPasswordScreen> {
  late final _target = TextEditingController(text: widget.target);
  late final _code = TextEditingController(text: widget.temp);
  final _password = TextEditingController();
  final _again = TextEditingController();
  late _Step _step = widget.temp.isNotEmpty ? _Step.password : _Step.contact;
  bool _invite = false;
  bool _busy = false;
  String? _error;
  int _wait = 0;
  Timer? _timer;

  @override
  void initState() {
    super.initState();
    if (widget.sendNow && widget.target.isNotEmpty && _step == _Step.contact) {
      WidgetsBinding.instance.addPostFrameCallback((_) => _send());
    }
  }

  @override
  void dispose() {
    _timer?.cancel();
    for (final c in [_target, _code, _password, _again]) {
      c.dispose();
    }
    super.dispose();
  }

  void _countdown(int seconds) {
    _timer?.cancel();
    setState(() => _wait = seconds);
    _timer = Timer.periodic(const Duration(seconds: 1), (timer) {
      if (!mounted) return;
      setState(() => _wait = _wait > 0 ? _wait - 1 : 0);
      if (_wait == 0) timer.cancel();
    });
  }

  Future<void> _run(Future<void> Function() job) async {
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await job();
    } on ApiError catch (e) {
      if (mounted) setState(() => _error = e.message);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _send() => _run(() async {
        final res = await SessionScope.read(context).api.post('/auth/code/', auth: false, body: {'target': _target.text.trim(), 'purpose': 'reset'});
        _code.clear();
        setState(() {
          _step = _Step.temp;
          _invite = res['invite'] == true;
        });
        if (!_invite) _countdown((res['resend'] as int?) ?? 45);
      });

  Future<void> _check() => _run(() async {
        await SessionScope.read(context).api.post('/auth/verify/', auth: false, body: {'target': _target.text.trim(), 'purpose': widget.purpose, 'code': _code.text.trim()});
        setState(() => _step = _Step.password);
      });

  Future<void> _save() async {
    if (_password.text != _again.text) {
      setState(() => _error = t('The two passwords are not the same.'));
      return;
    }
    await _run(() async {
      final session = SessionScope.read(context);
      final data = await session.api.post('/auth/verify/', auth: false, body: {
        'target': _target.text.trim(),
        'purpose': widget.purpose,
        'code': _code.text.trim(),
        'password': _password.text,
        'password2': _again.text,
        ...await session.deviceFields(),
      });
      if (mounted) Navigator.of(context).popUntil((route) => route.isFirst);
      await session.accept(data);
    });
  }

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final p = Pal.of(context);
    return SubPage(
      title: _step == _Step.password ? t('Choose your password') : (_step == _Step.temp ? t('Enter the temporary password') : t('Set your password')),
      children: [
        Glass(
          blur: true,
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            if (_step == _Step.contact) ...[
              Text(t('Type your phone number or email. We send a temporary password, then you choose your own.'), style: text.bodySmall),
              const SizedBox(height: 14),
              Field(label: t('Phone number or email'), controller: _target, contact: true, hint: '0712 345 678', error: _error),
              MainButton(label: t('Send me a temporary password'), icon: Icons.sms_outlined, busy: _busy, onTap: _send),
            ],
            if (_step == _Step.temp) ...[
              Text(_invite ? t('Use the temporary password from your invitation.') : '${t('We sent a temporary password.')} ${_target.text.trim()}',
                  style: text.bodySmall),
              const SizedBox(height: 14),
              TextField(
                controller: _code,
                autofocus: true,
                autocorrect: false,
                enableSuggestions: false,
                textAlign: TextAlign.center,
                textCapitalization: TextCapitalization.characters,
                autofillHints: const [AutofillHints.oneTimeCode],
                inputFormatters: [FilteringTextInputFormatter.allow(RegExp('[A-Za-z0-9]')), LengthLimitingTextInputFormatter(8)],
                style: TextStyle(fontFamily: 'Jakarta', fontSize: 24, fontWeight: FontWeight.w800, letterSpacing: 6, color: p.strong),
                decoration: InputDecoration(labelText: t('Temporary password'), errorText: _error),
              ),
              const SizedBox(height: 12),
              MainButton(label: t('Continue'), busy: _busy, onTap: _check),
              if (!_invite)
                Align(
                  alignment: Alignment.centerRight,
                  child: TextButton(onPressed: _wait > 0 || _busy ? null : _send, child: Text(_wait > 0 ? '${t('Send a new one')} ($_wait)' : t('Send a new one'))),
                ),
            ],
            if (_step == _Step.password) ...[
              Text(t('The temporary password is right. Now choose your own password. You will sign in with it from now on.'), style: text.bodySmall),
              const SizedBox(height: 14),
              Field(label: t('New password'), controller: _password, password: true, newPassword: true, autofocus: true),
              Field(label: t('Password again'), controller: _again, password: true, newPassword: true, error: _error),
              Text(t('At least 8 characters, with letters as well as numbers.'), style: text.bodySmall),
              const SizedBox(height: 12),
              MainButton(
                label: widget.purpose == 'signup' ? t('Save password and open my shop') : t('Save password and sign in'),
                icon: Icons.check_rounded,
                busy: _busy,
                onTap: _save,
              ),
            ],
          ]),
        ),
      ],
    );
  }
}
