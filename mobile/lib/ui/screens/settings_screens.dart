import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api.dart';
import '../../core/app_state.dart';
import '../../core/models.dart';
import '../../core/notifications.dart';
import '../../core/updater.dart';
import '../theme.dart';
import '../widgets/glass.dart';
import '../widgets/mascot.dart';
import 'update_screen.dart';

Widget _tile(BuildContext c, IconData icon, String title, {String? sub, Widget? trailing, VoidCallback? onTap, Color? color}) {
  final col = color ?? AccentScope.of(c).a;
  return ListTile(
    onTap: onTap,
    leading: Container(
      width: 36,
      height: 36,
      decoration: BoxDecoration(color: col.withValues(alpha: 0.15), borderRadius: BorderRadius.circular(11)),
      child: Icon(icon, color: col, size: 20),
    ),
    title: Text(title, style: TextStyle(fontWeight: FontWeight.w600, color: color == QC.red ? QC.red : QC.text)),
    subtitle: sub == null ? null : Text(sub, style: const TextStyle(color: QC.muted, fontSize: 12.5)),
    trailing: trailing ?? (onTap != null ? const Icon(Icons.chevron_right_rounded, color: QC.dim) : null),
  );
}

Widget _group(List<Widget> children) => Glass(
      radius: 24,
      padding: const EdgeInsets.symmetric(vertical: 6),
      child: Column(children: [
        for (int i = 0; i < children.length; i++) ...[
          if (i > 0) Divider(height: 1, indent: 60, color: Colors.white.withValues(alpha: 0.06)),
          children[i],
        ],
      ]),
    );

// ---------------------------------------------------------------- Account
class AccountScreen extends StatelessWidget {
  const AccountScreen({super.key});

  Future<void> _editName(BuildContext context) async {
    final app = context.appRead;
    final c = TextEditingController(text: app.user?.name ?? '');
    final ok = await showGlassSheet<bool>(
        context,
        (s) => Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.stretch, children: [
              Text(s.t('name'), style: displayStyle(22)),
              const SizedBox(height: 4),
              Text(s.t('name_hint'), style: const TextStyle(color: QC.muted)),
              const SizedBox(height: 14),
              GlassField(controller: c, hint: s.t('name'), autofocus: true, textCapitalization: TextCapitalization.words),
              const SizedBox(height: 16),
              GradientButton(label: s.t('save'), onPressed: () => Navigator.of(s).pop(true)),
            ]));
    if (ok != true || c.text.trim().isEmpty || !context.mounted) return;
    try {
      await app.updateName(c.text.trim());
      if (context.mounted) toast(context, context.t('saved'));
    } on ApiException catch (e) {
      if (context.mounted) toast(context, e.message, error: true);
    }
  }

  Future<void> _changePassword(BuildContext context) async {
    final app = context.appRead;
    final old = TextEditingController(), nw = TextEditingController();
    String? err;
    await showGlassSheet(context, (s) => StatefulBuilder(
          builder: (s, setS) => Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            Text(s.t('change_password'), style: displayStyle(22)),
            const SizedBox(height: 14),
            GlassField(controller: old, hint: s.t('current_password'), obscure: true, icon: Icons.lock_outline_rounded),
            const SizedBox(height: 10),
            GlassField(controller: nw, hint: s.t('new_password'), obscure: true, icon: Icons.lock_reset_rounded),
            if (err != null) Padding(padding: const EdgeInsets.only(top: 10), child: Text(err!, style: const TextStyle(color: QC.orange2))),
            const SizedBox(height: 16),
            GradientButton(
              label: s.t('save'),
              onPressed: () async {
                if (nw.text.length < 8) {
                  setS(() => err = app.lang == 'tr' ? 'En az 8 karakter.' : 'At least 8 characters.');
                  return;
                }
                try {
                  await app.api.passwordChange(old.text, nw.text);
                  if (s.mounted) Navigator.of(s).pop();
                  if (context.mounted) toast(context, context.t('saved'));
                } on ApiException catch (e) {
                  setS(() => err = e.message);
                }
              },
            ),
          ]),
        ));
  }

  Future<void> _resetPassword(BuildContext context) async {
    final app = context.appRead;
    try {
      final r = await app.api.resetRequest(app.user?.email ?? '');
      if (!context.mounted) return;
      final code = r['code'] ?? r['dev_code'];
      toast(context, code != null ? '${context.t('reset_code')}: $code' : context.t('reset_sent'));
    } on ApiException catch (e) {
      if (context.mounted) toast(context, e.message, error: true);
    }
  }

  Future<void> _twoFa(BuildContext context) async {
    final app = context.appRead;
    final on = app.user?.totpEnabled == true;
    String secret = '', uri = '';
    if (!on) {
      try {
        (secret, uri) = await app.api.totpSetup();
      } on ApiException catch (e) {
        if (context.mounted) toast(context, e.message, error: true);
        return;
      }
    }
    if (!context.mounted) return;
    final code = TextEditingController();
    String? err;
    await showGlassSheet(context, (s) => StatefulBuilder(
          builder: (s, setS) => SingleChildScrollView(
            child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.stretch, children: [
              Text(s.t('twofa'), style: displayStyle(22)),
              const SizedBox(height: 8),
              if (!on) ...[
                Text(s.t('twofa_setup'), style: const TextStyle(color: QC.muted)),
                const SizedBox(height: 12),
                Glass(
                  radius: 16,
                  onTap: () {
                    Clipboard.setData(ClipboardData(text: secret));
                    toast(context, context.t('copied'));
                  },
                  child: Row(children: [
                    Expanded(child: SelectableText(secret, style: monoStyle(15, color: AccentScope.of(s).b, w: FontWeight.w700))),
                    const Icon(Icons.copy_rounded, size: 18, color: QC.muted),
                  ]),
                ),
                if (uri.isNotEmpty)
                  TextButton.icon(
                    onPressed: () => Clipboard.setData(ClipboardData(text: uri)),
                    icon: const Icon(Icons.link_rounded, size: 16),
                    label: const Text('otpauth:// URI'),
                  ),
              ],
              const SizedBox(height: 10),
              GlassField(controller: code, hint: s.t('totp'), keyboard: TextInputType.number, mono: true, icon: Icons.shield_outlined),
              if (err != null) Padding(padding: const EdgeInsets.only(top: 10), child: Text(err!, style: const TextStyle(color: QC.orange2))),
              const SizedBox(height: 16),
              GradientButton(
                label: on ? s.t('disable') : s.t('enable'),
                onPressed: () async {
                  try {
                    if (on) {
                      await app.api.totpDisable(code.text.trim());
                    } else {
                      await app.api.totpEnable(code.text.trim());
                    }
                    app.setTotp(!on);
                    if (s.mounted) Navigator.of(s).pop();
                  } on ApiException catch (e) {
                    setS(() => err = e.message);
                  }
                },
              ),
            ]),
          ),
        ));
  }

  Future<void> _deleteAccount(BuildContext context) async {
    final app = context.appRead;
    final c = TextEditingController();
    final ok = await showGlassSheet<bool>(
        context,
        (s) => Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.stretch, children: [
              const Center(child: PixelMascot(state: MascotState.error, size: 80)),
              Text(s.t('delete_account'), style: displayStyle(22, color: QC.red)),
              const SizedBox(height: 8),
              Text(s.t('delete_warn'), style: const TextStyle(color: QC.muted)),
              const SizedBox(height: 14),
              GlassField(controller: c, hint: app.lang == 'tr' ? 'SİL' : 'DELETE', mono: true),
              const SizedBox(height: 16),
              GlassButton(label: s.t('delete_account'), color: QC.red, icon: Icons.delete_forever_rounded, onPressed: () => Navigator.of(s).pop(true)),
            ]));
    final word = c.text.trim().toUpperCase();
    if (ok != true || !(word == 'SİL' || word == 'SIL' || word == 'DELETE') || !context.mounted) return;
    try {
      await app.api.deleteAccount();
      await app.signOut(remote: false);
      if (context.mounted) Navigator.of(context).popUntil((r) => r.isFirst);
    } on ApiException catch (e) {
      if (context.mounted) toast(context, e.message, error: true);
    }
  }

  @override
  Widget build(BuildContext context) {
    final app = context.app;
    final u = app.user;
    return GlassPage(
      title: context.t('account'),
      child: ListView(padding: const EdgeInsets.fromLTRB(16, 10, 16, 40), children: [
        _group([
          _tile(context, Icons.badge_rounded, context.t('name'), sub: u?.name, onTap: () => _editName(context)),
          _tile(context, Icons.alternate_email_rounded, context.t('email'), sub: u?.email, color: QC.blue),
        ]),
        SectionLabel(context.t('password')),
        _group([
          _tile(context, Icons.password_rounded, context.t('change_password'), onTap: () => _changePassword(context), color: QC.violet),
          _tile(context, Icons.lock_reset_rounded, context.t('reset_password'), onTap: () => _resetPassword(context), color: QC.orange2),
          _tile(context, Icons.shield_rounded, context.t('twofa'),
              sub: u?.totpEnabled == true ? context.t('twofa_on') : context.t('twofa_off'), onTap: () => _twoFa(context), color: QC.success),
        ]),
        const SizedBox(height: 24),
        _group([_tile(context, Icons.delete_forever_rounded, context.t('delete_account'), color: QC.red, onTap: () => _deleteAccount(context))]),
      ]),
    );
  }
}

// ---------------------------------------------------------------- Devices
class DevicesScreen extends StatefulWidget {
  const DevicesScreen({super.key});
  @override
  State<DevicesScreen> createState() => _DevicesScreenState();
}

class _DevicesScreenState extends State<DevicesScreen> {
  @override
  void initState() {
    super.initState();
    context.appRead.refreshDevices();
  }

  @override
  Widget build(BuildContext context) {
    final app = context.app;
    final list = app.devices;
    return GlassPage(
      title: context.t('devices'),
      child: RefreshIndicator(
        onRefresh: app.refreshDevices,
        child: list.isEmpty
            ? ListView(children: [
                const SizedBox(height: 60),
                EmptyState(image: 'assets/anim/pair_float.webp', title: context.t('no_devices'), sub: context.t('pair_sub')),
              ])
            : ListView.separated(
                padding: const EdgeInsets.fromLTRB(16, 10, 16, 40),
                itemCount: list.length,
                separatorBuilder: (_, _) => const SizedBox(height: 10),
                itemBuilder: (c, i) {
                  final d = list[i];
                  return Glass(
                    radius: 22,
                    child: Row(children: [
                      Icon(d.isTerminal ? Icons.terminal_rounded : (d.client == 'web' ? Icons.language_rounded : Icons.phone_android_rounded),
                          color: d.online ? QC.success : QC.muted),
                      const SizedBox(width: 12),
                      Expanded(
                        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                          Text(d.name + (d.current ? ' · ${c.t('this_device')}' : ''), style: const TextStyle(fontWeight: FontWeight.w700)),
                          const SizedBox(height: 2),
                          Text(
                            d.online ? c.t('online') : c.t('last_seen', {'t': relTime(d.lastSeen, app.lang)}),
                            style: TextStyle(color: d.online ? QC.success : QC.muted, fontSize: 12.5),
                          ),
                          if (d.cwd.isNotEmpty) Text(d.cwd, style: monoStyle(11.5, color: QC.dim), maxLines: 1, overflow: TextOverflow.ellipsis),
                        ]),
                      ),
                      if (!d.current)
                        IconButton(
                          tooltip: c.t('remove'),
                          icon: const Icon(Icons.link_off_rounded, color: QC.red),
                          onPressed: () async {
                            try {
                              await app.api.deleteDevice(d.id);
                              await app.refreshDevices();
                            } on ApiException catch (e) {
                              if (c.mounted) toast(c, e.message, error: true);
                            }
                          },
                        ),
                    ]),
                  );
                },
              ),
      ),
    );
  }
}

// ---------------------------------------------------------------- Appearance
class AppearanceScreen extends StatelessWidget {
  const AppearanceScreen({super.key});
  @override
  Widget build(BuildContext context) {
    final app = context.app;
    final themes = [('orange', context.t('theme_orange')), ('violet', context.t('theme_violet')), ('amber', context.t('theme_amber'))];
    return GlassPage(
      title: context.t('appearance'),
      child: ListView(padding: const EdgeInsets.fromLTRB(16, 10, 16, 40), children: [
        SectionLabel(context.t('theme')),
        Row(children: [
          for (final t in themes)
            Expanded(
              child: Padding(
                padding: const EdgeInsets.symmetric(horizontal: 4),
                child: Glass(
                  radius: 20,
                  onTap: () => app.setAccent(t.$1),
                  borderColor: app.accent == t.$1 ? Accent.of(t.$1).a : null,
                  padding: const EdgeInsets.all(12),
                  child: Column(children: [
                    Container(
                      height: 54,
                      decoration: BoxDecoration(gradient: Accent.of(t.$1).gradient, borderRadius: BorderRadius.circular(14)),
                      child: app.accent == t.$1 ? const Icon(Icons.check_rounded, color: Color(0xFF1A0A00)) : null,
                    ),
                    const SizedBox(height: 8),
                    Text(t.$2, textAlign: TextAlign.center, style: const TextStyle(fontSize: 12.5, fontWeight: FontWeight.w600)),
                  ]),
                ),
              ),
            ),
        ]),
        const SizedBox(height: 18),
        _group([
          SwitchListTile(value: app.dots, onChanged: app.setDots, title: Text(context.t('dots_bg'))),
          SwitchListTile(value: app.animations, onChanged: app.setAnimations, title: Text(context.t('animations'))),
        ]),
      ]),
    );
  }
}

// ---------------------------------------------------------------- Notifications + updates
class NotificationSettingsScreen extends StatefulWidget {
  const NotificationSettingsScreen({super.key});
  @override
  State<NotificationSettingsScreen> createState() => _NotificationSettingsScreenState();
}

class _NotificationSettingsScreenState extends State<NotificationSettingsScreen> with WidgetsBindingObserver {
  bool _canInstall = true;
  String _version = '';
  bool _checking = false;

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
  void didChangeAppLifecycleState(AppLifecycleState s) {
    if (s == AppLifecycleState.resumed) _refresh();
  }

  Future<void> _refresh() async {
    if (!context.appRead.liveEnabled) return;
    final c = await Updater.canInstall();
    final v = await Updater.current();
    if (mounted) {
      setState(() {
        _canInstall = c;
        _version = '${v.name} (${v.code})';
      });
    }
  }

  Future<void> _check() async {
    setState(() => _checking = true);
    final tr = context.appRead.lang == 'tr';
    final api = context.appRead.api;
    try {
      final v = await Updater.current();
      final r = await Updater.check(api, version: v);
      if (!mounted) return;
      if (r != null && r.updateAvailable) {
        await Navigator.of(context).push(MaterialPageRoute(builder: (_) => UpdateScreen(info: r, currentVersion: v.name)));
      } else {
        toast(context, tr ? 'En güncel sürümü kullanıyorsun.' : "You're on the latest version.");
      }
    } on ApiException catch (e) {
      if (mounted) toast(context, e.message, error: true);
    } finally {
      if (mounted) setState(() => _checking = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final app = context.app;
    final tr = app.lang == 'tr';
    return GlassPage(
      title: context.t('notifications'),
      child: ListView(padding: const EdgeInsets.fromLTRB(16, 10, 16, 40), children: [
        _group([
          SwitchListTile(
            value: app.bgNotifications,
            onChanged: (v) {
              app.setBgNotifications(v);
              Notifier.registerBackground(v);
            },
            title: Text(context.t('notif_bg')),
          ),
          _tile(context, Icons.notifications_active_rounded, context.t('enable_notifs'), onTap: () => Notifier.requestPermission()),
          _tile(context, Icons.send_rounded, context.t('notif_test'),
              color: QC.violet,
              onTap: () => Notifier.show('QJar~Coder', tr ? '${app.user?.firstName ?? ''}, bildirimler çalışıyor! 🎉' : 'Notifications work! 🎉')),
        ]),
        SectionLabel(tr ? 'Güncellemeler' : 'Updates'),
        _group([
          _tile(context, Icons.system_update_rounded, tr ? 'Güncellemeleri denetle' : 'Check for updates',
              sub: _version.isEmpty ? null : '${context.t('version')}: $_version',
              trailing: _checking ? const SizedBox(width: 20, height: 20, child: CircularProgressIndicator(strokeWidth: 2)) : null,
              onTap: _checking ? null : _check),
          _tile(context, Icons.install_mobile_rounded, tr ? 'Bilinmeyen uygulamaları yükleme izni' : 'Install unknown apps permission',
              sub: _canInstall ? (tr ? 'Verildi' : 'Granted') : (tr ? 'Otomatik güncelleme için gerekli' : 'Needed for auto-update'),
              color: _canInstall ? QC.success : QC.orange2,
              onTap: Updater.openInstallSettings),
        ]),
      ]),
    );
  }
}

// ---------------------------------------------------------------- Memory & prompts
class MemoryPromptsScreen extends StatefulWidget {
  const MemoryPromptsScreen({super.key});
  @override
  State<MemoryPromptsScreen> createState() => _MemoryPromptsScreenState();
}

class _MemoryPromptsScreenState extends State<MemoryPromptsScreen> {
  int _tab = 0;
  List<MemoryItem> _mem = [];
  List<PromptItem> _prompts = [];
  bool _loading = true;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    final api = context.appRead.api;
    try {
      final r = await Future.wait([api.memory(), api.prompts()]);
      if (!mounted) return;
      setState(() {
        _mem = r[0] as List<MemoryItem>;
        _prompts = r[1] as List<PromptItem>;
        _loading = false;
      });
    } catch (_) {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _add() async {
    final a = TextEditingController(), b = TextEditingController();
    final isMem = _tab == 0;
    final ok = await showGlassSheet<bool>(
        context,
        (s) => Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.stretch, children: [
              Text(isMem ? s.t('memory') : s.t('prompts'), style: displayStyle(22)),
              const SizedBox(height: 14),
              GlassField(controller: a, hint: isMem ? s.t('key') : s.t('title'), autofocus: true),
              const SizedBox(height: 10),
              GlassField(controller: b, hint: isMem ? s.t('value') : s.t('body'), maxLines: 6),
              const SizedBox(height: 16),
              GradientButton(label: s.t('add'), onPressed: () => Navigator.of(s).pop(true)),
            ]));
    if (ok != true || a.text.trim().isEmpty || !mounted) return;
    try {
      final api = context.appRead.api;
      if (isMem) {
        await api.addMemory(a.text.trim(), b.text.trim());
      } else {
        await api.addPrompt(a.text.trim(), b.text.trim());
      }
      _load();
    } on ApiException catch (e) {
      if (mounted) toast(context, e.message, error: true);
    }
  }

  @override
  Widget build(BuildContext context) {
    final acc = AccentScope.of(context);
    final items = _tab == 0
        ? _mem.map((m) => (m.key, m.value)).toList()
        : _prompts.map((p) => (p.title, p.body)).toList();
    return GlassPage(
      title: context.t('memory_prompts'),
      actions: [GlassIconButton(icon: Icons.add_rounded, size: 42, onTap: _add)],
      child: Column(children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(16, 10, 16, 6),
          child: Glass(
            radius: 18,
            padding: const EdgeInsets.all(4),
            child: Row(children: [
              for (int i = 0; i < 2; i++)
                Expanded(
                  child: GestureDetector(
                    onTap: () => setState(() => _tab = i),
                    child: AnimatedContainer(
                      duration: const Duration(milliseconds: 200),
                      padding: const EdgeInsets.symmetric(vertical: 11),
                      alignment: Alignment.center,
                      decoration: BoxDecoration(gradient: _tab == i ? acc.gradient : null, borderRadius: BorderRadius.circular(14)),
                      child: Text(i == 0 ? context.t('memory') : context.t('prompts'),
                          style: TextStyle(fontWeight: FontWeight.w700, color: _tab == i ? const Color(0xFF1A0A00) : QC.muted)),
                    ),
                  ),
                ),
            ]),
          ),
        ),
        Expanded(
          child: _loading
              ? const Center(child: PixelMascot(state: MascotState.think, size: 80))
              : items.isEmpty
                  ? const Center(child: PixelMascot(state: MascotState.sleep, size: 90))
                  : ListView.separated(
                      padding: const EdgeInsets.fromLTRB(16, 8, 16, 40),
                      itemCount: items.length,
                      separatorBuilder: (_, _) => const SizedBox(height: 10),
                      itemBuilder: (c, i) => Glass(
                        radius: 20,
                        onTap: () {
                          Clipboard.setData(ClipboardData(text: items[i].$2));
                          toast(c, c.t('copied'));
                        },
                        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                          Text(items[i].$1, style: TextStyle(fontWeight: FontWeight.w700, color: acc.b)),
                          const SizedBox(height: 4),
                          Text(items[i].$2, maxLines: 6, overflow: TextOverflow.ellipsis, style: const TextStyle(color: QC.text, height: 1.4)),
                        ]),
                      ),
                    ),
        ),
      ]),
    );
  }
}

// ---------------------------------------------------------------- Language
class LanguageScreen extends StatelessWidget {
  const LanguageScreen({super.key});
  @override
  Widget build(BuildContext context) {
    final app = context.app;
    return GlassPage(
      title: context.t('language'),
      child: ListView(padding: const EdgeInsets.fromLTRB(16, 10, 16, 40), children: [
        _group([
          for (final l in const [('tr', 'Türkçe', '🇹🇷'), ('en', 'English', '🇬🇧')])
            ListTile(
              onTap: () => app.setLang(l.$1),
              leading: Text(l.$3, style: const TextStyle(fontSize: 24)),
              title: Text(l.$2, style: const TextStyle(fontWeight: FontWeight.w600)),
              trailing: app.lang == l.$1 ? Icon(Icons.check_circle_rounded, color: AccentScope.of(context).a) : null,
            ),
        ]),
      ]),
    );
  }
}

// ---------------------------------------------------------------- About
class AboutScreen extends StatelessWidget {
  const AboutScreen({super.key});
  @override
  Widget build(BuildContext context) {
    const states = [
      ('idle', 'Idle'), ('walk', 'Walk'), ('run', 'Run'), ('think', 'Think'), ('write', 'Code'), ('error', 'Error'),
      ('fix', 'Fix'), ('happy', 'Happy'), ('sleep', 'Sleep'), ('carry', 'Zamancı'), ('surprised', 'Wow'), ('success', 'Success'),
    ];
    return GlassPage(
      title: context.t('about'),
      child: ListView(padding: const EdgeInsets.fromLTRB(16, 10, 16, 40), children: [
        ClipRRect(borderRadius: BorderRadius.circular(24), child: Image.asset('assets/images/team_banner.webp', fit: BoxFit.cover)),
        const SizedBox(height: 16),
        GradientText('QJar~Coder', style: displayStyle(30)),
        const SizedBox(height: 4),
        Text(context.t('tagline'), style: const TextStyle(color: QC.muted)),
        const SizedBox(height: 4),
        Text('${context.t('version')} 1.0.0 · com.qjarcode.app', style: monoStyle(12, color: QC.dim)),
        SectionLabel(context.t('mascots')),
        Glass(
          radius: 24,
          child: GridView.count(
            crossAxisCount: 4,
            shrinkWrap: true,
            physics: const NeverScrollableScrollPhysics(),
            mainAxisSpacing: 8,
            children: [
              for (final s in states)
                Column(children: [
                  Expanded(child: Image.asset('assets/sprites/qjc_${s.$1}.webp', filterQuality: FilterQuality.none)),
                  Text(s.$2, style: const TextStyle(fontSize: 11, color: QC.muted)),
                ]),
            ],
          ),
        ),
        SectionLabel(context.t('license')),
        Glass(radius: 20, child: Text(context.t('license_text'), style: const TextStyle(height: 1.5))),
        const SizedBox(height: 12),
        _group([
          _tile(context, Icons.description_outlined, context.t('open_source_licenses'),
              color: QC.violet,
              onTap: () => showLicensePage(context: context, applicationName: 'QJar~Coder', applicationVersion: '1.0.0')),
          _tile(context, Icons.code_rounded, 'github.com/ThT0AltayHR/qjarcode', color: QC.blue),
          _tile(context, Icons.public_rounded, 'qjc.qjarcode.workers.dev', color: QC.orange2),
        ]),
      ]),
    );
  }
}
