import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/app_state.dart';
import '../theme.dart';
import 'glass.dart';

const _keywords = {
  'abstract', 'and', 'as', 'assert', 'async', 'await', 'break', 'case', 'catch', 'class', 'const', 'continue',
  'def', 'default', 'del', 'do', 'elif', 'else', 'enum', 'except', 'export', 'extends', 'false', 'final',
  'finally', 'fn', 'for', 'from', 'func', 'function', 'go', 'if', 'impl', 'import', 'in', 'interface', 'is',
  'lambda', 'let', 'match', 'mut', 'new', 'nil', 'none', 'None', 'not', 'null', 'or', 'package', 'pass', 'private',
  'pub', 'public', 'raise', 'return', 'self', 'static', 'struct', 'super', 'switch', 'this', 'throw', 'trait',
  'true', 'True', 'False', 'try', 'type', 'typeof', 'use', 'val', 'var', 'void', 'while', 'with', 'yield',
  'int', 'str', 'bool', 'float', 'double', 'String', 'echo', 'then', 'fi', 'done', 'esac', 'local', 'readonly',
};

class _Tok {
  final RegExp re;
  final Color color;
  final FontStyle? style;
  const _Tok(this.re, this.color, [this.style]);
}

final _tokens = <_Tok>[
  _Tok(RegExp(r'(#|//).*'), const Color(0xFF6B7280), FontStyle.italic),
  _Tok(RegExp(r'/\*[\s\S]*?\*/'), const Color(0xFF6B7280), FontStyle.italic),
  _Tok(RegExp(r'"""[\s\S]*?"""|' "'''" r"[\s\S]*?'''"), const Color(0xFF9EE6A0)),
  _Tok(RegExp(r'"(?:\\.|[^"\\])*"|' "'(?:\\\\.|[^'\\\\])*'" r'|`[^`]*`'), const Color(0xFFFFC387)),
  _Tok(RegExp(r'\b\d+(\.\d+)?\b|\b0x[0-9a-fA-F]+\b'), const Color(0xFFC4B5FD)),
  _Tok(RegExp(r'@\w+'), const Color(0xFF5DC7FF)),
  _Tok(RegExp(r'\b[A-Za-z_]\w*(?=\s*\()'), const Color(0xFF5DC7FF)),
  _Tok(RegExp(r'\b[A-Z][A-Za-z0-9_]*\b'), const Color(0xFFFFD580)),
];

/// Minimal multi-language syntax highlighter (keywords, strings, comments,
/// numbers, calls, types) in JetBrains Mono.
TextSpan highlight(String code, {double size = 12.5}) {
  final base = monoStyle(size, color: const Color(0xFFE4E4E7));
  final spans = <TextSpan>[];
  int i = 0;
  final wordRe = RegExp(r'[A-Za-z_]\w*');
  while (i < code.length) {
    _Tok? best;
    Match? bm;
    for (final t in _tokens) {
      final m = t.re.matchAsPrefix(code, i);
      if (m != null && m.end > i) {
        best = t;
        bm = m;
        break;
      }
    }
    if (best != null && bm != null) {
      spans.add(TextSpan(text: bm.group(0), style: base.copyWith(color: best.color, fontStyle: best.style)));
      i = bm.end;
      continue;
    }
    final w = wordRe.matchAsPrefix(code, i);
    if (w != null) {
      final word = w.group(0)!;
      spans.add(TextSpan(
          text: word,
          style: _keywords.contains(word) ? base.copyWith(color: const Color(0xFFFF8A3D), fontWeight: FontWeight.w600) : base));
      i = w.end;
      continue;
    }
    // accumulate plain chars until a potential token start
    final start = i;
    i++;
    while (i < code.length && !RegExp(r'[A-Za-z_0-9"#/' "'" r'`@]').hasMatch(code[i])) {
      i++;
    }
    spans.add(TextSpan(text: code.substring(start, i), style: base));
  }
  return TextSpan(children: spans, style: base);
}

class CodeCard extends StatelessWidget {
  const CodeCard({super.key, required this.code, this.language = '', this.filename = '', this.maxLines = 18});
  final String code;
  final String language;
  final String filename;
  final int maxLines;

  @override
  Widget build(BuildContext context) {
    final lines = code.split('\n');
    final shown = lines.length > maxLines ? lines.sublist(0, maxLines) : lines;
    final more = lines.length - shown.length;
    return Glass(
      radius: 18,
      padding: EdgeInsets.zero,
      tint: const Color(0xFF1B1B24),
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        Container(
          padding: const EdgeInsets.fromLTRB(12, 8, 4, 8),
          decoration: BoxDecoration(border: Border(bottom: BorderSide(color: Colors.white.withValues(alpha: 0.07)))),
          child: Row(children: [
            for (final c in const [Color(0xFFFF5F57), Color(0xFFFEBC2E), Color(0xFF28C840)])
              Container(
                  width: 9, height: 9, margin: const EdgeInsets.only(right: 6), decoration: BoxDecoration(color: c, shape: BoxShape.circle)),
            const SizedBox(width: 6),
            Expanded(
              child: Text(filename.isNotEmpty ? filename : (language.isNotEmpty ? language : 'code'),
                  overflow: TextOverflow.ellipsis, style: monoStyle(12, color: QC.muted)),
            ),
            if (language.isNotEmpty) PillTag(language, color: QC.violet),
            IconButton(
              visualDensity: VisualDensity.compact,
              icon: const Icon(Icons.copy_rounded, size: 17, color: QC.muted),
              tooltip: context.t('copy'),
              onPressed: () {
                Clipboard.setData(ClipboardData(text: code));
                toast(context, context.t('copied'));
              },
            ),
          ]),
        ),
        SingleChildScrollView(
          scrollDirection: Axis.horizontal,
          padding: const EdgeInsets.fromLTRB(10, 10, 14, 12),
          child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(
              List.generate(shown.length, (i) => '${i + 1}').join('\n'),
              textAlign: TextAlign.right,
              style: monoStyle(12.5, color: QC.dim),
            ),
            const SizedBox(width: 12),
            Text.rich(highlight(shown.join('\n'))),
          ]),
        ),
        if (more > 0)
          Padding(
            padding: const EdgeInsets.only(bottom: 10, left: 14),
            child: Text('… +$more', style: monoStyle(12, color: QC.dim)),
          ),
      ]),
    );
  }
}
