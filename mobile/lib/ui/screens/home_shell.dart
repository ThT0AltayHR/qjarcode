import 'dart:async';

import 'package:material_ui/material_ui.dart';

import '../../core/app_state.dart';
import '../../core/notifications.dart';
import '../widgets/glass.dart';
import '../widgets/dock.dart';
import 'chats_screen.dart';
import 'files_screen.dart';
import 'intro_screen.dart';
import 'notifications_screen.dart';
import 'permissions_onboarding.dart';
import 'update_screen.dart';
import '../../core/updater.dart';
import 'profile_screen.dart';
import 'qr_scan_screen.dart';
import 'tasks_screen.dart';

class HomeShell extends StatefulWidget {
  const HomeShell({super.key});
  @override
  State<HomeShell> createState() => _HomeShellState();
}

class _HomeShellState extends State<HomeShell> {
  int _index = 0;
  final _visited = <int>{0};
  Timer? _updateTimer;
  bool _updateShown = false;

  @override
  void dispose() {
    _updateTimer?.cancel();
    super.dispose();
  }

  Future<void> _checkUpdate() async {
    if (_updateShown || !mounted) return;
    try {
      final api = context.appRead.api;
      final v = await Updater.current();
      final r = await Updater.check(api, version: v);
      if (r == null || !r.updateAvailable || !mounted) return;
      _updateShown = true;
      await Navigator.of(context).push(MaterialPageRoute(
        fullscreenDialog: true,
        builder: (_) => UpdateScreen(info: r, currentVersion: v.name),
      ));
      _updateShown = false;
    } catch (_) {}
  }

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) async {
      if (!mounted) return;
      if (pendingQrScan) {
        pendingQrScan = false;
        Navigator.of(context).push(MaterialPageRoute(builder: (_) => const QrScanScreen()));
      }
      final app = context.appRead;
      if (app.liveEnabled) {
        if (await app.store.read('perm_onboarded') != '1' && mounted) {
          await Navigator.of(context).push(MaterialPageRoute(builder: (_) => const PermissionsOnboarding()));
        }
        unawaited(Notifier.registerBackground(app.bgNotifications));
        unawaited(Notifier.registerUpdateCheck());
        unawaited(_checkUpdate());
        _updateTimer = Timer.periodic(const Duration(hours: 6), (_) => _checkUpdate());
        try {
          final n = await app.api.notifications();
          app.setUnread(n.where((e) => !e.read).length);
        } catch (_) {}
      }
    });
  }

  @override
  Widget build(BuildContext context) {
    final app = context.app;
    final items = [
      DockItem(Icons.chat_bubble_outline_rounded, Icons.chat_bubble_rounded, context.t('chats')),
      DockItem(Icons.schedule_rounded, Icons.watch_later_rounded, context.t('tasks')),
      DockItem(Icons.folder_outlined, Icons.folder_rounded, context.t('files')),
      DockItem(Icons.notifications_none_rounded, Icons.notifications_rounded, context.t('notifications'),
          badge: app.unreadNotifications),
      DockItem(Icons.person_outline_rounded, Icons.person_rounded, context.t('profile')),
    ];
    final pages = <Widget>[
      const ChatsScreen(),
      const TasksScreen(),
      const FilesScreen(),
      const NotificationsScreen(),
      const ProfileScreen(),
    ];
    return Scaffold(
      extendBody: true,
      resizeToAvoidBottomInset: false,
      body: DottedBackground(
        child: Stack(children: [
          for (int i = 0; i < pages.length; i++)
            if (_visited.contains(i))
              Offstage(
                offstage: i != _index,
                child: TickerMode(enabled: i == _index, child: pages[i]),
              ),
          Positioned(
            left: 0,
            right: 0,
            bottom: 0,
            child: GlassDock(
              key: const Key('dock'),
              items: items,
              index: _index,
              onTap: (i) => setState(() {
                _index = i;
                _visited.add(i);
              }),
            ),
          ),
        ]),
      ),
    );
  }
}
