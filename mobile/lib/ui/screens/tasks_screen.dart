import 'dart:async';

import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api.dart';
import '../../core/app_state.dart';
import '../../core/models.dart';
import '../../core/nlp_time.dart';
import '../theme.dart';
import '../widgets/glass.dart';
import '../widgets/mascot.dart';
import '../widgets/zamanci.dart';

String fmtWhen(DateTime t, String lang) {
  final l = t.toLocal();
  final now = DateTime.now();
  final today = DateTime(now.year, now.month, now.day);
  final d = DateTime(l.year, l.month, l.day);
  final hm = DateFormat('HH:mm').format(l);
  if (d == today) return '${translate2(lang, 'today')} $hm';
  if (d == today.add(const Duration(days: 1))) return '${translate2(lang, 'tomorrow')} $hm';
  return '${DateFormat('d MMM EEE', lang).format(l)} $hm';
}

String translate2(String lang, String k) => lang == 'tr' ? (k == 'today' ? 'Bugün' : 'Yarın') : (k == 'today' ? 'Today' : 'Tomorrow');

class TasksScreen extends StatefulWidget {
  const TasksScreen({super.key});
  @override
  State<TasksScreen> createState() => _TasksScreenState();
}

class _TasksScreenState extends State<TasksScreen> {
  List<TaskItem> _tasks = [];
  bool _loading = true;
  String? _error;
  StreamSubscription<LiveEvent>? _sub;

  @override
  void initState() {
    super.initState();
    _load();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      _sub = context.appRead.live?.stream.where((e) => e.type == 'task').listen((_) => _load(silent: true));
    });
  }

  @override
  void dispose() {
    _sub?.cancel();
    super.dispose();
  }

  Future<void> _load({bool silent = false}) async {
    try {
      final t = await context.appRead.api.tasks();
      t.sort((a, b) => (a.runAt ?? DateTime(3000)).compareTo(b.runAt ?? DateTime(3000)));
      if (!mounted) return;
      setState(() {
        _tasks = t;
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

  Future<void> _create() async {
    final created = await Navigator.of(context).push<bool>(MaterialPageRoute(builder: (_) => const CreateTaskScreen()));
    if (created == true) _load(silent: true);
  }

  Future<void> _delete(TaskItem t) async {
    setState(() => _tasks.remove(t));
    try {
      await context.appRead.api.deleteTask(t.id);
    } on ApiException catch (e) {
      if (mounted) {
        toast(context, e.message, error: true);
        _load(silent: true);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final app = context.app;
    return SafeArea(
      bottom: false,
      child: RefreshIndicator(
        onRefresh: () => _load(silent: true),
        child: CustomScrollView(physics: const AlwaysScrollableScrollPhysics(parent: BouncingScrollPhysics()), slivers: [
          SliverPadding(
            padding: const EdgeInsets.fromLTRB(20, 12, 20, 0),
            sliver: SliverToBoxAdapter(
              child: Row(children: [
                Expanded(
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    GradientText(context.t('scheduled_tasks'), style: displayStyle(28)),
                    const SizedBox(height: 4),
                    Text(context.t('task_note'), style: const TextStyle(color: QC.muted, fontSize: 13)),
                  ]),
                ),
                GlassIconButton(key: const Key('new_task'), icon: Icons.add_alarm_rounded, onTap: _create, tooltip: context.t('new_task')),
              ]),
            ),
          ),
          SliverPadding(
            padding: const EdgeInsets.fromLTRB(20, 16, 20, 4),
            sliver: SliverToBoxAdapter(
              child: Glass(
                radius: 26,
                padding: const EdgeInsets.fromLTRB(6, 6, 16, 6),
                onTap: _create,
                child: Row(children: [
                  SizedBox(width: 110, height: 96, child: Image.asset('assets/anim/zamanci_float.webp', fit: BoxFit.contain)),
                  const SizedBox(width: 8),
                  Expanded(
                    child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                      Text('Zamancı', style: displayStyle(20)),
                      const SizedBox(height: 4),
                      Text(context.t('task_hint'), style: const TextStyle(color: QC.muted, fontSize: 13, height: 1.35)),
                    ]),
                  ),
                ]),
              ),
            ),
          ),
          if (_loading)
            const SliverFillRemaining(hasScrollBody: false, child: Center(child: PixelMascot(state: MascotState.think, size: 80)))
          else if (_tasks.isEmpty)
            SliverFillRemaining(
              hasScrollBody: false,
              child: Center(
                child: Padding(
                  padding: const EdgeInsets.only(bottom: 100),
                  child: Column(mainAxisSize: MainAxisSize.min, children: [
                    const PixelMascot(state: MascotState.sleep, size: 90),
                    Text(_error ?? context.t('no_tasks'), style: displayStyle(20)),
                    const SizedBox(height: 6),
                    Padding(
                      padding: const EdgeInsets.symmetric(horizontal: 40),
                      child: Text(context.t('no_tasks_sub'), textAlign: TextAlign.center, style: const TextStyle(color: QC.muted)),
                    ),
                    const SizedBox(height: 18),
                    SizedBox(width: 220, child: GradientButton(label: context.t('new_task'), icon: Icons.add_rounded, onPressed: _create)),
                  ]),
                ),
              ),
            )
          else
            SliverPadding(
              padding: const EdgeInsets.fromLTRB(16, 10, 16, 130),
              sliver: SliverList.separated(
                itemCount: _tasks.length,
                separatorBuilder: (_, _) => const SizedBox(height: 10),
                itemBuilder: (c, i) {
                  final t = _tasks[i];
                  return Dismissible(
                    key: ValueKey('task-${t.id}'),
                    direction: DismissDirection.endToStart,
                    background: Container(
                      alignment: Alignment.centerRight,
                      padding: const EdgeInsets.only(right: 24),
                      child: const Icon(Icons.delete_outline_rounded, color: QC.red),
                    ),
                    onDismissed: (_) => _delete(t),
                    child: _TaskTile(task: t, lang: app.lang),
                  );
                },
              ),
            ),
        ]),
      ),
    );
  }
}

class _TaskTile extends StatelessWidget {
  const _TaskTile({required this.task, required this.lang});
  final TaskItem task;
  final String lang;
  @override
  Widget build(BuildContext context) {
    final acc = AccentScope.of(context);
    final status = task.status;
    final col = switch (status) {
      'done' => QC.success,
      'failed' => QC.red,
      'started' || 'running' => QC.blue,
      _ => acc.a,
    };
    final label = switch (status) {
      'done' => context.t('done'),
      'failed' => context.t('failed'),
      'started' || 'running' => context.t('started'),
      _ => context.t('scheduled'),
    };
    return Glass(
      radius: 22,
      padding: const EdgeInsets.all(14),
      child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Container(
          width: 50,
          padding: const EdgeInsets.symmetric(vertical: 8),
          decoration: BoxDecoration(
            borderRadius: BorderRadius.circular(14),
            color: col.withValues(alpha: 0.12),
            border: Border.all(color: col.withValues(alpha: 0.35)),
          ),
          child: Column(children: [
            Text(task.runAt != null ? DateFormat('HH:mm').format(task.runAt!.toLocal()) : '--:--', style: monoStyle(13, color: col, w: FontWeight.w700)),
            Text(task.runAt != null ? DateFormat('d MMM', lang).format(task.runAt!.toLocal()) : '', style: const TextStyle(fontSize: 10.5, color: QC.muted)),
          ]),
        ),
        const SizedBox(width: 12),
        Expanded(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(task.prompt, maxLines: 3, overflow: TextOverflow.ellipsis, style: const TextStyle(fontSize: 14.5, height: 1.35)),
            const SizedBox(height: 8),
            Wrap(spacing: 6, runSpacing: 6, children: [
              PillTag(label, color: col),
              if (task.repeat != 'none')
                PillTag(task.repeat == 'daily' ? context.t('repeat_daily') : context.t('repeat_weekly'), color: QC.violet, icon: Icons.repeat_rounded),
              if (task.runAt != null) PillTag(fmtWhen(task.runAt!, lang), color: QC.muted, icon: Icons.schedule_rounded),
            ]),
            if (task.result.isNotEmpty) ...[
              const SizedBox(height: 8),
              Text(task.result, maxLines: 3, overflow: TextOverflow.ellipsis, style: monoStyle(11.5, color: QC.muted)),
            ],
          ]),
        ),
      ]),
    );
  }
}

class CreateTaskScreen extends StatefulWidget {
  const CreateTaskScreen({super.key});
  @override
  State<CreateTaskScreen> createState() => _CreateTaskScreenState();
}

class _CreateTaskScreenState extends State<CreateTaskScreen> {
  final _text = TextEditingController();
  DateTime _at = DateTime.now().add(const Duration(hours: 1));
  bool _autoParsed = false;
  String _repeat = 'none';
  String? _deviceId;
  bool _busy = false;

  @override
  void initState() {
    super.initState();
    final n = DateTime.now().add(const Duration(hours: 1));
    _at = DateTime(n.year, n.month, n.day, n.hour, 0);
  }

  @override
  void dispose() {
    _text.dispose();
    super.dispose();
  }

  void _onText(String v) {
    final p = parseWhen(v);
    setState(() {
      if (p.at != null) {
        _at = p.at!;
        _autoParsed = true;
      } else {
        _autoParsed = false;
      }
      if (p.repeat != null) _repeat = p.repeat!;
    });
  }

  Future<void> _pickDate() async {
    final d = await showDatePicker(
      context: context,
      initialDate: _at,
      firstDate: DateTime.now().subtract(const Duration(days: 1)),
      lastDate: DateTime.now().add(const Duration(days: 365)),
    );
    if (d != null) setState(() => _at = DateTime(d.year, d.month, d.day, _at.hour, _at.minute));
  }

  Future<void> _pickTime() async {
    final t = await showTimePicker(
      context: context,
      initialTime: TimeOfDay.fromDateTime(_at),
      builder: (c, child) => MediaQuery(data: MediaQuery.of(c).copyWith(alwaysUse24HourFormat: true), child: child!),
    );
    if (t != null) setState(() => _at = DateTime(_at.year, _at.month, _at.day, t.hour, t.minute));
  }

  Future<void> _save() async {
    final prompt = _text.text.trim();
    if (prompt.isEmpty) return;
    final app = context.appRead;
    setState(() => _busy = true);
    try {
      await app.api.createTask(prompt, _at, repeat: _repeat, deviceId: _deviceId, timezone: 'Europe/Istanbul');
      if (!mounted) return;
      await showZamanci(context, prompt, fmtWhen(_at, app.lang));
      if (mounted) Navigator.of(context).pop(true);
    } on ApiException catch (e) {
      if (mounted) {
        setState(() => _busy = false);
        toast(context, e.message, error: true);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final app = context.app;
    final acc = AccentScope.of(context);
    return GlassPage(
      title: context.t('new_task'),
      child: ListView(padding: const EdgeInsets.fromLTRB(18, 10, 18, 40), children: [
        Center(child: SizedBox(height: 170, child: Image.asset('assets/images/zamanci.webp', fit: BoxFit.contain))),
        const SizedBox(height: 8),
        GlassField(
          fieldKey: const Key('task_text'),
          controller: _text,
          hint: context.t('task_hint'),
          icon: Icons.edit_note_rounded,
          maxLines: 5,
          onChanged: _onText,
          autofocus: false,
        ),
        AnimatedSwitcher(
          duration: const Duration(milliseconds: 250),
          child: _autoParsed
              ? Padding(
                  key: const ValueKey('parsed'),
                  padding: const EdgeInsets.only(top: 10),
                  child: Row(children: [
                    Icon(Icons.auto_awesome_rounded, size: 16, color: acc.b),
                    const SizedBox(width: 6),
                    Expanded(child: Text(context.t('parsed_time', {'when': fmtWhen(_at, app.lang)}), style: TextStyle(color: acc.b, fontSize: 13))),
                  ]),
                )
              : const SizedBox.shrink(),
        ),
        SectionLabel(context.t('when')),
        Row(children: [
          Expanded(
            child: Glass(
              radius: 18,
              onTap: _pickDate,
              child: Row(children: [
                Icon(Icons.event_rounded, color: acc.b, size: 20),
                const SizedBox(width: 10),
                Expanded(
                  child: Text(DateFormat('d MMM y, EEE', app.lang).format(_at),
                      maxLines: 1, overflow: TextOverflow.ellipsis, style: const TextStyle(fontWeight: FontWeight.w600)),
                ),
              ]),
            ),
          ),
          const SizedBox(width: 10),
          SizedBox(
            width: 124,
            child: Glass(
              radius: 18,
              onTap: _pickTime,
              padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 16),
              child: Row(children: [
                Icon(Icons.access_time_rounded, color: acc.b, size: 20),
                const SizedBox(width: 8),
                Flexible(
                  child: FittedBox(
                    fit: BoxFit.scaleDown,
                    child: Text(DateFormat('HH:mm').format(_at), style: monoStyle(16, w: FontWeight.w700)),
                  ),
                ),
              ]),
            ),
          ),
        ]),
        SectionLabel(context.t('repeat')),
        Glass(
          radius: 18,
          padding: const EdgeInsets.all(4),
          child: Row(children: [
            for (final r in const ['none', 'daily', 'weekly'])
              Expanded(
                child: GestureDetector(
                  onTap: () => setState(() => _repeat = r),
                  child: AnimatedContainer(
                    duration: const Duration(milliseconds: 200),
                    padding: const EdgeInsets.symmetric(vertical: 11),
                    decoration: BoxDecoration(gradient: _repeat == r ? acc.gradient : null, borderRadius: BorderRadius.circular(14)),
                    alignment: Alignment.center,
                    child: Text(context.t('repeat_$r'),
                        style: TextStyle(fontWeight: FontWeight.w700, color: _repeat == r ? const Color(0xFF1A0A00) : QC.muted)),
                  ),
                ),
              ),
          ]),
        ),
        if (app.terminals.isNotEmpty) ...[
          SectionLabel(context.t('target_terminal')),
          Wrap(spacing: 8, runSpacing: 8, children: [
            ChoiceChip(label: Text(context.t('any_terminal')), selected: _deviceId == null, onSelected: (_) => setState(() => _deviceId = null)),
            for (final d in app.terminals)
              ChoiceChip(
                avatar: Icon(Icons.terminal_rounded, size: 16, color: d.online ? QC.success : QC.muted),
                label: Text(d.name),
                selected: _deviceId == d.id,
                onSelected: (_) => setState(() => _deviceId = d.id),
              ),
          ]),
        ],
        const SizedBox(height: 26),
        GradientButton(key: const Key('task_save'), label: context.t('schedule'), icon: Icons.alarm_add_rounded, loading: _busy, onPressed: _save),
        const SizedBox(height: 12),
        Text(context.t('task_note'), textAlign: TextAlign.center, style: const TextStyle(color: QC.dim, fontSize: 12.5)),
      ]),
    );
  }
}
