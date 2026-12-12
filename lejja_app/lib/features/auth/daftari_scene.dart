import 'dart:async';
import 'dart:math' as math;

import 'package:material_ui/material_ui.dart';

import '../../core/i18n.dart';
import '../../core/theme.dart';

/// The shop's paper book with the same sales kept in Lejja, drawn for the sign in screen.
/// All text is sample data. A new sale reaches the phone every few seconds.
class DaftariScene extends StatefulWidget {
  const DaftariScene({super.key});

  @override
  State<DaftariScene> createState() => _DaftariSceneState();
}

class _Sale {
  const _Sale(this.name, this.amount, this.credit, this.key);
  final String name;
  final int amount;
  final bool credit;
  final int key;
}

class _DaftariSceneState extends State<DaftariScene> with SingleTickerProviderStateMixin {
  // The drawing is laid out at this size and scaled to fit the screen.
  static const _w = 590.0;
  static const _h = 450.0;
  static const _pool = [
    ('Unga wa sembe 5kg', 9500, false),
    ('Mafuta ya kupikia 1L', 5200, false),
    ('Sabuni ya kipande', 1500, false),
    ('Maharage 2kg', 7000, true),
    ('Chumvi 1kg', 1000, false),
    ('Mchele wa 2800 x 2', 5600, false),
    ('Chai majani', 2500, false),
    ('Soda 500ml x 6', 6000, false),
    ('Unga wa ngano 2kg', 4400, true),
    ('Sukari 1kg', 3000, false),
  ];

  late final AnimationController _intro = AnimationController(vsync: this, duration: const Duration(milliseconds: 3400));
  final _rand = math.Random();
  Timer? _timer;
  int _next = 0;
  int _keys = 4;
  int _total = 42500;
  List<_Sale> _sales = const [
    _Sale('Sukari 2kg', 6000, false, 0),
    _Sale('Mchele wa 2800', 14000, false, 1),
    _Sale('Soda kreti', 18000, false, 2),
    _Sale('Mama Halima', 4500, true, 3),
  ];

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted) return;
      if (MediaQuery.of(context).disableAnimations) {
        _intro.value = 1;
      } else {
        _intro.forward();
        _later();
      }
    });
  }

  void _later() {
    _timer = Timer(Duration(milliseconds: 5200 + _rand.nextInt(2600)), () {
      if (!mounted) return;
      final (name, amount, credit) = _pool[_next % _pool.length];
      _next++;
      setState(() {
        _sales = [_Sale(name, amount, credit, _keys++), ..._sales.take(3)];
        _total += amount;
      });
      _later();
    });
  }

  @override
  void dispose() {
    _timer?.cancel();
    _intro.dispose();
    super.dispose();
  }

  /// 0 to 1 for the part of the intro between [from] and [to] seconds.
  double _part(double from, double to, [Curve curve = Curves.easeOutCubic]) {
    final now = _intro.value * 3.4;
    return curve.transform(((now - from) / (to - from)).clamp(0.0, 1.0));
  }

  @override
  Widget build(BuildContext context) {
    final p = Pal.of(context);
    return LayoutBuilder(builder: (context, box) {
      final k = math.min(box.maxWidth / _w, 1.0);
      return SizedBox(
        height: _h * k,
        child: ShaderMask(
          blendMode: BlendMode.dstIn,
          shaderCallback: (r) => const LinearGradient(
            begin: Alignment.topCenter,
            end: Alignment.bottomCenter,
            colors: [Colors.black, Colors.black, Colors.transparent],
            stops: [0, .88, 1],
          ).createShader(r),
          child: ClipRect(
            child: OverflowBox(
              alignment: Alignment.topLeft,
              minWidth: _w,
              maxWidth: _w,
              minHeight: _h,
              maxHeight: _h,
              child: Transform.scale(
                scale: k,
                alignment: Alignment.topLeft,
                child: AnimatedBuilder(animation: _intro, builder: (context, _) => _scene(p)),
              ),
            ),
          ),
        ),
      );
    });
  }

  Widget _scene(Pal p) {
    final paperIn = _part(.35, 1.65);
    final phoneIn = _part(1.7, 2.8);
    return Stack(clipBehavior: Clip.none, children: [
      Positioned(
        left: 12,
        top: 26,
        child: Opacity(
          opacity: paperIn,
          child: Transform.translate(
            offset: Offset(0, 34 * (1 - paperIn)),
            child: Transform.rotate(angle: (-3 - 6 * (1 - paperIn)) * math.pi / 180, child: _paper(p)),
          ),
        ),
      ),
      Positioned(
        right: 16,
        top: 8,
        child: Opacity(
          opacity: phoneIn,
          child: Transform.translate(offset: Offset(40 * (1 - phoneIn), 34 * (1 - phoneIn)), child: _phone(p)),
        ),
      ),
    ]);
  }

  // The paper book.
  static const _ink = Color(0xFF1D2F6B);

  TextStyle get _hand => const TextStyle(fontFamily: 'Caveat', fontWeight: FontWeight.w600, color: _ink, height: 1);

  Widget _written(double from, Widget child) {
    final f = _part(from, from + .75, Curves.linear);
    return ClipRect(child: Align(alignment: Alignment.centerLeft, widthFactor: f == 0 ? 0.0001 : f, child: child));
  }

  Widget _line(String name, String amount, double from) => SizedBox(
        height: 34,
        child: _written(
          from,
          SizedBox(
            width: 268,
            child: Row(children: [
              Expanded(child: Text(name, maxLines: 1, overflow: TextOverflow.clip, style: _hand.copyWith(fontSize: 21))),
              Text(amount, style: _hand.copyWith(fontSize: 21)),
            ]),
          ),
        ),
      );

  Widget _paper(Pal p) {
    final stampIn = _part(2.95, 3.4, Curves.easeOutBack);
    return Container(
      width: 342,
      height: 330,
      decoration: BoxDecoration(
        color: const Color(0xFFF7F4EC),
        borderRadius: BorderRadius.circular(3),
        boxShadow: [
          BoxShadow(color: Colors.black.withValues(alpha: .08), blurRadius: 2, offset: const Offset(0, 1)),
          BoxShadow(color: (p.dark ? Colors.black : Brand.navy).withValues(alpha: p.dark ? .5 : .22), blurRadius: 44, spreadRadius: -16, offset: const Offset(0, 26)),
        ],
      ),
      child: CustomPaint(
        painter: _RulesPainter(),
        child: Stack(children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(54, 26, 20, 0),
            child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
              SizedBox(
                height: 34,
                child: Opacity(
                  opacity: .7 * _part(.9, 1.3),
                  child: Row(children: [
                    Text('12 / 12', style: _hand.copyWith(fontSize: 19)),
                    const Spacer(),
                    Text(t('Sales'), style: _hand.copyWith(fontSize: 19)),
                  ]),
                ),
              ),
              _line('Sukari 2kg', '6,000', 1.1),
              _line('Mchele wa 2800 x 5', '14,000', 1.45),
              _line('Soda kreti 1', '18,000', 1.8),
              _line('Mama Halima (deni)', '4,500', 2.15),
              const SizedBox(height: 6),
              _written(
                2.5,
                Container(
                  width: 268,
                  height: 44,
                  decoration: BoxDecoration(border: Border(top: BorderSide(color: _ink.withValues(alpha: .5), width: 2))),
                  child: Row(children: [
                    Text(t('Total'), style: _hand.copyWith(fontSize: 25)),
                    const Spacer(),
                    Container(
                      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 3),
                      decoration: BoxDecoration(border: Border.all(color: _ink.withValues(alpha: .85), width: 2), borderRadius: BorderRadius.circular(40)),
                      child: Text('42,500', style: _hand.copyWith(fontSize: 23)),
                    ),
                  ]),
                ),
              ),
            ]),
          ),
          Positioned(
            right: 20,
            bottom: 22,
            child: Opacity(
              opacity: .78 * stampIn.clamp(0.0, 1.0),
              child: Transform.rotate(
                angle: -10 * math.pi / 180,
                child: Transform.scale(
                  scale: 1.9 - .9 * stampIn,
                  child: Container(
                    padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
                    decoration: BoxDecoration(border: Border.all(color: Brand.red, width: 2.5), borderRadius: BorderRadius.circular(6)),
                    child: Text(t('Closed').toUpperCase(),
                        style: const TextStyle(fontFamily: 'Jakarta', fontWeight: FontWeight.w800, fontSize: 13, letterSpacing: 1.8, color: Brand.red)),
                  ),
                ),
              ),
            ),
          ),
        ]),
      ),
    );
  }

  // The phone: a metal frame, a dark bezel and the Lejja screen behind glass.
  Widget _phone(Pal p) {
    // Graphite on the dark background, silver on the light one.
    final metal = p.dark
        ? const [Color(0xFF5A6273), Color(0xFF2A303C), Color(0xFF151A24), Color(0xFF3C4352), Color(0xFF1B2029)]
        : const [Color(0xFFF3F4F6), Color(0xFFB9BDC6), Color(0xFF8E939E), Color(0xFFD9DCE2), Color(0xFFA3A8B2)];
    final edge = p.dark ? Colors.white.withValues(alpha: .28) : Colors.white.withValues(alpha: .9);
    Widget key(double top, double h, {bool right = false}) => Positioned(
          top: top,
          left: right ? null : -2,
          right: right ? -2 : null,
          child: Container(width: 3, height: h, decoration: BoxDecoration(borderRadius: BorderRadius.circular(2), gradient: LinearGradient(colors: metal))),
        );
    return SizedBox(
      width: 228,
      height: 418,
      child: Stack(clipBehavior: Clip.none, children: [
        key(96, 30),
        key(136, 48),
        key(120, 64, right: true),
        Container(
          padding: const EdgeInsets.all(4),
          decoration: BoxDecoration(
            borderRadius: BorderRadius.circular(40),
            gradient: LinearGradient(begin: Alignment.topLeft, end: Alignment.bottomRight, colors: metal, stops: const [0, .22, .48, .74, 1]),
            border: Border.all(color: edge, width: 1),
            boxShadow: [
              BoxShadow(color: Colors.black.withValues(alpha: .25), blurRadius: 3, offset: const Offset(0, 2)),
              BoxShadow(color: (p.dark ? Colors.black : Brand.navy).withValues(alpha: p.dark ? .55 : .28), blurRadius: 60, spreadRadius: -22, offset: const Offset(0, 34)),
            ],
          ),
          child: Container(
            padding: const EdgeInsets.all(5),
            decoration: BoxDecoration(color: const Color(0xFF05080F), borderRadius: BorderRadius.circular(36)),
            child: ClipRRect(borderRadius: BorderRadius.circular(31), child: _screen()),
          ),
        ),
      ]),
    );
  }

  Widget _screen() {
    final saved = _part(3.05, 3.4, Curves.easeOutBack);
    return Stack(children: [
      Container(
        decoration: const BoxDecoration(
          color: Color(0xFFECEAF0),
          gradient: RadialGradient(center: Alignment.topLeft, radius: 1.2, colors: [Color(0xFFD9DEF2), Color(0xFFECEAF0), Color(0xFFF1E3E8)], stops: [0, .5, 1]),
        ),
        padding: const EdgeInsets.fromLTRB(11, 40, 11, 12),
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          Row(crossAxisAlignment: CrossAxisAlignment.end, children: [
            Text(t('Sales today'), style: const TextStyle(fontFamily: 'Jakarta', fontSize: 12, fontWeight: FontWeight.w700, color: Brand.navy)),
            const Spacer(),
            Text(t('Today'), style: const TextStyle(fontFamily: 'Jakarta', fontSize: 10.5, color: Color(0xFF646B7A))),
          ]),
          const SizedBox(height: 8),
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 13),
            decoration: BoxDecoration(
              color: Brand.navy.withValues(alpha: .92),
              borderRadius: BorderRadius.circular(16),
              boxShadow: [BoxShadow(color: Brand.navy.withValues(alpha: .5), blurRadius: 18, spreadRadius: -10, offset: const Offset(0, 10))],
            ),
            child: Row(crossAxisAlignment: CrossAxisAlignment.baseline, textBaseline: TextBaseline.alphabetic, children: [
              Text('TSh ', style: TextStyle(fontFamily: 'Jakarta', fontSize: 12, fontWeight: FontWeight.w600, color: Colors.white.withValues(alpha: .7))),
              TweenAnimationBuilder<double>(
                tween: Tween(end: _intro.value < .6 ? 0 : _total.toDouble()),
                duration: const Duration(milliseconds: 1000),
                curve: Curves.easeOutCubic,
                builder: (context, v, _) => Text(_money((v / 100).round() * 100),
                    style: const TextStyle(fontFamily: 'Jakarta', fontSize: 20, fontWeight: FontWeight.w800, letterSpacing: -.4, color: Colors.white)),
              ),
            ]),
          ),
          const SizedBox(height: 8),
          for (var i = 0; i < _sales.length; i++) _saleRow(_sales[i], i),
          const Spacer(),
          Opacity(
            opacity: saved.clamp(0.0, 1.0),
            child: Transform.scale(
              scale: .6 + .4 * saved,
              child: Container(
                padding: const EdgeInsets.symmetric(vertical: 5),
                decoration: BoxDecoration(color: Brand.green.withValues(alpha: .1), borderRadius: BorderRadius.circular(20)),
                child: Row(mainAxisAlignment: MainAxisAlignment.center, children: [
                  const Icon(Icons.check_rounded, size: 13, color: Brand.green),
                  const SizedBox(width: 5),
                  Text(t('Saved'), style: const TextStyle(fontFamily: 'Jakarta', fontSize: 11, fontWeight: FontWeight.w600, color: Brand.green)),
                ]),
              ),
            ),
          ),
        ]),
      ),
      // Light on the glass.
      Positioned.fill(
        child: IgnorePointer(
          child: DecoratedBox(
            decoration: BoxDecoration(
              gradient: LinearGradient(
                begin: Alignment.topLeft,
                end: const Alignment(.2, .3),
                colors: [Colors.white.withValues(alpha: .42), Colors.white.withValues(alpha: .08), Colors.white.withValues(alpha: 0)],
                stops: const [0, .6, 1],
              ),
            ),
          ),
        ),
      ),
      Positioned(
        top: 10,
        left: 0,
        right: 0,
        child: Center(child: Container(width: 64, height: 19, decoration: BoxDecoration(color: const Color(0xFF05080F), borderRadius: BorderRadius.circular(12)))),
      ),
    ]);
  }

  Widget _saleRow(_Sale s, int i) {
    final shown = _part(2.25 + i * .15, 2.85 + i * .15);
    return TweenAnimationBuilder<double>(
      key: ValueKey(s.key),
      tween: Tween(begin: s.key < 4 ? 1 : 0, end: 1),
      duration: const Duration(milliseconds: 700),
      curve: Curves.easeOutCubic,
      builder: (context, v, child) => Opacity(
        opacity: v * shown,
        child: Transform.translate(offset: Offset(0, -14 * (1 - v) + 14 * (1 - shown)), child: child),
      ),
      child: Container(
        margin: const EdgeInsets.only(bottom: 5),
        padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 6),
        decoration: BoxDecoration(
          color: Colors.white.withValues(alpha: .62),
          borderRadius: BorderRadius.circular(12),
          border: Border.all(color: Colors.white.withValues(alpha: .85)),
          boxShadow: [BoxShadow(color: Brand.navy.withValues(alpha: .12), blurRadius: 10, spreadRadius: -6, offset: const Offset(0, 4))],
        ),
        child: Row(children: [
          Expanded(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(s.name, maxLines: 1, overflow: TextOverflow.ellipsis,
                  style: const TextStyle(fontFamily: 'Jakarta', fontSize: 11.5, fontWeight: FontWeight.w600, color: Brand.navy)),
              Text(s.credit ? t('On credit') : t('Cash'),
                  style: TextStyle(fontFamily: 'Jakarta', fontSize: 10, color: s.credit ? Brand.amber : Brand.green)),
            ]),
          ),
          Text(_money(s.amount), style: const TextStyle(fontFamily: 'Jakarta', fontSize: 11.5, fontWeight: FontWeight.w700, color: Brand.navy)),
        ]),
      ),
    );
  }

  static String _money(int n) => n.toString().replaceAllMapped(RegExp(r'\B(?=(\d{3})+(?!\d))'), (m) => ',');
}

/// The ruled lines and the red margin of an exercise book page.
class _RulesPainter extends CustomPainter {
  @override
  void paint(Canvas canvas, Size size) {
    final rule = Paint()
      ..color = const Color(0x33466EAA)
      ..strokeWidth = 1;
    for (var y = 26.0 + 34; y < size.height; y += 34) {
      canvas.drawLine(Offset(0, y), Offset(size.width, y), rule);
    }
    final margin = Paint()
      ..color = const Color(0x61C8102E)
      ..strokeWidth = 1;
    canvas.drawLine(const Offset(38, 0), Offset(38, size.height), margin);
    // Soft light across the page, darker toward the bottom corner.
    final shade = Paint()
      ..shader = const LinearGradient(
        begin: Alignment.topLeft,
        end: Alignment.bottomRight,
        colors: [Color(0x55FFFFFF), Color(0x00FFFFFF), Color(0x0A000000)],
        stops: [0, .4, 1],
      ).createShader(Offset.zero & size);
    canvas.drawRect(Offset.zero & size, shade);
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => false;
}
