import 'package:material_ui/material_ui.dart';

import '../../core/api.dart';
import '../../core/app_state.dart';
import '../../core/models.dart';
import '../../core/native.dart';
import '../theme.dart';
import '../widgets/file_card.dart';
import '../widgets/glass.dart';
import '../widgets/mascot.dart';

/// All files shared across chats (kind=file messages), newest first.
class FilesScreen extends StatefulWidget {
  const FilesScreen({super.key});
  @override
  State<FilesScreen> createState() => _FilesScreenState();
}

class _FilesScreenState extends State<FilesScreen> {
  List<SharedFile> _files = [];
  bool _loading = true;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    final api = context.appRead.api;
    try {
      final chats = await api.chats();
      chats.sort((a, b) => (b.updatedAt ?? DateTime(2000)).compareTo(a.updatedAt ?? DateTime(2000)));
      final out = <SharedFile>[];
      await Future.wait(chats.take(20).map((c) async {
        try {
          final m = await api.messages(c.id);
          out.addAll(m.where((x) => x.kind == 'file').map((x) => SharedFile(x, c)));
        } catch (_) {}
      }));
      out.sort((a, b) => (b.message.createdAt ?? DateTime(2000)).compareTo(a.message.createdAt ?? DateTime(2000)));
      if (!mounted) return;
      setState(() {
        _files = out;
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

  @override
  Widget build(BuildContext context) {
    return SafeArea(
      bottom: false,
      child: RefreshIndicator(
        onRefresh: _load,
        child: CustomScrollView(physics: const AlwaysScrollableScrollPhysics(parent: BouncingScrollPhysics()), slivers: [
          SliverPadding(
            padding: const EdgeInsets.fromLTRB(20, 12, 20, 8),
            sliver: SliverToBoxAdapter(
              child: Row(children: [
                Expanded(child: GradientText(context.t('files'), style: displayStyle(28))),
                GlassIconButton(icon: Icons.folder_open_rounded, tooltip: context.t('open_downloads'), onTap: NativeBridge.openDownloads),
              ]),
            ),
          ),
          if (_loading)
            const SliverFillRemaining(hasScrollBody: false, child: Center(child: PixelMascot(state: MascotState.carry, size: 80)))
          else if (_files.isEmpty)
            SliverFillRemaining(
              hasScrollBody: false,
              child: Center(
                child: Padding(
                  padding: const EdgeInsets.only(bottom: 90),
                  child: EmptyState(
                    image: 'assets/anim/files_float.webp',
                    title: _error != null ? context.t('error') : context.t('no_files'),
                    sub: _error ?? context.t('no_files_sub'),
                  ),
                ),
              ),
            )
          else
            SliverPadding(
              padding: const EdgeInsets.fromLTRB(16, 6, 16, 130),
              sliver: SliverList.separated(
                itemCount: _files.length,
                separatorBuilder: (_, _) => const SizedBox(height: 10),
                itemBuilder: (c, i) {
                  final f = _files[i];
                  return FileCard(
                    name: f.name,
                    size: f.size,
                    url: f.url,
                    mime: f.mime,
                    host: f.host,
                    subtitle: c.t('files_from', {'chat': f.chat.title}),
                  );
                },
              ),
            ),
        ]),
      ),
    );
  }
}
