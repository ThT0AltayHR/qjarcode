import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';
import 'package:intl/date_symbol_data_local.dart';
import 'package:material_ui/material_ui.dart';
import 'package:workmanager/workmanager.dart';

import 'app.dart';
import 'core/api.dart';
import 'core/certs.dart';
import 'core/app_state.dart';
import 'core/notifications.dart';
import 'core/updater.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  installExtraRootCertificates(); // Android 7 lacks the Let's Encrypt roots
  SystemChrome.setEnabledSystemUIMode(SystemUiMode.edgeToEdge);
  SystemChrome.setSystemUIOverlayStyle(const SystemUiOverlayStyle(
    statusBarColor: Colors.transparent,
    systemNavigationBarColor: Colors.transparent,
    statusBarIconBrightness: Brightness.light,
    systemNavigationBarIconBrightness: Brightness.light,
  ));
  LicenseRegistry.addLicense(() async* {
    final ofl = await rootBundle.loadString('assets/fonts/OFL.txt');
    yield LicenseEntryWithLineBreaks(const ['Inter', 'Space Grotesk', 'JetBrains Mono'], ofl);
  });
  await initializeDateFormatting('tr');
  await initializeDateFormatting('en');
  unawaited(Updater.current()); // sets the User-Agent with the real version
  final state = AppState(api: ApiClient(), store: SecureStore());
  runApp(QjcApp(state: state));
  unawaited(state.init());
  try {
    await Workmanager().initialize(callbackDispatcher);
  } catch (e) {
    debugPrint('workmanager init failed: $e');
  }
  await Notifier.init();
}
