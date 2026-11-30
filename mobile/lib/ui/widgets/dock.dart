import 'dart:math' as math;
import 'dart:ui';

import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import '../theme.dart';

class DockItem {
  final IconData icon;
  final IconData activeIcon;
  final String label;
  final int badge;
  const DockItem(this.icon, this.activeIcon, this.label, {this.badge = 0});
}

/// macOS-style floating glass dock. Dragging/pressing over it magnifies the
/// icons around the finger with a gaussian falloff; tapping selects.
class GlassDock extends StatefulWidget {
  const GlassDock({super.key, required this.items, required this.index, required this.onTap});
  final List<DockItem> items;
  final int index;
  final ValueChanged<int> onTap;
  @override
  State<GlassDock> createState() => _GlassDockState();
}

class _GlassDockState extends State<GlassDock> with SingleTickerProviderStateMixin {
  double? _fingerX;
  late final AnimationController _settle =
      AnimationController(vsync: this, duration: const Duration(milliseconds: 260));
  double _lastX = 0;
  int _hover = -1;

  static const double _base = 50;
  static const double _gap = 8;

  @override
  void dispose() {
    _settle.dispose();
    super.dispose();
  }

  double _scaleFor(int i, double width) {
    final fx = _fingerX ?? _lastX;
    final strength = _fingerX != null ? 1.0 : (1 - _settle.value);
    if (strength <= 0) return 1;
    final n = widget.items.length;
    final total = n * _base + (n - 1) * _gap;
    final start = (width - total) / 2;
    final cx = start + i * (_base + _gap) + _base / 2;
    final d = (fx - cx).abs();
    const sigma = 58.0;
    final g = math.exp(-(d * d) / (2 * sigma * sigma));
    return 1 + 0.42 * g * strength;
  }

  int _indexAt(double x, double width) {
    final n = widget.items.length;
    final total = n * _base + (n - 1) * _gap;
    final start = (width - total) / 2;
    final i = ((x - start) / (_base + _gap)).floor();
    return i.clamp(0, n - 1);
  }

  void _down(double x, double w) {
    _settle.stop();
    setState(() {
      _fingerX = x;
      _lastX = x;
      final h = _indexAt(x, w);
      if (h != _hover) {
        _hover = h;
        HapticFeedback.selectionClick();
      }
    });
  }

  void _up(double w, {bool select = true}) {
    if (select && _fingerX != null) widget.onTap(_indexAt(_fingerX!, w));
    setState(() {
      _fingerX = null;
      _hover = -1;
    });
    _settle.forward(from: 0);
  }

  @override
  Widget build(BuildContext context) {
    final acc = AccentScope.of(context);
    final bottom = MediaQuery.of(context).padding.bottom;
    return Padding(
      padding: EdgeInsets.fromLTRB(14, 0, 14, 10 + bottom * 0.6),
      child: LayoutBuilder(builder: (context, c) {
        final w = math.min(c.maxWidth, 420.0);
        return Center(
          child: SizedBox(
            width: w,
            height: 104,
            child: GestureDetector(
              behavior: HitTestBehavior.opaque,
              onTapUp: (d) => widget.onTap(_indexAt(d.localPosition.dx, w)),
              onPanDown: (d) => _down(d.localPosition.dx, w),
              onPanUpdate: (d) => _down(d.localPosition.dx, w),
              onPanEnd: (_) => _up(w),
              onPanCancel: () => _up(w, select: false),
              child: AnimatedBuilder(
                animation: _settle,
                builder: (context, _) => Stack(alignment: Alignment.bottomCenter, clipBehavior: Clip.none, children: [
                  // glass slab
                  Positioned(
                    left: 0,
                    right: 0,
                    bottom: 0,
                    height: 72,
                    child: ClipRRect(
                      borderRadius: BorderRadius.circular(28),
                      child: BackdropFilter(
                        filter: ImageFilter.blur(sigmaX: 26, sigmaY: 26),
                        child: Container(
                          decoration: BoxDecoration(
                            borderRadius: BorderRadius.circular(28),
                            gradient: LinearGradient(
                              begin: Alignment.topCenter,
                              end: Alignment.bottomCenter,
                              colors: [Colors.white.withValues(alpha: 0.14), Colors.white.withValues(alpha: 0.05)],
                            ),
                            border: Border.all(color: Colors.white.withValues(alpha: 0.14)),
                          ),
                        ),
                      ),
                    ),
                  ),
                  Positioned(
                    left: 0,
                    right: 0,
                    bottom: 11,
                    child: Row(
                      mainAxisAlignment: MainAxisAlignment.center,
                      crossAxisAlignment: CrossAxisAlignment.end,
                      children: [
                        for (int i = 0; i < widget.items.length; i++) ...[
                          if (i > 0) const SizedBox(width: _gap),
                          _DockIcon(
                            item: widget.items[i],
                            active: i == widget.index,
                            scale: _scaleFor(i, w),
                            showLabel: i == _hover,
                            accent: acc,
                          ),
                        ],
                      ],
                    ),
                  ),
                ]),
              ),
            ),
          ),
        );
      }),
    );
  }
}

class _DockIcon extends StatelessWidget {
  const _DockIcon({required this.item, required this.active, required this.scale, required this.showLabel, required this.accent});
  final DockItem item;
  final bool active;
  final double scale;
  final bool showLabel;
  final Accent accent;

  @override
  Widget build(BuildContext context) {
    const base = _GlassDockState._base;
    return Semantics(
      button: true,
      selected: active,
      label: item.label,
      child: SizedBox(
        width: base,
        height: base + 2,
        child: Stack(clipBehavior: Clip.none, alignment: Alignment.bottomCenter, children: [
          Positioned(
            bottom: 4,
            child: Transform.scale(
              scale: scale,
              alignment: Alignment.bottomCenter,
              child: Container(
                width: 44,
                height: 44,
                decoration: BoxDecoration(
                  borderRadius: BorderRadius.circular(14),
                  gradient: active
                      ? accent.gradient
                      : LinearGradient(
                          begin: Alignment.topLeft,
                          end: Alignment.bottomRight,
                          colors: [Colors.white.withValues(alpha: 0.12), Colors.white.withValues(alpha: 0.04)],
                        ),
                  border: Border.all(color: Colors.white.withValues(alpha: active ? 0.35 : 0.1)),
                  boxShadow: active
                      ? [BoxShadow(color: accent.glow.withValues(alpha: 0.5), blurRadius: 18, offset: const Offset(0, 4))]
                      : null,
                ),
                child: Stack(clipBehavior: Clip.none, children: [
                  Center(
                    child: Icon(active ? item.activeIcon : item.icon,
                        size: 23, color: active ? const Color(0xFF1A0A00) : QC.text.withValues(alpha: 0.9)),
                  ),
                  if (item.badge > 0)
                    Positioned(
                      right: -4,
                      top: -4,
                      child: Container(
                        padding: const EdgeInsets.symmetric(horizontal: 5, vertical: 1),
                        decoration: BoxDecoration(
                          color: QC.violet,
                          borderRadius: BorderRadius.circular(10),
                          border: Border.all(color: QC.bg, width: 1.5),
                        ),
                        child: Text(item.badge > 9 ? '9+' : '${item.badge}',
                            style: const TextStyle(fontSize: 10, fontWeight: FontWeight.w700, color: Colors.white)),
                      ),
                    ),
                ]),
              ),
            ),
          ),
          // active indicator dot
          Positioned(
            bottom: -3,
            child: AnimatedOpacity(
              opacity: active ? 1 : 0,
              duration: const Duration(milliseconds: 200),
              child: Container(
                width: 4,
                height: 4,
                decoration: BoxDecoration(color: accent.b, shape: BoxShape.circle),
              ),
            ),
          ),
          if (showLabel)
            Positioned(
              bottom: base * scale + 16,
              child: Container(
                padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
                decoration: BoxDecoration(
                  color: QC.surface2.withValues(alpha: 0.95),
                  borderRadius: BorderRadius.circular(10),
                  border: Border.all(color: Colors.white.withValues(alpha: 0.12)),
                ),
                child: Text(item.label,
                    softWrap: false, style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600)),
              ),
            ),
        ]),
      ),
    );
  }
}
