import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api.dart';
import '../../core/app_state.dart';
import '../theme.dart';
import '../widgets/glass.dart';

/// Formats Terminal Account IDs as QJC-XXXX-XXXX (Crockford base32).
String normalizeTerminalId(String raw) {
  var s = raw.toUpperCase().replaceAll(RegExp(r'[^0-9A-Z]'), '');
  if (s.startsWith('QJC')) s = s.substring(3);
  s = s.replaceAll('O', '0').replaceAll('I', '1').replaceAll('L', '1');
  if (s.length > 8) s = s.substring(0, 8);
  if (s.isEmpty) return '';
  return s.length <= 4 ? 'QJC-$s' : 'QJC-${s.substring(0, 4)}-${s.substring(4)}';
}

bool isValidTerminalId(String s) => RegExp(r'^QJC-[0-9A-HJKMNP-TV-Z]{4}-[0-9A-HJKMNP-TV-Z]{4}$').hasMatch(s);

class PairScreen extends StatefulWidget {
  const PairScreen({super.key});
  @override
  State<PairScreen> createState() => _PairScreenState();
}

class _PairScreenState extends State<PairScreen> {
  final _id = TextEditingController();
  final _pin = TextEditingController();
  bool _busy = false;
  bool _ok = false;
  String? _error;

  @override
  void dispose() {
    _id.dispose();
    _pin.dispose();
    super.dispose();
  }

  Future<void> _paste() async {
    final d = await Clipboard.getData('text/plain');
    final t = d?.text ?? '';
    // Accept "QJC-XXXX-XXXX 123456" pasted together.
    final pin = RegExp(r'\b(\d{6})\b').firstMatch(t.replaceAll(RegExp(r'QJC-[\w-]+', caseSensitive: false), ''));
    setState(() {
      _id.text = normalizeTerminalId(RegExp(r'QJC[-\s]?\w{4}[-\s]?\w{4}', caseSensitive: false).firstMatch(t)?.group(0) ?? t);
      if (pin != null) _pin.text = pin.group(1)!;
    });
  }

  Future<void> _pair() async {
    final id = normalizeTerminalId(_id.text);
    final pin = _pin.text.trim();
    final app = context.appRead;
    if (!isValidTerminalId(id)) {
      setState(() => _error = app.lang == 'tr' ? 'Kimlik QJC-XXXX-XXXX biçiminde olmalı.' : 'ID must look like QJC-XXXX-XXXX.');
      return;
    }
    if (!RegExp(r'^\d{6}$').hasMatch(pin)) {
      setState(() => _error = app.lang == 'tr' ? 'PIN 6 haneli olmalı.' : 'PIN must be 6 digits.');
      return;
    }
    setState(() {
      _busy = true;
      _error = null;
      _id.text = id;
    });
    try {
      await app.api.pairConfirm(id, pin);
      await app.refreshDevices();
      if (!mounted) return;
      HapticFeedback.heavyImpact();
      setState(() {
        _busy = false;
        _ok = true;
      });
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() {
        _busy = false;
        _error = e.message;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    return GlassPage(
      title: context.t('pair_terminal'),
      child: ListView(padding: const EdgeInsets.fromLTRB(20, 6, 20, 40), children: [
        SizedBox(
          height: 220,
          child: Image.asset(_ok ? 'assets/anim/success_float.webp' : 'assets/anim/pair_float.webp', fit: BoxFit.contain),
        ),
        Text(_ok ? context.t('paired_ok') : context.t('pair_sub'),
            textAlign: TextAlign.center, style: TextStyle(color: _ok ? QC.success : QC.muted, height: 1.45, fontSize: 14.5)),
        const SizedBox(height: 20),
        if (!_ok) ...[
          GlassField(
            fieldKey: const Key('pair_id'),
            controller: _id,
            hint: 'QJC-XXXX-XXXX',
            icon: Icons.terminal_rounded,
            mono: true,
            textCapitalization: TextCapitalization.characters,
            suffix: TextButton(onPressed: _paste, child: Text(context.t('paste'))),
          ),
          const SizedBox(height: 12),
          GlassField(
            fieldKey: const Key('pair_pin'),
            controller: _pin,
            hint: context.t('pin'),
            icon: Icons.pin_rounded,
            keyboard: TextInputType.number,
            mono: true,
          ),
          if (_error != null) ...[
            const SizedBox(height: 12),
            Text(_error!, style: const TextStyle(color: QC.orange2)),
          ],
          const SizedBox(height: 20),
          GradientButton(key: const Key('pair_submit'), label: context.t('pair'), icon: Icons.link_rounded, loading: _busy, onPressed: _pair),
          const SizedBox(height: 18),
          Glass(
            radius: 18,
            child: Row(children: [
              const Icon(Icons.lightbulb_outline_rounded, color: QC.orange2, size: 20),
              const SizedBox(width: 10),
              Expanded(
                child: Text(
                  context.app.lang == 'tr' ? 'Terminalde: qjc → /mobile' : 'In the terminal: qjc → /mobile',
                  style: monoStyle(13, color: QC.muted),
                ),
              ),
            ]),
          ),
        ] else
          GradientButton(label: 'OK', icon: Icons.check_rounded, onPressed: () => Navigator.of(context).pop()),
      ]),
    );
  }
}
