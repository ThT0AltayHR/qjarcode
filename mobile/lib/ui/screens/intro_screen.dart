import 'package:material_ui/material_ui.dart';

import '../../core/app_state.dart';
import '../theme.dart';
import '../widgets/glass.dart';
import '../widgets/mascot.dart';
import 'auth_screen.dart';
import 'update_screen.dart';
import '../../core/updater.dart';

class IntroScreen extends StatefulWidget {
  const IntroScreen({super.key});
  @override
  State<IntroScreen> createState() => _IntroScreenState();
}

class _IntroScreenState extends State<IntroScreen> with TickerProviderStateMixin {
  late final AnimationController _in = AnimationController(vsync: this, duration: const Duration(milliseconds: 2600))
    ..forward();

  @override
  void initState() {
    super.initState();
    // Update check on every launch, also while signed out.
    WidgetsBinding.instance.addPostFrameCallback((_) async {
      final app = context.appRead;
      if (!app.liveEnabled) return;
      try {
        final v = await Updater.current();
        final r = await Updater.check(app.api, version: v);
        if (r != null && r.updateAvailable && mounted) {
          Navigator.of(context).push(MaterialPageRoute(fullscreenDialog: true, builder: (_) => UpdateScreen(info: r, currentVersion: v.name)));
        }
      } catch (_) {}
    });
  }

  @override
  void dispose() {
    _in.dispose();
    super.dispose();
  }

  Animation<double> _seg(double a, double b) =>
      CurvedAnimation(parent: _in, curve: Interval(a, b, curve: Curves.easeOutCubic));

  void _open(AuthMode mode, {bool qr = false}) {
    final app = context.appRead;
    app.markIntroSeen();
    if (qr) pendingQrScan = true;
    Navigator.of(context).push(PageRouteBuilder(
      transitionDuration: const Duration(milliseconds: 500),
      pageBuilder: (_, a, _) => FadeTransition(opacity: a, child: AuthScreen(mode: mode)),
    ));
  }

  @override
  Widget build(BuildContext context) {
    final app = context.app;
    final size = MediaQuery.of(context).size;
    final flow = ['Plan', 'Code', 'Run', 'Tests', 'Success'];
    return Scaffold(
      body: Stack(fit: StackFit.expand, children: [
        const ColoredBox(color: QC.bg),
        // hero art with slow zoom-in
        AnimatedBuilder(
          animation: _in,
          // Lift the art so the mascot's pedestal sits above the subtitle and buttons.
          builder: (_, child) => Transform.translate(
            offset: Offset(0, -size.height * 0.07),
            child: Transform.scale(scale: 1.12 - 0.12 * Curves.easeOut.transform(_in.value), child: child),
          ),
          child: Image.asset('assets/images/intro_hero.webp', fit: BoxFit.cover, alignment: const Alignment(0, 0.2)),
        ),
        // readability gradient
        DecoratedBox(
          decoration: BoxDecoration(
            gradient: LinearGradient(
              begin: Alignment.topCenter,
              end: Alignment.bottomCenter,
              stops: const [0, 0.30, 0.56, 0.72, 1],
              colors: [
                QC.bg.withValues(alpha: 0.85),
                QC.bg.withValues(alpha: 0.05),
                QC.bg.withValues(alpha: 0.0),
                QC.bg.withValues(alpha: 0.85),
                QC.bg,
              ],
            ),
          ),
        ),
        SafeArea(
          child: Padding(
            padding: const EdgeInsets.symmetric(horizontal: 24),
            child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
              const SizedBox(height: 8),
              Row(children: [
                FadeTransition(
                  opacity: _seg(0, 0.3),
                  child: Container(
                    padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
                    decoration: BoxDecoration(
                      borderRadius: BorderRadius.circular(12),
                      border: Border.all(color: QC.orange.withValues(alpha: 0.6), width: 1.5),
                    ),
                    child: Text('QJC', style: displayStyle(16, color: QC.orange, ls: 1)),
                  ),
                ),
                const Spacer(),
                _LangToggle(lang: app.lang, onChanged: app.setLang),
              ]),
              SizedBox(height: size.height * 0.025),
              FadeTransition(
                opacity: _seg(0.1, 0.45),
                child: SlideTransition(
                  position: Tween(begin: const Offset(0, 0.3), end: Offset.zero).animate(_seg(0.1, 0.45)),
                  child: GradientText('QJar~Coder', style: displayStyle(46, ls: -1.5)),
                ),
              ),
              const SizedBox(height: 10),
              FadeTransition(
                opacity: _seg(0.25, 0.6),
                child: Text(context.t('intro_title'), style: displayStyle(24, w: FontWeight.w600)),
              ),
              const SizedBox(height: 14),
              Wrap(spacing: 6, runSpacing: 6, children: [
                for (int i = 0; i < flow.length; i++)
                  FadeTransition(
                    opacity: _seg(0.35 + i * 0.08, 0.55 + i * 0.08),
                    child: ScaleTransition(
                      scale: Tween(begin: 0.6, end: 1.0).animate(_seg(0.35 + i * 0.08, 0.55 + i * 0.08)),
                      child: PillTag(flow[i], color: i == flow.length - 1 ? QC.success : (i.isEven ? QC.orange : QC.violet)),
                    ),
                  ),
              ]),
              // mascot greeting over the hero art
              Expanded(
                child: FadeTransition(
                opacity: _seg(0.6, 0.9),
                child: Align(
                  alignment: const Alignment(0.45, -0.35),
                  child: SpeechBubble(
                    text: app.lang == 'tr' ? 'Selam! Ben QJC. Hadi bir şey inşa edelim 🛠️' : "Hi! I'm QJC. Let's build something 🛠️",
                  ),
                ),
              ),
              ),
              FadeTransition(opacity: _seg(0.5, 0.9), child: const MascotParade(height: 46)),
              const SizedBox(height: 12),
              FadeTransition(
                opacity: _seg(0.55, 1),
                child: Text(context.t('intro_sub'),
                    textAlign: TextAlign.center, style: const TextStyle(color: QC.muted, height: 1.45, fontSize: 14.5)),
              ),
              const SizedBox(height: 18),
              FadeTransition(
                opacity: _seg(0.65, 1),
                child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                  GradientButton(
                    key: const Key('intro_login'),
                    label: context.t('login'),
                    icon: Icons.login_rounded,
                    onPressed: () => _open(AuthMode.login),
                  ),
                  const SizedBox(height: 12),
                  GlassButton(
                    key: const Key('intro_signup'),
                    label: context.t('signup'),
                    icon: Icons.person_add_alt_1_rounded,
                    onPressed: () => _open(AuthMode.signup),
                  ),
                  TextButton.icon(
                    onPressed: () => _open(AuthMode.login, qr: true),
                    icon: const Icon(Icons.qr_code_scanner_rounded, size: 18, color: QC.muted),
                    label: Text(context.t('scan_qr'), style: const TextStyle(color: QC.muted)),
                  ),
                ]),
              ),
              const SizedBox(height: 6),
            ]),
          ),
        ),
      ]),
    );
  }
}

/// Set from intro → after sign-in the home shell opens the QR scanner.
bool pendingQrScan = false;

class _LangToggle extends StatelessWidget {
  const _LangToggle({required this.lang, required this.onChanged});
  final String lang;
  final ValueChanged<String> onChanged;
  @override
  Widget build(BuildContext context) {
    final acc = AccentScope.of(context);
    return Glass(
      radius: 14,
      padding: const EdgeInsets.all(3),
      child: Row(mainAxisSize: MainAxisSize.min, children: [
        for (final l in ['tr', 'en'])
          GestureDetector(
            onTap: () => onChanged(l),
            child: AnimatedContainer(
              duration: const Duration(milliseconds: 220),
              padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
              decoration: BoxDecoration(
                gradient: lang == l ? acc.gradient : null,
                borderRadius: BorderRadius.circular(11),
              ),
              child: Text(l.toUpperCase(),
                  style: TextStyle(
                      fontWeight: FontWeight.w700, fontSize: 12, color: lang == l ? const Color(0xFF1A0A00) : QC.muted)),
            ),
          ),
      ]),
    );
  }
}
