import 'dart:math' as math;
import 'dart:ui';

import 'package:material_ui/material_ui.dart';

import '../../core/app_state.dart';
import '../theme.dart';
import 'glass.dart';
import 'mascot.dart';

/// "Zamancı" scheduling animation: the agent reads the message, mimics copying
/// it, packs the copy into its bag and carries it off into the distance (3D
/// perspective), then a clock draws itself: "Zamanlanmış görev ayarlandı".
Future<void> showZamanci(BuildContext context, String message, String whenLabel) {
  return showGeneralDialog(
    context: context,
    barrierDismissible: false,
    barrierColor: Colors.black.withValues(alpha: 0.55),
    transitionDuration: const Duration(milliseconds: 250),
    pageBuilder: (c, _, _) => ZamanciAnimation(message: message, whenLabel: whenLabel),
  );
}

class ZamanciAnimation extends StatefulWidget {
  const ZamanciAnimation({super.key, required this.message, required this.whenLabel, this.autoClose = true});
  final String message;
  final String whenLabel;
  final bool autoClose;
  @override
  State<ZamanciAnimation> createState() => _ZamanciAnimationState();
}

class _ZamanciAnimationState extends State<ZamanciAnimation> with SingleTickerProviderStateMixin {
  late final AnimationController _c = AnimationController(vsync: this, duration: const Duration(milliseconds: 5200));

  @override
  void initState() {
    super.initState();
    _c.forward().whenComplete(() async {
      if (!widget.autoClose) return;
      await Future.delayed(const Duration(milliseconds: 900));
      if (mounted) Navigator.of(context).maybePop();
    });
  }

  @override
  void dispose() {
    _c.dispose();
    super.dispose();
  }

  double _p(double a, double b, [Curve curve = Curves.easeInOutCubic]) =>
      curve.transform(((_c.value - a) / (b - a)).clamp(0.0, 1.0));

  @override
  Widget build(BuildContext context) {
    final size = MediaQuery.of(context).size;
    final acc = AccentScope.of(context);
    return BackdropFilter(
      filter: ImageFilter.blur(sigmaX: 14, sigmaY: 14),
      child: Material(
        type: MaterialType.transparency,
        child: AnimatedBuilder(
          animation: _c,
          builder: (context, _) {
            final t = _c.value;
            final walkIn = _p(0.0, 0.18);
            final read = _p(0.18, 0.42, Curves.linear);
            final copy = _p(0.42, 0.62);
            final carry = _p(0.62, 0.86, Curves.easeInCubic);
            final clock = _p(0.74, 1.0, Curves.easeOutCubic);

            MascotState st;
            String phase;
            if (t < 0.18) {
              st = MascotState.walk;
              phase = context.t('zamanci_reading');
            } else if (t < 0.42) {
              st = MascotState.think;
              phase = context.t('zamanci_reading');
            } else if (t < 0.62) {
              st = MascotState.write;
              phase = context.t('zamanci_copying');
            } else {
              st = MascotState.carry;
              phase = context.t('zamanci_carrying');
            }
            final cardW = math.min(size.width - 56, 340.0);
            final mascotSize = 120.0;
            final baseY = size.height * 0.52;
            // mascot path: walk in from left, then away to the right & into depth
            final mx = lerpDouble(-mascotSize, size.width / 2 - mascotSize / 2, walkIn)! + carry * size.width * 0.42;
            final depth = 1 - 0.62 * carry; // perspective shrink
            final my = baseY - carry * size.height * 0.10;

            // ghost copy flies from card into the bag
            final cardTop = size.height * 0.2;
            final ghostStart = Offset(size.width / 2, cardTop + 60);
            final bagPos = Offset(mx + mascotSize * 0.85, my + mascotSize * 0.55);
            final ghost = Offset.lerp(ghostStart, bagPos, copy)!;
            final ghostScale = 1 - 0.85 * copy;

            return Stack(children: [
              // message card (the original stays, dims once copied)
              Positioned(
                top: cardTop,
                left: (size.width - cardW) / 2,
                width: cardW,
                child: Opacity(
                  opacity: (_p(0.02, 0.14) * (1 - 0.6 * clock)).clamp(0.0, 1.0),
                  child: Transform(
                    alignment: Alignment.center,
                    transform: Matrix4.identity()
                      ..setEntry(3, 2, 0.0012)
                      ..rotateX(-0.25 * (1 - _p(0.02, 0.16))),
                    child: _MessageCard(message: widget.message, when: widget.whenLabel, scan: t >= 0.18 && t < 0.42 ? read : null),
                  ),
                ),
              ),
              // flying copy
              if (t >= 0.42 && t < 0.64)
                Positioned(
                  left: ghost.dx - cardW / 2,
                  top: ghost.dy - 50,
                  width: cardW,
                  child: Transform(
                    alignment: Alignment.center,
                    transform: Matrix4.identity()
                      ..setEntry(3, 2, 0.0015)
                      ..scaleByDouble(ghostScale, ghostScale, 1, 1)
                      ..rotateY(copy * 1.2)
                      ..rotateZ(copy * 0.5),
                    child: Opacity(opacity: 1 - 0.3 * copy, child: _MessageCard(message: widget.message, when: widget.whenLabel, ghost: true)),
                  ),
                ),
              // ground shadow
              Positioned(
                left: mx + mascotSize * (1 - depth) / 2 + 10,
                top: my + mascotSize * depth - 6,
                child: Container(
                  width: (mascotSize - 20) * depth,
                  height: 12 * depth,
                  decoration: BoxDecoration(
                    borderRadius: BorderRadius.circular(40),
                    gradient: RadialGradient(colors: [acc.a.withValues(alpha: 0.45), Colors.transparent]),
                  ),
                ),
              ),
              // Zamancı
              Positioned(
                left: mx,
                top: my,
                child: Opacity(
                  opacity: 1 - _p(0.82, 0.9),
                  child: Transform(
                    alignment: Alignment.bottomCenter,
                    transform: Matrix4.identity()
                      ..setEntry(3, 2, 0.002)
                      ..scaleByDouble(depth, depth, 1, 1)
                      ..rotateY(-0.5 * carry),
                    child: PixelMascot(state: st, size: mascotSize, animate: true),
                  ),
                ),
              ),
              // clock + confirmation
              if (clock > 0)
                Positioned(
                  left: 0,
                  right: 0,
                  top: size.height * 0.5 - 40,
                  child: Opacity(
                    opacity: clock,
                    child: Transform.scale(
                      scale: 0.8 + 0.2 * clock,
                      child: Column(children: [
                        SizedBox(
                          width: 150,
                          height: 150,
                          child: CustomPaint(painter: _ClockPainter(clock, acc.a, acc.b)),
                        ),
                        const SizedBox(height: 18),
                        GradientText(context.t('task_scheduled'), style: displayStyle(24), textAlign: TextAlign.center),
                        const SizedBox(height: 6),
                        Text(widget.whenLabel, style: monoStyle(14, color: QC.muted)),
                      ]),
                    ),
                  ),
                ),
              // phase caption
              Positioned(
                left: 0,
                right: 0,
                bottom: size.height * 0.12,
                child: Opacity(
                  opacity: 1 - clock,
                  child: Text(phase, textAlign: TextAlign.center, style: const TextStyle(color: QC.text, fontSize: 15, fontWeight: FontWeight.w600)),
                ),
              ),
            ]);
          },
        ),
      ),
    );
  }
}

class _MessageCard extends StatelessWidget {
  const _MessageCard({required this.message, required this.when, this.scan, this.ghost = false});
  final String message;
  final String when;
  final double? scan;
  final bool ghost;
  @override
  Widget build(BuildContext context) {
    final acc = AccentScope.of(context);
    return Glass(
      radius: 22,
      strong: true,
      padding: const EdgeInsets.all(16),
      borderColor: ghost ? acc.a.withValues(alpha: 0.7) : null,
      child: Stack(children: [
        Column(crossAxisAlignment: CrossAxisAlignment.start, mainAxisSize: MainAxisSize.min, children: [
          Row(children: [
            Icon(Icons.schedule_rounded, size: 16, color: acc.b),
            const SizedBox(width: 6),
            Text(when, style: monoStyle(12, color: acc.b)),
          ]),
          const SizedBox(height: 8),
          Text(message, maxLines: 4, overflow: TextOverflow.ellipsis, style: const TextStyle(fontSize: 15, height: 1.4)),
        ]),
        if (scan != null)
          Positioned.fill(
            child: LayoutBuilder(
              builder: (c, k) => Align(
                alignment: Alignment(-1 + 2 * scan!, 0),
                child: Container(
                  width: 36,
                  height: k.maxHeight,
                  decoration: BoxDecoration(
                    gradient: LinearGradient(colors: [
                      Colors.transparent,
                      QC.violet.withValues(alpha: 0.45),
                      Colors.transparent,
                    ]),
                  ),
                ),
              ),
            ),
          ),
      ]),
    );
  }
}

class _ClockPainter extends CustomPainter {
  _ClockPainter(this.t, this.a, this.b);
  final double t;
  final Color a;
  final Color b;
  @override
  void paint(Canvas canvas, Size size) {
    final c = size.center(Offset.zero);
    final r = size.width / 2 - 8;
    canvas.drawCircle(
        c,
        r + 6,
        Paint()
          ..color = a.withValues(alpha: 0.25 * t)
          ..maskFilter = const MaskFilter.blur(BlurStyle.normal, 18));
    canvas.drawCircle(c, r, Paint()..color = Colors.white.withValues(alpha: 0.06));
    final ring = Paint()
      ..style = PaintingStyle.stroke
      ..strokeWidth = 6
      ..strokeCap = StrokeCap.round
      ..shader = SweepGradient(colors: [a, b, a], transform: const GradientRotation(-math.pi / 2))
          .createShader(Rect.fromCircle(center: c, radius: r));
    canvas.drawArc(Rect.fromCircle(center: c, radius: r), -math.pi / 2, 2 * math.pi * t, false, ring);
    final tick = Paint()
      ..color = Colors.white.withValues(alpha: 0.5)
      ..strokeWidth = 2;
    for (int i = 0; i < 12; i++) {
      if (i / 12 > t) break;
      final an = i / 12 * 2 * math.pi - math.pi / 2;
      canvas.drawLine(c + Offset(math.cos(an), math.sin(an)) * (r - 14), c + Offset(math.cos(an), math.sin(an)) * (r - 8), tick);
    }
    final hand = Paint()
      ..color = Colors.white
      ..strokeWidth = 4
      ..strokeCap = StrokeCap.round;
    final ha = -math.pi / 2 + t * math.pi * 1.2;
    final ma = -math.pi / 2 + t * math.pi * 4;
    canvas.drawLine(c, c + Offset(math.cos(ha), math.sin(ha)) * r * 0.45, hand);
    canvas.drawLine(c, c + Offset(math.cos(ma), math.sin(ma)) * r * 0.68, hand..strokeWidth = 3);
    canvas.drawCircle(c, 5, Paint()..color = a);
  }

  @override
  bool shouldRepaint(_ClockPainter o) => o.t != t;
}
