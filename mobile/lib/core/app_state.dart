import 'dart:async';

import 'package:flutter/widgets.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';

import 'api.dart';
import 'i18n.dart';
import 'models.dart';

/// Key/value persistence. Secure on device, in-memory in tests.
abstract class KeyValueStore {
  Future<String?> read(String key);
  Future<void> write(String key, String value);
  Future<void> delete(String key);
}

class SecureStore implements KeyValueStore {
  static const _s = FlutterSecureStorage();
  @override
  Future<String?> read(String key) async {
    try {
      return await _s.read(key: key);
    } catch (_) {
      return null;
    }
  }

  @override
  Future<void> write(String key, String value) async {
    try {
      await _s.write(key: key, value: value);
    } catch (_) {}
  }

  @override
  Future<void> delete(String key) async {
    try {
      await _s.delete(key: key);
    } catch (_) {}
  }
}

class MemoryStore implements KeyValueStore {
  final Map<String, String> data;
  MemoryStore([Map<String, String>? init]) : data = {...?init};
  @override
  Future<String?> read(String key) async => data[key];
  @override
  Future<void> write(String key, String value) async => data[key] = value;
  @override
  Future<void> delete(String key) async => data.remove(key);
}

enum AuthStatus { unknown, signedOut, signedIn }

class AppState extends ChangeNotifier {
  AppState({required this.api, required this.store, this.liveEnabled = true});

  final ApiClient api;
  final KeyValueStore store;
  final bool liveEnabled;

  AuthStatus status = AuthStatus.unknown;
  User? user;
  String lang = 'tr';
  String accent = 'orange';
  bool dots = true;
  bool animations = true;
  bool bgNotifications = true;
  bool introSeen = false;
  int unreadNotifications = 0;
  List<Device> devices = [];
  LiveEvents? live;

  String t(String key, [Map<String, String>? args]) => translate(lang, key, args);

  Future<void> init() async {
    lang = await store.read('lang') ?? 'tr';
    accent = await store.read('accent') ?? 'orange';
    dots = (await store.read('dots')) != '0';
    animations = (await store.read('animations')) != '0';
    bgNotifications = (await store.read('bg_notif')) != '0';
    introSeen = (await store.read('intro_seen')) == '1';
    final token = await store.read('token');
    api.onUnauthorized = () {
      if (status == AuthStatus.signedIn) signOut(remote: false);
    };
    if (token == null || token.isEmpty) {
      status = AuthStatus.signedOut;
      notifyListeners();
      return;
    }
    api.token = token;
    // Show the cached user immediately (works offline), then refresh.
    final cachedName = await store.read('user_name');
    final cachedEmail = await store.read('user_email');
    if (cachedEmail != null) {
      user = User(id: await store.read('user_id') ?? '', email: cachedEmail, name: cachedName ?? '');
    }
    status = AuthStatus.signedIn;
    notifyListeners();
    _afterSignIn();
    try {
      await refreshMe();
    } on ApiException catch (e) {
      if (e.isAuth) await signOut(remote: false);
    }
  }

  Future<void> refreshMe() async {
    final u = await api.me();
    await _setUser(u);
  }

  Future<void> _setUser(User u) async {
    user = u;
    await store.write('user_id', u.id);
    await store.write('user_email', u.email);
    await store.write('user_name', u.name);
    notifyListeners();
  }

  Future<void> signIn(String email, String password, {String? totp}) async {
    final (token, u) = await api.login(email.trim(), password, totp: totp, deviceName: 'QJar~Coder Android');
    await _onToken(token, u);
  }

  Future<void> signUp(String email, String password, String name) async {
    final (token, u) = await api.signup(email.trim(), password, name.trim());
    await _onToken(token, u);
  }

  Future<void> _onToken(String token, User u) async {
    if (token.isEmpty) throw ApiException(500, 'no_token', 'Sunucu oturum anahtarı döndürmedi.');
    api.token = token;
    await store.write('token', token);
    await _setUser(u.email.isEmpty ? u : u);
    status = AuthStatus.signedIn;
    notifyListeners();
    _afterSignIn();
    if (u.terminalId.isEmpty) {
      try {
        await refreshMe();
      } catch (_) {}
    }
  }

  void _afterSignIn() {
    if (liveEnabled) {
      live?.stop();
      live = LiveEvents(api)..start();
      live!.stream.listen((e) {
        if (e.type == 'notification') {
          unreadNotifications++;
          notifyListeners();
        }
      });
    }
    refreshDevices();
  }

  Future<void> refreshDevices() async {
    try {
      devices = await api.devices();
      notifyListeners();
    } catch (_) {}
  }

  List<Device> get terminals => devices.where((d) => d.isTerminal).toList();
  bool deviceOnline(String? id) => id != null && devices.any((d) => d.id == id && d.online);
  bool get anyTerminalOnline => terminals.any((d) => d.online);

  Future<void> signOut({bool remote = true}) async {
    if (remote) {
      try {
        await api.logout();
      } catch (_) {}
    }
    live?.stop();
    live = null;
    api.token = null;
    await store.delete('token');
    user = null;
    devices = [];
    status = AuthStatus.signedOut;
    notifyListeners();
  }

  Future<void> updateName(String name) async {
    final u = await api.patchMe(name: name);
    await _setUser(u ?? user!.copyWith(name: name));
  }

  void setTotp(bool on) {
    if (user != null) {
      user = user!.copyWith(totpEnabled: on);
      notifyListeners();
    }
  }

  Future<void> setLang(String l) async {
    lang = l;
    await store.write('lang', l);
    notifyListeners();
  }

  Future<void> setAccent(String a) async {
    accent = a;
    await store.write('accent', a);
    notifyListeners();
  }

  Future<void> setDots(bool v) async {
    dots = v;
    await store.write('dots', v ? '1' : '0');
    notifyListeners();
  }

  Future<void> setAnimations(bool v) async {
    animations = v;
    await store.write('animations', v ? '1' : '0');
    notifyListeners();
  }

  Future<void> setBgNotifications(bool v) async {
    bgNotifications = v;
    await store.write('bg_notif', v ? '1' : '0');
    notifyListeners();
  }

  Future<void> markIntroSeen() async {
    introSeen = true;
    await store.write('intro_seen', '1');
  }

  void setUnread(int n) {
    unreadNotifications = n;
    notifyListeners();
  }

  @override
  void dispose() {
    live?.stop();
    super.dispose();
  }
}

class LiveEvent {
  final String type;
  final Map<String, dynamic> data;
  const LiveEvent(this.type, this.data);
}

/// Long-polls GET /events (25 s holds). If the endpoint fails, falls back to
/// emitting `tick` events every 3 s so screens re-fetch (plain polling), and
/// keeps retrying the long-poll in the background.
class LiveEvents {
  LiveEvents(this.api);
  final ApiClient api;
  final _ctrl = StreamController<LiveEvent>.broadcast();
  bool _running = false;
  String cursor = '';
  bool longPollOk = false;
  Timer? _tick;
  int _failures = 0;

  Stream<LiveEvent> get stream => _ctrl.stream;

  void start() {
    if (_running) return;
    _running = true;
    _loop();
  }

  Future<void> _loop() async {
    while (_running) {
      try {
        final (c, evs) = await api.events(cursor);
        if (!_running) break;
        cursor = c;
        _failures = 0;
        if (!longPollOk) {
          longPollOk = true;
          _tick?.cancel();
          _tick = null;
          _ctrl.add(const LiveEvent('mode', {'live': true}));
        }
        for (final e in evs) {
          _ctrl.add(LiveEvent(asStr(e['type'], 'message'), asMap(e['data'])));
        }
        if (evs.isEmpty) _ctrl.add(const LiveEvent('heartbeat', {}));
      } catch (_) {
        if (!_running) break;
        _failures++;
        if (longPollOk || _tick == null) {
          longPollOk = false;
          _ctrl.add(const LiveEvent('mode', {'live': false}));
          _tick ??= Timer.periodic(const Duration(seconds: 3), (_) => _ctrl.add(const LiveEvent('tick', {})));
        }
        await Future.delayed(Duration(seconds: (_failures * 3).clamp(3, 30)));
      }
    }
  }

  void stop() {
    _running = false;
    _tick?.cancel();
    _tick = null;
  }
}

class AppScope extends InheritedNotifier<AppState> {
  const AppScope({super.key, required AppState state, required super.child}) : super(notifier: state);

  static AppState of(BuildContext context) => context.dependOnInheritedWidgetOfExactType<AppScope>()!.notifier!;
  static AppState read(BuildContext context) => context.getInheritedWidgetOfExactType<AppScope>()!.notifier!;
}

extension AppCtx on BuildContext {
  AppState get app => AppScope.of(this);
  AppState get appRead => AppScope.read(this);
  String t(String key, [Map<String, String>? args]) => AppScope.of(this).t(key, args);
}
