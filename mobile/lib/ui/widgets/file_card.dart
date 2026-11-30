import 'dart:io';

import 'package:material_ui/material_ui.dart';

import '../../core/app_state.dart';
import '../../core/models.dart';
import '../../core/native.dart';
import '../theme.dart';
import 'glass.dart';

IconData fileIcon(String name, String mime) {
  final n = name.toLowerCase();
  if (n.endsWith('.gguf') || n.endsWith('.bin') || n.endsWith('.safetensors')) return Icons.psychology_alt_rounded;
  if (n.endsWith('.zip') || n.endsWith('.tar') || n.endsWith('.gz')) return Icons.folder_zip_rounded;
  if (mime.startsWith('image/')) return Icons.image_rounded;
  if (mime.startsWith('video/')) return Icons.movie_rounded;
  if (n.endsWith('.apk')) return Icons.android_rounded;
  if (RegExp(r'\.(py|dart|js|ts|kt|rs|go|java|c|cpp|sh|json|md|toml|yaml)$').hasMatch(n)) return Icons.code_rounded;
  return Icons.insert_drive_file_rounded;
}

/// File shared by the terminal: Download saves into public Downloads/QJarCode.
class FileCard extends StatefulWidget {
  const FileCard({super.key, required this.name, required this.size, required this.url, required this.mime, this.host = '', this.subtitle});
  final String name;
  final int size;
  final String url;
  final String mime;
  final String host;
  final String? subtitle;
  @override
  State<FileCard> createState() => _FileCardState();
}

class _FileCardState extends State<FileCard> {
  double? _progress; // null idle, -1 indeterminate, 0..1
  int _received = 0;
  bool _done = false;
  String? _savedAt;

  Future<void> _download() async {
    if (widget.url.isEmpty || _progress != null) return;
    setState(() {
      _progress = 0;
      _received = 0;
    });
    try {
      final r = await Downloader().download(widget.url, widget.name, widget.mime, onProgress: (p, rec, _) {
        if (!mounted) return;
        setState(() {
          _progress = p;
          _received = rec;
        });
      });
      if (!mounted) return;
      setState(() {
        _progress = null;
        _done = true;
        _savedAt = r.location;
      });
      toast(context, context.t('downloaded'));
    } on FileSystemException catch (e) {
      if (!mounted) return;
      setState(() => _progress = null);
      toast(context, e.message == 'storage_denied' ? context.t('storage_denied') : e.message, error: true);
    } catch (e) {
      if (!mounted) return;
      setState(() => _progress = null);
      toast(context, e.toString(), error: true);
    }
  }

  @override
  Widget build(BuildContext context) {
    final acc = AccentScope.of(context);
    final p = _progress;
    return Glass(
      radius: 22,
      padding: const EdgeInsets.all(14),
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        Row(children: [
          Container(
            width: 48,
            height: 48,
            decoration: BoxDecoration(
              borderRadius: BorderRadius.circular(15),
              gradient: LinearGradient(colors: [acc.a.withValues(alpha: 0.3), QC.violet.withValues(alpha: 0.2)]),
              border: Border.all(color: Colors.white.withValues(alpha: 0.12)),
            ),
            child: Icon(fileIcon(widget.name, widget.mime), color: acc.b, size: 24),
          ),
          const SizedBox(width: 12),
          Expanded(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(widget.name, maxLines: 2, overflow: TextOverflow.ellipsis, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 14.5)),
              const SizedBox(height: 3),
              Text(
                [formatBytes(widget.size), if (widget.host.isNotEmpty) widget.host, if (widget.subtitle != null) widget.subtitle!].join(' · '),
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: const TextStyle(color: QC.muted, fontSize: 12.5),
              ),
            ]),
          ),
          const SizedBox(width: 8),
          if (_done)
            IconButton(
              tooltip: context.t('open_downloads'),
              onPressed: NativeBridge.openDownloads,
              icon: const Icon(Icons.check_circle_rounded, color: QC.success),
            )
          else
            GestureDetector(
              onTap: _download,
              child: Container(
                padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 9),
                decoration: BoxDecoration(
                  gradient: p == null ? acc.gradient : null,
                  color: p == null ? null : Colors.white.withValues(alpha: 0.08),
                  borderRadius: BorderRadius.circular(14),
                ),
                child: Row(mainAxisSize: MainAxisSize.min, children: [
                  Icon(p == null ? Icons.download_rounded : Icons.downloading_rounded,
                      size: 18, color: p == null ? const Color(0xFF1A0A00) : acc.b),
                  const SizedBox(width: 6),
                  Text(
                    p == null ? context.t('download') : (p < 0 ? formatBytes(_received) : '${(p * 100).round()}%'),
                    style: TextStyle(fontWeight: FontWeight.w700, fontSize: 13, color: p == null ? const Color(0xFF1A0A00) : acc.b),
                  ),
                ]),
              ),
            ),
        ]),
        if (p != null) ...[
          const SizedBox(height: 12),
          ClipRRect(
            borderRadius: BorderRadius.circular(4),
            child: LinearProgressIndicator(
              value: p < 0 ? null : p,
              minHeight: 5,
              backgroundColor: Colors.white.withValues(alpha: 0.08),
            ),
          ),
        ],
        if (_savedAt != null) ...[
          const SizedBox(height: 8),
          Text(_savedAt!, maxLines: 1, overflow: TextOverflow.ellipsis, style: monoStyle(11, color: QC.dim)),
        ],
      ]),
    );
  }
}
