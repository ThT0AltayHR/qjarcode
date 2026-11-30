import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:material_ui/material_ui.dart';
import 'package:qjarcode/core/updater.dart';
import 'package:qjarcode/ui/screens/update_screen.dart';
import 'package:qjarcode/ui/widgets/glass.dart';

import 'helpers.dart';

void main() {
  testWidgets('intro shows sign in / sign up and switches language', (tester) async {
    await pumpApp(tester, signedIn: false);
    await settle(tester, 2800);
    expect(find.text('QJar~Coder'), findsWidgets);
    expect(find.byKey(const Key('intro_login')), findsOneWidget);
    expect(find.text('Giriş Yap'), findsOneWidget);
    await tester.tap(find.text('EN'));
    await settle(tester, 400);
    expect(find.text('Sign In'), findsOneWidget);
  });

  testWidgets('login with 2FA then lands on chats with origin icons', (tester) async {
    final b = standardBackend();
    var attempts = 0;
    b.on('POST', '/auth/login', (req) {
      attempts++;
      final body = jsonDecode(req.body) as Map;
      expect(body['client'], 'mobile');
      if (body['totp'] == null) {
        return http.Response(jsonEncode({'error': {'code': 'totp_required', 'message': '2FA'}}), 401);
      }
      return {'token': 'tok2', 'user': kUser};
    });
    final (state, _) = await pumpApp(tester, backend: b, signedIn: false);
    await settle(tester, 2800);
    await tester.tap(find.byKey(const Key('intro_login')));
    await settle(tester, 800);
    await tester.enterText(find.byKey(const Key('auth_email')), 'muhammed@example.com');
    await tester.enterText(find.byKey(const Key('auth_password')), 'supersecret1');
    await tester.tap(find.byKey(const Key('auth_submit')));
    await settle(tester, 600);
    expect(find.byKey(const Key('auth_totp')), findsOneWidget);
    await tester.enterText(find.byKey(const Key('auth_totp')), '123456');
    await tester.tap(find.byKey(const Key('auth_submit')));
    await settle(tester, 1500);
    expect(attempts, 2);
    expect(state.api.token, 'tok2');
    expect(await state.store.read('token'), 'tok2');
    expect(find.text('Merhaba, Muhammed'), findsOneWidget);
    expect(find.text('Model eğitimi'), findsOneWidget);
    expect(find.byKey(const Key('origin_terminal')), findsOneWidget);
    expect(find.byKey(const Key('origin_mobile')), findsOneWidget);
  });

  testWidgets('chat detail: permission approve, file card, preview, send to terminal', (tester) async {
    final b = standardBackend();
    b.on('GET', '/chats/c1/messages', (req) => req.url.queryParameters['after'] == '0' || req.url.queryParameters['after'] == null
        ? [
            {'seq': 1, 'id': 'm1', 'role': 'user', 'content': 'Modeli eğit', 'kind': 'text', 'source': 'terminal'},
            {'seq': 2, 'id': 'm2', 'role': 'event', 'content': '', 'kind': 'status', 'meta': {'agent_state': 'think', 'task': 'train.py', 'progress': 40}},
            {'seq': 3, 'id': 'm3', 'role': 'tool', 'content': 'Komut çalıştırılsın mı?', 'kind': 'permission',
              'meta': {'request_id': 'r1', 'action': 'run_command', 'command': 'python train.py', 'status': 'pending'}},
            {'seq': 4, 'id': 'm4', 'role': 'assistant', 'content': '', 'kind': 'preview', 'meta': {'language': 'python', 'filename': 'train.py', 'code': 'def main():\n    return 1'}},
            {'seq': 5, 'id': 'm5', 'role': 'tool', 'content': 'qjc-model.gguf', 'kind': 'file',
              'meta': {'name': 'qjc-model.gguf', 'size': 52428800, 'url': 'https://files.catbox.moe/x.gguf', 'host': 'catbox.moe', 'mime': 'application/octet-stream'}},
          ]
        : []);
    b.on('POST', '/permissions/r1', (_) => {'ok': true});
    b.on('POST', '/chats/c1/messages', (req) => {
          'message': {'seq': 6, 'id': 'm6', 'role': 'user', 'content': jsonDecode(req.body)['content'], 'kind': 'text', 'source': 'mobile'}
        });
    await pumpApp(tester, backend: b);
    await tester.tap(find.text('Model eğitimi'));
    await settle(tester, 1200);
    expect(find.text('Düşünüyor…'), findsOneWidget);
    expect(find.text('İzin isteği'), findsOneWidget);
    expect(find.text('train.py'), findsWidgets);
    await tester.tap(find.byKey(const Key('perm_approve')));
    await settle(tester, 400);
    expect(b.called('POST', '/permissions/r1').length, 1);
    expect(jsonDecode(b.called('POST', '/permissions/r1').first.body)['decision'], 'approve');
    expect(find.text('Onaylandı'), findsOneWidget);
    await tester.drag(find.byType(ListView).first, const Offset(0, -600));
    await settle(tester, 400);
    expect(find.text('qjc-model.gguf'), findsOneWidget);
    expect(find.text('İndir'), findsOneWidget);
    await tester.enterText(find.byKey(const Key('composer')), 'Testleri çalıştır');
    await tester.tap(find.byKey(const Key('send')));
    await settle(tester, 600);
    final sent = b.called('POST', '/chats/c1/messages');
    expect(sent.length, 1);
    final body = jsonDecode(sent.first.body);
    expect(body['source'], 'mobile');
    expect(body['role'], 'user');
    expect(find.text('Testleri çalıştır'), findsOneWidget);
  });

  testWidgets('mobile chat asks the AI proxy and addresses user by name', (tester) async {
    final b = standardBackend();
    b.on('GET', '/chats/c2/messages', (_) => []);
    var n = 10;
    b.on('POST', '/chats/c2/messages', (req) {
      final j = jsonDecode(req.body);
      return {'seq': n++, 'id': 'x$n', 'role': j['role'], 'content': j['content'], 'kind': 'text', 'source': 'mobile'};
    });
    b.on('POST', '/ai/chat', (req) {
      expect(jsonDecode(req.body)['system'], contains('Muhammed'));
      return {'text': 'Selam Muhammed! Nasıl yardımcı olabilirim?'};
    });
    await pumpApp(tester, backend: b);
    await tester.tap(find.text('Fikirler'));
    await settle(tester, 800);
    await tester.enterText(find.byKey(const Key('composer')), 'Selam');
    await tester.tap(find.byKey(const Key('send')));
    await settle(tester, 1200);
    expect(find.text('Selam Muhammed! Nasıl yardımcı olabilirim?'), findsOneWidget);
    expect(b.called('POST', '/chats/c2/messages').length, 2);
  });

  testWidgets('dock navigates; profile shows terminal id; notifications listed', (tester) async {
    await pumpApp(tester);
    final dock = find.byKey(const Key('dock'));
    expect(dock, findsOneWidget);
    final box = tester.getRect(dock);
    // tap 4th icon (notifications) then 5th (profile)
    await tester.tapAt(Offset(box.center.dx + 58, box.bottom - 40));
    await settle(tester, 800);
    expect(find.textContaining('dünkü model eğitimine'), findsOneWidget);
    await tester.tapAt(Offset(box.center.dx + 116, box.bottom - 40));
    await settle(tester, 800);
    expect(find.text('QJC-7K2M-9QXA'), findsOneWidget);
    expect(find.text('Terminal eşleştir'), findsWidgets);
  });

  testWidgets('schedule a task: natural text parsed, POST /tasks, Zamancı plays', (tester) async {
    final b = standardBackend();
    b.on('POST', '/tasks', (req) => {'task': {'id': 't1', ...jsonDecode(req.body) as Map<String, dynamic>, 'status': 'scheduled'}});
    await pumpApp(tester, backend: b);
    final box = tester.getRect(find.byKey(const Key('dock')));
    await tester.tapAt(Offset(box.center.dx - 58, box.bottom - 40));
    await settle(tester, 600);
    await tester.tap(find.byKey(const Key('new_task')));
    await settle(tester, 800);
    await tester.enterText(find.byKey(const Key('task_text')), "yarın 12:00'de testleri çalıştır");
    await settle(tester, 300);
    expect(find.textContaining('Metinden algılanan zaman'), findsOneWidget);
    await tester.scrollUntilVisible(find.byKey(const Key('task_save')), 300, scrollable: find.byType(Scrollable).last);
    await tester.tap(find.byKey(const Key('task_save')));
    await settle(tester, 1500);
    final posted = b.called('POST', '/tasks');
    expect(posted.length, 1);
    final j = jsonDecode(posted.first.body);
    expect(j['prompt'], contains('testleri'));
    expect(j['run_at'], contains('T12:00:00'));
    expect(j['repeat'], 'none');
    expect(find.text('Zamancı mesajını okuyor…'), findsOneWidget);
    await settle(tester, 1200);
    expect(find.text('Kopyalıyor…'), findsOneWidget);
    await settle(tester, 2200);
    expect(find.text('Zamanlanmış görev ayarlandı'), findsOneWidget);
    await settle(tester, 6000);
    expect(find.text('Zamanlanmış görev ayarlandı'), findsNothing); // dialog closed again
  });

  testWidgets('pair terminal posts terminal id + pin', (tester) async {
    final b = standardBackend();
    b.on('POST', '/devices/pair/confirm', (_) => {'ok': true});
    await pumpApp(tester, backend: b);
    final box = tester.getRect(find.byKey(const Key('dock')));
    await tester.tapAt(Offset(box.center.dx + 116, box.bottom - 40));
    await settle(tester, 600);
    await tester.tap(find.text('Terminal eşleştir').first);
    await settle(tester, 800);
    await tester.enterText(find.byKey(const Key('pair_id')), 'qjc7k2m9qxa');
    await tester.enterText(find.byKey(const Key('pair_pin')), '482913');
    await tester.tap(find.byKey(const Key('pair_submit')));
    await settle(tester, 800);
    final j = jsonDecode(b.called('POST', '/devices/pair/confirm').first.body);
    expect(j, {'terminal_id': 'QJC-7K2M-9QXA', 'pin': '482913'});
    expect(find.textContaining('Terminal eşleşti!'), findsOneWidget);
  });

  testWidgets('update screen shows version, size and changelog', (tester) async {
    await pumpApp(tester, signedIn: false);
    final ctx = tester.element(find.byType(Scaffold).first);
    Navigator.of(ctx).push(MaterialPageRoute(
      builder: (_) => const UpdateScreen(
        currentVersion: '1.0.0',
        info: ReleaseInfo(
          updateAvailable: true, mandatory: false, version: '1.1.0', versionCode: 12,
          apkUrl: 'https://x/QJarCode.apk', sha256: '', size: 52428800, changelogTr: '• Yeni Zamancı animasyonu',
        ),
      ),
    ));
    await settle(tester, 800);
    expect(find.text('QJar~Coder 1.1.0'), findsOneWidget);
    expect(find.textContaining('50.0 MB'), findsOneWidget);
    expect(find.text('• Yeni Zamancı animasyonu'), findsOneWidget);
    expect(find.byType(GradientButton), findsOneWidget);
  });
}
