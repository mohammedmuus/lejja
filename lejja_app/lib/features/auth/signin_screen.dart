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

/// Sign in, or open a new shop. Both use a 6 digit code by SMS or email; there is no password.
class SignInScreen extends StatefulWidget {
  const SignInScreen({super.key});

  @override
  State<SignInScreen> createState() => _SignInScreenState();
}

class _SignInScreenState extends State<SignInScreen> {
  String _tab = 'signin';
  String _sells = 'both';
  bool _codeStep = false;
  bool _busy = false;
  String? _error;
  int _wait = 0;
  Timer? _timer;
  final _target = TextEditingController();
  final _name = TextEditingController();
  final _shop = TextEditingController();
  final _area = TextEditingController();
  final _code = TextEditingController();

  @override
  void dispose() {
    _timer?.cancel();
    for (final c in [_target, _name, _shop, _area, _code]) {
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
      final res = await session.api.post('/auth/code/', auth: false, body: {
        'target': _target.text.trim(),
        'purpose': _tab,
        if (_tab == 'signup') ...{'name': _name.text.trim(), 'shop_name': _shop.text.trim(), 'area': _area.text.trim(), 'sells': _sells},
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
        'purpose': _tab,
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
                  Text(t('Review and organise your business with confidence.'), style: text.headlineMedium),
                  const SizedBox(height: 8),
                  Text(t('Sales, stock and expenses in one place.'), style: text.bodySmall),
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
                        items: {'signin': t('Sign in'), if (session.signupOpen) 'signup': t('Open your shop')},
                        value: _tab,
                        onChanged: (v) => setState(() {
                          _tab = v;
                          _error = null;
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
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      Text(_tab == 'signin' ? t('Welcome back') : t('Open your shop'), style: text.titleLarge),
      const SizedBox(height: 4),
      Text(_tab == 'signin' ? t('Type the phone number or email you use with Lejja. We send you a 6 digit code.') : t('Your first days are free. No card needed.'),
          style: text.bodySmall),
      const SizedBox(height: 14),
      if (_tab == 'signup') ...[
        Field(label: t('Your name'), controller: _name),
        Field(label: t('Shop name'), controller: _shop),
        Field(label: t('Area'), controller: _area, hint: 'Kariakoo, Dar es Salaam'),
        Text(t('You sell'), style: text.labelMedium),
        const SizedBox(height: 6),
        Align(
          alignment: Alignment.centerLeft,
          child: Seg<String>(items: {'retail': t('Retail'), 'wholesale': t('Wholesale'), 'both': t('Both')}, value: _sells, onChanged: (v) => setState(() => _sells = v)),
        ),
        const SizedBox(height: 12),
      ],
      Field(label: t('Phone number or email'), controller: _target, phone: true, hint: '0712 345 678', error: _error),
      MainButton(label: t('Send me a code'), icon: Icons.sms_outlined, busy: _busy, onTap: _send),
    ]);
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
        TextButton(onPressed: () => setState(() => _codeStep = false), child: Text(t('Use another number'))),
        const Spacer(),
        TextButton(onPressed: _wait > 0 || _busy ? null : _send, child: Text(_wait > 0 ? '${t('Send a new code')} ($_wait)' : t('Send a new code'))),
      ]),
    ]);
  }
}
