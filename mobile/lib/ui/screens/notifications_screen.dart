import 'dart:async';

import 'package:material_ui/material_ui.dart';

import '../../core/api.dart';
import '../../core/app_state.dart';
import '../../core/models.dart';
import '../../core/notifications.dart';
import '../theme.dart';
import '../widgets/glass.dart';
import '../widgets/mascot.dart';

class NotificationsScreen extends StatefulWidget {
  const NotificationsScreen({super.key});
  @override
  State<NotificationsScreen> createState() => _NotificationsScreenState();
}

class _NotificationsScreenState extends State<NotificationsScreen> {
  List<NotificationItem> _items = [];
  bool _loading = true;
  String? _error;
  bool _permOk = true;
  StreamSubscription<LiveEvent>? _sub;

  @override
  void initState() {
    super.initState();
    _load();
    WidgetsBinding.instance.addPostFrameCallback((_) async {
      final app = context.appRead;
      _sub = app.live?.stream.where((e) => e.type == 'notification').listen((e) {
        final n = NotificationItem.fromJson(e.data);
        if (n.body.isNotEmpty) Notifier.show(n.title, n.body, id: n.id.hashCode & 0x3fffffff);
        _load();
      });
      if (app.liveEnabled) {
        final ok = await Notifier.enabled();
        if (mounted) setState(() => _permOk = ok);
      }
    });
  }

  @override
  void dispose() {
    _sub?.cancel();
    super.dispose();
  }

  Future<void> _load() async {
    final app = context.appRead;
    try {
      final n = await app.api.notifications();
      n.sort((a, b) => (b.createdAt ?? DateTime(2000)).compareTo(a.createdAt ?? DateTime(2000)));
      if (!mounted) return;
      setState(() {
        _items = n;
        _loading = false;
        _error = null;
      });
      app.setUnread(n.where((e) => !e.read).length);
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() {
        _loading = false;
        _error = e.message;
      });
    }
  }

  Future<void> _read(NotificationItem n) async {
    if (n.read) return;
    final app = context.appRead;
    setState(() {
      final i = _items.indexOf(n);
      if (i >= 0) {
        _items[i] = NotificationItem(id: n.id, title: n.title, body: n.body, createdAt: n.createdAt, read: true, kind: n.kind);
      }
    });
    app.setUnread(_items.where((e) => !e.read).length);
    try {
      await app.api.readNotification(n.id);
    } catch (_) {}
  }

  Future<void> _readAll() async {
    for (final n in List.of(_items)) {
      await _read(n);
    }
  }

  @override
  Widget build(BuildContext context) {
    final app = context.app;
    return SafeArea(
      bottom: false,
      child: RefreshIndicator(
        onRefresh: _load,
        child: CustomScrollView(physics: const AlwaysScrollableScrollPhysics(parent: BouncingScrollPhysics()), slivers: [
          SliverPadding(
            padding: const EdgeInsets.fromLTRB(20, 12, 20, 8),
            sliver: SliverToBoxAdapter(
              child: Row(children: [
                Expanded(child: GradientText(context.t('notifications'), style: displayStyle(28))),
                if (_items.any((e) => !e.read))
                  TextButton(onPressed: _readAll, child: Text(context.t('mark_all_read'), style: const TextStyle(color: QC.muted))),
              ]),
            ),
          ),
          if (!_permOk)
            SliverPadding(
              padding: const EdgeInsets.fromLTRB(20, 4, 20, 8),
              sliver: SliverToBoxAdapter(
                child: Glass(
                  radius: 20,
                  onTap: () async {
                    final ok = await Notifier.requestPermission();
                    if (mounted) setState(() => _permOk = ok);
                  },
                  child: Row(children: [
                    Icon(Icons.notifications_active_rounded, color: AccentScope.of(context).a),
                    const SizedBox(width: 10),
                    Expanded(child: Text(context.t('enable_notifs'), style: const TextStyle(fontWeight: FontWeight.w600))),
                    const Icon(Icons.chevron_right_rounded, color: QC.muted),
                  ]),
                ),
              ),
            ),
          if (_loading)
            const SliverFillRemaining(hasScrollBody: false, child: Center(child: PixelMascot(state: MascotState.think, size: 80)))
          else if (_items.isEmpty)
            SliverFillRemaining(
              hasScrollBody: false,
              child: Center(
                child: Padding(
                  padding: const EdgeInsets.only(bottom: 90),
                  child: EmptyState(
                    image: 'assets/anim/bell_float.webp',
                    title: _error != null ? context.t('error') : context.t('no_notifs'),
                    sub: _error ?? context.t('no_notifs_sub'),
                  ),
                ),
              ),
            )
          else
            SliverPadding(
              padding: const EdgeInsets.fromLTRB(16, 6, 16, 130),
              sliver: SliverList.separated(
                itemCount: _items.length,
                separatorBuilder: (_, _) => const SizedBox(height: 10),
                itemBuilder: (c, i) {
                  final n = _items[i];
                  final acc = AccentScope.of(c);
                  return Glass(
                    radius: 22,
                    onTap: () => _read(n),
                    borderColor: n.read ? null : acc.a.withValues(alpha: 0.35),
                    child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                      PixelMascot(state: n.read ? MascotState.idle : MascotState.happy, size: 44, glow: !n.read),
                      const SizedBox(width: 10),
                      Expanded(
                        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                          Row(children: [
                            Expanded(
                              child: Text(n.title, maxLines: 1, overflow: TextOverflow.ellipsis, style: const TextStyle(fontWeight: FontWeight.w700)),
                            ),
                            Text(relTime(n.createdAt, app.lang), style: const TextStyle(color: QC.dim, fontSize: 12)),
                          ]),
                          const SizedBox(height: 4),
                          Text(n.body, style: TextStyle(color: n.read ? QC.muted : QC.text, height: 1.4, fontSize: 14)),
                        ]),
                      ),
                      if (!n.read)
                        Container(
                          margin: const EdgeInsets.only(left: 8, top: 6),
                          width: 8,
                          height: 8,
                          decoration: BoxDecoration(shape: BoxShape.circle, color: acc.a),
                        ),
                    ]),
                  );
                },
              ),
            ),
        ]),
      ),
    );
  }
}
