import 'dart:convert';

import 'package:flutter/widgets.dart';
import 'package:flutter_local_notifications/flutter_local_notifications.dart';
import 'package:workmanager/workmanager.dart';

import 'api.dart';
import 'app_state.dart';
import 'certs.dart';
import 'models.dart';
import 'updater.dart';

const kNotifTask = 'qjc.fetchNotifications';
const kNotifUnique = 'qjc-notifications-periodic';
const kUpdateTask = 'qjc.checkUpdate';
const kUpdateUnique = 'qjc-update-periodic';

class Notifier {
  static final FlutterLocalNotificationsPlugin _plugin = FlutterLocalNotificationsPlugin();
  static bool _ready = false;

  static const _details = NotificationDetails(
    android: AndroidNotificationDetails(
      'qjc_main',
      'QJar~Coder',
      channelDescription: 'Ajan durumu, görevler ve kişisel hatırlatmalar',
      importance: Importance.high,
      priority: Priority.high,
      color: Color(0xFFFF7A1A),
      icon: 'ic_stat_qjc',
    ),
  );

  static Future<void> init() async {
    if (_ready) return;
    try {
      await _plugin.initialize(
        settings: const InitializationSettings(android: AndroidInitializationSettings('ic_stat_qjc')),
      );
      _ready = true;
    } catch (_) {}
  }

  /// Android 13+ runtime permission (no-op below 13).
  static Future<bool> requestPermission() async {
    await init();
    try {
      final a = _plugin.resolvePlatformSpecificImplementation<AndroidFlutterLocalNotificationsPlugin>();
      return await a?.requestNotificationsPermission() ?? true;
    } catch (_) {
      return false;
    }
  }

  static Future<bool> enabled() async {
    await init();
    try {
      final a = _plugin.resolvePlatformSpecificImplementation<AndroidFlutterLocalNotificationsPlugin>();
      return await a?.areNotificationsEnabled() ?? true;
    } catch (_) {
      return false;
    }
  }

  static Future<void> show(String title, String body, {int? id}) async {
    await init();
    try {
      await _plugin.show(
        id: id ?? DateTime.now().millisecondsSinceEpoch.remainder(1 << 30),
        title: title,
        body: body,
        notificationDetails: _details,
      );
    } catch (_) {}
  }

  static Future<void> registerBackground(bool on) async {
    try {
      if (on) {
        await Workmanager().registerPeriodicTask(
          kNotifUnique,
          kNotifTask,
          frequency: const Duration(minutes: 15),
          constraints: Constraints(networkType: NetworkType.connected),
          existingWorkPolicy: ExistingPeriodicWorkPolicy.keep,
        );
      } else {
        await Workmanager().cancelByUniqueName(kNotifUnique);
      }
    } catch (_) {}
  }

  /// Update check every 6 h in the background (independent of sign-in).
  static Future<void> registerUpdateCheck() async {
    try {
      await Workmanager().registerPeriodicTask(
        kUpdateUnique,
        kUpdateTask,
        frequency: const Duration(hours: 6),
        constraints: Constraints(networkType: NetworkType.connected),
        existingWorkPolicy: ExistingPeriodicWorkPolicy.keep,
      );
    } catch (_) {}
  }

  /// Background update check: notifies once per new version.
  static Future<void> checkUpdateAndNotify(KeyValueStore store) async {
    final r = await Updater.check(ApiClient(token: await store.read('token')));
    if (r == null || !r.updateAvailable) return;
    final key = r.version.isEmpty ? '${r.versionCode}' : r.version;
    if (await store.read('update_notified') == key) return;
    final tr = (await store.read('lang') ?? 'tr') == 'tr';
    await show(
      tr ? 'QJar~Coder ${r.version} hazır 🚀' : 'QJar~Coder ${r.version} is ready 🚀',
      tr ? 'Güncellemek için dokun.' : 'Tap to update.',
      id: 7001,
    );
    await store.write('update_notified', key);
  }

  /// Fetches /notifications and shows the ones not shown before.
  static Future<int> fetchAndShow(ApiClient api, KeyValueStore store) async {
    final seenRaw = await store.read('notif_shown') ?? '[]';
    final seen = <String>{};
    try {
      seen.addAll((jsonDecode(seenRaw) as List).map((e) => e.toString()));
    } catch (_) {}
    final items = await api.notifications();
    for (final n in items) {
      if (n.read || seen.contains(n.id)) continue;
      await show(n.title, n.body, id: n.id.hashCode & 0x3fffffff);
      seen.add(n.id);
    }
    final keep = seen.toList();
    await store.write('notif_shown', jsonEncode(keep.length > 200 ? keep.sublist(keep.length - 200) : keep));
    return items.where((n) => !n.read).length;
  }
}

/// WorkManager entry point (separate isolate).
@pragma('vm:entry-point')
void callbackDispatcher() {
  Workmanager().executeTask((task, input) async {
    WidgetsFlutterBinding.ensureInitialized();
    installExtraRootCertificates();
    final store = SecureStore();
    if (task == kUpdateTask) {
      try {
        await Notifier.checkUpdateAndNotify(store);
      } catch (_) {}
      return true;
    }
    final token = await store.read('token');
    if (token == null || token.isEmpty) return true;
    if ((await store.read('bg_notif')) == '0') return true;
    try {
      await Notifier.fetchAndShow(ApiClient(token: token), store);
    } catch (_) {}
    return true;
  });
}

String relTime(DateTime? t, String lang) {
  if (t == null) return '';
  final d = DateTime.now().difference(t.toLocal());
  final tr = lang == 'tr';
  if (d.inSeconds < 60) return tr ? 'şimdi' : 'now';
  if (d.inMinutes < 60) return tr ? '${d.inMinutes} dk' : '${d.inMinutes}m';
  if (d.inHours < 24) return tr ? '${d.inHours} sa' : '${d.inHours}h';
  if (d.inDays < 7) return tr ? '${d.inDays} g' : '${d.inDays}d';
  final l = t.toLocal();
  return '${l.day.toString().padLeft(2, '0')}.${l.month.toString().padLeft(2, '0')}.${l.year}';
}

String asTitle(Map<String, dynamic> m) => asStr(m['title']);
