import 'dart:convert';

/// Tolerant JSON helpers: the backend is built in parallel, so every parser
/// accepts missing fields, numbers-as-strings and meta given as a JSON string.
int asInt(dynamic v, [int d = 0]) {
  if (v is int) return v;
  if (v is num) return v.toInt();
  if (v is String) return int.tryParse(v) ?? double.tryParse(v)?.toInt() ?? d;
  return d;
}

String asStr(dynamic v, [String d = '']) => v == null ? d : v.toString();

bool asBool(dynamic v) =>
    v == true || v == 1 || v == '1' || v == 'true' || v == 'yes';

Map<String, dynamic> asMap(dynamic v) {
  if (v is Map) return v.map((k, val) => MapEntry(k.toString(), val));
  if (v is String && v.trim().startsWith('{')) {
    try {
      final d = jsonDecode(v);
      if (d is Map) return d.map((k, val) => MapEntry(k.toString(), val));
    } catch (_) {}
  }
  return <String, dynamic>{};
}

DateTime? asDate(dynamic v) {
  if (v == null) return null;
  if (v is num) {
    // seconds or milliseconds epoch
    final n = v.toInt();
    return DateTime.fromMillisecondsSinceEpoch(n < 100000000000 ? n * 1000 : n);
  }
  final s = v.toString();
  final n = int.tryParse(s);
  if (n != null) return asDate(n);
  return DateTime.tryParse(s.contains('T') || s.contains('Z') ? s : s.replaceFirst(' ', 'T'));
}

class User {
  final String id;
  final String email;
  final String name;
  final String terminalId;
  final bool totpEnabled;
  final DateTime? createdAt;
  final Map<String, dynamic> prefs;

  const User({
    required this.id,
    required this.email,
    required this.name,
    this.terminalId = '',
    this.totpEnabled = false,
    this.createdAt,
    this.prefs = const {},
  });

  factory User.fromJson(Map<String, dynamic> j) => User(
        id: asStr(j['id']),
        email: asStr(j['email']),
        name: asStr(j['name'], asStr(j['email']).split('@').first),
        terminalId: asStr(j['terminal_id']),
        totpEnabled: asBool(j['totp_enabled']),
        createdAt: asDate(j['created_at']),
        prefs: asMap(j['prefs']),
      );

  String get firstName {
    final n = name.trim();
    if (n.isEmpty) return email.split('@').first;
    return n.split(RegExp(r'\s+')).first;
  }

  User copyWith({String? name, bool? totpEnabled, Map<String, dynamic>? prefs}) => User(
        id: id,
        email: email,
        name: name ?? this.name,
        terminalId: terminalId,
        totpEnabled: totpEnabled ?? this.totpEnabled,
        createdAt: createdAt,
        prefs: prefs ?? this.prefs,
      );
}

class Chat {
  final String id;
  final String title;
  final String origin; // terminal | mobile
  final String? deviceId;
  final DateTime? updatedAt;
  final String lastMessage;

  const Chat({
    required this.id,
    required this.title,
    required this.origin,
    this.deviceId,
    this.updatedAt,
    this.lastMessage = '',
  });

  bool get isTerminal => origin == 'terminal';

  factory Chat.fromJson(Map<String, dynamic> j) {
    final lm = j['last_message'];
    String last = '';
    if (lm is Map) {
      last = asStr(lm['content']);
    } else if (lm != null) {
      last = lm.toString();
    }
    return Chat(
      id: asStr(j['id']),
      title: asStr(j['title'], 'Sohbet'),
      origin: asStr(j['origin'], 'mobile'),
      deviceId: j['device_id']?.toString(),
      updatedAt: asDate(j['updated_at']),
      lastMessage: last,
    );
  }
}

class Message {
  final int seq;
  final String id;
  final String role; // user | assistant | system | tool | event
  final String content;
  final String kind; // text | file | task | permission | preview | status
  final Map<String, dynamic> meta;
  final DateTime? createdAt;
  final String source; // terminal | mobile
  final bool pending;

  const Message({
    required this.seq,
    required this.id,
    required this.role,
    required this.content,
    this.kind = 'text',
    this.meta = const {},
    this.createdAt,
    this.source = 'mobile',
    this.pending = false,
  });

  factory Message.fromJson(Map<String, dynamic> j) => Message(
        seq: asInt(j['seq']),
        id: asStr(j['id'], asStr(j['seq'])),
        role: asStr(j['role'], 'assistant'),
        content: asStr(j['content']),
        kind: asStr(j['kind'], 'text'),
        meta: asMap(j['meta']),
        createdAt: asDate(j['created_at']),
        source: asStr(j['source'], 'terminal'),
      );

  Message copyWith({Map<String, dynamic>? meta}) => Message(
        seq: seq,
        id: id,
        role: role,
        content: content,
        kind: kind,
        meta: meta ?? this.meta,
        createdAt: createdAt,
        source: source,
        pending: pending,
      );
}

class Device {
  final String id;
  final String client; // cli | mobile | web
  final String name;
  final bool online;
  final DateTime? lastSeen;
  final String cwd;
  final bool current;

  const Device({
    required this.id,
    required this.client,
    required this.name,
    this.online = false,
    this.lastSeen,
    this.cwd = '',
    this.current = false,
  });

  bool get isTerminal => client == 'cli' || client == 'terminal';

  factory Device.fromJson(Map<String, dynamic> j) => Device(
        id: asStr(j['id']),
        client: asStr(j['client'], 'cli'),
        name: asStr(j['device_name'], asStr(j['name'], 'Cihaz')),
        online: asBool(j['online']),
        lastSeen: asDate(j['last_seen']),
        cwd: asStr(j['cwd']),
        current: asBool(j['current']),
      );
}

class TaskItem {
  final String id;
  final String prompt;
  final DateTime? runAt;
  final String repeat;
  final String status;
  final String? chatId;
  final String? deviceId;
  final String timezone;
  final String result;

  const TaskItem({
    required this.id,
    required this.prompt,
    this.runAt,
    this.repeat = 'none',
    this.status = 'scheduled',
    this.chatId,
    this.deviceId,
    this.timezone = 'Europe/Istanbul',
    this.result = '',
  });

  factory TaskItem.fromJson(Map<String, dynamic> j) => TaskItem(
        id: asStr(j['id']),
        prompt: asStr(j['prompt']),
        runAt: asDate(j['run_at']),
        repeat: asStr(j['repeat'], 'none'),
        status: asStr(j['status'], 'scheduled'),
        chatId: j['chat_id']?.toString(),
        deviceId: j['device_id']?.toString(),
        timezone: asStr(j['timezone'], 'Europe/Istanbul'),
        result: asStr(j['result']),
      );
}

class NotificationItem {
  final String id;
  final String title;
  final String body;
  final DateTime? createdAt;
  final bool read;
  final String kind;

  const NotificationItem({
    required this.id,
    required this.title,
    required this.body,
    this.createdAt,
    this.read = false,
    this.kind = 'info',
  });

  factory NotificationItem.fromJson(Map<String, dynamic> j) => NotificationItem(
        id: asStr(j['id']),
        title: asStr(j['title'], 'QJar~Coder'),
        body: asStr(j['body'], asStr(j['content'], asStr(j['message']))),
        createdAt: asDate(j['created_at']),
        read: asBool(j['read']) || j['read_at'] != null,
        kind: asStr(j['kind'], 'info'),
      );
}

class MemoryItem {
  final String id;
  final String key;
  final String value;
  const MemoryItem({required this.id, required this.key, required this.value});
  factory MemoryItem.fromJson(Map<String, dynamic> j) =>
      MemoryItem(id: asStr(j['id'], asStr(j['key'])), key: asStr(j['key']), value: asStr(j['value']));
}

class PromptItem {
  final String id;
  final String title;
  final String body;
  const PromptItem({required this.id, required this.title, required this.body});
  factory PromptItem.fromJson(Map<String, dynamic> j) =>
      PromptItem(id: asStr(j['id']), title: asStr(j['title']), body: asStr(j['body']));
}

/// A file shared in some chat (aggregated for the Files tab).
class SharedFile {
  final Message message;
  final Chat chat;
  const SharedFile(this.message, this.chat);
  String get name => asStr(message.meta['name'], message.content);
  int get size => asInt(message.meta['size']);
  String get url => asStr(message.meta['url']);
  String get mime => asStr(message.meta['mime'], 'application/octet-stream');
  String get host => asStr(message.meta['host']);
}

String formatBytes(int b) {
  if (b <= 0) return '—';
  const u = ['B', 'KB', 'MB', 'GB'];
  double v = b.toDouble();
  int i = 0;
  while (v >= 1024 && i < u.length - 1) {
    v /= 1024;
    i++;
  }
  return '${v.toStringAsFixed(v >= 100 || i == 0 ? 0 : 1)} ${u[i]}';
}
