import 'dart:math' as math;
import 'dart:ui';

import 'package:material_ui/material_ui.dart';

import '../../core/app_state.dart';
import '../theme.dart';

/// Liquid-glass panel: backdrop blur + translucent gradient + 1px border + sheen.
class Glass extends StatelessWidget {
  const Glass({
    super.key,
    required this.child,
    this.radius = 22,
    this.blur = 22,
    this.padding = const EdgeInsets.all(16),
    this.tint,
    this.borderColor,
    this.onTap,
    this.margin,
    this.strong = false,
  });

  final Widget child;
  final double radius;
  final double blur;
  final EdgeInsetsGeometry padding;
  final EdgeInsetsGeometry? margin;
  final Color? tint;
  final Color? borderColor;
  final VoidCallback? onTap;
  final bool strong;

  @override
  Widget build(BuildContext context) {
    final br = BorderRadius.circular(radius);
    final t = tint;
    Widget body = Container(
      padding: padding,
      decoration: BoxDecoration(
        borderRadius: br,
        gradient: LinearGradient(
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
          colors: [
            (t ?? Colors.white).withValues(alpha: strong ? 0.13 : 0.085),
            (t ?? Colors.white).withValues(alpha: strong ? 0.05 : 0.025),
          ],
        ),
        border: Border.all(color: borderColor ?? Colors.white.withValues(alpha: 0.09), width: 1),
      ),
      child: child,
    );
    if (onTap != null) {
      body = Material(
        type: MaterialType.transparency,
        child: InkWell(borderRadius: br, onTap: onTap, child: body),
      );
    }
    return Container(
      margin: margin,
      decoration: BoxDecoration(
        borderRadius: br,
        boxShadow: [BoxShadow(color: Colors.black.withValues(alpha: 0.35), blurRadius: 24, offset: const Offset(0, 10))],
      ),
      child: ClipRRect(
        borderRadius: br,
        child: BackdropFilter(
          filter: ImageFilter.blur(sigmaX: blur, sigmaY: blur),
          child: Stack(children: [
            // top sheen line
            Positioned(
              left: radius,
              right: radius,
              top: 0,
              height: 1,
              child: DecoratedBox(
                decoration: BoxDecoration(
                  gradient: LinearGradient(colors: [
                    Colors.white.withValues(alpha: 0),
                    Colors.white.withValues(alpha: 0.35),
                    Colors.white.withValues(alpha: 0),
                  ]),
                ),
              ),
            ),
            body,
          ]),
        ),
      ),
    );
  }
}

class GradientText extends StatelessWidget {
  const GradientText(this.text, {super.key, required this.style, this.gradient, this.textAlign});
  final String text;
  final TextStyle style;
  final Gradient? gradient;
  final TextAlign? textAlign;
  @override
  Widget build(BuildContext context) {
    final g = gradient ?? AccentScope.of(context).gradient;
    return ShaderMask(
      blendMode: BlendMode.srcIn,
      shaderCallback: (r) => g.createShader(Rect.fromLTWH(0, 0, r.width, r.height)),
      child: Text(text, style: style, textAlign: textAlign),
    );
  }
}

/// Primary call-to-action with accent gradient, glow and press-scale.
class GradientButton extends StatefulWidget {
  const GradientButton({super.key, required this.label, this.onPressed, this.icon, this.loading = false, this.height = 54});
  final String label;
  final VoidCallback? onPressed;
  final IconData? icon;
  final bool loading;
  final double height;
  @override
  State<GradientButton> createState() => _GradientButtonState();
}

class _GradientButtonState extends State<GradientButton> {
  bool _down = false;
  @override
  Widget build(BuildContext context) {
    final acc = AccentScope.of(context);
    final enabled = widget.onPressed != null && !widget.loading;
    return GestureDetector(
      onTapDown: enabled ? (_) => setState(() => _down = true) : null,
      onTapCancel: () => setState(() => _down = false),
      onTapUp: enabled ? (_) => setState(() => _down = false) : null,
      onTap: enabled ? widget.onPressed : null,
      child: AnimatedScale(
        scale: _down ? 0.97 : 1,
        duration: const Duration(milliseconds: 120),
        child: AnimatedOpacity(
          opacity: enabled || widget.loading ? 1 : 0.5,
          duration: const Duration(milliseconds: 200),
          child: Container(
            height: widget.height,
            decoration: BoxDecoration(
              gradient: acc.gradient,
              borderRadius: BorderRadius.circular(widget.height / 2),
              boxShadow: [
                BoxShadow(color: acc.glow.withValues(alpha: 0.45), blurRadius: 26, offset: const Offset(0, 8)),
              ],
              border: Border.all(color: Colors.white.withValues(alpha: 0.25)),
            ),
            alignment: Alignment.center,
            child: widget.loading
                ? const SizedBox(
                    width: 22, height: 22, child: CircularProgressIndicator(strokeWidth: 2.4, color: Colors.black))
                : Row(mainAxisSize: MainAxisSize.min, children: [
                    if (widget.icon != null) ...[Icon(widget.icon, color: const Color(0xFF1A0A00), size: 20), const SizedBox(width: 8)],
                    Text(widget.label,
                        style: const TextStyle(
                            color: Color(0xFF1A0A00), fontWeight: FontWeight.w700, fontSize: 16, letterSpacing: 0.2)),
                  ]),
          ),
        ),
      ),
    );
  }
}

class GlassButton extends StatelessWidget {
  const GlassButton({super.key, required this.label, this.onPressed, this.icon, this.height = 52, this.color});
  final String label;
  final VoidCallback? onPressed;
  final IconData? icon;
  final double height;
  final Color? color;
  @override
  Widget build(BuildContext context) {
    return SizedBox(
      height: height,
      child: Glass(
        radius: height / 2,
        padding: EdgeInsets.zero,
        onTap: onPressed,
        child: Center(
          child: Row(mainAxisSize: MainAxisSize.min, children: [
            if (icon != null) ...[Icon(icon, size: 19, color: color ?? QC.text), const SizedBox(width: 8)],
            Text(label, style: TextStyle(fontWeight: FontWeight.w600, fontSize: 15, color: color ?? QC.text)),
          ]),
        ),
      ),
    );
  }
}

class GlassIconButton extends StatelessWidget {
  const GlassIconButton({super.key, required this.icon, this.onTap, this.size = 44, this.tooltip, this.color});
  final IconData icon;
  final VoidCallback? onTap;
  final double size;
  final String? tooltip;
  final Color? color;
  @override
  Widget build(BuildContext context) {
    final w = SizedBox(
      width: size,
      height: size,
      child: Glass(
        radius: size / 2.6,
        padding: EdgeInsets.zero,
        onTap: onTap,
        child: Center(child: Icon(icon, size: size * 0.48, color: color ?? QC.text)),
      ),
    );
    return tooltip == null ? w : Tooltip(message: tooltip!, child: w);
  }
}

class GlassField extends StatelessWidget {
  const GlassField({
    super.key,
    required this.controller,
    required this.hint,
    this.icon,
    this.obscure = false,
    this.keyboard,
    this.maxLines = 1,
    this.suffix,
    this.onSubmitted,
    this.mono = false,
    this.autofocus = false,
    this.fieldKey,
    this.onChanged,
    this.textCapitalization = TextCapitalization.none,
  });
  final TextEditingController controller;
  final String hint;
  final IconData? icon;
  final bool obscure;
  final TextInputType? keyboard;
  final int maxLines;
  final Widget? suffix;
  final ValueChanged<String>? onSubmitted;
  final ValueChanged<String>? onChanged;
  final bool mono;
  final bool autofocus;
  final Key? fieldKey;
  final TextCapitalization textCapitalization;

  @override
  Widget build(BuildContext context) {
    return Glass(
      radius: 18,
      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 2),
      child: Row(children: [
        if (icon != null) ...[Icon(icon, size: 20, color: QC.muted), const SizedBox(width: 10)],
        Expanded(
          child: TextField(
            key: fieldKey,
            controller: controller,
            obscureText: obscure,
            keyboardType: keyboard,
            maxLines: obscure ? 1 : maxLines,
            minLines: 1,
            autofocus: autofocus,
            onSubmitted: onSubmitted,
            onChanged: onChanged,
            textCapitalization: textCapitalization,
            style: mono ? monoStyle(15) : const TextStyle(fontSize: 15.5, color: QC.text),
            decoration: InputDecoration(
              hintText: hint,
              hintStyle: const TextStyle(color: QC.dim),
              border: InputBorder.none,
              contentPadding: const EdgeInsets.symmetric(vertical: 15),
            ),
          ),
        ),
        ?suffix,
      ]),
    );
  }
}

/// Colourful dotted "code grid" backdrop with slowly drifting glow orbs.
class DottedBackground extends StatefulWidget {
  const DottedBackground({super.key, required this.child, this.image, this.imageOpacity = 1});
  final Widget child;
  final String? image;
  final double imageOpacity;
  @override
  State<DottedBackground> createState() => _DottedBackgroundState();
}

class _DottedBackgroundState extends State<DottedBackground> with SingleTickerProviderStateMixin {
  late final AnimationController _c = AnimationController(vsync: this, duration: const Duration(seconds: 18));

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    final anim = context.app.animations;
    if (anim && !_c.isAnimating) {
      _c.repeat();
    } else if (!anim) {
      _c.stop();
    }
  }

  @override
  void dispose() {
    _c.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final app = context.app;
    final acc = AccentScope.of(context);
    return Stack(fit: StackFit.expand, children: [
      const ColoredBox(color: QC.bg),
      if (widget.image != null)
        Opacity(
          opacity: widget.imageOpacity,
          child: Image.asset(widget.image!, fit: BoxFit.cover, alignment: Alignment.topCenter),
        ),
      RepaintBoundary(
        child: AnimatedBuilder(
          animation: _c,
          builder: (_, _) => CustomPaint(painter: _OrbPainter(_c.value, acc.a)),
        ),
      ),
      if (app.dots) const RepaintBoundary(child: CustomPaint(painter: _DotsPainter())),
      widget.child,
    ]);
  }
}

class _OrbPainter extends CustomPainter {
  _OrbPainter(this.t, this.accent);
  final double t;
  final Color accent;
  @override
  void paint(Canvas canvas, Size size) {
    void orb(Offset c, double r, Color col, double a) {
      final p = Paint()
        ..shader = RadialGradient(colors: [col.withValues(alpha: a), col.withValues(alpha: 0)])
            .createShader(Rect.fromCircle(center: c, radius: r));
      canvas.drawCircle(c, r, p);
    }

    final w = size.width, h = size.height;
    final a = t * 2 * math.pi;
    orb(Offset(w * (0.85 + 0.08 * math.sin(a)), h * (0.08 + 0.05 * math.cos(a))), w * 0.75, accent, 0.22);
    orb(Offset(w * (0.1 + 0.08 * math.cos(a)), h * (0.75 + 0.06 * math.sin(a))), w * 0.7, QC.violet, 0.16);
    orb(Offset(w * (0.5 + 0.2 * math.sin(a + 1)), h * (0.45 + 0.1 * math.cos(a + 2))), w * 0.35, QC.blue, 0.05);
  }

  @override
  bool shouldRepaint(_OrbPainter o) => o.t != t || o.accent != accent;
}

class _DotsPainter extends CustomPainter {
  const _DotsPainter();
  static const _cols = [QC.orange, QC.violet, QC.blue, QC.pink, QC.orange2];
  @override
  void paint(Canvas canvas, Size size) {
    const step = 18.0;
    final p = Paint();
    int i = 0;
    for (double y = step / 2; y < size.height; y += step) {
      for (double x = step / 2; x < size.width; x += step) {
        i++;
        final h = (i * 2654435761) & 0xffff;
        final fade = (1 - (y / size.height) * 0.6);
        if (h % 23 == 0) {
          p.color = _cols[h % _cols.length].withValues(alpha: 0.55 * fade);
          canvas.drawCircle(Offset(x, y), 1.3, p);
        } else {
          p.color = Colors.white.withValues(alpha: 0.055 * fade);
          canvas.drawCircle(Offset(x, y), 0.9, p);
        }
      }
    }
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => false;
}

class EmptyState extends StatelessWidget {
  const EmptyState({super.key, required this.image, required this.title, required this.sub, this.action});
  final String image;
  final String title;
  final String sub;
  final Widget? action;
  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 32, vertical: 12),
      child: Column(mainAxisSize: MainAxisSize.min, children: [
        SizedBox(height: 200, child: Image.asset(image, fit: BoxFit.contain, gaplessPlayback: true)),
        const SizedBox(height: 8),
        Text(title, textAlign: TextAlign.center, style: displayStyle(22)),
        const SizedBox(height: 8),
        Text(sub, textAlign: TextAlign.center, style: const TextStyle(color: QC.muted, height: 1.45)),
        if (action != null) ...[const SizedBox(height: 20), action!],
      ]),
    );
  }
}

class SectionLabel extends StatelessWidget {
  const SectionLabel(this.text, {super.key});
  final String text;
  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.fromLTRB(6, 18, 6, 10),
        child: Text(text.toUpperCase(),
            style: const TextStyle(color: QC.muted, fontSize: 12, letterSpacing: 1.4, fontWeight: FontWeight.w600)),
      );
}

class PillTag extends StatelessWidget {
  const PillTag(this.text, {super.key, this.color, this.icon});
  final String text;
  final Color? color;
  final IconData? icon;
  @override
  Widget build(BuildContext context) {
    final c = color ?? AccentScope.of(context).a;
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
      decoration: BoxDecoration(
        color: c.withValues(alpha: 0.12),
        borderRadius: BorderRadius.circular(99),
        border: Border.all(color: c.withValues(alpha: 0.35)),
      ),
      child: Row(mainAxisSize: MainAxisSize.min, children: [
        if (icon != null) ...[Icon(icon, size: 13, color: c), const SizedBox(width: 4)],
        Text(text, style: TextStyle(color: c, fontSize: 12, fontWeight: FontWeight.w600)),
      ]),
    );
  }
}

void toast(BuildContext context, String msg, {bool error = false}) {
  final m = ScaffoldMessenger.maybeOf(context);
  m?.hideCurrentSnackBar();
  m?.showSnackBar(SnackBar(
    content: Row(children: [
      Icon(error ? Icons.error_outline_rounded : Icons.check_circle_outline_rounded,
          color: error ? QC.red : AccentScope.of(context).a, size: 20),
      const SizedBox(width: 10),
      Expanded(child: Text(msg)),
    ]),
  ));
}

Future<T?> showGlassSheet<T>(BuildContext context, Widget Function(BuildContext) builder) {
  return showModalBottomSheet<T>(
    context: context,
    isScrollControlled: true,
    useSafeArea: true,
    backgroundColor: Colors.transparent,
    barrierColor: Colors.black.withValues(alpha: 0.6),
    builder: (c) => Padding(
      padding: EdgeInsets.only(bottom: MediaQuery.of(c).viewInsets.bottom),
      child: Glass(
        radius: 30,
        blur: 30,
        strong: true,
        margin: const EdgeInsets.fromLTRB(8, 0, 8, 8),
        padding: const EdgeInsets.fromLTRB(20, 10, 20, 20),
        child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          Center(
            child: Container(
              width: 40,
              height: 4,
              margin: const EdgeInsets.only(bottom: 14),
              decoration: BoxDecoration(color: Colors.white24, borderRadius: BorderRadius.circular(2)),
            ),
          ),
          Flexible(child: builder(c)),
        ]),
      ),
    ),
  );
}

/// Consistent page scaffold for pushed screens: dotted bg + glass top bar.
class GlassPage extends StatelessWidget {
  const GlassPage({super.key, required this.title, required this.child, this.actions = const [], this.image});
  final String title;
  final Widget child;
  final List<Widget> actions;
  final String? image;
  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: QC.bg,
      body: DottedBackground(
        image: image,
        imageOpacity: 0.35,
        child: SafeArea(
          bottom: false,
          child: Column(children: [
            Padding(
              padding: const EdgeInsets.fromLTRB(12, 8, 12, 4),
              child: Row(children: [
                GlassIconButton(
                  icon: Icons.arrow_back_ios_new_rounded,
                  size: 42,
                  onTap: () => Navigator.of(context).maybePop(),
                ),
                const SizedBox(width: 12),
                Expanded(child: Text(title, style: displayStyle(22), overflow: TextOverflow.ellipsis)),
                ...actions,
              ]),
            ),
            Expanded(child: child),
          ]),
        ),
      ),
    );
  }
}
