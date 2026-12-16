import 'dart:async';

import 'package:material_ui/material_ui.dart';

import '../../core/api.dart';
import '../../core/glass.dart';
import '../../core/i18n.dart';
import '../../core/session.dart';
import '../../core/widgets.dart';

/// Choosing a password. Three ways in: a temporary password already typed at
/// sign in (temp), the temporary password from an invitation, or a 6 digit
/// code sent now for a first time or a forgotten password.
class SetPasswordScreen extends StatefulWidget {
  const SetPasswordScreen({super.key, required this.target, this.temp = '', this.sendNow = false});

  final String target;

  /// The temporary password the person signed in with, already checked by the server.
  final String temp;

  /// Send a code straight away, because the person has no password yet.
  final bool sendNow;

  @override
  State<SetPasswordScreen> createState() => _SetPasswordScreenState();
}

class _SetPasswordScreenState extends State<SetPasswordScreen> {
  late final _target = TextEditingController(text: widget.target);
  final _code = TextEditingController();
  final _password = TextEditingController();
  final _again = TextEditingController();
  bool _sent = false;
  bool _invite = false;
  bool _busy = false;
  String? _error;
  int _wait = 0;
  Timer? _timer;

  bool get _temp => widget.temp.isNotEmpty;

  @override
  void initState() {
    super.initState();
    if (widget.sendNow && widget.target.isNotEmpty && !_temp) {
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

  Future<void> _send() async {
    final session = SessionScope.read(context);
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final res = await session.api.post('/auth/code/', auth: false, body: {'target': _target.text.trim(), 'purpose': 'reset'});
      setState(() {
        _sent = true;
        _invite = res['invite'] == true;
      });
      if (!_invite) _countdown((res['resend'] as int?) ?? 45);
    } on ApiError catch (e) {
      setState(() => _error = e.message);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _save() async {
    final session = SessionScope.read(context);
    if (_password.text != _again.text) {
      setState(() => _error = t('The two passwords are not the same.'));
      return;
    }
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final data = await session.api.post('/auth/verify/', auth: false, body: {
        'target': _target.text.trim(),
        'purpose': 'reset',
        'code': _temp ? widget.temp : _code.text.trim(),
        'password': _password.text,
        'password2': _again.text,
        ...await session.deviceFields(),
      });
      if (mounted) Navigator.of(context).popUntil((route) => route.isFirst);
      await session.accept(data);
    } on ApiError catch (e) {
      if (mounted) setState(() => _error = e.message);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    final ready = _temp || _sent;
    return SubPage(
      title: _temp ? t('Choose your password') : t('Set your password'),
      children: [
        Glass(
          blur: true,
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            if (_temp)
              Text(t('You signed in with a temporary password. Choose your own password to keep using Lejja.'), style: text.bodySmall)
            else if (!ready)
              Text(t('Type your phone number or email. We send a code to set your password.'), style: text.bodySmall)
            else
              Text(_invite ? t('Use the temporary password from your invitation.') : t('We sent a 6 digit code.'), style: text.bodySmall),
            const SizedBox(height: 14),
            if (!_temp) Field(label: t('Phone number or email'), controller: _target, contact: true, readOnly: _sent, hint: '0712 345 678'),
            if (!ready) ...[
              if (_error != null) Padding(padding: const EdgeInsets.only(bottom: 10), child: Text(_error!, style: text.bodySmall)),
              MainButton(label: t('Send me a code'), icon: Icons.sms_outlined, busy: _busy, onTap: _send),
            ] else ...[
              if (!_temp) Field(label: _invite ? t('Temporary password') : t('Code'), controller: _code),
              Field(label: t('New password'), controller: _password, password: true, newPassword: true, autofocus: _temp),
              Field(label: t('Password again'), controller: _again, password: true, newPassword: true, error: _error),
              Text(t('At least 8 characters, with letters as well as numbers.'), style: text.bodySmall),
              const SizedBox(height: 12),
              MainButton(label: t('Save password and sign in'), icon: Icons.check_rounded, busy: _busy, onTap: _save),
              if (!_temp && !_invite)
                Align(
                  alignment: Alignment.centerRight,
                  child: TextButton(
                    onPressed: _wait > 0 || _busy ? null : _send,
                    child: Text(_wait > 0 ? '${t('Send a new code')} ($_wait)' : t('Send a new code')),
                  ),
                ),
            ],
          ]),
        ),
      ],
    );
  }
}
