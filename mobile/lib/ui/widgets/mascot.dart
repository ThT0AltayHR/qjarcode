import 'dart:math' as math;

import 'package:material_ui/material_ui.dart';

import '../../core/app_state.dart';
import '../theme.dart';

/// Agent states shared with the CLI (`kind=status` meta.agent_state).
enum MascotState { idle, walk, run, think, write, error, fix, happy, success, sleep, surprised, carry }

MascotState mascotStateFrom(String s) {
  switch (s) {
    case 'think':
      return MascotState.think;
    case 'write':
    case 'code':
      return MascotState.write;
    case 'run':
      return MascotState.run;
    case 'error':
      return MascotState.error;
    case 'fix':
      return MascotState.fix;
    case 'success':
    case 'done':
      return MascotState.success;
    case 'sleep':
      return MascotState.sleep;
    case 'walk':
      return MascotState.walk;
    case 'carry':
      return MascotState.carry;
    default:
      return MascotState.idle;
  }
}

const _orange = Color(0xFFFF7A1A);
const _light = Color(0xFFFFB347);
const _dark = Color(0xFFCC520A);
const _eye = Color(0xFF0C0A0E);
const _white = Color(0xFFFFFFFF);
const _red = Color(0xFFFF4D4D);
const _violet = Color(0xFF8B7CFF);
const _steel = Color(0xFFBEBEC8);
const _bag = Color(0xFF8C5228);

/// 20×20 pixel grid for the QJC agent. Same design as assets/sprites/*.webp.
Map<(int, int), Color> mascotGrid(MascotState st, int f) {
  final g = <(int, int), Color>{};
  void p(int x, int y, Color c) {
    if (x >= 0 && x < 20 && y >= 0 && y < 20) g[(x, y)] = c;
  }

  final happy = st == MascotState.happy || st == MascotState.success;
  int bob = 0;
  if (st == MascotState.idle || st == MascotState.think || st == MascotState.write) {
    bob = (f % 4 == 1 || f % 4 == 2) ? 1 : 0;
  }
  if (happy) bob = const [0, -2, -3, -2, 0, -1, -2, -1][f % 8];
  if (st == MascotState.run) bob = f % 2;
  if (st == MascotState.sleep) bob = 2;
  final oy = 3 + bob;
  final wig = st == MascotState.sleep ? 0 : ((f % 4 == 1) ? 1 : 0) - ((f % 4 == 3) ? 1 : 0);
  for (final ax in [6, 13]) {
    p(ax + (ax == 6 ? wig : -wig), oy - 2, _light);
    p(ax, oy - 1, _orange);
  }
  const bx0 = 4, bx1 = 15;
  var by0 = oy;
  final by1 = oy + 9;
  if (st == MascotState.sleep) by0 += 1;
  for (int y = by0; y <= by1; y++) {
    for (int x = bx0; x <= bx1; x++) {
      if ((x == bx0 || x == bx1) && (y == by0 || y == by1)) continue;
      var c = _orange;
      if (y >= by1 - 1) c = _dark;
      if (x == bx0 + 1 && y >= by0 + 1 && y <= by0 + 3) c = _light;
      p(x, y, c);
    }
  }
  final ey = by0 + 3;
  final blink = (st == MascotState.idle || st == MascotState.think || st == MascotState.write) && f == 5;
  if (st == MascotState.sleep || blink) {
    for (final ex in [7, 11]) {
      p(ex, ey + 1, _eye);
      p(ex + 1, ey + 1, _eye);
    }
  } else if (st == MascotState.error) {
    for (final ex in [7, 11]) {
      p(ex, ey, _red);
      p(ex + 1, ey + 1, _eye);
      p(ex + 1, ey, _eye);
      p(ex, ey + 1, _eye);
    }
  } else if (happy) {
    for (final ex in [7, 11]) {
      p(ex, ey + 1, _eye);
      p(ex + 1, ey, _eye);
      if (ex == 11) {
        p(ex + 2, ey + 1, _eye);
      } else {
        p(ex - 1, ey + 1, _eye);
      }
    }
  } else {
    final look = st == MascotState.think ? (f < 4 ? -1 : 0) : 0;
    for (final ex in [7, 11]) {
      p(ex, ey + look, _eye);
      p(ex + 1, ey + look, _eye);
      p(ex, ey + 1 + look, _eye);
      p(ex + 1, ey + 1 + look, _eye);
      p(ex + 1, ey + look, _white);
    }
  }
  final my = ey + 3;
  if (st == MascotState.error) {
    p(9, my, _eye);
    p(10, my, _eye);
    p(8, my + 1, _eye);
    p(11, my + 1, _eye);
  } else if (happy) {
    for (int x = 8; x < 12; x++) {
      p(x, my, _eye);
    }
    p(9, my + 1, _red);
    p(10, my + 1, _red);
  } else if (st == MascotState.surprised) {
    p(9, my, _eye);
    p(10, my, _eye);
    p(9, my + 1, _eye);
    p(10, my + 1, _eye);
  } else if (st == MascotState.sleep) {
    p(9, my, _dark);
    p(10, my, _dark);
  } else {
    p(8, my, _eye);
    p(11, my, _eye);
    p(9, my + 1, _eye);
    p(10, my + 1, _eye);
  }
  final ay = by0 + 5;
  switch (st) {
    case MascotState.happy:
    case MascotState.success:
      final up = f % 2 == 0;
      p(bx0 - 1, ay - (up ? 3 : 2), _orange);
      p(bx0 - 1, ay - (up ? 2 : 1), _orange);
      p(bx1 + 1, ay - (up ? 3 : 2), _orange);
      p(bx1 + 1, ay - (up ? 2 : 1), _orange);
    case MascotState.write:
      final d = f % 2;
      p(bx0 - 1, ay + d, _orange);
      p(bx0, ay + 2, _light);
      p(bx1 + 1, ay + 1 - d, _orange);
      p(bx1, ay + 2, _light);
    case MascotState.think:
      p(bx0 - 1, ay, _orange);
      p(bx1 + 1, ay - 1, _orange);
      p(bx1, ay - 2, _orange);
    case MascotState.fix:
      p(bx0 - 1, ay, _orange);
      final sw = f % 2;
      p(bx1 + 1, ay - sw, _orange);
      p(bx1 + 2, ay - 1 - sw, _steel);
      p(bx1 + 3, ay - 2 - sw, _steel);
    case MascotState.carry:
      p(bx0 - 1, ay, _orange);
      p(bx1 + 1, ay, _orange);
      for (int x = bx1 + 1; x < bx1 + 4; x++) {
        for (int y = ay + 1; y < ay + 4; y++) {
          p(x, y, _bag);
        }
      }
      p(bx1 + 2, ay, const Color(0xFF6E3C1E));
    case MascotState.sleep:
      break;
    default:
      final sw = (st == MascotState.walk || st == MascotState.run) ? f % 2 : 0;
      p(bx0 - 1, ay + sw, _orange);
      p(bx0 - 1, ay + 1 + sw, _orange);
      p(bx1 + 1, ay + 1 - sw, _orange);
      p(bx1 + 1, ay + 2 - sw, _orange);
  }
  final ly = by1 + 1;
  if (st == MascotState.sleep) {
  } else if (st == MascotState.walk || st == MascotState.run || st == MascotState.carry) {
    final ph = f % 4;
    final lx = const [(6, 12), (7, 11), (6, 12), (5, 13)][ph];
    p(lx.$1, ly, _dark);
    p(lx.$1 + 1, ly, _dark);
    p(lx.$2, ly, _dark);
    p(lx.$2 + 1, ly, _dark);
    if (ph == 1) p(lx.$1, ly + 1, _dark);
    if (ph == 3) p(lx.$2 + 1, ly + 1, _dark);
  } else if (happy && bob < 0) {
    p(7, ly, _dark);
    p(12, ly, _dark);
  } else {
    for (final x in [6, 7, 12, 13]) {
      p(x, ly, _dark);
    }
  }
  if (st == MascotState.think && f % 4 < 3) {
    for (final q in const [(16, 1), (17, 0), (18, 1), (18, 2), (17, 3), (17, 5)]) {
      p(q.$1, q.$2, _violet);
    }
  }
  if (st == MascotState.sleep) {
    final z = f % 4;
    const zc = Color(0xFFC8C8DC);
    p(16, 4 - z, zc);
    p(17, 4 - z, zc);
    p(16, 5 - z, zc);
    p(17, 3 - z, zc);
  }
  if (st == MascotState.error && f % 2 == 0) {
    p(17, 1, _red);
    p(17, 2, _red);
    p(17, 4, _red);
  }
  if (happy) {
    const pts = [(1, 2), (18, 3), (2, 10), (17, 11), (0, 6)];
    const cols = [_light, _violet, Color(0xFF5DC7FF)];
    for (int i = 0; i < pts.length; i++) {
      if ((i + f) % 3 == 0) p(pts[i].$1, pts[i].$2, cols[i % 3]);
    }
  }
  if (st == MascotState.write) {
    for (int i = 0; i < 3; i++) {
      if ((f + i) % 3 == 0) p(16 + i, 2 + i, i.isOdd ? _violet : _light);
    }
  }
  return g;
}

class MascotPainter extends CustomPainter {
  MascotPainter(this.state, this.frame, {this.glow = true, this.flip = false});
  final MascotState state;
  final int frame;
  final bool glow;
  final bool flip;

  @override
  void paint(Canvas canvas, Size size) {
    final s = math.min(size.width, size.height) / 20;
    final ox = (size.width - s * 20) / 2, oy = (size.height - s * 20) / 2;
    final grid = mascotGrid(state, frame);
    if (glow) {
      final gp = Paint()
        ..color = (state == MascotState.error ? _red : _orange).withValues(alpha: 0.35)
        ..maskFilter = MaskFilter.blur(BlurStyle.normal, s * 2.2);
      canvas.drawRRect(
          RRect.fromRectAndRadius(Rect.fromLTWH(ox + s * 4, oy + s * 4, s * 12, s * 10), Radius.circular(s * 3)), gp);
      // ground shadow
      final sh = Paint()
        ..color = Colors.black.withValues(alpha: 0.45)
        ..maskFilter = MaskFilter.blur(BlurStyle.normal, s * 0.8);
      canvas.drawOval(Rect.fromLTWH(ox + s * 5, oy + s * 15.2, s * 10, s * 1.6), sh);
    }
    final paint = Paint()..isAntiAlias = false;
    grid.forEach((k, c) {
      final x = flip ? 19 - k.$1 : k.$1;
      paint.color = c;
      canvas.drawRect(Rect.fromLTWH(ox + x * s, oy + k.$2 * s, s + 0.6, s + 0.6), paint);
    });
  }

  @override
  bool shouldRepaint(MascotPainter o) => o.state != state || o.frame != frame || o.flip != flip;
}

/// Animated pixel agent. 8 frames per loop at ~7 fps, plus a gentle sway for
/// error (shake) and success (bounce scale).
class PixelMascot extends StatefulWidget {
  const PixelMascot({super.key, this.state = MascotState.idle, this.size = 96, this.glow = true, this.flip = false, this.animate});
  final MascotState state;
  final double size;
  final bool glow;
  final bool flip;
  final bool? animate;
  @override
  State<PixelMascot> createState() => _PixelMascotState();
}

class _PixelMascotState extends State<PixelMascot> with SingleTickerProviderStateMixin {
  late final AnimationController _c = AnimationController(vsync: this, duration: const Duration(milliseconds: 1150));

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    _sync();
  }

  @override
  void didUpdateWidget(PixelMascot old) {
    super.didUpdateWidget(old);
    _sync();
  }

  void _sync() {
    final scope = context.getInheritedWidgetOfExactType<AppScope>();
    final on = widget.animate ?? (scope?.notifier?.animations ?? true);
    if (on && !_c.isAnimating) _c.repeat();
    if (!on && _c.isAnimating) _c.stop();
  }

  @override
  void dispose() {
    _c.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return RepaintBoundary(
      child: AnimatedBuilder(
        animation: _c,
        builder: (_, _) {
          final f = (_c.value * 8).floor() % 8;
          double dx = 0;
          if (widget.state == MascotState.error) dx = math.sin(_c.value * math.pi * 16) * widget.size * 0.02;
          return Transform.translate(
            offset: Offset(dx, 0),
            child: CustomPaint(
              size: Size.square(widget.size),
              painter: MascotPainter(widget.state, f, glow: widget.glow, flip: widget.flip),
            ),
          );
        },
      ),
    );
  }
}

/// Glass speech bubble with a tail and typewriter reveal.
class SpeechBubble extends StatefulWidget {
  const SpeechBubble({super.key, required this.text, this.tailLeft = true, this.maxWidth = 220});
  final String text;
  final bool tailLeft;
  final double maxWidth;
  @override
  State<SpeechBubble> createState() => _SpeechBubbleState();
}

class _SpeechBubbleState extends State<SpeechBubble> with SingleTickerProviderStateMixin {
  late AnimationController _c;
  @override
  void initState() {
    super.initState();
    _c = AnimationController(vsync: this, duration: Duration(milliseconds: 30 * widget.text.length + 200))..forward();
  }

  @override
  void didUpdateWidget(SpeechBubble old) {
    super.didUpdateWidget(old);
    if (old.text != widget.text) {
      _c.duration = Duration(milliseconds: 30 * widget.text.length + 200);
      _c.forward(from: 0);
    }
  }

  @override
  void dispose() {
    _c.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return ConstrainedBox(
      constraints: BoxConstraints(maxWidth: widget.maxWidth),
      child: CustomPaint(
        painter: _BubblePainter(widget.tailLeft),
        child: Padding(
          padding: const EdgeInsets.fromLTRB(14, 10, 14, 10),
          child: AnimatedBuilder(
            animation: _c,
            builder: (_, _) {
              final n = (widget.text.length * _c.value).round();
              return Text(widget.text.substring(0, n.clamp(0, widget.text.length)),
                  style: const TextStyle(fontSize: 13, color: QC.text, height: 1.35));
            },
          ),
        ),
      ),
    );
  }
}

class _BubblePainter extends CustomPainter {
  _BubblePainter(this.tailLeft);
  final bool tailLeft;
  @override
  void paint(Canvas canvas, Size size) {
    final r = RRect.fromRectAndRadius(Offset.zero & size, const Radius.circular(16));
    final path = Path()..addRRect(r);
    final tx = tailLeft ? 18.0 : size.width - 18;
    path.moveTo(tx - 7, size.height - 1);
    path.lineTo(tx - (tailLeft ? 10 : -10), size.height + 9);
    path.lineTo(tx + 7, size.height - 1);
    canvas.drawPath(
        path,
        Paint()
          ..shader = LinearGradient(colors: [Colors.white.withValues(alpha: 0.16), Colors.white.withValues(alpha: 0.07)])
              .createShader(Offset.zero & size));
    canvas.drawRRect(
        r,
        Paint()
          ..style = PaintingStyle.stroke
          ..color = Colors.white.withValues(alpha: 0.18));
  }

  @override
  bool shouldRepaint(_BubblePainter o) => false;
}

/// A little parade of agents walking across (used on intro).
class MascotParade extends StatefulWidget {
  const MascotParade({super.key, this.height = 64});
  final double height;
  @override
  State<MascotParade> createState() => _MascotParadeState();
}

class _MascotParadeState extends State<MascotParade> with SingleTickerProviderStateMixin {
  late final AnimationController _c = AnimationController(vsync: this, duration: const Duration(seconds: 14))..repeat();
  @override
  void dispose() {
    _c.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    const states = [MascotState.walk, MascotState.think, MascotState.write, MascotState.happy, MascotState.carry];
    return SizedBox(
      height: widget.height,
      child: LayoutBuilder(builder: (context, c) {
        return AnimatedBuilder(
          animation: _c,
          builder: (_, _) => Stack(clipBehavior: Clip.none, children: [
            for (int i = 0; i < states.length; i++)
              Positioned(
                left: ((_c.value + i / states.length) % 1.0) * (c.maxWidth + widget.height) - widget.height,
                top: 0,
                child: PixelMascot(state: states[i], size: widget.height),
              ),
          ]),
        );
      }),
    );
  }
}
