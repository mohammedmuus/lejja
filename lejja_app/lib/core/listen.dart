import 'dart:math' as math;

import 'package:material_ui/material_ui.dart';
import 'package:speech_to_text/speech_to_text.dart';

import 'i18n.dart';
import 'theme.dart';
import 'widgets.dart';

/// One shared listener for Sell and Stock in. Tap once to start, tap again to stop.
/// Only the text from the phone's speech recognition is used; no recording is kept.
class Listener1 {
  final SpeechToText _speech = SpeechToText();
  bool _ready = false;

  /// True while the microphone is open.
  final ValueNotifier<bool> on = ValueNotifier(false);

  /// How loud the voice is, 0 to 1, for the moving rings.
  final ValueNotifier<double> level = ValueNotifier(0);

  /// The words heard so far, shown as they come.
  final ValueNotifier<String> words = ValueNotifier('');

  bool get listening => on.value;

  Future<void> stop() => _speech.stop();

  void dispose() {
    _speech.cancel();
    on.dispose();
    level.dispose();
    words.dispose();
  }

  /// Listens once, in Kiswahili or English to match the app, and passes every version of what was heard.
  Future<void> once(BuildContext context, void Function(List<String> heard) done, {VoidCallback? changed}) async {
    if (on.value) {
      await _speech.stop();
      return;
    }
    if (!_ready) {
      _ready = await _speech.initialize(
        onStatus: (s) {
          on.value = s == 'listening';
          if (!on.value) level.value = 0;
          changed?.call();
        },
        onError: (_) {
          on.value = false;
          level.value = 0;
          changed?.call();
        },
      );
      if (!_ready) {
        if (context.mounted) say(context, t('Allow the microphone to speak the products.'), error: true);
        return;
      }
    }
    final want = Prefs.lang.value == 'sw' ? 'sw' : 'en';
    final locale = (await _speech.locales()).where((l) => l.localeId.toLowerCase().startsWith(want)).firstOrNull;
    words.value = '';
    on.value = true;
    changed?.call();
    await _speech.listen(
      listenOptions: SpeechListenOptions(partialResults: true, cancelOnError: true, localeId: locale?.localeId),
      onSoundLevelChange: (db) => level.value = ((db + 2) / 12).clamp(0, 1).toDouble(),
      onResult: (r) {
        words.value = r.recognizedWords;
        if (!r.finalResult) return;
        done([r.recognizedWords, ...r.alternates.map((a) => a.recognizedWords)]);
      },
    );
  }
}

/// The card shown while the microphone is open: rings that grow with the voice,
/// the words as they are heard, a hint of what to say, and a button to stop.
class ListeningPanel extends StatefulWidget {
  const ListeningPanel({super.key, required this.listener, required this.hint, required this.onStop});

  final Listener1 listener;
  final String hint;
  final VoidCallback onStop;

  @override
  State<ListeningPanel> createState() => _ListeningPanelState();
}

class _ListeningPanelState extends State<ListeningPanel> with SingleTickerProviderStateMixin {
  late final AnimationController _pulse = AnimationController(vsync: this, duration: const Duration(milliseconds: 1400))..repeat();

  @override
  void dispose() {
    _pulse.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final p = Pal.of(context);
    return Material(
      color: p.dark ? const Color(0xFF0E1630) : Colors.white,
      elevation: 12,
      shadowColor: Colors.black26,
      borderRadius: BorderRadius.circular(22),
      child: Padding(
        padding: const EdgeInsets.fromLTRB(16, 14, 12, 14),
        child: Row(children: [
          SizedBox(
            width: 64,
            height: 64,
            child: AnimatedBuilder(
              animation: Listenable.merge([_pulse, widget.listener.level]),
              builder: (context, _) => CustomPaint(painter: _Rings(_pulse.value, widget.listener.level.value), child: const Center(child: _MicDot())),
            ),
          ),
          const SizedBox(width: 12),
          Expanded(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, mainAxisSize: MainAxisSize.min, children: [
              Row(children: [
                Container(width: 8, height: 8, decoration: const BoxDecoration(color: Brand.red, shape: BoxShape.circle)),
                const SizedBox(width: 6),
                Text(t('Listening'), style: TextStyle(fontFamily: 'Jakarta', fontWeight: FontWeight.w700, fontSize: 14, color: p.strong)),
              ]),
              const SizedBox(height: 4),
              ValueListenableBuilder<String>(
                valueListenable: widget.listener.words,
                builder: (context, w, _) => Text(
                  w.isEmpty ? widget.hint : w,
                  maxLines: 2,
                  overflow: TextOverflow.ellipsis,
                  style: TextStyle(fontSize: 13, height: 1.3, color: w.isEmpty ? p.muted : p.strong, fontStyle: w.isEmpty ? FontStyle.italic : FontStyle.normal),
                ),
              ),
            ]),
          ),
          const SizedBox(width: 8),
          TextButton.icon(onPressed: widget.onStop, icon: const Icon(Icons.stop_rounded, size: 18), label: Text(t('Tap to stop'))),
        ]),
      ),
    );
  }
}

class _MicDot extends StatelessWidget {
  const _MicDot();

  @override
  Widget build(BuildContext context) {
    return Container(
      width: 36,
      height: 36,
      decoration: const BoxDecoration(color: Brand.red, shape: BoxShape.circle),
      child: const Icon(Icons.mic_rounded, color: Colors.white, size: 20),
    );
  }
}

class _Rings extends CustomPainter {
  _Rings(this.t, this.level);

  final double t;
  final double level;

  @override
  void paint(Canvas canvas, Size size) {
    final c = size.center(Offset.zero);
    for (var i = 0; i < 2; i++) {
      final phase = (t + i * .5) % 1;
      final r = 18 + phase * (10 + 6 * level);
      canvas.drawCircle(c, r, Paint()..color = Brand.red.withValues(alpha: (1 - phase) * .35));
    }
    canvas.drawCircle(c, 18 + 8 * math.sqrt(level), Paint()..color = Brand.red.withValues(alpha: .18));
  }

  @override
  bool shouldRepaint(covariant _Rings old) => old.t != t || old.level != level;
}
