import 'package:material_ui/material_ui.dart';

import '../../core/api.dart';
import '../../core/app_state.dart';
import '../theme.dart';
import '../widgets/glass.dart';
import '../widgets/mascot.dart';

enum AuthMode { login, signup }

class AuthScreen extends StatefulWidget {
  const AuthScreen({super.key, this.mode = AuthMode.login});
  final AuthMode mode;
  @override
  State<AuthScreen> createState() => _AuthScreenState();
}

class _AuthScreenState extends State<AuthScreen> {
  late AuthMode mode = widget.mode;
  final _name = TextEditingController();
  final _email = TextEditingController();
  final _pw = TextEditingController();
  final _totp = TextEditingController();
  bool _needTotp = false;
  bool _busy = false;
  bool _showPw = false;
  String? _error;
  MascotState _mascot = MascotState.idle;

  @override
  void dispose() {
    for (final c in [_name, _email, _pw, _totp]) {
      c.dispose();
    }
    super.dispose();
  }

  Future<void> _submit() async {
    final app = context.appRead;
    final email = _email.text.trim();
    final pw = _pw.text;
    if (!RegExp(r'^[^@\s]+@[^@\s]+\.[^@\s]+$').hasMatch(email)) {
      setState(() {
        _error = app.lang == 'tr' ? 'Geçerli bir e-posta gir.' : 'Enter a valid email.';
        _mascot = MascotState.error;
      });
      return;
    }
    if (pw.length < 8) {
      setState(() {
        _error = app.lang == 'tr' ? 'Şifre en az 8 karakter olmalı.' : 'Password must be at least 8 characters.';
        _mascot = MascotState.error;
      });
      return;
    }
    if (mode == AuthMode.signup && _name.text.trim().isEmpty) {
      setState(() {
        _error = app.lang == 'tr' ? 'Adını yaz — yapay zekân sana böyle seslenecek.' : 'Tell us your name.';
        _mascot = MascotState.surprised;
      });
      return;
    }
    setState(() {
      _busy = true;
      _error = null;
      _mascot = MascotState.think;
    });
    try {
      if (mode == AuthMode.login) {
        await app.signIn(email, pw, totp: _needTotp ? _totp.text.trim() : null);
      } else {
        await app.signUp(email, pw, _name.text.trim());
      }
      if (!mounted) return;
      setState(() => _mascot = MascotState.success);
      Navigator.of(context).popUntil((r) => r.isFirst);
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() {
        _busy = false;
        _mascot = MascotState.error;
        if (e.totpRequired) {
          _needTotp = true;
          _error = context.t('totp_needed');
          _mascot = MascotState.surprised;
        } else {
          _error = e.message;
        }
      });
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _busy = false;
        _mascot = MascotState.error;
        _error = e.toString();
      });
    }
  }

  Future<void> _forgot() async {
    final app = context.appRead;
    final email = TextEditingController(text: _email.text);
    final code = TextEditingController();
    final pw = TextEditingController();
    bool sent = false;
    String? msg;
    await showGlassSheet(context, (c) {
      return StatefulBuilder(builder: (c, setS) {
        return SingleChildScrollView(
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            Text(c.t('reset_password'), style: displayStyle(22)),
            const SizedBox(height: 6),
            Text(sent ? c.t('reset_sent') : c.t('need_signin_device'), style: const TextStyle(color: QC.muted)),
            const SizedBox(height: 16),
            GlassField(controller: email, hint: c.t('email'), icon: Icons.alternate_email_rounded, keyboard: TextInputType.emailAddress),
            if (sent) ...[
              const SizedBox(height: 10),
              GlassField(controller: code, hint: c.t('reset_code'), icon: Icons.pin_rounded, keyboard: TextInputType.number, mono: true),
              const SizedBox(height: 10),
              GlassField(controller: pw, hint: c.t('new_password'), icon: Icons.lock_reset_rounded, obscure: true),
            ],
            if (msg != null) Padding(padding: const EdgeInsets.only(top: 10), child: Text(msg!, style: const TextStyle(color: QC.orange2))),
            const SizedBox(height: 16),
            GradientButton(
              label: sent ? c.t('save') : c.t('reset_password'),
              onPressed: () async {
                try {
                  if (!sent) {
                    final r = await app.api.resetRequest(email.text.trim());
                    setS(() {
                      sent = true;
                      final dev = r['code'] ?? r['dev_code'];
                      msg = dev != null ? '${c.t('reset_code')}: $dev' : null;
                    });
                  } else {
                    await app.api.resetConfirm(email.text.trim(), code.text.trim(), pw.text);
                    if (c.mounted) Navigator.of(c).pop();
                    if (mounted) toast(context, context.t('saved'));
                  }
                } on ApiException catch (e) {
                  setS(() => msg = e.message);
                }
              },
            ),
          ]),
        );
      });
    });
  }

  @override
  Widget build(BuildContext context) {
    final login = mode == AuthMode.login;
    return Scaffold(
      resizeToAvoidBottomInset: true,
      body: DottedBackground(
        image: 'assets/images/auth_bg.webp',
        imageOpacity: 0.9,
        child: SafeArea(
          child: Column(children: [
            Padding(
              padding: const EdgeInsets.fromLTRB(12, 8, 12, 0),
              child: Row(children: [
                GlassIconButton(icon: Icons.arrow_back_ios_new_rounded, size: 42, onTap: () => Navigator.of(context).maybePop()),
              ]),
            ),
            Expanded(
              child: SingleChildScrollView(
                padding: const EdgeInsets.fromLTRB(22, 4, 22, 24),
                child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                  Row(crossAxisAlignment: CrossAxisAlignment.end, children: [
                    PixelMascot(state: _mascot, size: 92),
                    const SizedBox(width: 6),
                    Expanded(
                      child: Padding(
                        padding: const EdgeInsets.only(bottom: 52),
                        child: SpeechBubble(
                          text: _mascot == MascotState.error
                              ? (context.app.lang == 'tr' ? 'Hmm, bir şey ters gitti…' : 'Hmm, something went wrong…')
                              : _mascot == MascotState.think
                                  ? context.t('ai_thinking')
                                  : (login ? context.t('login_sub') : context.t('signup_sub')),
                        ),
                      ),
                    ),
                  ]),
                  const SizedBox(height: 8),
                  GradientText(login ? context.t('welcome_back') : context.t('create_account'), style: displayStyle(34)),
                  const SizedBox(height: 22),
                  Glass(
                    radius: 28,
                    strong: true,
                    padding: const EdgeInsets.all(18),
                    child: AutofillGroup(
                      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                        AnimatedSize(
                          duration: const Duration(milliseconds: 250),
                          child: login
                              ? const SizedBox(width: double.infinity)
                              : Padding(
                                  padding: const EdgeInsets.only(bottom: 12),
                                  child: GlassField(
                                    fieldKey: const Key('auth_name'),
                                    controller: _name,
                                    hint: context.t('name'),
                                    icon: Icons.badge_outlined,
                                    textCapitalization: TextCapitalization.words,
                                  ),
                                ),
                        ),
                        GlassField(
                          fieldKey: const Key('auth_email'),
                          controller: _email,
                          hint: context.t('email'),
                          icon: Icons.alternate_email_rounded,
                          keyboard: TextInputType.emailAddress,
                        ),
                        const SizedBox(height: 12),
                        GlassField(
                          fieldKey: const Key('auth_password'),
                          controller: _pw,
                          hint: context.t('password'),
                          icon: Icons.lock_outline_rounded,
                          obscure: !_showPw,
                          onSubmitted: (_) => _submit(),
                          suffix: IconButton(
                            icon: Icon(_showPw ? Icons.visibility_off_rounded : Icons.visibility_rounded, color: QC.muted, size: 20),
                            onPressed: () => setState(() => _showPw = !_showPw),
                          ),
                        ),
                        if (_needTotp) ...[
                          const SizedBox(height: 12),
                          GlassField(
                            fieldKey: const Key('auth_totp'),
                            controller: _totp,
                            hint: context.t('totp'),
                            icon: Icons.shield_outlined,
                            keyboard: TextInputType.number,
                            mono: true,
                            autofocus: true,
                          ),
                        ],
                        if (_error != null) ...[
                          const SizedBox(height: 12),
                          Row(children: [
                            const Icon(Icons.info_outline_rounded, color: QC.orange2, size: 18),
                            const SizedBox(width: 8),
                            Expanded(child: Text(_error!, style: const TextStyle(color: QC.orange2, fontSize: 13.5))),
                          ]),
                        ],
                        const SizedBox(height: 18),
                        GradientButton(
                          key: const Key('auth_submit'),
                          label: login ? context.t('login') : context.t('signup'),
                          loading: _busy,
                          onPressed: _submit,
                        ),
                        if (login)
                          TextButton(
                            onPressed: _forgot,
                            child: Text(context.t('forgot'), style: const TextStyle(color: QC.muted)),
                          ),
                      ]),
                    ),
                  ),
                  const SizedBox(height: 14),
                  TextButton(
                    onPressed: () => setState(() {
                      mode = login ? AuthMode.signup : AuthMode.login;
                      _error = null;
                      _needTotp = false;
                      _mascot = MascotState.idle;
                    }),
                    child: Text(login ? context.t('no_account') : context.t('have_account'),
                        style: TextStyle(color: AccentScope.of(context).b, fontWeight: FontWeight.w600)),
                  ),
                ]),
              ),
            ),
          ]),
        ),
      ),
    );
  }
}
