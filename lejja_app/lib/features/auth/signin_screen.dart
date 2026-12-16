import 'dart:async';

import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api.dart';
import '../../core/glass.dart';
import '../../core/i18n.dart';
import '../../core/session.dart';
import '../../core/theme.dart';
import '../../core/widgets.dart';
import 'daftari_scene.dart';
import 'set_password_screen.dart';

/// Open your shop (the first tab for people new to this phone) or sign in with a phone number or email and a password.
class SignInScreen extends StatefulWidget {
  const SignInScreen({super.key});

  @override
  State<SignInScreen> createState() => _SignInScreenState();
}

class _ShopRow {
  final name = TextEditingController();
  final area = TextEditingController();
  String sells = 'both';

  void dispose() {
    name.dispose();
    area.dispose();
  }
}

class _SignInScreenState extends State<SignInScreen> {
  late String _tab;
  bool _codeStep = false;
  bool _busy = false;
  bool _missing = false;
  String? _error;
  int _wait = 0;
  Timer? _timer;
  final _target = TextEditingController();
  final _password = TextEditingController();
  final _again = TextEditingController();
  final _name = TextEditingController();
  final _code = TextEditingController();
  final List<_ShopRow> _shops = [_ShopRow()];

  @override
  void initState() {
    super.initState();
    final session = SessionScope.read(context);
    _tab = session.known || !session.signupOpen ? 'signin' : 'signup';
  }

  @override
  void dispose() {
    _timer?.cancel();
    for (final c in [_target, _password, _again, _name, _code]) {
      c.dispose();
    }
    for (final r in _shops) {
      r.dispose();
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

  void _setPassword({bool send = false, String temp = ''}) {
    Navigator.of(context).push(MaterialPageRoute(builder: (_) => SetPasswordScreen(target: _target.text.trim(), sendNow: send, temp: temp)));
  }

  Future<void> _signIn() async {
    final session = SessionScope.read(context);
    setState(() {
      _busy = true;
      _error = null;
      _missing = false;
    });
    try {
      final data = await session.api.post('/auth/signin/', auth: false, body: {
        'target': _target.text.trim(),
        'password': _password.text,
        ...await session.deviceFields(),
      });
      await session.accept(data);
    } on ApiError catch (e) {
      if (!mounted) return;
      if (e.reason == 'temp') {
        // The temporary password from the invitation is right: now they choose their own.
        _setPassword(temp: _password.text.trim());
        _password.clear();
      } else if (e.reason == 'unset') {
        _setPassword(send: true);
      } else {
        setState(() {
          _error = e.message;
          _missing = e.reason == 'missing';
        });
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _send() async {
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
      final res = await session.api.post('/auth/code/', auth: false, body: {
        'target': _target.text.trim(),
        'purpose': 'signup',
        'name': _name.text.trim(),
        'password': _password.text,
        'password2': _again.text,
        'shops': [
          for (final r in _shops)
            if (r.name.text.trim().isNotEmpty) {'name': r.name.text.trim(), 'area': r.area.text.trim(), 'sells': r.sells},
        ],
      });
      _code.clear();
      setState(() => _codeStep = true);
      _countdown((res['resend'] as int?) ?? 45);
    } on ApiError catch (e) {
      setState(() => _error = e.message);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _verify() async {
    final session = SessionScope.read(context);
    if (_code.text.trim().length != 6) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final data = await session.api.post('/auth/verify/', auth: false, body: {
        'target': _target.text.trim(),
        'purpose': 'signup',
        'code': _code.text.trim(),
        ...await session.deviceFields(),
      });
      await session.accept(data);
    } on ApiError catch (e) {
      if (mounted) setState(() => _error = e.message);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final session = SessionScope.of(context);
    final p = Pal.of(context);
    final text = Theme.of(context).textTheme;
    return Scaffold(
      backgroundColor: Colors.transparent,
      body: Stack(children: [
        const Positioned.fill(child: GlassBackdrop()),
        SafeArea(
          child: Align(
            alignment: Alignment.topCenter,
            child: SingleChildScrollView(
              keyboardDismissBehavior: ScrollViewKeyboardDismissBehavior.onDrag,
              padding: const EdgeInsets.fromLTRB(18, 14, 18, 28),
              child: ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 440),
                child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                  Row(children: [
                    const LejjaLogo(size: 40),
                    const SizedBox(width: 10),
                    Text('Lejja', style: text.headlineSmall),
                    const Spacer(),
                    PrefToggles(onLang: (l) => session.setLang(l), onTheme: session.toggleTheme),
                  ]),
                  const SizedBox(height: 26),
                  Text(t('Review and organise your business with certainty.'), style: text.headlineMedium),
                  const SizedBox(height: 18),
                  if (!_codeStep) ...[const DaftariScene(), const SizedBox(height: 14)] else const SizedBox(height: 2),
                  if (session.notice != null)
                    Padding(
                      padding: const EdgeInsets.only(bottom: 12),
                      child: Glass(padding: const EdgeInsets.all(12), child: Text(session.notice!, style: text.bodySmall)),
                    ),
                  if (!_codeStep)
                    Align(
                      alignment: Alignment.centerLeft,
                      child: Seg<String>(
                        items: {if (session.signupOpen) 'signup': t('Open your shop'), 'signin': t('Sign in')},
                        value: _tab,
                        onChanged: (v) => setState(() {
                          _tab = v;
                          _error = null;
                          _missing = false;
                        }),
                      ),
                    ),
                  const SizedBox(height: 12),
                  Glass(
                    blur: true,
                    child: AnimatedSize(
                      duration: const Duration(milliseconds: 450),
                      curve: Curves.easeOutCubic,
                      child: _codeStep ? _codeForm(context, p) : _detailsForm(context),
                    ),
                  ),
                ]),
              ),
            ),
          ),
        ),
      ]),
    );
  }

  Widget _detailsForm(BuildContext context) {
    final text = Theme.of(context).textTheme;
    if (_tab == 'signin') {
      return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        Text(t('Welcome back'), style: text.titleLarge),
        const SizedBox(height: 4),
        Text(t('Sign in with the phone number or email you use with Lejja and your password.'), style: text.bodySmall),
        const SizedBox(height: 14),
        Field(label: t('Phone number or email'), controller: _target, contact: true, hint: '0712 345 678'),
        Field(label: t('Password'), controller: _password, password: true, error: _missing ? null : _error),
        if (_missing) ...[
          Text(_error ?? '', style: text.bodySmall?.copyWith(color: Pal.of(context).redText)),
          const SizedBox(height: 8),
          SoftButton(
            label: t('Open your shop'),
            icon: Icons.storefront_outlined,
            onTap: () => setState(() {
              _tab = 'signup';
              _missing = false;
              _error = null;
            }),
          ),
          const SizedBox(height: 10),
        ],
        MainButton(label: t('Sign in'), icon: Icons.login_rounded, busy: _busy, onTap: _signIn),
        const SizedBox(height: 6),
        TextButton(onPressed: () => _setPassword(), child: Text(t('First time here or forgot your password?'))),
      ]);
    }
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      Text(t('Open your shop'), style: text.titleLarge),
      const SizedBox(height: 4),
      Text('${t('Start with a trial. No card is needed.')} ${t('One plan covers all your shops.')}', style: text.bodySmall),
      const SizedBox(height: 14),
      Field(label: t('Your name'), controller: _name),
      for (var i = 0; i < _shops.length; i++) _shopRow(context, i),
      if (_shops.length < 10)
        Align(
          alignment: Alignment.centerLeft,
          child: SoftButton(label: t('Add another shop'), icon: Icons.add_rounded, onTap: () => setState(() => _shops.add(_ShopRow()))),
        ),
      const SizedBox(height: 12),
      Field(label: t('Phone number or email'), controller: _target, contact: true, hint: '0712 345 678'),
      Field(label: t('Password'), controller: _password, password: true, newPassword: true),
      Field(label: t('Password again'), controller: _again, password: true, newPassword: true, error: _error),
      Text(t('At least 8 characters, with letters as well as numbers.'), style: text.bodySmall),
      const SizedBox(height: 12),
      MainButton(label: t('Send me a code'), icon: Icons.sms_outlined, busy: _busy, onTap: _send),
    ]);
  }

  Widget _shopRow(BuildContext context, int i) {
    final text = Theme.of(context).textTheme;
    final row = _shops[i];
    return Container(
      margin: const EdgeInsets.only(bottom: 10),
      padding: const EdgeInsets.fromLTRB(12, 8, 12, 4),
      decoration: BoxDecoration(border: Border.all(color: Pal.of(context).line), borderRadius: BorderRadius.circular(14)),
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        Row(children: [
          Expanded(child: Text('${t('Shop')} ${i + 1}', style: text.labelMedium)),
          if (i > 0)
            TextButton(
              onPressed: () => setState(() => _shops.removeAt(i).dispose()),
              child: Text(t('Remove')),
            ),
        ]),
        Field(label: t('Shop name'), controller: row.name),
        Field(label: t('Area'), controller: row.area, hint: i == 0 ? 'Kariakoo, Dar es Salaam' : null),
        Text(t('You sell'), style: text.labelMedium),
        const SizedBox(height: 6),
        Align(
          alignment: Alignment.centerLeft,
          child: Seg<String>(
            items: {'retail': t('Retail'), 'wholesale': t('Wholesale'), 'both': t('Both')},
            value: row.sells,
            onChanged: (v) => setState(() => row.sells = v),
          ),
        ),
        const SizedBox(height: 10),
      ]),
    );
  }

  Widget _codeForm(BuildContext context, Pal p) {
    final text = Theme.of(context).textTheme;
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      Text(t('Enter the code'), style: text.titleLarge),
      const SizedBox(height: 4),
      Text('${t('We sent a 6 digit code.')} ${_target.text.trim()}', style: text.bodySmall),
      const SizedBox(height: 14),
      TextField(
        controller: _code,
        autofocus: true,
        keyboardType: TextInputType.number,
        textAlign: TextAlign.center,
        autofillHints: const [AutofillHints.oneTimeCode],
        inputFormatters: [FilteringTextInputFormatter.digitsOnly, LengthLimitingTextInputFormatter(6)],
        style: TextStyle(fontFamily: 'Jakarta', fontSize: 26, fontWeight: FontWeight.w800, letterSpacing: 12, color: p.strong),
        decoration: InputDecoration(hintText: '000000', errorText: _error),
        onChanged: (v) {
          if (v.length == 6) _verify();
        },
      ),
      const SizedBox(height: 12),
      MainButton(label: t('Continue'), busy: _busy, onTap: _verify),
      const SizedBox(height: 8),
      Row(children: [
        TextButton(onPressed: () => setState(() => _codeStep = false), child: Text(t('Back'))),
        const Spacer(),
        TextButton(onPressed: _wait > 0 || _busy ? null : _send, child: Text(_wait > 0 ? '${t('Send a new code')} ($_wait)' : t('Send a new code'))),
      ]),
    ]);
  }
}
