import 'dart:async';

import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api.dart';
import '../../core/app_state.dart';
import '../../core/models.dart';
import '../theme.dart';
import '../widgets/code_view.dart';
import '../widgets/file_card.dart';
import '../widgets/glass.dart';
import '../widgets/mascot.dart';

class ChatDetailScreen extends StatefulWidget {
  const ChatDetailScreen({super.key, required this.chat});
  final Chat chat;
  @override
  State<ChatDetailScreen> createState() => _ChatDetailScreenState();
}

class _ChatDetailScreenState extends State<ChatDetailScreen> {
  final _input = TextEditingController();
  final _scroll = ScrollController();
  final List<Message> _msgs = [];
  int _lastSeq = 0;
  bool _loading = true;
  bool _sending = false;
  bool _aiTyping = false;
  String? _error;
  StreamSubscription<LiveEvent>? _sub;
  Timer? _fallback;
  bool _fetching = false;
  late Chat chat = widget.chat;

  @override
  void initState() {
    super.initState();
    _load();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      final app = context.appRead;
      _sub = app.live?.stream.listen((e) {
        if (e.type == 'message') {
          final cid = asStr(e.data['chat_id'], asStr(asMap(e.data['message'])['chat_id']));
          if (cid.isEmpty || cid == chat.id) _fetchNew();
        } else if (e.type == 'tick') {
          _fetchNew();
        }
      });
      // Safety net polling even when long-poll is healthy (cheap `after=` query).
      if (app.liveEnabled) {
        _fallback = Timer.periodic(const Duration(seconds: 6), (_) => _fetchNew());
      }
    });
  }

  @override
  void dispose() {
    _sub?.cancel();
    _fallback?.cancel();
    _input.dispose();
    _scroll.dispose();
    super.dispose();
  }

  Future<void> _load() async {
    try {
      final m = await context.appRead.api.messages(chat.id);
      if (!mounted) return;
      setState(() {
        _msgs
          ..clear()
          ..addAll(m);
        _lastSeq = m.fold(0, (a, b) => b.seq > a ? b.seq : a);
        _loading = false;
        _error = null;
      });
      _toBottom(jump: true);
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() {
        _loading = false;
        _error = e.message;
      });
    }
  }

  Future<void> _fetchNew() async {
    if (_fetching || !mounted) return;
    _fetching = true;
    try {
      final m = await context.appRead.api.messages(chat.id, after: _lastSeq);
      if (!mounted || m.isEmpty) return;
      setState(() {
        for (final x in m) {
          _msgs.removeWhere((p) => p.pending && p.role == x.role && p.content == x.content);
          final i = _msgs.indexWhere((p) => (p.seq == x.seq && x.seq != 0) || (p.id == x.id && x.id.isNotEmpty));
          if (i >= 0) {
            _msgs[i] = x;
          } else {
            _msgs.add(x);
          }
          if (x.seq > _lastSeq) _lastSeq = x.seq;
        }
      });
      _toBottom();
    } catch (_) {
    } finally {
      _fetching = false;
    }
  }

  void _toBottom({bool jump = false}) {
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!_scroll.hasClients) return;
      final max = _scroll.position.maxScrollExtent;
      if (jump) {
        _scroll.jumpTo(max);
      } else {
        _scroll.animateTo(max, duration: const Duration(milliseconds: 350), curve: Curves.easeOutCubic);
      }
    });
  }

  Future<void> _send() async {
    final text = _input.text.trim();
    if (text.isEmpty || _sending) return;
    final app = context.appRead;
    HapticFeedback.lightImpact();
    final pending = Message(
      seq: 0,
      id: 'local-${DateTime.now().microsecondsSinceEpoch}',
      role: 'user',
      content: text,
      source: 'mobile',
      createdAt: DateTime.now(),
      pending: true,
    );
    setState(() {
      _sending = true;
      _msgs.add(pending);
      _input.clear();
    });
    _toBottom();
    try {
      final sent = await app.api.sendMessage(chat.id, text,
          kind: 'text', meta: chat.isTerminal ? {'target': 'terminal', 'device_id': chat.deviceId} : null);
      if (!mounted) return;
      setState(() {
        final i = _msgs.indexOf(pending);
        if (sent != null && i >= 0) {
          _msgs[i] = sent;
          if (sent.seq > _lastSeq) _lastSeq = sent.seq;
        }
        _sending = false;
      });
      if (!chat.isTerminal) await _askAi();
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() {
        _msgs.remove(pending);
        _input.text = text;
        _sending = false;
      });
      toast(context, e.message, error: true);
    }
  }

  /// Mobile-only chats talk to the backend AI proxy directly.
  Future<void> _askAi() async {
    final app = context.appRead;
    setState(() => _aiTyping = true);
    _toBottom();
    try {
      final hist = _msgs
          .where((m) => m.kind == 'text' && (m.role == 'user' || m.role == 'assistant'))
          .toList();
      final recent = hist.length > 20 ? hist.sublist(hist.length - 20) : hist;
      final name = app.user?.firstName ?? '';
      final system = app.lang == 'tr'
          ? 'Sen QJar~Coder (QJC) adlı yardımsever bir yazılım asistanısın. Kullanıcının adı $name; ona adıyla hitap et. Türkçe, net ve samimi yanıt ver. Kod bloklarını ``` ile yaz.'
          : 'You are QJar~Coder (QJC), a helpful coding assistant. The user\'s name is $name; address them by name. Be concise and warm. Use ``` code fences.';
      final reply = await app.api.aiChat(recent.map((m) => {'role': m.role, 'content': m.content}).toList(), system: system);
      if (reply.trim().isNotEmpty) {
        final saved = await app.api.sendMessage(chat.id, reply, role: 'assistant');
        if (!mounted) return;
        setState(() {
          final m = saved ??
              Message(seq: 0, id: 'ai-${DateTime.now().millisecondsSinceEpoch}', role: 'assistant', content: reply, createdAt: DateTime.now());
          if (!_msgs.any((x) => x.id == m.id && m.seq != 0)) _msgs.add(m);
          if (m.seq > _lastSeq) _lastSeq = m.seq;
        });
      }
    } on ApiException catch (e) {
      if (mounted) toast(context, e.message, error: true);
    } finally {
      if (mounted) setState(() => _aiTyping = false);
      _toBottom();
    }
  }

  Future<void> _decide(Message m, bool approve) async {
    final rid = asStr(m.meta['request_id']);
    if (rid.isEmpty) return;
    HapticFeedback.mediumImpact();
    final i = _msgs.indexOf(m);
    setState(() {
      if (i >= 0) _msgs[i] = m.copyWith(meta: {...m.meta, 'status': approve ? 'approved' : 'denied'});
    });
    try {
      await context.appRead.api.permissionDecision(rid, approve);
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() {
        if (i >= 0) _msgs[i] = m;
      });
      toast(context, e.message, error: true);
    }
  }

  Map<String, dynamic>? get _status {
    for (final m in _msgs.reversed) {
      if (m.kind == 'status') return m.meta;
    }
    return null;
  }

  Future<void> _rename() async {
    final c = TextEditingController(text: chat.title);
    final ok = await showGlassSheet<bool>(context, (ctx) => Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          Text(ctx.t('rename'), style: displayStyle(22)),
          const SizedBox(height: 14),
          GlassField(controller: c, hint: ctx.t('title'), autofocus: true),
          const SizedBox(height: 16),
          GradientButton(label: ctx.t('save'), onPressed: () => Navigator.of(ctx).pop(true)),
        ]));
    if (ok != true || !mounted) return;
    try {
      await context.appRead.api.renameChat(chat.id, c.text.trim());
      setState(() => chat = Chat(
          id: chat.id, title: c.text.trim(), origin: chat.origin, deviceId: chat.deviceId, updatedAt: chat.updatedAt, lastMessage: chat.lastMessage));
    } on ApiException catch (e) {
      if (mounted) toast(context, e.message, error: true);
    }
  }

  Future<void> _delete() async {
    try {
      await context.appRead.api.deleteChat(chat.id);
      if (mounted) Navigator.of(context).pop();
    } on ApiException catch (e) {
      if (mounted) toast(context, e.message, error: true);
    }
  }

  @override
  Widget build(BuildContext context) {
    final app = context.app;
    final acc = AccentScope.of(context);
    final online = app.deviceOnline(chat.deviceId);
    final st = _status;
    final visible = _msgs.where((m) => m.kind != 'status').toList();
    return Scaffold(
      backgroundColor: QC.bg,
      resizeToAvoidBottomInset: true,
      body: DottedBackground(
        child: SafeArea(
          child: Column(children: [
            // header
            Padding(
              padding: const EdgeInsets.fromLTRB(12, 8, 8, 6),
              child: Row(children: [
                GlassIconButton(icon: Icons.arrow_back_ios_new_rounded, size: 42, onTap: () => Navigator.of(context).maybePop()),
                const SizedBox(width: 12),
                Expanded(
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Text(chat.title, maxLines: 1, overflow: TextOverflow.ellipsis, style: displayStyle(19)),
                    const SizedBox(height: 2),
                    Row(children: [
                      Icon(chat.isTerminal ? Icons.terminal_rounded : Icons.chat_bubble_outline_rounded, size: 13, color: QC.muted),
                      const SizedBox(width: 5),
                      Flexible(
                        child: Text(
                          chat.isTerminal
                              ? '${context.t('terminal_chat')} · ${online ? context.t('online') : context.t('offline')}'
                              : context.t('mobile_chat'),
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          style: TextStyle(color: chat.isTerminal && online ? QC.success : QC.muted, fontSize: 12.5),
                        ),
                      ),
                      const SizedBox(width: 8),
                      _LiveBadge(live: app.live),
                    ]),
                  ]),
                ),
                PopupMenuButton<String>(
                  icon: const Icon(Icons.more_horiz_rounded, color: QC.text),
                  color: QC.surface2,
                  onSelected: (v) => v == 'rename' ? _rename() : _delete(),
                  itemBuilder: (c) => [
                    PopupMenuItem(value: 'rename', child: Text(c.t('rename'))),
                    PopupMenuItem(value: 'delete', child: Text(c.t('delete'), style: const TextStyle(color: QC.red))),
                  ],
                ),
              ]),
            ),
            if (chat.isTerminal || st != null)
              Padding(padding: const EdgeInsets.fromLTRB(14, 2, 14, 6), child: AgentStatusCard(meta: st, online: online)),
            Expanded(
              child: _loading
                  ? const Center(child: PixelMascot(state: MascotState.think, size: 90))
                  : _error != null && _msgs.isEmpty
                      ? Center(
                          child: EmptyState(
                            image: 'assets/anim/write_float.webp',
                            title: context.t('error'),
                            sub: _error!,
                            action: GlassButton(label: context.t('retry'), onPressed: _load),
                          ),
                        )
                      : ListView.builder(
                          controller: _scroll,
                          padding: const EdgeInsets.fromLTRB(14, 8, 14, 16),
                          itemCount: visible.length + (_aiTyping ? 1 : 0),
                          itemBuilder: (c, i) {
                            if (i >= visible.length) return const _TypingRow();
                            final m = visible[i];
                            return _MessageView(
                              key: ValueKey('m-${m.id}-${m.seq}'),
                              m: m,
                              onDecision: (ok) => _decide(m, ok),
                            );
                          },
                        ),
            ),
            // composer
            Padding(
              padding: const EdgeInsets.fromLTRB(12, 4, 12, 10),
              child: Glass(
                radius: 26,
                strong: true,
                padding: const EdgeInsets.fromLTRB(16, 4, 6, 4),
                child: Row(crossAxisAlignment: CrossAxisAlignment.end, children: [
                  Expanded(
                    child: TextField(
                      key: const Key('composer'),
                      controller: _input,
                      minLines: 1,
                      maxLines: 5,
                      textInputAction: TextInputAction.newline,
                      style: const TextStyle(fontSize: 15.5),
                      decoration: InputDecoration(
                        border: InputBorder.none,
                        hintText: chat.isTerminal ? context.t('type_task') : context.t('type_message'),
                        hintStyle: const TextStyle(color: QC.dim),
                        contentPadding: const EdgeInsets.symmetric(vertical: 14),
                      ),
                    ),
                  ),
                  Padding(
                    padding: const EdgeInsets.only(bottom: 4),
                    child: GestureDetector(
                      key: const Key('send'),
                      onTap: _send,
                      child: Container(
                        width: 44,
                        height: 44,
                        decoration: BoxDecoration(
                          shape: BoxShape.circle,
                          gradient: acc.gradient,
                          boxShadow: [BoxShadow(color: acc.glow.withValues(alpha: 0.5), blurRadius: 16)],
                        ),
                        child: _sending
                            ? const Padding(padding: EdgeInsets.all(12), child: CircularProgressIndicator(strokeWidth: 2, color: Colors.black))
                            : Icon(chat.isTerminal ? Icons.rocket_launch_rounded : Icons.arrow_upward_rounded,
                                color: const Color(0xFF1A0A00), size: 22),
                      ),
                    ),
                  ),
                ]),
              ),
            ),
          ]),
        ),
      ),
    );
  }
}

class _LiveBadge extends StatelessWidget {
  const _LiveBadge({required this.live});
  final LiveEvents? live;
  @override
  Widget build(BuildContext context) {
    if (live == null) return const SizedBox.shrink();
    return StreamBuilder<LiveEvent>(
      stream: live!.stream.where((e) => e.type == 'mode'),
      builder: (c, _) {
        final ok = live!.longPollOk;
        return PillTag(ok ? c.t('live') : c.t('polling'), color: ok ? QC.success : QC.orange2, icon: ok ? Icons.bolt_rounded : Icons.sync_rounded);
      },
    );
  }
}

/// Animated agent status (mascot acts out think/write/error/fix/success).
class AgentStatusCard extends StatelessWidget {
  const AgentStatusCard({super.key, required this.meta, required this.online});
  final Map<String, dynamic>? meta;
  final bool online;

  @override
  Widget build(BuildContext context) {
    final raw = asStr(meta?['agent_state'], online ? 'idle' : 'sleep');
    final st = mascotStateFrom(raw);
    final task = asStr(meta?['task']);
    final pRaw = meta?['progress'];
    double? progress;
    if (pRaw is num) progress = (pRaw > 1 ? pRaw / 100 : pRaw).toDouble().clamp(0, 1);
    final label = context.t('agent_${raw == 'code' ? 'write' : raw}');
    String? bubble;
    switch (st) {
      case MascotState.think:
        bubble = context.t('bubble_think');
      case MascotState.error:
        bubble = context.t('bubble_error');
      case MascotState.success:
        bubble = context.t('bubble_success');
      case MascotState.write:
        bubble = context.t('bubble_write');
      default:
        bubble = null;
    }
    final color = st == MascotState.error ? QC.red : (st == MascotState.success ? QC.success : AccentScope.of(context).a);
    return Glass(
      radius: 22,
      padding: const EdgeInsets.fromLTRB(8, 8, 14, 10),
      borderColor: color.withValues(alpha: 0.25),
      child: Row(children: [
        PixelMascot(state: st, size: 62),
        const SizedBox(width: 8),
        Expanded(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, mainAxisSize: MainAxisSize.min, children: [
            Row(children: [
              Text(label, style: TextStyle(fontWeight: FontWeight.w700, color: color)),
              if (bubble != null) ...[
                const SizedBox(width: 8),
                Flexible(
                  child: Text('“$bubble”',
                      maxLines: 1, overflow: TextOverflow.ellipsis, style: const TextStyle(color: QC.muted, fontSize: 12, fontStyle: FontStyle.italic)),
                ),
              ],
            ]),
            if (task.isNotEmpty) ...[
              const SizedBox(height: 3),
              Text(task, maxLines: 2, overflow: TextOverflow.ellipsis, style: monoStyle(12, color: QC.text.withValues(alpha: 0.85))),
            ],
            if (progress != null) ...[
              const SizedBox(height: 8),
              ClipRRect(
                borderRadius: BorderRadius.circular(4),
                child: LinearProgressIndicator(
                  value: progress,
                  minHeight: 5,
                  color: color,
                  backgroundColor: Colors.white.withValues(alpha: 0.08),
                ),
              ),
            ],
          ]),
        ),
      ]),
    );
  }
}

class _TypingRow extends StatelessWidget {
  const _TypingRow();
  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.symmetric(vertical: 6),
        child: Row(children: [
          const PixelMascot(state: MascotState.think, size: 44),
          const SizedBox(width: 6),
          SpeechBubble(text: context.t('ai_thinking')),
        ]),
      );
}

class _MessageView extends StatelessWidget {
  const _MessageView({super.key, required this.m, required this.onDecision});
  final Message m;
  final ValueChanged<bool> onDecision;

  @override
  Widget build(BuildContext context) {
    switch (m.kind) {
      case 'file':
        return Padding(
          padding: const EdgeInsets.symmetric(vertical: 6),
          child: FileCard(
            name: asStr(m.meta['name'], m.content),
            size: asInt(m.meta['size']),
            url: asStr(m.meta['url']),
            mime: asStr(m.meta['mime'], 'application/octet-stream'),
            host: asStr(m.meta['host']),
          ),
        );
      case 'permission':
        return Padding(padding: const EdgeInsets.symmetric(vertical: 6), child: PermissionCard(meta: m.meta, content: m.content, onDecision: onDecision));
      case 'preview':
        return Padding(
          padding: const EdgeInsets.symmetric(vertical: 6),
          child: CodeCard(
            code: asStr(m.meta['code'], m.content),
            language: asStr(m.meta['language']),
            filename: asStr(m.meta['filename']),
          ),
        );
      case 'task':
        return Padding(
          padding: const EdgeInsets.symmetric(vertical: 6),
          child: Glass(
            radius: 18,
            padding: const EdgeInsets.all(12),
            tint: QC.violet,
            child: Row(children: [
              const Icon(Icons.rocket_launch_rounded, color: Color(0xFFC4B5FD), size: 20),
              const SizedBox(width: 10),
              Expanded(child: Text(m.content, style: const TextStyle(fontSize: 14))),
            ]),
          ),
        );
    }
    if (m.role == 'system' || m.role == 'event' || m.role == 'tool') {
      return Padding(
        padding: const EdgeInsets.symmetric(vertical: 6),
        child: Center(
          child: Container(
            padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
            decoration: BoxDecoration(
              color: Colors.white.withValues(alpha: 0.05),
              borderRadius: BorderRadius.circular(12),
              border: Border.all(color: Colors.white.withValues(alpha: 0.06)),
            ),
            child: Text(m.content, textAlign: TextAlign.center, style: monoStyle(11.5, color: QC.muted)),
          ),
        ),
      );
    }
    final mine = m.role == 'user';
    final acc = AccentScope.of(context);
    final parts = _splitFences(m.content);
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 5),
      child: Row(
        mainAxisAlignment: mine ? MainAxisAlignment.end : MainAxisAlignment.start,
        crossAxisAlignment: CrossAxisAlignment.end,
        children: [
          if (!mine) ...[const PixelMascot(state: MascotState.idle, size: 30, glow: false, animate: false), const SizedBox(width: 6)],
          Flexible(
            child: ConstrainedBox(
              constraints: BoxConstraints(maxWidth: MediaQuery.of(context).size.width * 0.8),
              child: mine
                  ? Container(
                      padding: const EdgeInsets.fromLTRB(14, 10, 14, 10),
                      decoration: BoxDecoration(
                        gradient: LinearGradient(colors: [acc.a.withValues(alpha: 0.95), acc.b.withValues(alpha: 0.85)]),
                        borderRadius: const BorderRadius.only(
                          topLeft: Radius.circular(20),
                          topRight: Radius.circular(20),
                          bottomLeft: Radius.circular(20),
                          bottomRight: Radius.circular(6),
                        ),
                        boxShadow: [BoxShadow(color: acc.glow.withValues(alpha: 0.25), blurRadius: 14, offset: const Offset(0, 4))],
                      ),
                      child: Column(crossAxisAlignment: CrossAxisAlignment.end, children: [
                        SelectableText(m.content, style: const TextStyle(color: Color(0xFF1A0A00), fontSize: 15, height: 1.4)),
                        const SizedBox(height: 3),
                        Row(mainAxisSize: MainAxisSize.min, children: [
                          Icon(m.source == 'terminal' ? Icons.terminal_rounded : Icons.phone_iphone_rounded,
                              size: 11, color: const Color(0x991A0A00)),
                          const SizedBox(width: 3),
                          if (m.pending)
                            const Icon(Icons.schedule_rounded, size: 11, color: Color(0x991A0A00))
                          else
                            const Icon(Icons.done_all_rounded, size: 12, color: Color(0x991A0A00)),
                        ]),
                      ]),
                    )
                  : Glass(
                      radius: 20,
                      padding: const EdgeInsets.fromLTRB(14, 10, 14, 10),
                      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                        for (final p in parts)
                          if (p.$1 == null)
                            SelectableText(p.$2.trim(), style: const TextStyle(fontSize: 15, height: 1.45))
                          else
                            Padding(padding: const EdgeInsets.symmetric(vertical: 6), child: CodeCard(code: p.$2, language: p.$1!)),
                      ]),
                    ),
            ),
          ),
        ],
      ),
    );
  }
}

/// Splits ``` fenced blocks: (language|null, text).
List<(String?, String)> _splitFences(String s) {
  final out = <(String?, String)>[];
  final re = RegExp(r'```([\w+-]*)\n([\s\S]*?)```');
  int i = 0;
  for (final m in re.allMatches(s)) {
    if (m.start > i) out.add((null, s.substring(i, m.start)));
    out.add((m.group(1) ?? '', m.group(2)!.trimRight()));
    i = m.end;
  }
  if (i < s.length) out.add((null, s.substring(i)));
  return out.where((e) => e.$1 != null || e.$2.trim().isNotEmpty).toList();
}

class PermissionCard extends StatelessWidget {
  const PermissionCard({super.key, required this.meta, required this.content, required this.onDecision});
  final Map<String, dynamic> meta;
  final String content;
  final ValueChanged<bool> onDecision;

  @override
  Widget build(BuildContext context) {
    final status = asStr(meta['status'], 'pending');
    final action = asStr(meta['action'], 'run_command');
    final cmd = asStr(meta['command']);
    final path = asStr(meta['path']);
    final pending = status == 'pending';
    final color = status == 'approved' ? QC.success : (status == 'denied' ? QC.red : QC.orange2);
    return Glass(
      radius: 22,
      padding: const EdgeInsets.all(14),
      borderColor: color.withValues(alpha: 0.4),
      tint: color,
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        Row(children: [
          Icon(Icons.shield_moon_rounded, color: color, size: 20),
          const SizedBox(width: 8),
          Expanded(child: Text(context.t('permission_req'), style: const TextStyle(fontWeight: FontWeight.w700))),
          PillTag(
            pending ? context.t('pending') : (status == 'approved' ? context.t('approved') : context.t('denied')),
            color: color,
          ),
        ]),
        const SizedBox(height: 8),
        if (content.isNotEmpty) Text(content, style: const TextStyle(color: QC.muted, fontSize: 13.5)),
        const SizedBox(height: 8),
        Container(
          padding: const EdgeInsets.all(10),
          decoration: BoxDecoration(color: Colors.black.withValues(alpha: 0.35), borderRadius: BorderRadius.circular(12)),
          child: Text(
            cmd.isNotEmpty ? '\$ $cmd' : (path.isNotEmpty ? '$action → $path' : action),
            style: monoStyle(12.5, color: QC.orange2),
          ),
        ),
        if (pending) ...[
          const SizedBox(height: 12),
          Row(children: [
            Expanded(
              child: GlassButton(
                key: const Key('perm_deny'),
                label: context.t('deny'),
                icon: Icons.close_rounded,
                height: 44,
                color: QC.red,
                onPressed: () => onDecision(false),
              ),
            ),
            const SizedBox(width: 10),
            Expanded(
              child: GradientButton(
                key: const Key('perm_approve'),
                label: context.t('approve'),
                icon: Icons.check_rounded,
                height: 44,
                onPressed: () => onDecision(true),
              ),
            ),
          ]),
        ],
      ]),
    );
  }
}
