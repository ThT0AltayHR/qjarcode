import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mobile_scanner/mobile_scanner.dart';

import '../../core/api.dart';
import '../../core/app_state.dart';
import '../theme.dart';
import '../widgets/glass.dart';

/// Extracts the login code from `qjarcode://login?c=<code>`.
String? parseQrLogin(String raw) {
  final s = raw.trim();
  final u = Uri.tryParse(s);
  if (u != null && u.scheme == 'qjarcode' && (u.host == 'login' || u.path.contains('login'))) {
    final c = u.queryParameters['c'];
    if (c != null && c.isNotEmpty) return c;
  }
  final m = RegExp(r'qjarcode://login\?c=([\w-]+)').firstMatch(s);
  return m?.group(1);
}

class QrScanScreen extends StatefulWidget {
  const QrScanScreen({super.key});
  @override
  State<QrScanScreen> createState() => _QrScanScreenState();
}

class _QrScanScreenState extends State<QrScanScreen> {
  final MobileScannerController _ctrl = MobileScannerController(formats: const [BarcodeFormat.qrCode]);
  bool _handling = false;
  bool _done = false;

  @override
  void dispose() {
    _ctrl.dispose();
    super.dispose();
  }

  Future<void> _onDetect(BarcodeCapture cap) async {
    if (_handling || _done) return;
    final raw = cap.barcodes.map((b) => b.rawValue ?? '').firstWhere((v) => v.isNotEmpty, orElse: () => '');
    if (raw.isEmpty) return;
    _handling = true;
    final code = parseQrLogin(raw);
    if (code == null) {
      toast(context, context.t('qr_invalid'), error: true);
      await Future.delayed(const Duration(seconds: 2));
      _handling = false;
      return;
    }
    HapticFeedback.mediumImpact();
    await _ctrl.stop();
    if (!mounted) return;
    final ok = await showDialog<bool>(
      context: context,
      builder: (c) => AlertDialog(
        title: Text(c.t('qr_title')),
        content: Text(c.t('qr_confirm')),
        actions: [
          TextButton(onPressed: () => Navigator.of(c).pop(false), child: Text(c.t('cancel'))),
          FilledButton(onPressed: () => Navigator.of(c).pop(true), child: Text(c.t('approve'))),
        ],
      ),
    );
    if (ok == true && mounted) {
      try {
        await context.appRead.api.qrApprove(code);
        if (!mounted) return;
        setState(() => _done = true);
        toast(context, context.t('qr_ok'));
        await Future.delayed(const Duration(milliseconds: 1400));
        if (mounted) Navigator.of(context).maybePop();
        return;
      } on ApiException catch (e) {
        if (mounted) toast(context, e.message, error: true);
      }
    }
    _handling = false;
    if (mounted) await _ctrl.start();
  }

  @override
  Widget build(BuildContext context) {
    final acc = AccentScope.of(context);
    return Scaffold(
      backgroundColor: Colors.black,
      body: Stack(fit: StackFit.expand, children: [
        MobileScanner(
          controller: _ctrl,
          onDetect: _onDetect,
          errorBuilder: (c, e) => Center(
            child: Padding(
              padding: const EdgeInsets.all(32),
              child: Text(c.t('camera_denied'), textAlign: TextAlign.center, style: const TextStyle(color: QC.muted)),
            ),
          ),
        ),
        // dimmed overlay with a glowing cut-out frame
        IgnorePointer(
          child: CustomPaint(painter: _FramePainter(acc.a, _done)),
        ),
        SafeArea(
          child: Column(children: [
            Padding(
              padding: const EdgeInsets.fromLTRB(12, 8, 12, 0),
              child: Row(children: [
                GlassIconButton(icon: Icons.close_rounded, size: 42, onTap: () => Navigator.of(context).maybePop()),
                const Spacer(),
                GlassIconButton(icon: Icons.flash_on_rounded, size: 42, onTap: () => _ctrl.toggleTorch()),
              ]),
            ),
            const Spacer(),
            Padding(
              padding: const EdgeInsets.fromLTRB(20, 0, 20, 30),
              child: Glass(
                radius: 24,
                strong: true,
                child: Column(mainAxisSize: MainAxisSize.min, children: [
                  Text(context.t('qr_title'), style: displayStyle(20)),
                  const SizedBox(height: 6),
                  Text(context.t('qr_sub'), textAlign: TextAlign.center, style: const TextStyle(color: QC.muted)),
                ]),
              ),
            ),
          ]),
        ),
      ]),
    );
  }
}

class _FramePainter extends CustomPainter {
  _FramePainter(this.color, this.done);
  final Color color;
  final bool done;
  @override
  void paint(Canvas canvas, Size size) {
    final side = size.width * 0.68;
    final r = Rect.fromCenter(center: Offset(size.width / 2, size.height * 0.42), width: side, height: side);
    final rr = RRect.fromRectAndRadius(r, const Radius.circular(28));
    final path = Path()
      ..fillType = PathFillType.evenOdd
      ..addRect(Offset.zero & size)
      ..addRRect(rr);
    canvas.drawPath(path, Paint()..color = Colors.black.withValues(alpha: 0.55));
    final c = done ? QC.success : color;
    canvas.drawRRect(
        rr,
        Paint()
          ..style = PaintingStyle.stroke
          ..strokeWidth = 3
          ..color = c
          ..maskFilter = const MaskFilter.blur(BlurStyle.solid, 4));
  }

  @override
  bool shouldRepaint(_FramePainter o) => o.done != done || o.color != color;
}
