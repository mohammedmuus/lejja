import 'package:material_ui/material_ui.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../core/glass.dart';
import '../../core/i18n.dart';
import '../../core/session.dart';
import '../../core/theme.dart';
import '../../core/widgets.dart';

class _Centre extends StatelessWidget {
  const _Centre({required this.children});

  final List<Widget> children;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: Colors.transparent,
      body: Stack(children: [
        const Positioned.fill(child: GlassBackdrop()),
        SafeArea(
          child: Center(
            child: SingleChildScrollView(
              padding: const EdgeInsets.all(22),
              child: ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 420),
                child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.stretch, children: children),
              ),
            ),
          ),
        ),
      ]),
    );
  }
}

class StartingScreen extends StatelessWidget {
  const StartingScreen({super.key});

  /// Continues the phone's own splash: the same mark, the same size, the same place,
  /// so only one start screen is ever seen.
  @override
  Widget build(BuildContext context) {
    final p = Pal.of(context);
    return Scaffold(
      backgroundColor: p.bg,
      body: Stack(children: [
        const Center(child: LejjaLogo(size: 96)),
        Align(
          alignment: const Alignment(0, .32),
          child: SizedBox(width: 20, height: 20, child: CircularProgressIndicator(strokeWidth: 2, color: p.muted)),
        ),
      ]),
    );
  }
}

class OfflineScreen extends StatelessWidget {
  const OfflineScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return _Centre(children: [
      const Center(child: LejjaLogo(size: 54)),
      const SizedBox(height: 18),
      Glass(
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          Text(t('No internet'), style: Theme.of(context).textTheme.titleLarge),
          const SizedBox(height: 6),
          Text(t('Lejja needs the internet the first time you sign in. After that it works without it.'), style: Theme.of(context).textTheme.bodySmall),
          const SizedBox(height: 16),
          MainButton(label: t('Try again'), icon: Icons.refresh_rounded, onTap: () => SessionScope.read(context).retry()),
        ]),
      ),
    ]);
  }
}

class UpdateScreen extends StatelessWidget {
  const UpdateScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final config = SessionScope.of(context).config;
    final link = '${Theme.of(context).platform == TargetPlatform.iOS ? config['appstore_link'] ?? '' : config['play_link'] ?? ''}';
    return _Centre(children: [
      const Center(child: LejjaLogo(size: 54)),
      const SizedBox(height: 18),
      Glass(
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          Text(t('Update Lejja'), style: Theme.of(context).textTheme.titleLarge),
          const SizedBox(height: 6),
          Text(t('Please update Lejja to keep using it.'), style: Theme.of(context).textTheme.bodySmall),
          const SizedBox(height: 16),
          if (link.isNotEmpty) MainButton(label: t('Update'), icon: Icons.download_rounded, onTap: () => launchUrl(Uri.parse(link), mode: LaunchMode.externalApplication)),
        ]),
      ),
    ]);
  }
}

class BlockedScreen extends StatelessWidget {
  const BlockedScreen({super.key, required this.reason});

  final String reason;

  @override
  Widget build(BuildContext context) {
    return _Centre(children: [
      const Center(child: LejjaLogo(size: 54)),
      const SizedBox(height: 18),
      Glass(
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          Text(t('Lejja cannot open on this phone'), style: Theme.of(context).textTheme.titleLarge),
          const SizedBox(height: 6),
          Text(t(reason), style: Theme.of(context).textTheme.bodySmall),
        ]),
      ),
    ]);
  }
}

/// Opens the app with the PIN, or with a fingerprint or face.
class LockScreen extends StatefulWidget {
  const LockScreen({super.key});

  @override
  State<LockScreen> createState() => _LockScreenState();
}

class _LockScreenState extends State<LockScreen> {
  String _pin = '';
  String? _error;
  bool _busy = false;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!SessionScope.read(context).pinOn) _bio();
    });
  }

  Future<void> _bio() async {
    final ok = await SessionScope.read(context).unlock();
    if (!ok && mounted) setState(() => _error = t('Not unlocked. Try again.'));
  }

  Future<void> _press(String key) async {
    if (_busy) return;
    setState(() {
      _error = null;
      if (key == 'del') {
        if (_pin.isNotEmpty) _pin = _pin.substring(0, _pin.length - 1);
      } else if (_pin.length < 4) {
        _pin += key;
      }
    });
    if (_pin.length == 4) {
      _busy = true;
      final left = await SessionScope.read(context).unlockWithPin(_pin);
      _busy = false;
      if (!mounted) return;
      if (left < Session.pinTries) {
        setState(() {
          _pin = '';
          _error = '${t('Wrong PIN.')} $left ${t('tries left')}';
        });
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final session = SessionScope.of(context);
    final p = Pal.of(context);
    return _Centre(children: [
      const Center(child: LejjaLogo(size: 54)),
      const SizedBox(height: 14),
      Center(child: Text(session.name, style: Theme.of(context).textTheme.titleLarge)),
      const SizedBox(height: 18),
      if (session.pinOn) ...[
        Row(mainAxisAlignment: MainAxisAlignment.center, children: [
          for (var i = 0; i < 4; i++)
            AnimatedContainer(
              duration: const Duration(milliseconds: 250),
              margin: const EdgeInsets.symmetric(horizontal: 8),
              width: 14,
              height: 14,
              decoration: BoxDecoration(shape: BoxShape.circle, color: i < _pin.length ? p.strong : p.soft),
            ),
        ]),
        const SizedBox(height: 10),
        SizedBox(height: 20, child: Center(child: Text(_error ?? '', style: TextStyle(color: p.redText, fontSize: 12.5)))),
        const SizedBox(height: 8),
        PinPad(onKey: _press),
      ] else ...[
        if (_error != null) Center(child: Text(_error!, style: TextStyle(color: p.redText))),
        const SizedBox(height: 12),
        MainButton(label: t('Unlock'), icon: Icons.fingerprint_rounded, onTap: _bio),
      ],
      const SizedBox(height: 14),
      Center(child: TextButton(onPressed: () => session.endLocally(t('Sign in again with a code.')), child: Text(t('Sign in with a code instead')))),
    ]);
  }
}

class PinPad extends StatelessWidget {
  const PinPad({super.key, required this.onKey});

  final ValueChanged<String> onKey;

  @override
  Widget build(BuildContext context) {
    final p = Pal.of(context);
    Widget key(String k) => Padding(
          padding: const EdgeInsets.all(6),
          child: Material(
            color: k.isEmpty ? Colors.transparent : p.glassHi,
            shape: const CircleBorder(),
            child: InkWell(
              customBorder: const CircleBorder(),
              onTap: k.isEmpty ? null : () => onKey(k),
              child: SizedBox(
                width: 68,
                height: 68,
                child: Center(
                  child: k == 'del'
                      ? Icon(Icons.backspace_outlined, color: p.strong, semanticLabel: t('Delete last digit'))
                      : Text(k, style: TextStyle(fontFamily: 'Jakarta', fontSize: 24, fontWeight: FontWeight.w700, color: p.strong)),
                ),
              ),
            ),
          ),
        );
    return Column(children: [
      for (final row in const [['1', '2', '3'], ['4', '5', '6'], ['7', '8', '9'], ['', '0', 'del']])
        Row(mainAxisAlignment: MainAxisAlignment.center, children: row.map(key).toList()),
    ]);
  }
}
