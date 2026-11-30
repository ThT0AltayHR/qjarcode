import 'dart:async';

import 'package:material_ui/material_ui.dart';

import '../../core/api.dart';
import '../../core/app_state.dart';
import '../../core/models.dart';
import '../../core/notifications.dart';
import '../theme.dart';
import '../widgets/glass.dart';
import '../widgets/mascot.dart';
import 'chat_detail_screen.dart';
import 'pair_screen.dart';
import 'qr_scan_screen.dart';

class ChatsScreen extends StatefulWidget {
  const ChatsScreen({super.key});
  @override
  State<ChatsScreen> createState() => _ChatsScreenState();
}

class _ChatsScreenState extends State<ChatsScreen> {
  List<Chat> _chats = [];
  bool _loading = true;
  String? _error;
  String _q = '';
  StreamSubscription<LiveEvent>? _sub;
  DateTime _lastFetch = DateTime(2000);
  final _search = TextEditingController();

  @override
  void initState() {
    super.initState();
    _load();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      final live = context.appRead.live;
      _sub = live?.stream.listen((e) {
        if (e.type == 'chat' || e.type == 'message' || e.type == 'device') {
          _load(silent: true);
          if (e.type == 'device' && mounted) context.appRead.refreshDevices();
        } else if (e.type == 'tick' && DateTime.now().difference(_lastFetch).inSeconds > 9) {
          _load(silent: true);
        }
      });
    });
  }

  @override
  void dispose() {
    _sub?.cancel();
    _search.dispose();
    super.dispose();
  }

  Future<void> _load({bool silent = false}) async {
    _lastFetch = DateTime.now();
    if (!silent) setState(() => _loading = _chats.isEmpty);
    try {
      final c = await context.appRead.api.chats();
      c.sort((a, b) => (b.updatedAt ?? DateTime(2000)).compareTo(a.updatedAt ?? DateTime(2000)));
      if (!mounted) return;
      setState(() {
        _chats = c;
        _loading = false;
        _error = null;
      });
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() {
        _loading = false;
        _error = e.message;
      });
    }
  }

  Future<void> _newChat() async {
    final app = context.appRead;
    final ctrl = TextEditingController();
    String? deviceId;
    final terminals = app.terminals;
    final res = await showGlassSheet<bool>(context, (c) {
      return StatefulBuilder(builder: (c, setS) {
        return Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          Text(c.t('new_chat'), style: displayStyle(22)),
          const SizedBox(height: 14),
          GlassField(controller: ctrl, hint: c.t('title'), icon: Icons.edit_rounded, autofocus: true),
          if (terminals.isNotEmpty) ...[
            const SizedBox(height: 14),
            Wrap(spacing: 8, runSpacing: 8, children: [
              ChoiceChip(
                label: Text(c.t('mobile_chat')),
                avatar: const Icon(Icons.chat_bubble_outline_rounded, size: 16),
                selected: deviceId == null,
                onSelected: (_) => setS(() => deviceId = null),
              ),
              for (final d in terminals)
                ChoiceChip(
                  label: Text(d.name),
                  avatar: Icon(Icons.terminal_rounded, size: 16, color: d.online ? QC.success : QC.muted),
                  selected: deviceId == d.id,
                  onSelected: (_) => setS(() => deviceId = d.id),
                ),
            ]),
          ],
          const SizedBox(height: 18),
          GradientButton(label: c.t('new_chat'), icon: Icons.add_rounded, onPressed: () => Navigator.of(c).pop(true)),
        ]);
      });
    });
    if (res != true || !mounted) return;
    try {
      final title = ctrl.text.trim().isEmpty ? (app.lang == 'tr' ? 'Yeni sohbet' : 'New chat') : ctrl.text.trim();
      final chat = await app.api.createChat(title, origin: deviceId == null ? 'mobile' : 'terminal', deviceId: deviceId);
      if (!mounted) return;
      await Navigator.of(context).push(MaterialPageRoute(builder: (_) => ChatDetailScreen(chat: chat)));
      _load(silent: true);
    } on ApiException catch (e) {
      if (mounted) toast(context, e.message, error: true);
    }
  }

  @override
  Widget build(BuildContext context) {
    final app = context.app;
    final name = app.user?.firstName ?? '';
    final list = _q.isEmpty
        ? _chats
        : _chats.where((c) => '${c.title} ${c.lastMessage}'.toLowerCase().contains(_q.toLowerCase())).toList();
    final hasTerminal = app.terminals.isNotEmpty;
    return SafeArea(
      bottom: false,
      child: RefreshIndicator(
        color: AccentScope.of(context).a,
        backgroundColor: QC.surface2,
        onRefresh: () async {
          await Future.wait([_load(silent: true), app.refreshDevices()]);
        },
        child: CustomScrollView(
          physics: const AlwaysScrollableScrollPhysics(parent: BouncingScrollPhysics()),
          slivers: [
            SliverPadding(
              padding: const EdgeInsets.fromLTRB(20, 12, 20, 0),
              sliver: SliverToBoxAdapter(
                child: Row(children: [
                  Expanded(
                    child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                      GradientText(context.t('hello', {'name': name}), style: displayStyle(30)),
                      const SizedBox(height: 4),
                      Text(context.t('hello_sub'), style: const TextStyle(color: QC.muted, fontSize: 15)),
                    ]),
                  ),
                  GlassIconButton(
                    icon: Icons.qr_code_scanner_rounded,
                    tooltip: context.t('scan_qr'),
                    onTap: () => Navigator.of(context).push(MaterialPageRoute(builder: (_) => const QrScanScreen())),
                  ),
                  const SizedBox(width: 10),
                  GlassIconButton(key: const Key('new_chat'), icon: Icons.add_rounded, tooltip: context.t('new_chat'), onTap: _newChat),
                ]),
              ),
            ),
            SliverPadding(
              padding: const EdgeInsets.fromLTRB(20, 18, 20, 6),
              sliver: SliverToBoxAdapter(
                child: _StatusStrip(hasTerminal: hasTerminal),
              ),
            ),
            SliverPadding(
              padding: const EdgeInsets.fromLTRB(20, 10, 20, 8),
              sliver: SliverToBoxAdapter(
                child: GlassField(
                  controller: _search,
                  hint: context.t('search'),
                  icon: Icons.search_rounded,
                  onChanged: (v) => setState(() => _q = v),
                ),
              ),
            ),
            if (_loading)
              const SliverFillRemaining(hasScrollBody: false, child: Center(child: PixelMascot(state: MascotState.think, size: 90)))
            else if (_error != null && _chats.isEmpty)
              SliverFillRemaining(
                hasScrollBody: false,
                child: Center(
                  child: EmptyState(
                    image: 'assets/anim/write_float.webp',
                    title: context.t('error'),
                    sub: _error!,
                    action: GlassButton(label: context.t('retry'), icon: Icons.refresh_rounded, onPressed: _load),
                  ),
                ),
              )
            else if (list.isEmpty)
              SliverFillRemaining(
                hasScrollBody: false,
                child: Center(
                  child: EmptyState(
                    image: 'assets/anim/write_float.webp',
                    title: context.t('no_chats'),
                    sub: context.t('no_chats_sub'),
                    action: SizedBox(
                      width: 220,
                      child: GradientButton(label: context.t('new_chat'), icon: Icons.add_rounded, onPressed: _newChat),
                    ),
                  ),
                ),
              )
            else
              SliverPadding(
                padding: const EdgeInsets.fromLTRB(16, 4, 16, 130),
                sliver: SliverList.separated(
                  itemCount: list.length,
                  separatorBuilder: (_, _) => const SizedBox(height: 10),
                  itemBuilder: (c, i) => _ChatTile(
                    chat: list[i],
                    online: app.deviceOnline(list[i].deviceId),
                    onTap: () async {
                      await Navigator.of(context).push(MaterialPageRoute(builder: (_) => ChatDetailScreen(chat: list[i])));
                      _load(silent: true);
                    },
                  ),
                ),
              ),
          ],
        ),
      ),
    );
  }
}

class _StatusStrip extends StatelessWidget {
  const _StatusStrip({required this.hasTerminal});
  final bool hasTerminal;
  @override
  Widget build(BuildContext context) {
    final app = context.app;
    final terms = app.terminals;
    final online = terms.where((d) => d.online).toList();
    return Glass(
      radius: 24,
      padding: const EdgeInsets.fromLTRB(12, 12, 14, 12),
      onTap: hasTerminal ? null : () => Navigator.of(context).push(MaterialPageRoute(builder: (_) => const PairScreen())),
      child: Row(children: [
        PixelMascot(state: online.isNotEmpty ? MascotState.write : MascotState.sleep, size: 54),
        const SizedBox(width: 12),
        Expanded(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(
              hasTerminal
                  ? (online.isNotEmpty ? '${online.first.name} · ${context.t('online')}' : '${terms.first.name} · ${context.t('offline')}')
                  : context.t('pair_terminal'),
              style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 15),
              overflow: TextOverflow.ellipsis,
            ),
            const SizedBox(height: 3),
            Text(
              hasTerminal
                  ? (online.isNotEmpty && online.first.cwd.isNotEmpty ? online.first.cwd : context.t('terminal_chat'))
                  : context.t('pair_sub'),
              maxLines: 2,
              overflow: TextOverflow.ellipsis,
              style: hasTerminal && online.isNotEmpty ? monoStyle(12, color: QC.muted) : const TextStyle(color: QC.muted, fontSize: 12.5),
            ),
          ]),
        ),
        if (hasTerminal)
          _OnlineDot(online: online.isNotEmpty)
        else
          Icon(Icons.chevron_right_rounded, color: AccentScope.of(context).a),
      ]),
    );
  }
}

class _OnlineDot extends StatefulWidget {
  const _OnlineDot({required this.online});
  final bool online;
  @override
  State<_OnlineDot> createState() => _OnlineDotState();
}

class _OnlineDotState extends State<_OnlineDot> with SingleTickerProviderStateMixin {
  late final AnimationController _c = AnimationController(vsync: this, duration: const Duration(milliseconds: 1600))..repeat();
  @override
  void dispose() {
    _c.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final col = widget.online ? QC.success : QC.dim;
    return SizedBox(
      width: 18,
      height: 18,
      child: AnimatedBuilder(
        animation: _c,
        builder: (_, _) => Stack(alignment: Alignment.center, children: [
          if (widget.online)
            Container(
              width: 8 + 10 * _c.value,
              height: 8 + 10 * _c.value,
              decoration: BoxDecoration(shape: BoxShape.circle, color: col.withValues(alpha: 0.35 * (1 - _c.value))),
            ),
          Container(width: 9, height: 9, decoration: BoxDecoration(shape: BoxShape.circle, color: col)),
        ]),
      ),
    );
  }
}

class _ChatTile extends StatelessWidget {
  const _ChatTile({required this.chat, required this.online, required this.onTap});
  final Chat chat;
  final bool online;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final acc = AccentScope.of(context);
    final app = context.app;
    final term = chat.isTerminal;
    return Glass(
      radius: 22,
      padding: const EdgeInsets.fromLTRB(14, 14, 12, 14),
      onTap: onTap,
      child: Row(children: [
        Container(
          width: 46,
          height: 46,
          decoration: BoxDecoration(
            borderRadius: BorderRadius.circular(15),
            gradient: LinearGradient(colors: [
              (term ? acc.a : QC.violet).withValues(alpha: 0.28),
              (term ? acc.b : QC.blue).withValues(alpha: 0.10),
            ]),
            border: Border.all(color: (term ? acc.a : QC.violet).withValues(alpha: 0.35)),
          ),
          child: Center(
            child: Text(
              chat.title.isNotEmpty ? chat.title.characters.first.toUpperCase() : '?',
              style: displayStyle(20, color: term ? acc.b : const Color(0xFFC4B5FD)),
            ),
          ),
        ),
        const SizedBox(width: 12),
        Expanded(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Row(children: [
              Expanded(
                child: Text(chat.title,
                    maxLines: 1, overflow: TextOverflow.ellipsis, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 15.5)),
              ),
              Text(relTime(chat.updatedAt, app.lang), style: const TextStyle(color: QC.dim, fontSize: 12)),
            ]),
            const SizedBox(height: 4),
            Text(
              chat.lastMessage.isEmpty ? (term ? context.t('terminal_chat') : context.t('mobile_chat')) : chat.lastMessage,
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              style: const TextStyle(color: QC.muted, fontSize: 13.5),
            ),
          ]),
        ),
        const SizedBox(width: 10),
        // origin badge: terminal icon (with online dot) or chat bubble
        SizedBox(
          width: 34,
          height: 34,
          child: Stack(clipBehavior: Clip.none, children: [
            Container(
              decoration: BoxDecoration(
                color: Colors.white.withValues(alpha: 0.06),
                borderRadius: BorderRadius.circular(11),
                border: Border.all(color: Colors.white.withValues(alpha: 0.08)),
              ),
              child: Center(
                child: Icon(
                  term ? Icons.terminal_rounded : Icons.chat_bubble_outline_rounded,
                  key: Key(term ? 'origin_terminal' : 'origin_mobile'),
                  size: 18,
                  color: term ? acc.b : const Color(0xFFC4B5FD),
                ),
              ),
            ),
            if (term)
              Positioned(
                right: -2,
                top: -2,
                child: Container(
                  width: 11,
                  height: 11,
                  decoration: BoxDecoration(
                    shape: BoxShape.circle,
                    color: online ? QC.success : QC.dim,
                    border: Border.all(color: QC.bg, width: 2),
                  ),
                ),
              ),
          ]),
        ),
      ]),
    );
  }
}
