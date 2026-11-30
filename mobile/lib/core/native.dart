import 'dart:async';
import 'dart:io';

import 'package:flutter/services.dart';
import 'package:http/http.dart' as http;
import 'package:path_provider/path_provider.dart';

/// Bridge to MainActivity.kt (channel `qjarcode/native`).
class NativeBridge {
  static const _ch = MethodChannel('qjarcode/native');

  static Future<int> sdkInt() async {
    try {
      return await _ch.invokeMethod<int>('sdkInt') ?? 0;
    } catch (_) {
      return 0;
    }
  }

  /// Android 7–9 need WRITE_EXTERNAL_STORAGE for the public Downloads folder.
  static Future<bool> ensureLegacyStorage() async {
    try {
      return await _ch.invokeMethod<bool>('ensureLegacyStorage') ?? false;
    } catch (_) {
      return false;
    }
  }

  /// Copies [path] into public Downloads/QJarCode (MediaStore on Android 10+).
  static Future<String?> saveToDownloads(String path, String name, String mime) =>
      _ch.invokeMethod<String>('saveToDownloads', {'path': path, 'name': name, 'mime': mime});

  static Future<void> openDownloads() async {
    try {
      await _ch.invokeMethod('openDownloads');
    } catch (_) {}
  }
}

class DownloadResult {
  final String location;
  DownloadResult(this.location);
}

/// Streams [url] to a temp file with progress, then hands it to the native
/// side to publish into the phone's public Downloads folder.
class Downloader {
  Downloader({http.Client? client}) : _client = client ?? http.Client();
  final http.Client _client;

  Future<DownloadResult> download(String url, String name, String mime,
      {void Function(double progress, int received, int total)? onProgress}) async {
    final sdk = await NativeBridge.sdkInt();
    if (sdk > 0 && sdk < 29) {
      final ok = await NativeBridge.ensureLegacyStorage();
      if (!ok) throw const FileSystemException('storage_denied');
    }
    final resp = await _client.send(http.Request('GET', Uri.parse(url))).timeout(const Duration(seconds: 30));
    if (resp.statusCode >= 400) throw HttpException('HTTP ${resp.statusCode}');
    final total = resp.contentLength ?? 0;
    final dir = await getTemporaryDirectory();
    final safe = name.replaceAll(RegExp(r'[\\/:*?"<>|]'), '_');
    final tmp = File('${dir.path}/dl_${DateTime.now().millisecondsSinceEpoch}_$safe');
    final sink = tmp.openWrite();
    int received = 0;
    await for (final chunk in resp.stream) {
      sink.add(chunk);
      received += chunk.length;
      onProgress?.call(total > 0 ? received / total : -1, received, total);
    }
    await sink.close();
    final loc = await NativeBridge.saveToDownloads(tmp.path, safe, mime);
    try {
      await tmp.delete();
    } catch (_) {}
    return DownloadResult(loc ?? 'Download/QJarCode/$safe');
  }
}
