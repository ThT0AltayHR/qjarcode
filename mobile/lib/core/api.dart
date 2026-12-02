import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:http/http.dart' as http;

import 'models.dart';

const kApiBase = String.fromEnvironment('QJC_API', defaultValue: 'https://qjc.qjarcode.workers.dev/api');

/// User-Agent sent with every request (Cloudflare blocks some UA-less clients).
/// Set from the real app version at startup (see Updater.current()).
String kUserAgent = 'QJarCode-Android/1.0.0 (Flutter; Android)';

class ApiException implements Exception {
  final int status;
  final String code;
  final String message;
  ApiException(this.status, this.code, this.message);

  bool get isAuth => status == 401;
  bool get totpRequired => code == 'totp_required';
  bool get isNetwork => status == 0;

  @override
  String toString() => message.isNotEmpty ? message : code;
}

/// Thin client for the QJarCode REST contract (SPEC.md).
class ApiClient {
  ApiClient({http.Client? client, this.baseUrl = kApiBase, this.token}) : _client = client ?? http.Client();

  final http.Client _client;
  final String baseUrl;
  String? token;
  void Function()? onUnauthorized;

  Map<String, String> get _headers => {
        'Content-Type': 'application/json',
        'Accept': 'application/json',
        'X-QJC-Client': 'mobile',
        'User-Agent': kUserAgent,
        if (token != null && token!.isNotEmpty) 'Authorization': 'Bearer $token',
      };

  Uri _uri(String path, [Map<String, dynamic>? q]) {
    final qp = <String, String>{};
    q?.forEach((k, v) {
      if (v != null && v.toString().isNotEmpty) qp[k] = v.toString();
    });
    return Uri.parse('$baseUrl$path').replace(queryParameters: qp.isEmpty ? null : qp);
  }

  Future<dynamic> req(String method, String path,
      {Object? body, Map<String, dynamic>? query, Duration timeout = const Duration(seconds: 20)}) async {
    final uri = _uri(path, query);
    http.Response r;
    try {
      final rq = http.Request(method, uri)..headers.addAll(_headers);
      if (body != null) rq.body = jsonEncode(body);
      final streamed = await _client.send(rq).timeout(timeout);
      r = await http.Response.fromStream(streamed).timeout(timeout);
    } on TimeoutException {
      throw ApiException(0, 'timeout', 'Sunucu yanıt vermedi (zaman aşımı).');
    } on SocketException {
      throw ApiException(0, 'network', 'İnternet bağlantısı yok.');
    } on TlsException {
      throw ApiException(0, 'tls', 'Güvenli bağlantı kurulamadı. Cihazının tarih ve saatini kontrol et.');
    } on http.ClientException catch (e) {
      throw ApiException(0, 'network', e.message);
    }
    dynamic data;
    if (r.body.isNotEmpty) {
      try {
        data = jsonDecode(utf8.decode(r.bodyBytes));
      } catch (_) {
        data = r.body;
      }
    }
    if (r.statusCode >= 400) {
      String code = 'http_${r.statusCode}';
      String msg = '';
      if (data is Map && data['error'] != null) {
        final e = data['error'];
        if (e is Map) {
          code = asStr(e['code'], code);
          msg = asStr(e['message']);
        } else {
          msg = e.toString();
        }
      }
      if (r.statusCode == 401 && code != 'totp_required' && code != 'invalid_credentials') {
        onUnauthorized?.call();
      }
      throw ApiException(r.statusCode, code, msg.isEmpty ? 'Hata (${r.statusCode})' : msg);
    }
    return data;
  }

  static List<Map<String, dynamic>> listOf(dynamic d, [List<String> keys = const []]) {
    dynamic l = d;
    if (d is Map) {
      for (final k in [...keys, 'items', 'data', 'results']) {
        if (d[k] is List) {
          l = d[k];
          break;
        }
      }
    }
    if (l is! List) return [];
    return l.whereType<Map>().map((e) => e.map((k, v) => MapEntry(k.toString(), v))).toList();
  }

  // ---------------- auth ----------------
  Future<(String, User)> signup(String email, String password, String name, {String deviceName = 'Android'}) async {
    final d = asMap(await req('POST', '/auth/signup', body: {
      'email': email,
      'password': password,
      'name': name,
      'client': 'mobile',
      'device_name': deviceName,
    }));
    return (asStr(d['token']), User.fromJson(asMap(d['user'])));
  }

  Future<(String, User)> login(String email, String password, {String? totp, String deviceName = 'Android'}) async {
    final d = asMap(await req('POST', '/auth/login', body: {
      'email': email,
      'password': password,
      if (totp != null && totp.isNotEmpty) 'totp': totp,
      'client': 'mobile',
      'device_name': deviceName,
    }));
    return (asStr(d['token']), User.fromJson(asMap(d['user'])));
  }

  Future<void> logout() => req('POST', '/auth/logout');

  Future<User> me() async {
    final d = asMap(await req('GET', '/me'));
    return User.fromJson(asMap(d['user'] ?? d));
  }

  Future<User?> patchMe({String? name, Map<String, dynamic>? prefs}) async {
    final d = asMap(await req('PATCH', '/me', body: {if (name != null) 'name': name, if (prefs != null) 'prefs': prefs}));
    final u = asMap(d['user']);
    return u.isEmpty ? null : User.fromJson(u);
  }

  Future<(String, String)> totpSetup() async {
    final d = asMap(await req('POST', '/auth/totp/setup'));
    return (asStr(d['secret']), asStr(d['otpauth_uri']));
  }

  Future<void> totpEnable(String code) => req('POST', '/auth/totp/enable', body: {'code': code});
  Future<void> totpDisable(String code) => req('POST', '/auth/totp/disable', body: {'code': code});

  Future<void> passwordChange(String oldPw, String newPw) =>
      req('POST', '/auth/password/change', body: {'old_password': oldPw, 'current_password': oldPw, 'new_password': newPw});

  Future<Map<String, dynamic>> resetRequest(String email) async =>
      asMap(await req('POST', '/auth/reset/request', body: {'email': email}));

  Future<void> resetConfirm(String email, String code, String newPw) =>
      req('POST', '/auth/reset/confirm', body: {'email': email, 'code': code, 'new_password': newPw});

  Future<void> deleteAccount() => req('DELETE', '/account');

  Future<void> qrApprove(String code) => req('POST', '/auth/qr/approve', body: {'code': code});

  // ---------------- devices ----------------
  Future<Map<String, dynamic>> pairConfirm(String terminalId, String pin) async =>
      asMap(await req('POST', '/devices/pair/confirm', body: {'terminal_id': terminalId, 'pin': pin}));

  Future<List<Device>> devices() async =>
      listOf(await req('GET', '/devices'), ['devices']).map(Device.fromJson).toList();

  Future<void> deleteDevice(String id) => req('DELETE', '/devices/$id');

  // ---------------- chats ----------------
  Future<List<Chat>> chats() async => listOf(await req('GET', '/chats'), ['chats']).map(Chat.fromJson).toList();

  Future<Chat> createChat(String title, {String origin = 'mobile', String? deviceId}) async {
    final d = asMap(await req('POST', '/chats',
        body: {'title': title, 'origin': origin, if (deviceId != null) 'device_id': deviceId}));
    return Chat.fromJson(asMap(d['chat'] ?? d));
  }

  Future<Chat> chat(String id) async {
    final d = asMap(await req('GET', '/chats/$id'));
    return Chat.fromJson(asMap(d['chat'] ?? d));
  }

  Future<void> renameChat(String id, String title) => req('PATCH', '/chats/$id', body: {'title': title});
  Future<void> deleteChat(String id) => req('DELETE', '/chats/$id');

  Future<List<Message>> messages(String chatId, {int after = 0}) async =>
      listOf(await req('GET', '/chats/$chatId/messages', query: {'after': after}), ['messages'])
          .map(Message.fromJson)
          .toList();

  Future<Message?> sendMessage(String chatId, String content,
      {String role = 'user', String kind = 'text', Map<String, dynamic>? meta}) async {
    final d = await req('POST', '/chats/$chatId/messages', body: {
      'role': role,
      'content': content,
      'kind': kind,
      if (meta != null) 'meta': meta,
      'source': 'mobile',
    });
    final m = asMap(d is Map && d['message'] != null ? d['message'] : d);
    return m.isEmpty ? null : Message.fromJson(m);
  }

  Future<void> permissionDecision(String requestId, bool approve) =>
      req('POST', '/permissions/$requestId', body: {'decision': approve ? 'approve' : 'deny'});

  /// Long-poll: returns (cursor, events). Server holds up to 25 s.
  Future<(String, List<Map<String, dynamic>>)> events(String after) async {
    final d = asMap(await req('GET', '/events', query: {'after': after}, timeout: const Duration(seconds: 35)));
    return (asStr(d['cursor'], after), listOf(d['events']));
  }

  // ---------------- tasks ----------------
  Future<List<TaskItem>> tasks() async => listOf(await req('GET', '/tasks'), ['tasks']).map(TaskItem.fromJson).toList();

  Future<TaskItem?> createTask(String prompt, DateTime runAt,
      {String repeat = 'none', String timezone = 'Europe/Istanbul', String? chatId, String? deviceId}) async {
    final d = asMap(await req('POST', '/tasks', body: {
      'prompt': prompt,
      'run_at': isoWithOffset(runAt),
      'repeat': repeat,
      'timezone': timezone,
      if (chatId != null) 'chat_id': chatId,
      if (deviceId != null) 'device_id': deviceId,
    }));
    final t = asMap(d['task'] ?? d);
    return t.isEmpty ? null : TaskItem.fromJson(t);
  }

  Future<void> patchTask(String id, Map<String, dynamic> body) => req('PATCH', '/tasks/$id', body: body);
  Future<void> deleteTask(String id) => req('DELETE', '/tasks/$id');

  // ---------------- notifications ----------------
  Future<List<NotificationItem>> notifications({String? after}) async =>
      listOf(await req('GET', '/notifications', query: {'after': after}), ['notifications'])
          .map(NotificationItem.fromJson)
          .toList();

  Future<void> readNotification(String id) => req('POST', '/notifications/$id/read');

  // ---------------- memory & prompts ----------------
  Future<List<MemoryItem>> memory() async =>
      listOf(await req('GET', '/memory'), ['memory']).map(MemoryItem.fromJson).toList();
  Future<void> addMemory(String key, String value) => req('POST', '/memory', body: {'key': key, 'value': value});
  Future<List<PromptItem>> prompts() async =>
      listOf(await req('GET', '/prompts'), ['prompts']).map(PromptItem.fromJson).toList();
  Future<void> addPrompt(String title, String body) => req('POST', '/prompts', body: {'title': title, 'body': body});

  // ---------------- AI ----------------
  Future<String> aiChat(List<Map<String, String>> messages, {String? system}) async {
    final d = asMap(await req('POST', '/ai/chat',
        body: {'messages': messages, if (system != null) 'system': system, 'stream': false},
        timeout: const Duration(seconds: 60)));
    for (final k in ['text', 'content', 'reply', 'message', 'output']) {
      final v = d[k];
      if (v is String && v.isNotEmpty) return v;
      if (v is Map && v['content'] is String) return v['content'] as String;
    }
    final c = d['choices'];
    if (c is List && c.isNotEmpty) {
      final m = asMap(asMap(c.first)['message']);
      return asStr(m['content']);
    }
    return '';
  }

  Future<Map<String, dynamic>> releaseLatest() async => asMap(await req('GET', '/release/latest'));
}

String isoWithOffset(DateTime t) {
  final l = t.toLocal();
  final o = l.timeZoneOffset;
  String two(int v) => v.abs().toString().padLeft(2, '0');
  final sign = o.isNegative ? '-' : '+';
  return '${l.year.toString().padLeft(4, '0')}-${two(l.month)}-${two(l.day)}T${two(l.hour)}:${two(l.minute)}:00'
      '$sign${two(o.inHours)}:${two(o.inMinutes % 60)}';
}
