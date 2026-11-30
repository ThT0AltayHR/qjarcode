import 'package:flutter_localizations/flutter_localizations.dart' show GlobalWidgetsLocalizations;
import 'package:material_ui/material_ui.dart';

import 'core/app_state.dart';
import 'ui/screens/home_shell.dart';
import 'ui/screens/intro_screen.dart';
import 'ui/theme.dart';
import 'ui/widgets/glass.dart';
import 'ui/widgets/mascot.dart';

class QjcApp extends StatelessWidget {
  const QjcApp({super.key, required this.state});
  final AppState state;

  @override
  Widget build(BuildContext context) {
    return AppScope(
      state: state,
      child: ListenableBuilder(
        listenable: state,
        builder: (context, _) {
          final accent = Accent.of(state.accent);
          return AccentScope(
            accent: accent,
            child: MaterialApp(
              title: 'QJar~Coder',
              debugShowCheckedModeBanner: false,
              theme: buildTheme(accent),
              darkTheme: buildTheme(accent),
              themeMode: ThemeMode.dark,
              locale: Locale(state.lang),
              supportedLocales: const [Locale('tr'), Locale('en')],
              localizationsDelegates: const [
                ...GlobalMaterialLocalizations.delegates,
                GlobalWidgetsLocalizations.delegate,
              ],
              home: const RootGate(),
            ),
          );
        },
      ),
    );
  }
}

class RootGate extends StatelessWidget {
  const RootGate({super.key});
  @override
  Widget build(BuildContext context) {
    final app = context.app;
    Widget child;
    switch (app.status) {
      case AuthStatus.unknown:
        child = const _Splash(key: ValueKey('splash'));
      case AuthStatus.signedOut:
        child = const IntroScreen(key: ValueKey('intro'));
      case AuthStatus.signedIn:
        child = const HomeShell(key: ValueKey('home'));
    }
    return AnimatedSwitcher(
      duration: const Duration(milliseconds: 550),
      switchInCurve: Curves.easeOutCubic,
      transitionBuilder: (c, a) => FadeTransition(
        opacity: a,
        child: ScaleTransition(scale: Tween(begin: 0.98, end: 1.0).animate(a), child: c),
      ),
      child: child,
    );
  }
}

class _Splash extends StatelessWidget {
  const _Splash({super.key});
  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: DottedBackground(
        child: Center(
          child: Column(mainAxisSize: MainAxisSize.min, children: [
            const PixelMascot(state: MascotState.idle, size: 120),
            const SizedBox(height: 16),
            GradientText('QJar~Coder', style: displayStyle(34)),
          ]),
        ),
      ),
    );
  }
}
