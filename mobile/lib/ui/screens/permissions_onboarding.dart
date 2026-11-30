import 'package:material_ui/material_ui.dart';

import '../../core/app_state.dart';
import '../../core/notifications.dart';
import '../../core/updater.dart';
import '../theme.dart';
import '../widgets/glass.dart';
import '../widgets/mascot.dart';

/// First-launch onboarding: notifications (Android 13+) and "install unknown
/// apps" (needed for in-app auto-updates, Android 8+).
class PermissionsOnboarding extends StatefulWidget {
  const PermissionsOnboarding({super.key});
  @override
  State<PermissionsOnboarding> createState() => _PermissionsOnboardingState();
}

class _PermissionsOnboardingState extends State<PermissionsOnboarding> with WidgetsBindingObserver {
  bool _notif = false;
  bool _install = false;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    _refresh();
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    super.dispose();
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.resumed) _refresh();
  }

  Future<void> _refresh() async {
    if (!context.appRead.liveEnabled) return; // tests: no platform channels
    final n = await Notifier.enabled();
    final i = await Updater.canInstall();
    if (mounted) {
      setState(() {
        _notif = n;
        _install = i;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    final tr = context.app.lang == 'tr';
    return Scaffold(
      body: DottedBackground(
        child: SafeArea(
          child: Padding(
            padding: const EdgeInsets.fromLTRB(22, 16, 22, 18),
            child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
              const SizedBox(height: 10),
              Center(child: SizedBox(height: 190, child: Image.asset('assets/anim/bell_float.webp', fit: BoxFit.contain))),
              GradientText(tr ? 'Birkaç izin, sonra hazırız' : 'A couple of permissions', style: displayStyle(30), textAlign: TextAlign.center),
              const SizedBox(height: 8),
              Text(
                tr
                    ? 'Ajanların işi bitince haber verelim ve yeni sürümler çıktığında uygulamayı kendisi güncellesin.'
                    : 'Get pinged when your agents finish, and let the app update itself when a new version ships.',
                textAlign: TextAlign.center,
                style: const TextStyle(color: QC.muted, height: 1.45),
              ),
              const SizedBox(height: 22),
              _PermTile(
                key: const Key('perm_notif'),
                icon: Icons.notifications_active_rounded,
                color: QC.orange,
                title: tr ? 'Bildirimler' : 'Notifications',
                sub: tr ? 'Görev bitti, izin isteği, kişisel hatırlatmalar' : 'Task done, permission requests, reminders',
                granted: _notif,
                onTap: () async {
                  await Notifier.requestPermission();
                  _refresh();
                },
              ),
              const SizedBox(height: 12),
              _PermTile(
                key: const Key('perm_install'),
                icon: Icons.system_update_rounded,
                color: QC.violet,
                title: tr ? 'Bilinmeyen uygulamaları yükle' : 'Install unknown apps',
                sub: tr ? 'Otomatik güncellemeler için (Ayarlar açılır)' : 'For automatic updates (opens Settings)',
                granted: _install,
                onTap: () async {
                  await Updater.openInstallSettings();
                },
              ),
              const Spacer(),
              const Center(child: PixelMascot(state: MascotState.happy, size: 54)),
              const SizedBox(height: 10),
              GradientButton(
                key: const Key('perm_continue'),
                label: tr ? 'Devam et' : 'Continue',
                icon: Icons.arrow_forward_rounded,
                onPressed: () async {
                  await context.appRead.store.write('perm_onboarded', '1');
                  if (context.mounted) Navigator.of(context).pop();
                },
              ),
            ]),
          ),
        ),
      ),
    );
  }
}

class _PermTile extends StatelessWidget {
  const _PermTile({super.key, required this.icon, required this.color, required this.title, required this.sub, required this.granted, required this.onTap});
  final IconData icon;
  final Color color;
  final String title;
  final String sub;
  final bool granted;
  final VoidCallback onTap;
  @override
  Widget build(BuildContext context) => Glass(
        radius: 22,
        onTap: granted ? null : onTap,
        borderColor: granted ? QC.success.withValues(alpha: 0.4) : null,
        child: Row(children: [
          Container(
            width: 44,
            height: 44,
            decoration: BoxDecoration(borderRadius: BorderRadius.circular(14), color: color.withValues(alpha: 0.18)),
            child: Icon(icon, color: color),
          ),
          const SizedBox(width: 12),
          Expanded(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(title, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 15)),
              const SizedBox(height: 2),
              Text(sub, style: const TextStyle(color: QC.muted, fontSize: 12.5)),
            ]),
          ),
          Icon(granted ? Icons.check_circle_rounded : Icons.chevron_right_rounded, color: granted ? QC.success : QC.muted),
        ]),
      );
}
