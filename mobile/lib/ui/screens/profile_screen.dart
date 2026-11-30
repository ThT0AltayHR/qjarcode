import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/app_state.dart';
import '../theme.dart';
import '../widgets/glass.dart';
import '../widgets/mascot.dart';
import 'pair_screen.dart';
import 'qr_scan_screen.dart';
import 'settings_screens.dart';

class ProfileScreen extends StatelessWidget {
  const ProfileScreen({super.key});

  void _push(BuildContext context, Widget w) => Navigator.of(context).push(MaterialPageRoute(builder: (_) => w));

  @override
  Widget build(BuildContext context) {
    final app = context.app;
    final u = app.user;
    final acc = AccentScope.of(context);
    final tid = u?.terminalId ?? '';
    final cats = <(IconData, String, Color, Widget)>[
      (Icons.manage_accounts_rounded, context.t('account'), acc.a, const AccountScreen()),
      (Icons.devices_rounded, context.t('devices'), QC.blue, const DevicesScreen()),
      (Icons.palette_rounded, context.t('appearance'), QC.violet, const AppearanceScreen()),
      (Icons.notifications_rounded, context.t('notifications'), QC.pink, const NotificationSettingsScreen()),
      (Icons.psychology_rounded, context.t('memory_prompts'), QC.orange2, const MemoryPromptsScreen()),
      (Icons.translate_rounded, context.t('language'), QC.success, const LanguageScreen()),
      (Icons.info_outline_rounded, context.t('about'), QC.muted, const AboutScreen()),
    ];
    return SafeArea(
      bottom: false,
      child: ListView(
        padding: const EdgeInsets.fromLTRB(18, 12, 18, 130),
        physics: const BouncingScrollPhysics(),
        children: [
          GradientText(context.t('profile'), style: displayStyle(28)),
          const SizedBox(height: 16),
          Glass(
            radius: 28,
            strong: true,
            padding: const EdgeInsets.all(16),
            child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
              Row(children: [
                Container(
                  width: 74,
                  height: 74,
                  decoration: BoxDecoration(
                    shape: BoxShape.circle,
                    gradient: RadialGradient(colors: [acc.a.withValues(alpha: 0.35), Colors.transparent]),
                    border: Border.all(color: acc.a.withValues(alpha: 0.5), width: 1.5),
                  ),
                  child: const Center(child: PixelMascot(state: MascotState.happy, size: 62)),
                ),
                const SizedBox(width: 14),
                Expanded(
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Text(u?.name ?? '', style: displayStyle(22), maxLines: 1, overflow: TextOverflow.ellipsis),
                    const SizedBox(height: 3),
                    Text(u?.email ?? '', style: const TextStyle(color: QC.muted), maxLines: 1, overflow: TextOverflow.ellipsis),
                    const SizedBox(height: 6),
                    Row(children: [
                      PillTag(u?.totpEnabled == true ? '2FA ✓' : '2FA ✗',
                          color: u?.totpEnabled == true ? QC.success : QC.muted, icon: Icons.shield_rounded),
                    ]),
                  ]),
                ),
              ]),
              const SizedBox(height: 14),
              Container(
                padding: const EdgeInsets.fromLTRB(14, 10, 6, 10),
                decoration: BoxDecoration(
                  color: Colors.black.withValues(alpha: 0.3),
                  borderRadius: BorderRadius.circular(16),
                  border: Border.all(color: Colors.white.withValues(alpha: 0.06)),
                ),
                child: Row(children: [
                  Expanded(
                    child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                      Text(context.t('terminal_id'), style: const TextStyle(color: QC.muted, fontSize: 12)),
                      const SizedBox(height: 3),
                      Text(tid.isEmpty ? 'QJC-····-····' : tid, style: monoStyle(17, color: acc.b, w: FontWeight.w700)),
                    ]),
                  ),
                  IconButton(
                    tooltip: context.t('copy_id'),
                    icon: const Icon(Icons.copy_rounded, color: QC.muted, size: 20),
                    onPressed: tid.isEmpty
                        ? null
                        : () {
                            Clipboard.setData(ClipboardData(text: tid));
                            toast(context, context.t('copied'));
                          },
                  ),
                ]),
              ),
            ]),
          ),
          SectionLabel(context.t('quick_actions')),
          Row(children: [
            Expanded(
              child: _QuickAction(
                icon: Icons.link_rounded,
                label: context.t('pair_terminal'),
                color: acc.a,
                onTap: () => _push(context, const PairScreen()),
              ),
            ),
            const SizedBox(width: 10),
            Expanded(
              child: _QuickAction(
                icon: Icons.qr_code_scanner_rounded,
                label: context.t('qr_title'),
                color: QC.violet,
                onTap: () => _push(context, const QrScanScreen()),
              ),
            ),
          ]),
          SectionLabel(context.t('settings')),
          Glass(
            radius: 24,
            padding: const EdgeInsets.symmetric(vertical: 6),
            child: Column(children: [
              for (int i = 0; i < cats.length; i++) ...[
                if (i > 0) Divider(height: 1, indent: 60, color: Colors.white.withValues(alpha: 0.06)),
                ListTile(
                  leading: Container(
                    width: 36,
                    height: 36,
                    decoration: BoxDecoration(
                      color: cats[i].$3.withValues(alpha: 0.15),
                      borderRadius: BorderRadius.circular(11),
                    ),
                    child: Icon(cats[i].$1, color: cats[i].$3, size: 20),
                  ),
                  title: Text(cats[i].$2, style: const TextStyle(fontWeight: FontWeight.w600)),
                  trailing: const Icon(Icons.chevron_right_rounded, color: QC.dim),
                  onTap: () => _push(context, cats[i].$4),
                ),
              ],
            ]),
          ),
          const SizedBox(height: 16),
          GlassButton(
            label: context.t('logout'),
            icon: Icons.logout_rounded,
            color: QC.red,
            onPressed: () => context.appRead.signOut(),
          ),
          const SizedBox(height: 16),
          Center(child: Text('QJar~Coder · v1.0.0', style: monoStyle(11.5, color: QC.dim))),
        ],
      ),
    );
  }
}

class _QuickAction extends StatelessWidget {
  const _QuickAction({required this.icon, required this.label, required this.color, required this.onTap});
  final IconData icon;
  final String label;
  final Color color;
  final VoidCallback onTap;
  @override
  Widget build(BuildContext context) => Glass(
        radius: 22,
        onTap: onTap,
        padding: const EdgeInsets.all(14),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Container(
            width: 40,
            height: 40,
            decoration: BoxDecoration(
              borderRadius: BorderRadius.circular(13),
              gradient: LinearGradient(colors: [color.withValues(alpha: 0.4), color.withValues(alpha: 0.12)]),
            ),
            child: Icon(icon, color: Colors.white, size: 22),
          ),
          const SizedBox(height: 10),
          Text(label, maxLines: 2, style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 13.5)),
        ]),
      );
}
