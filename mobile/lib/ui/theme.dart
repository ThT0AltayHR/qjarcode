import 'package:material_ui/material_ui.dart';

class QC {
  static const bg = Color(0xFF07070A);
  static const surface = Color(0xFF0E0E12);
  static const surface2 = Color(0xFF15151B);
  static const text = Color(0xFFF5F5F7);
  static const muted = Color(0xFFA1A1AA);
  static const dim = Color(0xFF6B6B76);
  static const orange = Color(0xFFFF7A1A);
  static const orange2 = Color(0xFFFFB347);
  static const violet = Color(0xFF8B7CFF);
  static const blue = Color(0xFF5DC7FF);
  static const pink = Color(0xFFFF6FB1);
  static const red = Color(0xFFFF5A5F);
  static const success = Color(0xFF4ADE80);
  static const border = Color(0x14FFFFFF); // white 8%

  static const ui = 'Inter';
  static const display = 'SpaceGrotesk';
  static const mono = 'JetBrainsMono';
}

class Accent {
  final Color a;
  final Color b;
  final Color glow;
  const Accent(this.a, this.b, this.glow);

  static Accent of(String name) {
    switch (name) {
      case 'violet':
        return const Accent(Color(0xFF8B7CFF), Color(0xFFC4B5FD), Color(0xFF8B7CFF));
      case 'amber':
        return const Accent(Color(0xFFFFB020), Color(0xFFFFD580), Color(0xFFFFB020));
      default:
        return const Accent(QC.orange, QC.orange2, QC.orange);
    }
  }

  LinearGradient get gradient =>
      LinearGradient(colors: [a, b], begin: Alignment.topLeft, end: Alignment.bottomRight);
}

class AccentScope extends InheritedWidget {
  const AccentScope({super.key, required this.accent, required super.child});
  final Accent accent;
  static Accent of(BuildContext c) =>
      c.dependOnInheritedWidgetOfExactType<AccentScope>()?.accent ?? Accent.of('orange');
  @override
  bool updateShouldNotify(AccentScope old) => old.accent.a != accent.a;
}

ThemeData buildTheme(Accent accent) {
  final base = ThemeData(
    brightness: Brightness.dark,
    useMaterial3: true,
    fontFamily: QC.ui,
    scaffoldBackgroundColor: QC.bg,
    colorScheme: ColorScheme.dark(
      primary: accent.a,
      secondary: QC.violet,
      surface: QC.surface,
      onPrimary: Colors.black,
      onSurface: QC.text,
      error: QC.red,
    ),
  );
  return base.copyWith(
    textTheme: base.textTheme.apply(bodyColor: QC.text, displayColor: QC.text, fontFamily: QC.ui),
    splashFactory: InkSparkle.splashFactory,
    snackBarTheme: SnackBarThemeData(
      behavior: SnackBarBehavior.floating,
      backgroundColor: QC.surface2,
      contentTextStyle: const TextStyle(color: QC.text, fontFamily: QC.ui),
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(16),
        side: const BorderSide(color: QC.border),
      ),
    ),
    dialogTheme: DialogThemeData(
      backgroundColor: QC.surface2,
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(24), side: const BorderSide(color: QC.border)),
    ),
    bottomSheetTheme: const BottomSheetThemeData(backgroundColor: Colors.transparent),
    switchTheme: SwitchThemeData(
      thumbColor: WidgetStateProperty.resolveWith((s) => s.contains(WidgetState.selected) ? Colors.white : QC.muted),
      trackColor: WidgetStateProperty.resolveWith(
          (s) => s.contains(WidgetState.selected) ? accent.a : Colors.white.withValues(alpha: 0.08)),
      trackOutlineColor: WidgetStateProperty.all(Colors.white.withValues(alpha: 0.1)),
    ),
    progressIndicatorTheme: ProgressIndicatorThemeData(color: accent.a),
    textSelectionTheme: TextSelectionThemeData(
      cursorColor: accent.a,
      selectionColor: accent.a.withValues(alpha: 0.35),
      selectionHandleColor: accent.a,
    ),
  );
}

TextStyle displayStyle(double size, {FontWeight w = FontWeight.w700, Color color = QC.text, double ls = -0.5}) =>
    TextStyle(fontFamily: QC.display, fontSize: size, fontWeight: w, color: color, letterSpacing: ls, height: 1.1);

TextStyle monoStyle(double size, {Color color = QC.text, FontWeight w = FontWeight.w400}) =>
    TextStyle(fontFamily: QC.mono, fontSize: size, color: color, fontWeight: w, height: 1.45);
