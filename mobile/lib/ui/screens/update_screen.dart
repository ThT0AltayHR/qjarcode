import 'dart:io';

import 'package:material_ui/material_ui.dart';

import '../../core/app_state.dart';
import '../../core/models.dart';
import '../../core/updater.dart';
import '../theme.dart';
import '../widgets/glass.dart';
import '../widgets/mascot.dart';

/// Premium full-screen update flow: changelog → download (progress, sha256)
/// → system package installer.
class UpdateScreen extends StatefulWidget {
  const UpdateScreen({super.key, required this.info, this.currentVersion = ''});
  final ReleaseInfo info;
  final String currentVersion;
  @override
  State<UpdateScreen> createState() => _UpdateScreenState();
}

class _UpdateScreenState extends State<UpdateScreen> with WidgetsBindingObserver {
  double? _progress;
  int _received = 0;
  String? _error;
  File? _apk;
  bool _needPermission = false;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    super.dispose();
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState s) async {
    // back from the "install unknown apps" settings page
    if (s == AppLifecycleState.resumed && _needPermission && await Updater.canInstall()) {
      setState(() => _needPermission = false);
      if (_apk != null) _install();
    }
  }

  Future<void> _start() async {
    if (!await Updater.canInstall()) {
      setState(() => _needPermission = true);
      await Updater.openInstallSettings();
      return;
    }
    if (_apk != null) return _install();
    setState(() {
      _progress = 0;
      _error = null;
    });
    try {
      final f = await Updater.download(widget.info, onProgress: (p, r, _) {
        if (mounted) {
          setState(() {
            _progress = p;
            _received = r;
          });
        }
      });
      if (!mounted) return;
      setState(() {
        _apk = f;
        _progress = 1;
      });
      await _install();
    } catch (e) {
      if (!mounted) return;
      final tr = context.appRead.lang == 'tr';
      setState(() {
        _progress = null;
        _error = e is StateError
            ? (tr ? 'Dosya doğrulanamadı (sha256 uyuşmuyor). Tekrar dene.' : 'Verification failed (sha256 mismatch). Try again.')
            : e.toString();
      });
    }
  }

  Future<void> _install() async {
    try {
      await Updater.install(_apk!);
    } catch (e) {
      if (mounted) setState(() => _error = e.toString());
    }
  }

  @override
  Widget build(BuildContext context) {
    final app = context.app;
    final tr = app.lang == 'tr';
    final acc = AccentScope.of(context);
    final info = widget.info;
    final p = _progress;
    final log = info.changelog(app.lang);
    return PopScope(
      canPop: !info.mandatory,
      child: Scaffold(
        body: DottedBackground(
          child: SafeArea(
            child: Padding(
              padding: const EdgeInsets.fromLTRB(22, 10, 22, 18),
              child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                Row(children: [
                  PillTag(tr ? 'Yeni sürüm' : 'New version', icon: Icons.auto_awesome_rounded),
                  const Spacer(),
                  if (!info.mandatory)
                    GlassIconButton(icon: Icons.close_rounded, size: 40, onTap: () => Navigator.of(context).maybePop()),
                ]),
                SizedBox(height: 200, child: Image.asset('assets/anim/success_float.webp', fit: BoxFit.contain)),
                GradientText('QJar~Coder ${info.version}', style: displayStyle(34), textAlign: TextAlign.center),
                const SizedBox(height: 6),
                Text(
                  [
                    if (widget.currentVersion.isNotEmpty) '${widget.currentVersion} → ${info.version}',
                    formatBytes(info.size),
                    if (info.mandatory) (tr ? 'Zorunlu güncelleme' : 'Required update'),
                  ].join(' · '),
                  textAlign: TextAlign.center,
                  style: monoStyle(13, color: QC.muted),
                ),
                const SizedBox(height: 18),
                Expanded(
                  child: Glass(
                    radius: 24,
                    padding: const EdgeInsets.all(16),
                    child: SingleChildScrollView(
                      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                        Text(tr ? 'Neler yeni' : "What's new", style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 16)),
                        const SizedBox(height: 10),
                        Text(log.isEmpty ? (tr ? 'Performans ve kararlılık iyileştirmeleri.' : 'Performance and stability improvements.') : log,
                            style: const TextStyle(color: QC.text, height: 1.5, fontSize: 14.5)),
                      ]),
                    ),
                  ),
                ),
                const SizedBox(height: 16),
                if (p != null) ...[
                  Row(children: [
                    PixelMascot(state: p >= 1 ? MascotState.success : MascotState.carry, size: 44),
                    const SizedBox(width: 10),
                    Expanded(
                      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                        Text(
                          p >= 1
                              ? (tr ? 'Doğrulandı ✓ Yükleyici açılıyor…' : 'Verified ✓ Opening installer…')
                              : '${tr ? 'İndiriliyor' : 'Downloading'} ${p < 0 ? formatBytes(_received) : '${(p * 100).round()}%'}',
                          style: const TextStyle(fontWeight: FontWeight.w600),
                        ),
                        const SizedBox(height: 8),
                        ClipRRect(
                          borderRadius: BorderRadius.circular(5),
                          child: LinearProgressIndicator(
                            value: p < 0 ? null : p,
                            minHeight: 7,
                            color: acc.a,
                            backgroundColor: Colors.white.withValues(alpha: 0.08),
                          ),
                        ),
                      ]),
                    ),
                  ]),
                  const SizedBox(height: 14),
                ],
                if (_needPermission)
                  Padding(
                    padding: const EdgeInsets.only(bottom: 10),
                    child: Text(
                      tr ? 'Ayarlar’da “Bu kaynaktan izin ver” seçeneğini aç, sonra geri dön.' : 'Enable “Allow from this source” in Settings, then come back.',
                      textAlign: TextAlign.center,
                      style: const TextStyle(color: QC.orange2),
                    ),
                  ),
                if (_error != null)
                  Padding(
                    padding: const EdgeInsets.only(bottom: 10),
                    child: Text(_error!, textAlign: TextAlign.center, style: const TextStyle(color: QC.orange2)),
                  ),
                GradientButton(
                  key: const Key('update_now'),
                  label: _apk != null ? (tr ? 'Yükle' : 'Install') : (tr ? 'Şimdi güncelle' : 'Update now'),
                  icon: Icons.system_update_rounded,
                  loading: p != null && p < 1,
                  onPressed: _start,
                ),
                if (!info.mandatory)
                  TextButton(
                    onPressed: () => Navigator.of(context).maybePop(),
                    child: Text(tr ? 'Daha sonra' : 'Later', style: const TextStyle(color: QC.muted)),
                  ),
              ]),
            ),
          ),
        ),
      ),
    );
  }
}
