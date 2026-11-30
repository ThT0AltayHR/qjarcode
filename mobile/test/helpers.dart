import 'package:flutter/widgets.dart' show Size;
import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:intl/date_symbol_data_local.dart';
import 'package:qjarcode/app.dart';
import 'package:qjarcode/core/api.dart';
import 'package:qjarcode/core/app_state.dart';

/// Records every request so tests can assert on the contract.
class FakeBackend {
  final List<http.Request> calls = [];
  final Map<String, dynamic Function(http.Request)> routes = {};

  void on(String method, String path, dynamic Function(http.Request) h) => routes['$method $path'] = h;

  MockClient get client => MockClient((req) async {
        calls.add(req);
        final path = req.url.path.replaceFirst('/api', '');
        final h = routes['${req.method} $path'];
        if (h == null) {
          return http.Response(jsonEncode({'error': {'code': 'not_found', 'message': 'no route $path'}}), 404);
        }
        final r = h(req);
        if (r is http.Response) return r;
        return http.Response.bytes(utf8.encode(jsonEncode(r)), 200, headers: {'content-type': 'application/json'});
      });

  List<http.Request> called(String method, String pathPart) =>
      calls.where((c) => c.method == method && c.url.path.contains(pathPart)).toList();
}

const kUser = {
  'id': 'u1',
  'email': 'muhammed@example.com',
  'name': 'Muhammed',
  'terminal_id': 'QJC-7K2M-9QXA',
  'totp_enabled': false,
  'created_at': '2026-11-30T10:00:00Z',
  'prefs': {},
};

FakeBackend standardBackend() {
  final b = FakeBackend();
  b.on('GET', '/me', (_) => {'user': kUser});
  b.on('GET', '/devices', (_) => [
        {'id': 'd1', 'client': 'cli', 'device_name': 'Laptop', 'online': true, 'cwd': '~/projects/qjc'},
      ]);
  b.on('GET', '/chats', (_) => [
        {'id': 'c1', 'title': 'Model eğitimi', 'origin': 'terminal', 'device_id': 'd1', 'updated_at': '2026-11-30T21:00:00Z', 'last_message': 'Epoch 3/10 tamam'},
        {'id': 'c2', 'title': 'Fikirler', 'origin': 'mobile', 'updated_at': '2026-11-30T20:00:00Z', 'last_message': {'content': 'Merhaba'}},
      ]);
  b.on('GET', '/notifications', (_) => [
        {'id': 'n1', 'title': 'QJC', 'body': 'Muhammed, dünkü model eğitimine devam edelim mi?', 'created_at': '2026-11-30T19:00:00Z'},
      ]);
  b.on('GET', '/tasks', (_) => []);
  return b;
}

Future<(AppState, FakeBackend)> pumpApp(WidgetTester tester, {FakeBackend? backend, bool signedIn = true}) async {
  await initializeDateFormatting('tr');
  await initializeDateFormatting('en');
  tester.view.physicalSize = const Size(1080, 2340);
  tester.view.devicePixelRatio = 3;
  addTearDown(tester.view.reset);
  final b = backend ?? standardBackend();
  final store = MemoryStore(signedIn
      ? {'token': 'tok', 'user_email': 'muhammed@example.com', 'user_name': 'Muhammed', 'perm_onboarded': '1'}
      : {});
  final state = AppState(api: ApiClient(client: b.client, baseUrl: 'https://test/api'), store: store, liveEnabled: false);
  await tester.pumpWidget(QjcApp(state: state));
  await state.init();
  await tester.pump(const Duration(milliseconds: 600));
  await tester.pump(const Duration(milliseconds: 600));
  return (state, b);
}

Future<void> settle(WidgetTester tester, [int ms = 1200]) async {
  for (int i = 0; i < ms ~/ 100; i++) {
    await tester.pump(const Duration(milliseconds: 100));
  }
}
