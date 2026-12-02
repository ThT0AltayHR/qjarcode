import 'package:flutter_test/flutter_test.dart';
import 'package:qjarcode/core/api.dart';
import 'package:qjarcode/core/certs.dart';
import 'package:qjarcode/core/models.dart';
import 'package:qjarcode/core/nlp_time.dart';
import 'package:qjarcode/core/updater.dart';
import 'package:qjarcode/ui/screens/pair_screen.dart';
import 'package:qjarcode/ui/screens/qr_scan_screen.dart';
import 'package:qjarcode/ui/widgets/code_view.dart';

void main() {
  final now = DateTime(2026, 12, 1, 10, 0); // Tuesday

  group('natural-language time', () {
    test('yarın 12:00', () {
      final p = parseWhen("yarın 12:00'de testleri çalıştır", now: now);
      expect(p.at, DateTime(2026, 12, 2, 12, 0));
    });
    test('2 saat sonra', () => expect(parseWhen('2 saat sonra deploy et', now: now).at, DateTime(2026, 12, 1, 12, 0)));
    test('in 30 minutes', () => expect(parseWhen('in 30 minutes', now: now).at, DateTime(2026, 12, 1, 10, 30)));
    test('cuma akşam 8', () => expect(parseWhen('cuma akşam 8 rapor', now: now).at, DateTime(2026, 12, 4, 20, 0)));
    test('cumartesi not cuma', () => expect(parseWhen('cumartesi 09:30', now: now).at, DateTime(2026, 12, 5, 9, 30)));
    test('tomorrow 9am', () => expect(parseWhen('tomorrow at 9am', now: now).at, DateTime(2026, 12, 2, 9, 0)));
    test('time already passed today -> tomorrow', () => expect(parseWhen('08:15 yedek al', now: now).at, DateTime(2026, 12, 2, 8, 15)));
    test('her gün repeat', () => expect(parseWhen('her gün 09:00', now: now).repeat, 'daily'));
    test('no time', () => expect(parseWhen('testleri çalıştır', now: now).at, isNull));
  });

  test('terminal id normalization', () {
    expect(normalizeTerminalId('qjc7k2m9qxa'), 'QJC-7K2M-9QXA');
    expect(normalizeTerminalId(' 7k2m-9qxa '), 'QJC-7K2M-9QXA');
    expect(isValidTerminalId('QJC-7K2M-9QXA'), isTrue);
    expect(isValidTerminalId('QJC-7K2M-9QX'), isFalse);
  });

  test('qr login payload', () {
    expect(parseQrLogin('qjarcode://login?c=AbC123'), 'AbC123');
    expect(parseQrLogin('https://example.com'), isNull);
  });

  test('release info + version compare', () {
    expect(compareVersions('1.0.1', '1.0.0'), 1);
    expect(compareVersions('v1.2.0', '1.10.0'), -1);
    final r = ReleaseInfo.fromJson({
      'update_available': true,
      'mandatory': false,
      'latest': {'apk_version': '1.1.0', 'apk_version_code': 12, 'apk_url': 'https://x/QJarCode.apk', 'apk_sha256': 'AB', 'apk_size': 52000000},
    }, currentCode: 5, currentVersion: '1.0.0');
    expect(r.updateAvailable, isTrue);
    expect(r.version, '1.1.0');
    expect(r.sha256, 'ab');
    final flat = ReleaseInfo.fromJson({'apk_version': '1.0.0', 'apk_version_code': 5, 'apk_url': 'u', 'min_supported_apk_code': 9},
        currentCode: 5, currentVersion: '1.0.0');
    expect(flat.updateAvailable, isFalse);
    expect(flat.mandatory, isTrue);
    // backend /release/check shape: latest is a version string
    final chk = ReleaseInfo.fromJson({
      'platform': 'android', 'current': '1.0.0+3', 'latest': '1.0.4', 'latest_version_code': 9, 'update_available': true,
      'mandatory': false, 'apk_url': 'https://x/QJarCode.apk', 'apk_sha256': 'ff', 'apk_size': 1000, 'changelog_tr': 'yeni',
    }, currentCode: 3, currentVersion: '1.0.0');
    expect(chk.updateAvailable, isTrue);
    expect(chk.version, '1.0.4');
    expect(chk.versionCode, 9);
    expect(chk.changelog('tr'), 'yeni');
  });

  test('tolerant models', () {
    final m = Message.fromJson({'seq': '7', 'role': 'tool', 'kind': 'file', 'meta': '{"name":"m.gguf","size":1024}'});
    expect(m.seq, 7);
    expect(m.meta['name'], 'm.gguf');
    expect(formatBytes(1536), '1.5 KB');
    expect(ApiClient.listOf({'chats': [{'id': 1}]}, ['chats']).length, 1);
    expect(isoWithOffset(DateTime(2026, 12, 2, 12, 0)), startsWith('2026-12-02T12:00:00'));
  });

  test('highlighter produces spans', () {
    final s = highlight('def f(x):\n  return "hi" # c');
    expect(s.toPlainText(), 'def f(x):\n  return "hi" # c');
    expect(s.children!.length, greaterThan(5));
  });

  test('extra root certificates install without throwing (Android 7 TLS fix)', () {
    installExtraRootCertificates();
    installExtraRootCertificates();
  });

  test('User-Agent is sent with API requests', () {
    expect(kUserAgent, startsWith('QJarCode-Android/'));
  });
}
