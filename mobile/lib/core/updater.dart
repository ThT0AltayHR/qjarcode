import 'dart:async';
import 'dart:io';

import 'package:crypto/crypto.dart';
import 'package:flutter/services.dart';
import 'package:http/http.dart' as http;
import 'package:path_provider/path_provider.dart';

import 'api.dart';
import 'models.dart';

/// Release info from GET /release/check (falls back to /release/latest).
class ReleaseInfo {
  final bool updateAvailable;
  final bool mandatory;
  final String version;
  final int versionCode;
  final String apkUrl;
  final String sha256;
  final int size;
  final String changelogTr;
  final String changelogEn;

  const ReleaseInfo({
    required this.updateAvailable,
    required this.mandatory,
    required this.version,
    required this.versionCode,
    required this.apkUrl,
    required this.sha256,
    required this.size,
    this.changelogTr = '',
    this.changelogEn = '',
  });

  String changelog(String lang) => (lang == 'tr' ? changelogTr : changelogEn).isNotEmpty
      ? (lang == 'tr' ? changelogTr : changelogEn)
      : (changelogTr.isNotEmpty ? changelogTr : changelogEn);

  /// Accepts `{update_available, mandatory, latest:{...}}` or a flat latest object.
  factory ReleaseInfo.fromJson(Map<String, dynamic> j, {required int currentCode, required String currentVersion}) {
    final l = asMap(j['latest']).isNotEmpty ? {...j, ...asMap(j['latest'])} : j;
    final latestStr = j['latest'] is String ? j['latest'] as String : '';
    final version = asStr(l['apk_version'], asStr(l['version'], latestStr));
    final code = asInt(l['apk_version_code'], asInt(l['version_code'], asInt(j['latest_version_code'])));
    bool avail;
    if (j.containsKey('update_available')) {
      avail = asBool(j['update_available']);
    } else {
      avail = code > 0 ? code > currentCode : compareVersions(version, currentVersion) > 0;
    }
    final minCode = asInt(l['min_supported_apk_code'], asInt(j['min_supported_code']));
    return ReleaseInfo(
      updateAvailable: avail && asStr(l['apk_url']).isNotEmpty,
      mandatory: asBool(j['mandatory']) || (minCode > 0 && currentCode < minCode),
      version: version,
      versionCode: code,
      apkUrl: asStr(l['apk_url']),
      sha256: asStr(l['apk_sha256']).toLowerCase(),
      size: asInt(l['apk_size']),
      changelogTr: asStr(l['changelog_tr']),
      changelogEn: asStr(l['changelog_en']),
    );
  }
}

int compareVersions(String a, String b) {
  List<int> p(String s) => s.replaceAll(RegExp(r'^[vV]'), '').split(RegExp(r'[.+-]')).map((e) => int.tryParse(e) ?? 0).toList();
  final x = p(a), y = p(b);
  for (int i = 0; i < 4; i++) {
    final d = (i < x.length ? x[i] : 0) - (i < y.length ? y[i] : 0);
    if (d != 0) return d.sign;
  }
  return 0;
}

class AppVersion {
  final String name;
  final int code;
  const AppVersion(this.name, this.code);
}

class Updater {
  static const _ch = MethodChannel('qjarcode/native');

  static Future<AppVersion> current() async {
    try {
      final m = await _ch.invokeMapMethod<String, dynamic>('appVersion');
      final v = AppVersion(asStr(m?['name'], '1.0.0'), asInt(m?['code'], 1));
      kUserAgent = 'QJarCode-Android/${v.name}+${v.code} (Flutter; Android)';
      return v;
    } catch (_) {
      return const AppVersion('1.0.0', 1);
    }
  }

  static Future<ReleaseInfo?> check(ApiClient api, {AppVersion? version}) async {
    final v = version ?? await current();
    try {
      final d = asMap(await api.req('GET', '/release/check',
          query: {'platform': 'android', 'version': '${v.name}+${v.code}', 'code': v.code}, timeout: const Duration(seconds: 15)));
      return ReleaseInfo.fromJson(d, currentCode: v.code, currentVersion: v.name);
    } on ApiException catch (e) {
      if (e.status != 404) rethrow;
      final d = await api.releaseLatest();
      return ReleaseInfo.fromJson(d, currentCode: v.code, currentVersion: v.name);
    }
  }

  /// Android 8+: per-app "install unknown apps" toggle. Always true on 7.
  static Future<bool> canInstall() async {
    try {
      return await _ch.invokeMethod<bool>('canInstallPackages') ?? true;
    } catch (_) {
      return true;
    }
  }

  static Future<void> openInstallSettings() async {
    try {
      await _ch.invokeMethod('openInstallSettings');
    } catch (_) {}
  }

  /// Downloads the APK into app cache with progress, verifies sha256.
  static Future<File> download(ReleaseInfo r, {void Function(double p, int rec, int total)? onProgress, http.Client? client}) async {
    final c = client ?? http.Client();
    final resp = await c.send(http.Request('GET', Uri.parse(r.apkUrl))).timeout(const Duration(seconds: 30));
    if (resp.statusCode >= 400) throw HttpException('HTTP ${resp.statusCode}');
    final total = resp.contentLength ?? r.size;
    final dir = Directory('${(await getTemporaryDirectory()).path}/updates');
    if (!dir.existsSync()) dir.createSync(recursive: true);
    for (final f in dir.listSync()) {
      try {
        f.deleteSync();
      } catch (_) {}
    }
    final file = File('${dir.path}/QJarCode-${r.version.isEmpty ? r.versionCode : r.version}.apk');
    final sink = file.openWrite();
    final hashOut = _DigestSink();
    final hasher = sha256.startChunkedConversion(hashOut);
    int rec = 0;
    await for (final chunk in resp.stream) {
      sink.add(chunk);
      hasher.add(chunk);
      rec += chunk.length;
      onProgress?.call(total > 0 ? rec / total : -1, rec, total);
    }
    await sink.close();
    hasher.close();
    final got = hashOut.value.toString();
    if (r.sha256.isNotEmpty && got != r.sha256) {
      try {
        file.deleteSync();
      } catch (_) {}
      throw StateError('sha256 mismatch');
    }
    return file;
  }

  /// Hands the APK to the system package installer via FileProvider.
  static Future<void> install(File apk) => _ch.invokeMethod('installApk', {'path': apk.path});
}

class _DigestSink implements Sink<Digest> {
  late Digest value;
  @override
  void add(Digest data) => value = data;
  @override
  void close() {}
}
